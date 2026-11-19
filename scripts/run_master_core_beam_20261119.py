"""Bounded native Mega Master core search; never an exhaustive-optimum claim.

All 403 joint kit products and three leads enter an 8-draw native screen.
Two configurations per trio advance to 150 draws; one per trio advances to
the same frozen 600-draw battery. Bench order and buddy choice are declared
reference choices. Complete native cells are cached, including repeat draws.
"""
from pathlib import Path
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
from itertools import product
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.plan_master_cores_20261119 import prepare, TREE
from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiment_cache import ExperimentCache, dependencies, digest, validate_battle_result
from countercurrent.experiments import parse_team, battle_cell, team_json, make_side
from countercurrent.rulesets import ruleset_preflight
from countercurrent.today_log import _private_path


def save(path, value):
    temporary = path.with_suffix(path.suffix + '.partial')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.replace(path)


def buddy_for(ids):
    # Identity-based, independent of lead or equipped kit. Other placements
    # remain untested; this is not a Best Buddy optimization claim.
    return next((s for s in ('palkia_origin', 'dialga_origin', 'zacian_crowned_sword')
                 if s in ids), sorted(ids)[0])


def reference_team(catalog, rows, buddy):
    return parse_team(catalog, [dict(row, level=51.0 if row['species_id'] == buddy else 50.0)
                                for row in rows])


def init_worker():
    global CATALOG, CPMS, RULES
    CATALOG, CPMS = Catalog.pinned(), load_reference_cpm()
    RULES = ruleset_preflight(dict(format_id='master-mega', ruleset_id='mega_master_uncapped_v1'),
                              catalog=CATALOG)


def native(task):
    own, opponent = task
    start = time.monotonic()
    value = battle_cell(CATALOG, own, opponent, 'shield_tree_lookahead', 'experienced',
                        0, 'a', 900, CPMS, ruleset=RULES, shield_tree=TREE)
    return value, time.monotonic() - start


def score_row(row, cells, freq):
    draws = sum(freq.values())
    wins = sum(freq[s] * v['utility'] for s, v in cells.items())
    p = wins / draws
    return dict(row, score=p, wins_equivalent=wins, draws=draws,
                strict_wins=sum(freq[s] for s,v in cells.items() if v['winner']=='a'),
                losses=sum(freq[s] for s,v in cells.items() if v['winner']=='b'),
                ties=sum(freq[s] for s,v in cells.items() if v['winner'] is None),
                estimated_bo3=3*p*p-2*p*p*p,
                matchups=[dict(scenario_id=s, occurrences=freq[s], utility=v['utility'])
                          for s,v in cells.items()])


def ranking_key(row):
    return -row['score'], -row['recommended_members'], row['id']


def can_advance(upper_wins, row, threshold):
    if upper_wins != threshold['wins_equivalent']:
        return upper_wins > threshold['wins_equivalent']
    return (-row['recommended_members'], row['id']) < (-threshold['recommended_members'], threshold['id'])


def candidates(plan, catalog):
    members = plan['kit_definitions']['members']
    result = []
    for trio in plan['trios']:
        for kits in product(*(members[s]['options'] for s in trio)):
            buddy = buddy_for(trio)
            for lead in trio:
                rows = sorted(kits, key=lambda k: (k['species_id'] != lead, k['species_id']))
                team = reference_team(catalog, rows, buddy)
                result.append(dict(id=digest(team_json(team)), trio=list(trio), team=team_json(team),
                                   recommended_members=sum(
                                       (r['fast_move'], sorted(r['charged_moves'])) ==
                                       (members[r['species_id']]['recommended']['fast_move'],
                                        sorted(members[r['species_id']]['recommended']['charged_moves']))
                                       for r in rows)))
    if len({r['id'] for r in result}) != len(result):
        raise ValueError('Duplicate candidate configurations')
    return result


def opponent_teams(catalog, sample, raw):
    rankings = {r['speciesId']: r for r in json.loads(raw)}
    result, exceptions = {}, []
    for scenario in sample:
        if scenario['id'] in result:
            continue
        rows = []
        ids = scenario['species_ids']
        # Same explicit opponent buddy assumption as the matched pilot.
        buddy = 'palkia_origin' if 'palkia_origin' in ids else ids[0]
        for sid in ids:
            moves = rankings[sid]['moveset']
            charges = [m for m in moves[1:] if m in catalog.species[sid]['chargedMoves']]
            if len(charges) != 2:
                if sid != 'magnezone_shadow' or charges != ['WILD_CHARGE']:
                    raise ValueError('Recommendation incompatible with pinned engine: ' + sid)
                charges = ['WILD_CHARGE', 'MIRROR_SHOT']
                exceptions.append(dict(scenario_id=scenario['id'], species_id=sid,
                                       unavailable_recommendation=moves,
                                       explicit_legal_fallback=[moves[0], *charges],
                                       reason='Current Magnet Bomb absent from pinned catalog; fallback is a declared older legal hypothesis, not observed equipment.'))
            row = dict(species_id=sid, fast_move=moves[0], charged_moves=charges, ivs=[15, 15, 15])
            if 'supermega' in catalog.species[sid].get('tags', ()):
                row['mega_level'] = 4
            rows.append(row)
        result[scenario['id']] = reference_team(catalog, rows, buddy)
    return result, exceptions


