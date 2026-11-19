"""Reproduce the dated public-meta core menu and plan; optionally time native cells.

All generated files/caches are outside Git. This is not a completed team search.
"""
from pathlib import Path
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
from itertools import combinations
import json
from math import prod
from random import Random
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiment_cache import (ExperimentCache, dependencies, digest,
                                            validate_battle_result)
from countercurrent.experiments import parse_team, battle_cell, team_json
from countercurrent.rulesets import ruleset_preflight
from countercurrent.today_log import _private_path

PIN = 'd02018eb6bfc4a041cca69d7bc9de0d5179a8365'
RANKINGS_URL = ('https://raw.githubusercontent.com/pvpoke/pvpoke/' + PIN +
                '/src/data/rankings/mega/overall/rankings-10000.json')
TREE = dict(max_depth=1, thrower_model='experienced', epsilon=0,
            charge_lookahead_turns=8)


def checked(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('Input SHA-256 mismatch: ' + str(path))
    return raw


def prepare(output):
    import csv
    d = ROOT / 'data/meta'
    provenance = json.loads((d / '2026-11-19-ml-provenance.json').read_text())
    checked(d / '2026-11-19-ml-teams.csv', provenance['aggregate_csv_sha256'])
    checked(d / '2026-11-19-ml-kits.json', provenance['kit_file_sha256'])
    checked(d / '2026-11-19-ml-core-menu.json', provenance['core_menu_sha256'])
    menu = json.loads((d / '2026-11-19-ml-core-menu.json').read_text())
    kits = json.loads((d / '2026-11-19-ml-kits.json').read_text())
    buckets = {s['id']: Counter() for s in provenance['sources']}
    for row in csv.DictReader((d / '2026-11-19-ml-teams.csv').open()):
        buckets[row['source']][tuple(row['species_ids'].split('/'))] += int(row['count'])
    weighted = Counter()
    for source in provenance['sources']:
        rows = buckets[source['id']]
        total = sum(rows.values())
        for ids, n in rows.items():
            weighted[ids] += source['mass'] * n / total
    scenarios = [dict(id=f'ml-{i:04d}', species_ids=list(ids), source_weight=w)
                 for i, (ids, w) in enumerate(sorted(weighted.items()), 1)]
    sample = Random(0).choices(scenarios, weights=[s['source_weight'] for s in scenarios], k=600)
    sample_hash = hashlib.sha256(json.dumps([s['id'] for s in sample],
                                           separators=(',', ':')).encode()).hexdigest()
    if sample_hash != provenance['sample_id_sequence_sha256']:
        raise ValueError('Regenerated sample differs from frozen seed-0 draw')
    trios = sorted({tuple(sorted([*row['core'], third['third']]))
                    for row in menu for third in row['third_options']})
    catalog = Catalog.pinned()
    for trio in trios:
        if len({catalog.species[s]['dex'] for s in trio}) != 3:
            raise ValueError('Duplicate species in planned trio')
    configurations = [prod(len(kits['members'][s]['options']) for s in t) * 6 * 3 for t in trios]
    unique_a = len({s['id'] for s in sample[:150]})
    unique_b = len({s['id'] for s in sample})
    counts = dict(core_groups=len(menu), forms=len(kits['members']), distinct_trios=len(trios),
                  kits=sum(len(v['options']) for v in kits['members'].values()),
                  ordered_kits_and_buddy_configurations=sum(configurations),
                  stage_A_logical_battles=sum(configurations) * 150 * 2,
                  stage_A_distinct_cells_max=sum(configurations) * unique_a * 2,
                  stage_B_min_25_logical_battles=sum(sorted(configurations)[:25]) * 600 * 2,
                  stage_B_max_all_core_finalists_logical_battles=sum(configurations) * 600 * 2,
                  first150_distinct_scenarios=unique_a, all600_distinct_scenarios=unique_b,
                  sample_id_sequence_sha256=sample_hash)
    plan = dict(counts=counts, trios=trios, kit_definitions=kits, core_menu=menu,
                source_provenance=provenance, own_policy='shield_tree_lookahead',
                opponent_policy='experienced', seeds=[0], cmp_orientations=['a', 'b'],
                shield_tree=TREE, ruleset_id='mega_master_uncapped_v1', max_turns=900,
                stage_B_selection='top25 overall plus up to3 per core; union known after A',
                scoring='Equal mass per PPS draw; duplicate draws share native cached results. No double weighting.')
    (output / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    (output / 'sample600.json').write_text(json.dumps(sample, indent=2) + '\n')
    return plan, sample


def init_worker():
    global CATALOG, CPMS, RULES
    CATALOG, CPMS = Catalog.pinned(), load_reference_cpm()
    RULES = ruleset_preflight(dict(format_id='master-mega',
                                  ruleset_id='mega_master_uncapped_v1'), catalog=CATALOG)


def pilot_cell(task):
    own, opponent, tie = task
    start = time.monotonic()
    result = battle_cell(CATALOG, own, opponent, 'shield_tree_lookahead',
                         'experienced', 0, tie, 900, CPMS, ruleset=RULES, shield_tree=TREE)
    return result, time.monotonic() - start


def pilot(plan, sample, output, workers, rankings_path):
    raw = rankings_path.read_bytes() if rankings_path else urllib.request.urlopen(RANKINGS_URL, timeout=30).read()
    if hashlib.sha256(raw).hexdigest() != plan['kit_definitions']['rankings_sha256']:
        raise ValueError('ML ranking pin mismatch')
    rankings = {r['speciesId']: r for r in json.loads(raw)}
    c = Catalog.pinned()
    def team(ids, buddy):
        builds = []
        for slot, sid in enumerate(ids):
            ms = rankings[sid]['moveset']; p = c.species[sid]
            row = dict(species_id=sid, fast_move=ms[0],
                       charged_moves=[m for m in ms[1:] if m in p['chargedMoves']],
                       ivs=[15, 15, 15], level=51 if slot == buddy else 50)
            if 'supermega' in p.get('tags', ()):
                row['mega_level'] = 4
            builds.append(row)
        return parse_team(c, builds)
    own = team(['mewtwo_mega_y', 'dialga_origin', 'zacian_crowned_sword'], 1)
    selected = list(dict((s['id'], s) for s in sample).values())[:8]
    tasks = [(own, team(s['species_ids'],
                       s['species_ids'].index('palkia_origin') if 'palkia_origin' in s['species_ids'] else 0), tie)
             for s in selected for tie in ('a', 'b')]
    print('RUNTIME_PILOT planned_native_cells=16 workers=' + str(workers) +
          ' approximate_startup_and_execution=5..60s; no candidate ranking', flush=True)
    start = time.monotonic(); times = []; statuses = Counter()
    deps = dependencies(c)
    with ExperimentCache(output / 'pilot.sqlite3') as cache, ProcessPoolExecutor(
            max_workers=workers, initializer=init_worker) as pool:
        for i, (task, (result, duration)) in enumerate(zip(tasks, pool.map(pilot_cell, tasks)), 1):
            validate_battle_result(result, max_turns=900)
            a, b, tie = task
            key = digest(dict(dependencies=deps, own=team_json(a), opponent=team_json(b),
                              pa='shield_tree_lookahead', pb='experienced', seed=0,
                              tie=tie, cap=900, shield_tree=TREE, purpose='runtime_pilot_v1'))
            cache.put(key, result); times.append(duration); statuses[result['status']] += 1
            print(json.dumps(dict(pilot_completed=i, pilot_total=16, seconds=duration,
                                  status=result['status'], turns=result.get('turns'))), flush=True)
    elapsed = time.monotonic() - start
    throughput = len(tasks) / elapsed
    report = dict(native_cells=len(tasks), wall_seconds=elapsed, cells_per_second=throughput,
                  statuses=dict(statuses), individual_seconds=times,
                  dependencies=deps, own=team_json(own),
                  tested_scenario_ids=[s['id'] for s in selected],
                  stage_A_pilot_based_hours=plan['counts']['stage_A_distinct_cells_max'] / throughput / 3600,
                  note='Tiny hardware/runtime pilot, not a team comparison or reliable full-run ETA.')
    (output / 'runtime-pilot.json').write_text(json.dumps(report, indent=2) + '\n')
    print('RUNTIME_PILOT_RESULT ' + json.dumps(report), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--runtime-pilot', action='store_true')
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--rankings', type=Path)
    args = parser.parse_args()
    if not 1 <= args.workers <= 256:
        parser.error('workers must be 1..256')
    output = _private_path(Path(args.output_dir) / 'plan.json').parent
    output.mkdir(parents=True, exist_ok=False)
    plan, sample = prepare(output)
    print('PLANNED_COUNTS ' + json.dumps(plan['counts']), flush=True)
    print('PRELIMINARY_STAGE_A_ETA_HOURS ' + json.dumps([
        plan['counts']['stage_A_distinct_cells_max'] * t / args.workers / 3600
        for t in (.55, 1.60)]) + ' from earlier per-cell timing; Stage B additional and conditional', flush=True)
    if args.runtime_pilot:
        pilot(plan, sample, output, args.workers, args.rankings)
    else:
        print('PLAN_ONLY: no battles executed', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
