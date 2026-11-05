"""Persistent, versioned exact-loadout facts consumed by complete-team search.

No recommended equipment, individual viability ranking, ownership, or usage
filter enters this index. Contextual roles require full-team battle evidence.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import deepcopy
from dataclasses import asdict
from heapq import merge
from itertools import combinations
import json
from math import ceil
from pathlib import Path
import sqlite3
import zlib

from .catalog import Catalog, load_reference_cpm
from .experiment_cache import dependencies, digest
from .experiments import check_cancelled, modeled_member, parse_build, source_pool
from .rulesets import RULESETS, filter_pool, ruleset_preflight
from .today_log import _private_path
from .trait_index import TRAITS, loadout_traits, species_traits
from research_engine.battle_state_core import Move, _effect_vectors, effect_probability


SCHEMA_VERSION = 2
DEFAULT_RULESET = 'ordinary_great_1500_v1'
DEFAULT_DB = Path.home() / '.cache' / 'countercurrent' / 'loadout_atlas.sqlite3'


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def _row_payload(value):
    try:
        return json.loads(zlib.decompress(value))
    except (TypeError, ValueError, zlib.error) as exc:
        raise ValueError('Atlas loadout integrity check failed; cached data preserved') from exc


def _rules(catalog, identity):
    if type(identity) is not str or identity not in RULESETS:
        raise ValueError('Unknown atlas ruleset_id')
    league = RULESETS[identity][0]
    label = ('mega-halloween-cup-hypothesis' if identity == 'mega_halloween_1500_v1' else
             league + ('-mega-hypothesis' if identity.startswith('mega_') else '-hypothesis'))
    return ruleset_preflight(dict(format_id=label, ruleset_id=identity,
                                 eligibility_mode='source_all'), catalog=catalog)


def _slot_count(p):
    f, c = len(set(p['fastMoves'])), len(set(p['chargedMoves']))
    return f * (c + c * (c - 1) // 2)


def _ids(catalog, values):
    if values is None:
        return sorted(catalog.species)
    if (type(values) is not list or not values or
            any(type(s) is not str or s not in catalog.species for s in values) or
            len(set(values)) != len(values)):
        raise ValueError('Atlas species must be distinct exact source form IDs')
    return list(values)


def _move_fact(raw):
    move = Move.from_gm(raw)
    own, opposing = _effect_vectors(move)
    return dict(type=move.move_type, power=move.power, energy_cost=move.energy_cost,
                energy_gain=move.energy_gain, turns=move.turns,
                self_stages=list(own), opponent_stages=list(opposing),
                effect_probability=effect_probability(move),
                damage_method=move.damage_method, is_mega_move=move.is_mega_move)


def _cadence(fast, cost):
    if fast.energy_gain <= 0:
        return None
    energy, elapsed, times = 0, 0, []
    for _ in range(3):
        moves = max(0, ceil((cost - energy) / fast.energy_gain))
        elapsed += moves * fast.turns
        energy = min(100, energy + moves * fast.energy_gain) - cost
        times.append(elapsed)
    # This counts Fast Attack turns only, not charged-action/animation time.
    return times


class LoadoutAtlas:
    def __init__(self, path=DEFAULT_DB):
        self.path = _private_path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.path, timeout=30)
        self.db.row_factory = sqlite3.Row
        version = self.db.execute('PRAGMA user_version').fetchone()[0]
        tables = {r[0] for r in self.db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if version not in (0, SCHEMA_VERSION) or tables and 'atlas_versions' not in tables:
            self.db.close()
            raise ValueError('Unsupported atlas database schema; preserve it and choose a new database')
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS atlas_versions (
                version_id TEXT PRIMARY KEY, payload TEXT NOT NULL, checksum TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS partitions (
                partition_id TEXT PRIMARY KEY, species_id TEXT NOT NULL,
                payload TEXT NOT NULL, checksum TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS version_forms (
                version_id TEXT NOT NULL REFERENCES atlas_versions(version_id),
                species_id TEXT NOT NULL, partition_id TEXT NOT NULL REFERENCES partitions(partition_id),
                PRIMARY KEY(version_id,species_id));
            CREATE TABLE IF NOT EXISTS loadouts (
                row_id INTEGER PRIMARY KEY,
                partition_id TEXT NOT NULL REFERENCES partitions(partition_id),
                loadout_key TEXT NOT NULL, fast_move TEXT NOT NULL,
                charged_slots INTEGER NOT NULL, modelable_profiles INTEGER NOT NULL,
                charged_first TEXT NOT NULL, charged_second TEXT,
                payload BLOB NOT NULL, checksum TEXT NOT NULL,
                UNIQUE(partition_id,loadout_key));
            CREATE TABLE IF NOT EXISTS loadout_traits (
                row_id INTEGER NOT NULL REFERENCES loadouts(row_id), trait TEXT NOT NULL,
                PRIMARY KEY(row_id,trait)) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS atlas_trait_lookup ON loadout_traits(trait,row_id);
            CREATE INDEX IF NOT EXISTS atlas_loadout_lookup ON loadouts(loadout_key,partition_id);
        ''')
        self.db.execute(f'PRAGMA user_version={SCHEMA_VERSION}')
        self.db.commit()
        self.path.chmod(0o600)
        self._verified = {}
        self._verification_token = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None

    def _version(self, catalog, ruleset_id, *, create=False):
        deps = dependencies(catalog)
        identity = digest(dict(schema=SCHEMA_VERSION, dependencies=deps, ruleset_id=ruleset_id))
        existing = self.db.execute('SELECT payload,checksum FROM atlas_versions WHERE version_id=?', (identity,)).fetchone()
        if existing is None:
            if not create:
                raise ValueError('Atlas version is missing for current source/mechanics/ruleset; build or resume it')
            metadata = dict(version_id=identity, dependencies=deps, ruleset_id=ruleset_id,
                            source_timestamp=catalog.raw.get('timestamp'),
                            inventory=[dict(species_id=s, source_slot_combinations=_slot_count(p))
                                       for s, p in sorted(catalog.species.items())])
            with self.db:
                self.db.execute('INSERT INTO atlas_versions VALUES (?,?,?)', (identity, _json(metadata), digest(metadata)))
            return metadata
        metadata = json.loads(existing['payload'])
        if digest(metadata) != existing['checksum'] or metadata.get('version_id') != identity:
            raise ValueError('Atlas version integrity check failed; preserve database and use a new path')
        return metadata

    def _partition_id(self, catalog, sid, metadata):
        p = catalog.species[sid]
        forms = [p]
        if p.get('formChange') or p.get('extraChargedMoves') or p.get('nativeStatBuffs'):
            forms = [other for other in catalog.species.values() if other.get('dex') == p.get('dex')]
        moves = sorted({mid for form in forms for key in ('fastMoves','chargedMoves','extraChargedMoves')
                        for mid in form.get(key, [])})
        return digest(dict(schema=SCHEMA_VERSION, engine=metadata['dependencies']['engine_sha256'],
                           cpm=metadata['dependencies']['cpm_sha256'], ruleset_id=metadata['ruleset_id'],
                           species_id=sid, forms=forms, moves={mid: catalog.moves[mid] for mid in moves}))

    def _partition(self, partition_id):
        token = (self.db.execute('PRAGMA data_version').fetchone()[0],self.db.total_changes)
        if token != self._verification_token:
            self._verified.clear()
            self._verification_token = token
        if partition_id in self._verified:
            return self._verified[partition_id]
        entry = self.db.execute('SELECT payload,checksum FROM partitions WHERE partition_id=?', (partition_id,)).fetchone()
        if entry is None:
            return None
        header = json.loads(entry['payload'])
        if digest(header) != entry['checksum']:
            raise ValueError('Atlas partition integrity check failed; cached data preserved')
        rows = self.db.execute('SELECT * FROM loadouts WHERE partition_id=? ORDER BY loadout_key',
                               (partition_id,)).fetchall()
        if (len(rows) != header['factual_rows'] or
                digest([(r['loadout_key'],r['checksum']) for r in rows]) != header['rows_digest'] or
                header['factual_rows'] + header['deferred_factual_rows'] != header['source_slot_combinations']):
            raise ValueError('Atlas partition coverage integrity check failed; cached data preserved')
        expected_traits = set()
        for row in rows:
            payload = _row_payload(row['payload'])
            if digest(payload) != row['checksum'] or payload.get('loadout_key') != row['loadout_key']:
                raise ValueError('Atlas loadout integrity check failed; cached data preserved')
            expected_columns = (payload['fast_move'],payload['charged_slots'],payload['modelable_profile_count'],
                                payload['charged_moves'][0],payload['charged_moves'][1] if payload['charged_slots']==2 else None)
            if tuple(row[k] for k in ('fast_move','charged_slots','modelable_profiles','charged_first','charged_second')) != expected_columns:
                raise ValueError('Atlas lookup-column integrity check failed; cached data preserved')
            expected_traits.update((row['row_id'],trait) for trait in payload['traits'])
        indexed_traits = set(tuple(r) for r in self.db.execute(
            'SELECT t.row_id,t.trait FROM loadout_traits t JOIN loadouts l ON l.row_id=t.row_id WHERE l.partition_id=?',
            (partition_id,)))
        if indexed_traits != expected_traits:
            raise ValueError('Atlas trait-index integrity check failed; cached data preserved')
        self._verified[partition_id] = header
        return header

    def _compute(self, catalog, sid, metadata, rules, cancelled, coverage_cache):
        p, cpms = catalog.species[sid], load_reference_cpm()
        groups, census = source_pool(catalog, [sid], eligibility='source_all', ruleset=rules, cancelled=cancelled)
        builds = [b for group in groups.values() for b in group]
        features = species_traits(catalog, p, cpms)
        features['dynamic_form_route'] = p.get('formChange')
        if p.get('formChange') or p.get('extraChargedMoves') or p.get('nativeStatBuffs'):
            features['dynamic_form_source_profiles'] = {
                other['speciesId']: {k: other.get(k) for k in
                    ('baseStats','types','fastMoves','chargedMoves','extraChargedMoves','nativeStatBuffs','formChange')}
                for other in catalog.species.values() if other.get('dex') == p.get('dex')}
        profiles, seen = [], set()
        for b in builds:
            key = (b.level, b.mega_level)
            if key in seen:
                continue
            seen.add(key)
            member = modeled_member(catalog, b, cpms, ruleset=rules)
            fighter = member.combatant
            profiles.append(dict(level=b.level, mega_level=b.mega_level,
                active_attack=fighter.attack, active_defense=fighter.defense, hp=fighter.max_hp,
                initial_state=asdict(member.special_state) if member.special_state is not None else None,
                aegislash_stats=asdict(member.aegislash_stats) if member.aegislash_stats else None,
                minior_stats=asdict(member.minior_stats) if member.minior_stats else None))
        features['ruleset_stat_profiles'] = profiles
        by_loadout = defaultdict(list)
        for b in builds:
            by_loadout[(b.fast_move, tuple(sorted(b.charged_moves)))].append(b.json())
        all_moves = sorted(set(p['fastMoves']) | set(p['chargedMoves']) | set(p.get('extraChargedMoves', [])))
        facts = {m: _move_fact(catalog.moves[m]) for m in all_moves}
        rows = []
        # Smeargle's source union is not a verified freely selectable kit.
        # Keep the entire Cartesian count/disposition; never materialize nearly
        # a million invented builds or silently remove this form from coverage.
        deferred = _slot_count(p) if sid == 'smeargle' else 0
        if not deferred:
            charges = sorted(set(p['chargedMoves']))
            for fast in sorted(set(p['fastMoves'])):
                move = Move.from_gm(catalog.moves[fast])
                for pair in merge(((m,) for m in charges), combinations(charges, 2)):
                    check_cancelled(cancelled)
                    row = loadout_traits(catalog, p, fast, pair, features, coverage_cache=coverage_cache)
                    row['loadout_key'] = row.pop('key')
                    row.update(modelable_profile_count=len(by_loadout[(fast,pair)]),
                               modelable_profiles=by_loadout[(fast,pair)],
                               fast_turns_to_three_repeated_charges={m: _cadence(move, catalog.moves[m]['energy']) for m in pair},
                               cadence_basis='fast_attack_turns_only_excludes_charged_action_time',
                               contextual_roles_assigned=False, live_legal_verified=None,
                               move_obtainability_verified=None)
                    rows.append(row)
        rows.sort(key=lambda r:r['loadout_key'])
        header = dict(species_id=sid, species_features=features, move_facts=facts,
                      source_slot_combinations=_slot_count(p), factual_rows=len(rows),
                      deferred_factual_rows=deferred,
                      disposition='requires_copy_acquisition_contract' if deferred else 'factual_profiles_computed',
                      census=census[0], builds=[b.json() for b in builds],
                      rows_digest=digest([(r['loadout_key'],digest(r)) for r in rows]))
        return header, rows

    def build(self, catalog, *, ruleset_id=DEFAULT_RULESET, species_ids=None,
              max_new_forms=None, cancelled=None, progress=None):
        if max_new_forms is not None and (type(max_new_forms) is not int or max_new_forms < 0):
            raise ValueError('max_new_forms must be a nonnegative integer')
        catalog = catalog.snapshot()
        selected = sorted(_ids(catalog, species_ids))
        rules = _rules(catalog, ruleset_id)
        metadata = self._version(catalog, ruleset_id, create=True)
        computed, reused, cache = 0, 0, {}
        for sid in selected:
            check_cancelled(cancelled)
            if dependencies(catalog) != metadata['dependencies']:
                raise ValueError('Atlas dependencies changed during build; restart before resuming')
            partition_id = self._partition_id(catalog, sid, metadata)
            header = self._partition(partition_id)
            if header is None:
                if max_new_forms is not None and computed >= max_new_forms:
                    break
                header, rows = self._compute(catalog, sid, metadata, rules, cancelled, cache)
                if header['factual_rows'] + header['deferred_factual_rows'] != _slot_count(catalog.species[sid]):
                    raise ValueError('Atlas source census does not match computed/disposed rows')
                with self.db:
                    self.db.execute('INSERT INTO partitions VALUES (?,?,?,?)',
                        (partition_id,sid,_json(header),digest(header)))
                    self.db.executemany('INSERT INTO loadouts (partition_id,loadout_key,fast_move,charged_slots,modelable_profiles,charged_first,charged_second,payload,checksum) VALUES (?,?,?,?,?,?,?,?,?)',
                        [(partition_id,r['loadout_key'],r['fast_move'],r['charged_slots'],
                          r['modelable_profile_count'],r['charged_moves'][0],
                          r['charged_moves'][1] if r['charged_slots']==2 else None,
                          zlib.compress(_json(r).encode()),digest(r)) for r in rows])
                    row_ids = {r['loadout_key']:r['row_id'] for r in self.db.execute(
                        'SELECT row_id,loadout_key FROM loadouts WHERE partition_id=?',(partition_id,))}
                    self.db.executemany('INSERT INTO loadout_traits VALUES (?,?)',
                        [(row_ids[r['loadout_key']],trait) for r in rows for trait in r['traits']])
                computed += 1
            else:
                reused += 1
            with self.db:
                self.db.execute('INSERT OR IGNORE INTO version_forms VALUES (?,?,?)',
                                (metadata['version_id'],sid,partition_id))
            if progress is not None:
                progress(dict(species_id=sid, computed_forms=computed, reused_forms=reused))
        result = self.manifest(catalog, ruleset_id=ruleset_id)
        result.update(computed_forms_this_call=computed,reused_forms_this_call=reused)
        return result

    def manifest(self, catalog, *, ruleset_id=DEFAULT_RULESET):
        metadata = self._version(catalog, ruleset_id)
        links = self.db.execute('SELECT species_id,partition_id FROM version_forms WHERE version_id=? ORDER BY species_id',
                                (metadata['version_id'],)).fetchall()
        forms = []
        for link in links:
            if link['partition_id'] != self._partition_id(catalog,link['species_id'],metadata):
                raise ValueError('Atlas manifest dependency integrity check failed')
            h = self._partition(link['partition_id'])
            forms.append({k: h[k] for k in ('species_id','source_slot_combinations','factual_rows',
                                            'deferred_factual_rows','disposition')})
        total = sum(r['source_slot_combinations'] for r in metadata['inventory'])
        factual = sum(r['factual_rows'] for r in forms)
        deferred = sum(r['deferred_factual_rows'] for r in forms)
        return dict(schema_version=SCHEMA_VERSION,version_id=metadata['version_id'],
                    dependencies=metadata['dependencies'],ruleset_id=ruleset_id,
                    source_timestamp=metadata['source_timestamp'], source_species_forms=len(metadata['inventory']),
                    completed_forms=len(forms), missing_forms=len(metadata['inventory'])-len(forms),
                    source_slot_combinations=total, factual_rows=factual,deferred_factual_rows=deferred,
                    all_forms_accounted=len(forms)==len(metadata['inventory']) and factual+deferred==total,
                    all_source_loadouts_have_factual_profiles=factual==total, forms=forms,
                    strategic_rankings_available=False,live_legality_verified=False)

    def query(self, catalog, *, ruleset_id=DEFAULT_RULESET, species_id=None, fast_move=None,
              contains_charged_moves=None, require_traits=None, charged_slots=None, modelable_only=False,
              limit=30, cursor=None, expected_version_id=None, expected_query_sha256=None):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError('Atlas query limit must be 1..1000')
        if species_id is not None and (type(species_id) is not str or species_id not in catalog.species):
            raise ValueError('Unknown atlas species/form')
        if fast_move is not None and (type(fast_move) is not str or fast_move not in catalog.moves):
            raise ValueError('Unknown exact fast move ID')
        traits = [] if require_traits is None else require_traits
        charges = [] if contains_charged_moves is None else contains_charged_moves
        if (type(traits) is not list or any(type(t) is not str or t not in TRAITS for t in traits)
                or len(set(traits)) != len(traits)):
            raise ValueError('Unknown or duplicate factual trait')
        if (type(charges) is not list or len(charges)>2
                or any(type(m) is not str or m not in catalog.moves for m in charges)
                or len(set(charges))!=len(charges)):
            raise ValueError('Exact distinct charged move IDs required')
        if charged_slots is not None and (type(charged_slots) is not int or charged_slots not in (1,2)):
            raise ValueError('charged_slots must be 1 or 2')
        if type(modelable_only) is not bool:
            raise ValueError('modelable_only must be boolean')
        metadata = self._version(catalog, ruleset_id)
        query_hash = digest(dict(species_id=species_id,fast_move=fast_move,charged_moves=sorted(charges),
                                 traits=sorted(traits),charged_slots=charged_slots,modelable_only=modelable_only))
        if ((cursor is not None and (expected_version_id is None or expected_query_sha256 is None)) or
                expected_version_id not in (None, metadata['version_id'])):
            raise ValueError('Atlas cursor requires the same source/mechanics/ruleset version')
        if expected_query_sha256 not in (None,query_hash):
            raise ValueError('Atlas query changed between pages')
        links = {r['species_id']:r['partition_id'] for r in self.db.execute(
            'SELECT species_id,partition_id FROM version_forms WHERE version_id=?',(metadata['version_id'],))}
        scope = ([species_id] if species_id is not None else [r['species_id'] for r in metadata['inventory']])
        # Validate all indexed query-scope partitions before filtering. A damaged
        # lookup index must not turn a real affordance into an apparent zero match.
        for sid in scope:
            if sid in links:
                if links[sid] != self._partition_id(catalog,sid,metadata):
                    raise ValueError('Atlas form dependency integrity check failed')
                self._partition(links[sid])
        clauses, args = ['v.version_id=?'], [metadata['version_id']]
        for column, value in [('v.species_id',species_id),('l.fast_move',fast_move),('l.charged_slots',charged_slots)]:
            if value is not None:
                clauses.append(column+'=?'); args.append(value)
        if cursor is not None:
            if type(cursor) is not str:
                raise ValueError('Atlas cursor must be a loadout key')
            clauses.append('l.loadout_key>?');args.append(cursor)
        if modelable_only:
            clauses.append('l.modelable_profiles>0')
        for trait in traits:
            if TRAITS[trait].scope == 'species':
                clauses.append("EXISTS(SELECT 1 FROM json_each(p.payload,'$.species_features.traits') WHERE value=?)")
            else:
                clauses.append('EXISTS(SELECT 1 FROM loadout_traits t WHERE t.row_id=l.row_id AND t.trait=?)')
            args.append(trait)
        for move in charges:
            clauses.append('(l.charged_first=? OR l.charged_second=?)')
            args.extend((move,move))
        sql = ('SELECT l.* FROM version_forms v JOIN loadouts l ON l.partition_id=v.partition_id '
               'JOIN partitions p ON p.partition_id=v.partition_id WHERE '+ ' AND '.join(clauses)+
               ' ORDER BY l.loadout_key LIMIT ?')
        rows = self.db.execute(sql, (*args,limit+1)).fetchall()
        headers, results = {}, []
        for entry in rows[:limit]:
            pid = entry['partition_id']
            if pid not in headers:
                headers[pid] = self._partition(pid)
            h = headers[pid]
            row = _row_payload(entry['payload'])
            row.update(loadout_id=digest(dict(source=metadata['dependencies']['catalog_sha256'],
                                              key=row['loadout_key'],access_route='source_declared_slots')),
                       species_features=deepcopy(h['species_features']),
                       move_facts={mid:deepcopy(h['move_facts'][mid]) for mid in (row['fast_move'],*row['charged_moves'])},
                       automatic_extra_move_facts={mid:deepcopy(h['move_facts'][mid])
                           for mid in catalog.species[row['species_id']].get('extraChargedMoves',[])})
            results.append(row)
        unindexed = len(set(scope)-links.keys())
        deferred = sum(json.loads(r[0])['deferred_factual_rows'] for r in self.db.execute(
            'SELECT p.payload FROM version_forms v JOIN partitions p ON p.partition_id=v.partition_id '
            'WHERE v.version_id=?'+(' AND v.species_id=?' if species_id else ''),
            (metadata['version_id'],species_id) if species_id else (metadata['version_id'],)))
        return dict(status='exact_loadout_facts_not_individual_rankings',version_id=metadata['version_id'],
                    query_sha256=query_hash,results=results,page_size=len(results),
                    next_cursor=results[-1]['loadout_key'] if len(rows)>limit else None,
                    contextual_roles_assigned=False, unindexed_forms_in_query_scope=unindexed,
                    deferred_factual_rows_in_query_scope=deferred,
                    all_query_scope_forms_indexed=unindexed==0,
                    all_query_scope_loadouts_profiled=unindexed==0 and deferred==0)

    def source_pool(self, catalog, request):
        """Restore all requested source kits; no trait/default/top-N pruning."""
        rules = ruleset_preflight(request,catalog=catalog)
        metadata = self._version(catalog,rules['ruleset_id'])
        selected = _ids(catalog,request.get('candidate_species'))
        links = {r['species_id']:r['partition_id'] for r in self.db.execute(
            'SELECT species_id,partition_id FROM version_forms WHERE version_id=?',(metadata['version_id'],))}
        missing = [sid for sid in selected if sid not in links]
        if missing:
            raise ValueError(f'Atlas is incomplete for {len(missing)} requested source forms; build/resume before team search')
        groups,census = defaultdict(list),[]
        for sid in selected:
            if links[sid] != self._partition_id(catalog,sid,metadata):
                raise ValueError('Atlas form dependency integrity check failed')
            h = self._partition(links[sid])
            census.append(h['census'])
            groups[catalog.species[sid].get('dex',sid)].extend(parse_build(catalog,b) for b in h['builds'])
        pool = filter_pool(catalog,(dict(groups),census),rules['eligibility_mode'],rules)
        return pool,dict(version_id=metadata['version_id'],source_species_requested=len(selected),
                         all_requested_forms_indexed=True,
                         source_loadouts_requested=sum(r['source_loadouts'] for r in pool[1]),
                         equipment_basis='all_source_declared_loadouts_not_recommended_sets',
                         individual_loadout_ranking_used=False)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',default=str(DEFAULT_DB))
    parser.add_argument('--source',help='Optional explicit reviewed source JSON; default is repository pin')
    parser.add_argument('--ruleset-id',choices=list(RULESETS),default=DEFAULT_RULESET)
    subs=parser.add_subparsers(dest='command',required=True)
    build=subs.add_parser('build')
    build.add_argument('--species',action='append')
    build.add_argument('--max-new-forms',type=int)
    subs.add_parser('status')
    query=subs.add_parser('query')
    query.add_argument('--species');query.add_argument('--fast');query.add_argument('--charged',action='append')
    query.add_argument('--trait',action='append');query.add_argument('--charged-slots',type=int)
    query.add_argument('--modelable-only',action='store_true');query.add_argument('--limit',type=int,default=30)
    query.add_argument('--cursor');query.add_argument('--expected-version');query.add_argument('--expected-query')
    args=parser.parse_args(argv)
    try:
        catalog=Catalog.pinned(Path(args.source)) if args.source else Catalog.pinned()
        with LoadoutAtlas(args.db) as atlas:
            if args.command=='build':
                result=atlas.build(catalog,ruleset_id=args.ruleset_id,species_ids=args.species,max_new_forms=args.max_new_forms)
            elif args.command=='status':
                result=atlas.manifest(catalog,ruleset_id=args.ruleset_id)
            else:
                result=atlas.query(catalog,ruleset_id=args.ruleset_id,species_id=args.species,fast_move=args.fast,
                    contains_charged_moves=args.charged,require_traits=args.trait,charged_slots=args.charged_slots,
                    modelable_only=args.modelable_only,limit=args.limit,cursor=args.cursor,
                    expected_version_id=args.expected_version,expected_query_sha256=args.expected_query)
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
        return 0
    except (ValueError,OSError,sqlite3.Error) as exc:
        parser.exit(1,'Atlas failed: '+str(exc)+'\n')


if __name__=='__main__':
    raise SystemExit(main())