class Runner:
    def __init__(self, args, deps, opponents, catalog):
        self.args, self.deps, self.opponents, self.catalog = args, deps, opponents, catalog
        self.native_done = 0
        self.start = time.monotonic()
        self.cache = ExperimentCache(args.db)
        self.pool = ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker)

    def key(self, own, opponent):
        return digest(dict(dependencies=self.deps, own=own, opponent=team_json(opponent),
                           pa='shield_tree_lookahead', pb='experienced', seed=0, tie='a',
                           cap=900, shield_tree=TREE, purpose='master_core_beam_v1'))

    def race(self, name, rows, sample, keep):
        """Exact top-k of this screening sample using optimistic win bounds.

        This only skips configurations proved unable to advance under the
        same deterministic tie ordering as full scoring. It does not prove
        anything about their performance on the larger next-stage sample.
        """
        freq = Counter(s['id'] for s in sample)
        draws = len(sample)
        results, complete, groups, pruned = {}, {}, {}, {}
        for row in rows:
            groups.setdefault(tuple(row['trio']), []).append(row)
            for sid in freq:
                value = self.cache.get(self.key(row['team'], self.opponents[sid]))
                if value is not None:
                    validate_battle_result(value, max_turns=900)
                    if value['status'] != 'resolved':
                        raise RuntimeError('Cached unscored cell')
                    results[row['id'], sid] = value
        print('RACE_PLAN '+json.dumps(dict(stage=name, configurations=len(rows), draws=draws,
              distinct_opponents=len(freq), keep_per_trio=keep, cached_cells=len(results),
              additional_native_upper_bound=len(rows)*len(freq)-len(results))),flush=True)

        def update_complete():
            for row in rows:
                if row['id'] not in complete and all((row['id'], s) in results for s in freq):
                    complete[row['id']] = score_row(row, {s: results[row['id'], s] for s in freq}, freq)

        def collect(label, jobs):
            if not jobs:
                return
            tasks, keys = [], []
            for row,sid in jobs:
                tasks.append((parse_team(self.catalog,row['team']),self.opponents[sid]))
                keys.append(self.key(row['team'],self.opponents[sid]))
            begin=last=time.monotonic()
            print('RACE_BATCH '+json.dumps(dict(stage=name,batch=label,planned=len(jobs))),flush=True)
            for i,(value,duration) in enumerate(self.pool.map(native,tasks,chunksize=1),1):
                validate_battle_result(value,max_turns=900)
                self.cache.put(keys[i-1],value)
                row,sid=jobs[i-1];results[row['id'],sid]=value;self.native_done+=1
                if value['status']!='resolved':
                    raise RuntimeError('Unscored native cell: '+value['status']+'/'+value['reason'])
                now=time.monotonic()
                if now-last>=20 or i==len(jobs):
                    progress=dict(stage=name,batch=label,completed=i,planned=len(jobs),
                                  native_done_total=self.native_done,stage_seconds=now-begin,
                                  cells_per_second=i/(now-begin),proven_nonadvancing=len(pruned))
                    save(self.args.output_dir/'progress.json',progress)
                    print('PROGRESS '+json.dumps(progress),flush=True);last=now

        update_complete()
        bootstrap=[]
        for trio,group in groups.items():
            need=max(0,keep-sum(r['id'] in complete for r in group))
            seeds=sorted((r for r in group if r['id'] not in complete),
                         key=lambda r:(-r['recommended_members'],r['id']))[:need]
            bootstrap.extend((row,s) for row in seeds for s in freq if (row['id'],s) not in results)
        collect('bootstrap',bootstrap);update_complete()
        for step,sid in enumerate(freq,1):
            thresholds={}
            for trio,group in groups.items():
                known=sorted((complete[r['id']] for r in group if r['id'] in complete),key=ranking_key)
                if len(known)<min(keep,len(group)):
                    raise AssertionError('Missing fully scored incumbent')
                thresholds[trio]=known[min(keep,len(group))-1]
            jobs=[]
            for row in rows:
                if row['id'] in complete or row['id'] in pruned:
                    continue
                known={s:results[row['id'],s] for s in freq if (row['id'],s) in results}
                observed=sum(freq[s] for s in known)
                wins=sum(freq[s]*v['utility'] for s,v in known.items())
                upper=wins+draws-observed
                threshold=thresholds[tuple(row['trio'])]
                if not can_advance(upper,row,threshold):
                    pruned[row['id']]=dict(id=row['id'],trio=row['trio'],observed_draws=observed,
                        lower_wins=wins,upper_wins=upper,threshold_id=threshold['id'],
                        threshold_wins=threshold['wins_equivalent'],
                        rule='optimistic remaining wins plus deterministic tie ordering cannot enter advancing group')
                elif (row['id'],sid) not in results:
                    jobs.append((row,sid))
            collect('opponent_'+str(step),jobs);update_complete()
        scores=sorted(complete.values(),key=ranking_key)
        if len(complete)+len(pruned)!=len(rows):
            raise AssertionError('Incomplete screening ledger')
        save(self.args.output_dir/(name+'.json'),scores)
        save(self.args.output_dir/(name+'-bound-prunes.json'),list(pruned.values()))
        print('RACE_COMPLETE '+json.dumps(dict(stage=name,configurations_entered=len(rows),
              configurations_fully_scored=len(complete),proven_nonadvancing=len(pruned),
              native_done_total=self.native_done,best_tested_score=scores[0]['score'])),flush=True)
        return scores

    def stage(self, name, rows, sample):
        freq = Counter(s['id'] for s in sample)
        results, missing, tasks, keys = {}, [], [], []
        for row in rows:
            own = parse_team(self.catalog, row['team'])
            for sid in freq:
                opponent = self.opponents[sid]
                key = self.key(row['team'], opponent)
                value = self.cache.get(key)
                if value is None:
                    missing.append((row['id'], sid)); tasks.append((own, opponent)); keys.append(key)
                else:
                    validate_battle_result(value, max_turns=900)
                    results[row['id'], sid] = value
        n = len(tasks)
        print('STAGE_PLAN ' + json.dumps(dict(stage=name, configurations=len(rows), draws=len(sample),
              distinct_opponents=len(freq), logical_battles=len(rows)*len(sample), missing_native_cells=n,
              cached_cells=len(results), estimated_minutes_at_5_4_cells_sec=n/5.4/60)), flush=True)
        begin = last = time.monotonic()
        for i, (value, duration) in enumerate(self.pool.map(native, tasks, chunksize=1), 1):
            validate_battle_result(value, max_turns=900)
            self.cache.put(keys[i-1], value)
            results[missing[i-1]] = value
            self.native_done += 1
            if value['status'] != 'resolved':
                raise RuntimeError('Unscored native cell at ' + repr(missing[i-1]) + ': ' + value['status'] + '/' + value['reason'])
            now = time.monotonic()
            if now-last >= 20 or i == n:
                speed = i/(now-begin)
                progress = dict(stage=name, completed=i, planned=n, native_done_total=self.native_done,
                                stage_seconds=now-begin, cells_per_second=speed,
                                remaining_minutes=(n-i)/speed/60)
                save(self.args.output_dir/'progress.json', progress)
                print('PROGRESS ' + json.dumps(progress), flush=True); last=now
        scores = []
        for row in rows:
            cells = {sid: results[row['id'], sid] for sid in freq}
            if any(v['status'] != 'resolved' for v in cells.values()):
                raise RuntimeError('Cached unscored cell')
            scores.append(score_row(row,cells,freq))
        scores.sort(key=ranking_key)
        save(self.args.output_dir/(name+'.json'), scores)
        print('STAGE_COMPLETE ' + json.dumps(dict(stage=name, configurations=len(rows),
              resolved_logical_battles=len(rows)*len(sample), native_done_total=self.native_done,
              best_tested_score=scores[0]['score'])), flush=True)
        return scores

    def close(self):
        self.pool.shutdown(wait=True)
        self.cache.close()


