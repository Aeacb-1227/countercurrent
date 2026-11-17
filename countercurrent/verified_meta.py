"""Repo-pinned complete opponent observations; never synthesize a composition.

Owner CSVs are the opponent-only projections of data/battle_logs. Public cores
with two members are usage evidence, never teams. Source windows and missing
moves/IVs stay distinct from the simulated rankings equipment assumptions.
"""
from collections import defaultdict
import csv
from hashlib import sha256
from io import StringIO
import json
from math import isfinite
from pathlib import Path

from .meta_opponent_log import canonical_token, parse_csv
from .rulesets import is_mega_form, ruleset_preflight

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'data/meta/2026-11-06-public-usage-snapshot.csv'
WEIGHTED_PIN = ROOT / 'data/meta/2026-11-17-gl-provenance.json'
WEIGHTED_MAX_SCENARIOS = 3000
OWNER_WEIGHTS = {'great': 1., 'great_mega_no_mega': 1., 'great_mega_with_mega': .102,
                 'rule_changed': .25}
OWNER_RULES = {'great': 'ordinary_great_1500_v1',
               'great-mega': 'mega_great_1500_v1',
               'great-mega-halloween': 'mega_halloween_1500_v1'}
OWNER_ALIASES = {
    'Castform (Normal)': 'castform', 'Morpeko': 'morpeko_full_belly',
    'Shadow Alolan Ninetales': 'ninetales_alolan_shadow', 'Alolan Ninetales': 'ninetales_alolan',
    'Hisuian Electrode': 'electrode_hisuian', 'Galarian Corsola': 'corsola_galarian',
    'Galarian Weezing': 'weezing_galarian', 'Gourgeist': 'gourgeist_average',
    'Shadow Giratina': 'giratina_altered_shadow',
    **{f'Mega {name}': name.lower() + '_mega' for name in
       ('Sableye', 'Dragonite', 'Malamar', 'Mawile', 'Houndoom')},
}


def _resolve(catalog, token):
    if token in catalog.species:
        return token
    names = defaultdict(set)
    for sid, species in catalog.species.items():
        name = species['speciesName']
        names[canonical_token(name)].add(sid)
        if name.endswith(' (Shadow)'):
            names[canonical_token('Shadow ' + name[:-9])].add(sid)
    found = names[canonical_token(token)]
    if len(found) != 1:
        raise ValueError('Unresolved verified opponent form: ' + token)
    return next(iter(found))


def _citation(path, number, **fields):
    return dict(path=str(path.relative_to(ROOT)), row=number,
                sha256=sha256(path.read_bytes()).hexdigest(), **fields)


def public_rows():
    with PUBLIC.open() as stream:
        for number, row in enumerate(csv.DictReader(stream), 2):
            # This pin labels all its samples Mega; never relabel as open GL.
            format_id = row['league'] + ('-mega' if row['cup'] == 'Mega' else '')
            yield number, row, format_id


def verified_scenarios(catalog, format_id):
    from .opponent_moveset_pool import load_rankings, recommended_build
    grouped = {}
    observations, exclusions = 0, []
    seen = set()
    for path in sorted((ROOT / 'data/meta').glob('*-opponents.csv')):
        rows = parse_csv(path.read_text())
        for number, row in enumerate(rows, 2):
            if row.format_id != format_id or row.identity in seen:
                continue
            seen.add(row.identity)
            try:
                ids = tuple(_resolve(catalog, name) for name in row.opponent_team)
            except ValueError as exc:
                exclusions.append(dict(path=str(path.relative_to(ROOT)), row=number, reason=str(exc)))
                continue
            citation = _citation(path, number, battle_id=row.battle_id, source=row.source,
                                 observed_date=row.observed_date.isoformat() if row.observed_date else None,
                                 reported_date=row.reported_date.isoformat(), format_id=row.format_id,
                                 observed_tokens=list(row.opponent_team), species_ids=list(ids))
            entry = grouped.setdefault(ids, dict(count=0, source=[]))
            entry['count'] += 1
            entry['source'].append(citation)
            observations += 1
    for number, row, scope in public_rows():
        if scope != format_id or row['source'] != 'GO Battle Log' or row['section'] not in {'top_teams', 'top_cores'}:
            continue
        tokens = row['pokemon'].replace('+', '/').split('/')
        if len(tokens) != 3:
            continue
        if row['value_kind'] == 'wl':
            games = sum(int(n) for n in row['value'].split('-'))
        elif row['value_kind'] == 'count':
            games = int(row['value'])
        else:
            continue
        ids = tuple(_resolve(catalog, token) for token in tokens)
        citation = _citation(PUBLIC, number, source='https://gobattlelog.com/', format_id=scope,
                             window_start=row['window_start'], window_end=row['window_end'],
                             observed_tokens=tokens, species_ids=list(ids), observed_count=games)
        entry = grouped.setdefault(ids, dict(count=0, source=[]))
        entry['count'] += games
        entry['source'].append(citation)
        observations += games
    if not grouped:
        raise ValueError('No verified complete teams for requested format ' + format_id + '; provide explicit hypothesis scenarios or verified evidence')
    if format_id != 'great':
        raise ValueError('No format-matched pinned recommended moveset rankings for ' + format_id + '; Great League rankings cannot certify another format')
    rankings = load_rankings()
    from .experiments import Build
    scenarios = []
    for index, (ids, entry) in enumerate(sorted(grouped.items())):
        team = [recommended_build(catalog, Build(sid, '', ()), rankings.get(sid)).json() for sid in ids]
        scenarios.append(dict(id=f'verified-{format_id}-{index+1}', basis='observed_complete_team',
                              weight=entry['count'], team=team, source=entry['source'],
                              source_ref='; '.join(c['path'] + ':' + str(c['row']) for c in entry['source'])))
    return scenarios, dict(format_id=format_id, observation_count=observations,
                          complete_team_count=len(scenarios), excluded=exclusions,
                          equipment_basis='pinned_exact_form_rankings_recommendation_not_observed_moves',
                          order_basis='reported_named_order_not_independently_verified_lead',
                          counts_basis='observed_sample_counts_not_population_priors',
                          battle_log_projection='data/meta/*-opponents.csv; no personal outcomes read')


def _read_pin(path):
    try:
        return path.read_bytes()
    except FileNotFoundError as exc:
        raise ValueError(f'Missing weighted evidence snapshot {path}') from exc


def public_open_form(catalog, token):
    sid = _resolve(catalog, token)
    info = catalog.species[sid]
    return info.get('released') is True and not is_mega_form(info)


def _modeled_opponent_build(catalog, sid, rankings):
    """Use an exact legal recommendation when available, then source equipment."""
    from .experiments import Build
    from .opponent_moveset_pool import recommended_build

    pokemon = catalog.species[sid]
    try:
        return recommended_build(catalog, Build(sid, '', ()), rankings.get(sid)), 'exact_rankings'
    except ValueError:
        # Legacy/Mega forms can lack a legal exact-form recommendation. Keep
        # their identity and choose legal source moves explicitly as a model.
        moves = rankings.get(sid, {}).get('moveset') or ()
        if is_mega_form(pokemon):
            base = sid.split('_mega')[0]
            moves = rankings.get(base, {}).get('moveset') or ()
        fast = sorted(set(pokemon['fastMoves']),
                      key=lambda m: (m not in moves, -catalog.moves[m]['energyGain'] /
                                     max(1, catalog.moves[m].get('turns', 1)), m))[0]
        charges = sorted(set(pokemon['chargedMoves']),
                         key=lambda m: (m not in moves, -catalog.moves[m]['power'] /
                                        max(1, catalog.moves[m]['energy']), m))
        return Build(sid, fast, tuple(sorted(charges[:pokemon.get('maximumChargedSlots', 2)]))), 'source_fallback'