def advance(scores, per_trio):
    counts = Counter(); rows=[]
    for row in scores:
        trio = tuple(row['trio'])
        if counts[trio] < per_trio:
            rows.append({k: row[k] for k in ('id', 'trio', 'team', 'recommended_members')})
            counts[trio] += 1
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--db', required=True, type=Path)
    parser.add_argument('--rankings', required=True, type=Path)
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    args.output_dir = _private_path(args.output_dir/'manifest.json').parent
    args.db = _private_path(args.db)
    if not 1 <= args.workers <= 64:
        parser.error('workers must be 1..64')
    args.output_dir.mkdir(parents=True, exist_ok=args.resume)
    plan, sample = prepare(args.output_dir)
    raw = args.rankings.read_bytes()
    if hashlib.sha256(raw).hexdigest() != plan['kit_definitions']['rankings_sha256']:
        raise ValueError('Ranking pin mismatch')
    catalog = Catalog.pinned(); deps = dependencies(catalog)
    opponents, exceptions = opponent_teams(catalog, sample, raw)
    rows = candidates(plan, catalog)
    cpms = load_reference_cpm()
    rules = ruleset_preflight(dict(format_id='master-mega', ruleset_id='mega_master_uncapped_v1'), catalog=catalog)
    for team in [parse_team(catalog, r['team']) for r in rows] + list(opponents.values()):
        if any(len(b.charged_moves) != 2 for b in team):
            raise ValueError('Two ordinary charged moves required')
        make_side(catalog, team, cpms, ruleset=rules)
    trios = len(plan['trios'])
    counts = dict(joint_kit_products=403, lead_choices=3, initial_configurations=len(rows),
                  screen_draws=8, screen_native_max=len(rows)*len({s['id'] for s in sample[:8]}),
                  stage_A_configurations=trios*2, stage_A_draws=150,
                  stage_A_native_max=trios*2*len({s['id'] for s in sample[:150]}),
                  stage_B_configurations=trios, stage_B_draws=600,
                  stage_B_native_max=trios*len(opponents))
    counts['total_native_without_cache_reuse_max'] = counts['screen_native_max']+counts['stage_A_native_max']+counts['stage_B_native_max']
    counts['expected_new_native_with_cross_stage_reuse'] = counts['screen_native_max']+trios*2*(114-8)+trios*(251-114)
    manifest = dict(status='running', dependencies=deps, counts=counts,
                    runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    sample_sha256=plan['counts']['sample_id_sequence_sha256'],
                    own_policy='shield_tree_lookahead', opponent_policy='experienced', seed=0,
                    cmp_tie='a', max_turns=900, shield_tree=TREE,
                    own_buddy_rule='Origin Palkia, else Origin Dialga, else Crowned Zacian, else alphabetical first form',
                    opponent_buddy_rule='Origin Palkia if present, else reported lead',
                    opponent_kit_exceptions=exceptions,
                    limitations=['Bounded native beam search, not original exhaustive search or a global optimum.',
                    'All joint kits and three leads enter 8-draw screening; two configurations per trio enter 150 draws; one per trio enters 600. Pruned configurations are not disproved.',
                    'Bench order is alphabetical; alternative bench orders and buddy placements not searched.',
                    'Fixed CMP tie a only; opposite tie sensitivity not evaluated.',
                    'Source-weight mixture is a declared hypothesis, not calibrated usage.',
                    'Switch policy is stay, with native outcome-tree catch attempts at incoming-charge boundaries; reserve labels are not validated safe-swap/closer roles.',
                    'Native engine eligibility remains false; game-parity gate and human policy calibration remain unverified.',
                    'Best-of-three estimate assumes independent identical games from the conditional modeled score; not a prediction of live GBL sets.'])
    save(args.output_dir/'manifest.json', manifest)
    save(args.output_dir/'opponents.json', {sid: team_json(t) for sid,t in opponents.items()})
    print('BOUNDED_SEARCH_PLANNED_COUNTS '+json.dumps(counts), flush=True)
    print('ETA_MINUTES_AT_MEASURED_5_4_CELLS_SEC '+str(counts['expected_new_native_with_cross_stage_reuse']/5.4/60)+
          '; allow 90..180 minutes for matchup variability; no optimum claim', flush=True)
    run=Runner(args,deps,opponents,catalog)
    try:
        screen=run.race('screen8',rows,sample[:8],2)
        a=run.race('stage_A150',advance(screen,2),sample[:150],1)
        b=run.stage('stage_B600',advance(a,1),sample)
        by_core=[]
        for core in plan['core_menu']:
            ranked=[r for r in b if set(core['core']) <= set(r['trio'])]
            by_core.append(dict(core=core['core'], teams=ranked))
        save(args.output_dir/'results.json',dict(top10=b[:10], all_teams=b, by_core=by_core))
        manifest.update(status='completed',native_executed_this_invocation=run.native_done,
                        seconds=time.monotonic()-run.start, configurations_600=len(b),
                        native_cache_rows=run.cache.connection.execute('select count(*) from experiments').fetchone()[0])
        save(args.output_dir/'manifest.json',manifest)
        print('SEARCH_COMPLETE '+json.dumps({k:manifest[k] for k in ('status','native_executed_this_invocation','seconds','configurations_600')}),flush=True)
        for i,row in enumerate(b[:10],1):
            print('TOP_TEAM '+json.dumps(dict(rank=i,**{k:row[k] for k in ('id','team','score','estimated_bo3','wins_equivalent','losses','ties')})),flush=True)
    except BaseException as exc:
        manifest.update(status='failed_or_interrupted', error=type(exc).__name__+': '+str(exc),
                        native_executed_this_invocation=run.native_done)
        save(args.output_dir/'manifest.json',manifest)
        raise
    finally:
        run.close()


if __name__ == '__main__':
    main()