def weighted_scenarios(catalog, format_id, raw_weights=None):
    from .opponent_moveset_pool import load_rankings

    if format_id != 'great':
        raise ValueError('No weighted complete teams for requested format ' + format_id)
    raw_weights = {} if raw_weights is None else raw_weights
    if type(raw_weights) is not dict or set(raw_weights) - set(OWNER_WEIGHTS) or any(
            type(value) not in (int, float) or not isfinite(value) or not 0 < value <= 1
            for value in raw_weights.values()):
        raise ValueError('owner_cup_weights must specify positive fractions for known owner buckets')
    weights = {**OWNER_WEIGHTS, **raw_weights}
    manifest = json.loads(_read_pin(WEIGHTED_PIN))
    sources, excluded, grouped, cores, species = [], [], {}, [], []
    equipment = {}
    rankings = load_rankings()

    def add(ids, citation):
        scope = citation['format_id']
        # Source display order is the single declared simulation hypothesis.
        # Keep cup scopes distinct even for otherwise identical observations.
        grouped.setdefault((scope, ids), []).append(citation)

    seen = set()
    for path in sorted((ROOT / 'data/meta').glob('*-opponents.csv')):
        payload = path.read_bytes()
        rows = parse_csv(payload.decode())
        checksum = sha256(payload).hexdigest()
        dates = [r.reported_date.isoformat() for r in rows]
        owner_source = dict(id='owner', path=str(path.relative_to(ROOT)), sha256=checksum,
                            sample_size=len(rows), window=f'{min(dates)} to {max(dates)} (report dates)',
                            weight=1., weight_basis='base; see owner_cup_weights')
        sources.append(owner_source)
        for number, row in enumerate(rows, 2):
            if row.identity in seen:
                continue
            seen.add(row.identity)
            ids = tuple(OWNER_ALIASES.get(token) or _resolve(catalog, token) for token in row.opponent_team)
            if any(catalog.species[sid].get('released') is not True for sid in ids):
                raise ValueError(f'Owner row {path.name}:{number} requires an unreleased or unknown form')
            mega = any(is_mega_form(catalog.species[sid]) for sid in ids)
            bucket = ('great' if row.format_id == 'great' else
                      ('great_mega_with_mega' if mega else 'great_mega_no_mega')
                      if row.format_id == 'great-mega' else 'rule_changed')
            add(ids, dict(path=owner_source['path'], row=number, sha256=checksum, source_id='owner',
                          format_id=row.format_id, source=row.source, battle_id=row.battle_id,
                          reported_date=row.reported_date.isoformat(),
                          observed_date=row.observed_date.isoformat() if row.observed_date else None,
                          observed_tokens=list(row.opponent_team), species_ids=list(ids),
                          form_assumptions={token: OWNER_ALIASES[token] for token in row.opponent_team
                                            if token in {'Gourgeist', 'Shadow Giratina'}},
                          observed_count=1, weight=weights[bucket], has_mega_or_primal=mega))

    for source in manifest['sources']:
        path = WEIGHTED_PIN.parent / source['path']
        payload = _read_pin(path)
        checksum = sha256(payload).hexdigest()
        if checksum != source['sha256']:
            raise ValueError(f'Weighted evidence SHA-256 mismatch for {path}')
        source_weight = source['quality'] * source['freshness']
        counters = dict(admitted_rows=0, admitted_team_observations=0, excluded_rows=0)
        sources.append({**source, **counters, 'path': str(path.relative_to(ROOT)), 'weight': source_weight})
        audit_source = sources[-1]
        for number, row in enumerate(csv.DictReader(StringIO(payload.decode())), 2):
            tokens = row['species_ids'].split('/')
            width = {'teams': 3, 'cores': 2, 'species': 1}[source['kind']]
            citation = dict(path=audit_source['path'], row=number, sha256=checksum,
                            input_row=int(row['input_row']), source=source['url'],
                            format_id=source['format_id'], source_id=source['id'],
                            fetched=source['fetched'], window=source['window'])
            try:
                ids = tuple(_resolve(catalog, label) for label in tokens)
                if len(ids) != width or len({catalog.species[s]['dex'] for s in ids}) != width:
                    raise ValueError('Incorrect member count or repeated Pokédex species')
                if any(not public_open_form(catalog, s) for s in ids):
                    raise ValueError('Source-unreleased or Mega form outside the open-GL evidence scope')
            except ValueError as exc:
                excluded.append({**citation, 'tokens': tokens, 'reason': str(exc)})
                audit_source['excluded_rows'] += 1
                continue
            audit_source['admitted_rows'] += 1
            citation.update(species_ids=list(ids), weight=source_weight)
            if row.get('published_labels'):
                citation['observed_tokens'] = row['published_labels'].split('/')
            if row.get('count'):
                citation['observed_count'] = int(row['count'])
            if row.get('share_pct'):
                citation['share_pct'] = float(row['share_pct'])
            if width == 3:
                citation['weight'] *= citation['observed_count']
                audit_source['admitted_team_observations'] += citation['observed_count']
                add(ids, citation)
            elif width == 2:
                cores.append(citation)
            else:
                species.append(citation)

    if not any(scope == format_id for scope, _ in grouped):
        raise ValueError('No weighted complete teams for requested format ' + format_id)
    scenarios, scopes = [], {}
    for i, ((scope, ids), citations) in enumerate(sorted(grouped.items()), 1):
        for sid in ids:
            if sid not in equipment:
                equipment[sid] = _modeled_opponent_build(catalog, sid, rankings)
        identity = f'weighted-{scope}-{i}'
        scopes[identity] = OWNER_RULES[scope]
        scenarios.append(dict(id=identity, basis='observed_complete_team',
                              weight=sum(c['weight'] for c in citations), source=citations,
                              team=[equipment[sid][0].json() for sid in ids],
                              source_ref='; '.join(f"{c['path']}:{c['row']}" for c in citations)))
    return scenarios, dict(
        format_id=format_id, complete_team_count=len(scenarios),
        observation_count=sum(c['observed_count'] for citations in grouped.values() for c in citations),
        mode='weighted_evidence', owner_cup_weights=weights, sources=sources, excluded=excluded,
        owner_observations=dict((scope, sum(c['source_id'] == 'owner'
                                          for (observed_scope, _), citations in grouped.items()
                                          if observed_scope == scope for c in citations))
                                for scope in OWNER_RULES),
        mega_weight_source=manifest['mega_weight'], scenario_rule_ids=scopes,
        core_evidence=cores, species_evidence=species, pvpoke_usage_weight=0,
        equipment_basis_by_species={sid: item[1] for sid, item in equipment.items()},
        order_basis='source display order used as a simulation hypothesis; PokeSHIORI parties merge normal and Shadow',
        counts_basis='weighted observed counts with overlapping PokeSHIORI windows; holoholo is corroboration only')


def scenario_rulesets(catalog, audit, own_ruleset):
    if not audit or audit.get('mode') != 'weighted_evidence':
        return {}
    by_id = {identity: ruleset_preflight({'ruleset_id': identity, 'format_id': scope},
                                        catalog=catalog)
             for scope, identity in OWNER_RULES.items()}
    by_id[own_ruleset['ruleset_id']] = own_ruleset
    return {scenario: by_id[identity] for scenario, identity in audit['scenario_rule_ids'].items()}


def resolve_opponents(catalog, request):
    """Materialize only when explicitly requested; saved requests keep citations."""
    source = request.get('opponent_source')
    if source is None:
        if 'owner_cup_weights' in request:
            raise ValueError('owner_cup_weights requires weighted_evidence')
        return request, None
    if source == 'weighted_evidence':
        scenarios, audit = weighted_scenarios(catalog, request['format_id'], request.get('owner_cup_weights'))
    elif source == 'verified' and 'owner_cup_weights' not in request:
        scenarios, audit = verified_scenarios(catalog, request['format_id'])
    else:
        raise ValueError('opponent_source must be verified or weighted_evidence; hypotheses require explicit scenarios')
    if 'scenarios' in request and request['scenarios'] != scenarios:
        raise ValueError('Verified opponent scenarios differ from pinned source rows')
    return {**request, 'scenarios': scenarios}, audit
