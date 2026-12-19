"""Rank ordered, equipped box teams on a reusable weighted battle panel."""
import argparse
import csv
from itertools import combinations, permutations
import json
from pathlib import Path
import sys

from .catalog import Catalog, load_reference_cpm
from .cup_config import eligible_species, load_cup
from .experiment_cache import (ExperimentCache, cached_battle_result, dependencies,
                               digest, validate_battle_result)
from .experiments import (BATTLE_CMP_TIE, battle_cell, modeled_stats, parse_build,
                          parse_team, species_key, team_json)
from .rulesets import is_mega_form, require_format_forms, require_released, ruleset_preflight
from research_engine.battle_state_core import SpecialMechanicRequired

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / 'examples/box'
FORMATS = {'great': 'ordinary_great_1500_v1', 'master': 'ordinary_master_uncapped_v1',
           'great-mega': 'mega_great_1500_v1', 'master-mega': 'mega_master_uncapped_v1'}
SEASON = 'daydream-destinations'
POLICY = 'revealed_matchup_protect'
REPLY = 'public_threat_pressure'
CAP = 900


def read(path):
    return json.loads(path.read_text())


def reference_kits(league):
    if league == 'great':
        kits = read(ROOT / 'data/research/great_mega_2026_11_06_opponent_kits.json')['opponents']
        result = {sid: dict(rows[0], species_id=sid) for sid, rows in kits.items()}
        battery = read(ROOT / 'examples/daydream-mega-marowak/battery.json')
        result.update({row['species_id']: row for row in battery['partner_kits']})
        for row in read(ROOT / 'data/reference/daydream_open_great_panel.json')['rows']:
            sid = row['species_id']
            result.setdefault(sid, dict(species_id=sid, fast_move=row['moves'][0],
                                        charged_moves=row['moves'][1:]))
        return result
    rows = read(ROOT / 'data/reference/pvpoke_rankings_mega_10000_d02018e.json')
    return {r['speciesId']: dict(species_id=r['speciesId'], fast_move=r['moveset'][0],
                                 charged_moves=r['moveset'][1:3],
                                 **({'mega_level': 4} if len(r['moveset']) == 4 else {})) for r in rows}


def load_sample(path):
    if path.suffix != '.csv':
        return read(path)
    with path.open(newline='') as stream:
        return [dict(team=row['species_ids'].split('/'), weight=int(row['count']))
                for row in csv.DictReader(stream)]


def panel(cache, key, rows, resolve, catalog):
    hit = cache.get(key)
    if hit is not None:
        rows = hit['rows']
    if not isinstance(rows, list) or not rows:
        raise ValueError('Expected a nonempty panel array')
    teams = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) - {'team', 'weight'} or not isinstance(row.get('team'), list):
            raise ValueError('Expected team array and optional weight')
        weight = row.get('weight', 1)
        if type(weight) is not int or weight <= 0:
            raise ValueError('Expected positive integer weight')
        team = parse_team(catalog, [resolve(item).json() for item in row['team']])
        teams[team] = teams.get(team, 0) + weight
    if hit is None:
        cache.put(key, {'rows': [dict(team=team_json(t), weight=w) for t, w in teams.items()]})
    return teams


def orders(catalog, builds):
    for trio in combinations(builds, 3):
        if len({species_key(catalog, b) for b in trio}) < 3:
            continue
        if sum(is_mega_form(catalog.species[b.species_id]) for b in trio) > 1:
            continue
        if sum((b.level or 0) > 50 for b in trio) > 1:
            continue
        yield from permutations(trio)


def run(args, cache):
    catalog = Catalog.pinned(season=SEASON)
    cpms = load_reference_cpm()
    fmt = args.format
    rules = ruleset_preflight(dict(format_id=fmt, ruleset_id=FORMATS[fmt]), catalog=catalog)
    league = rules['league']
    kits = reference_kits(league)
    cup = load_cup(args.cup) if args.cup else None
    allowed = None
    if cup:
        if (cup.league, cup.cp_cap, cup.allow_megas) != (league, rules['cp_cap'], rules['mega_allowed']):
            raise ValueError('Cup must match league, cap and Mega setting')
        allowed = {p['speciesId'] for p in eligible_species(catalog, cup)[0]}

    def resolve(item):
        if isinstance(item, str):
            if item not in kits:
                raise ValueError(f'No reference kit for {item}. Supply an explicit build.')
            item = kits[item]
        if not isinstance(item, dict) or item.get('species_id') not in catalog.species:
            raise ValueError(f'Invalid or unknown build {item}')
        build = parse_build(catalog, item)
        sid = build.species_id
        require_released(catalog, [sid], rules['eligibility_mode'], context='Box screen')
        require_format_forms(catalog, [sid], rules, context='Box screen')
        stats = modeled_stats(catalog.species[sid], build, cpms, rules)
        if cup and (sid not in allowed or stats.level > cup.max_level):
            raise ValueError(f'{sid} outside {cup.cup_id} or above its level limit')
        return build

    deps = dependencies(catalog)
    sample = load_sample(args.meta or EXAMPLES / (fmt + '.json'))
    context = digest([deps, fmt, read(args.cup) if cup else None])
    panel_key = digest(['panel', context, kits, sample])
    foes = panel(cache, panel_key, sample, resolve, catalog)
    roster = read(args.box)
    if not isinstance(roster, dict) or league not in roster or not all(
            k in FORMATS and isinstance(v, list) for k, v in roster.items()):
        raise ValueError(f'Expected box with a {league} array and optional format arrays')
    pool = roster[league] + (roster.get(fmt, []) if fmt != league else [])
    excluded = []
    builds = []
    for item in pool:
        if not isinstance(item, (str, dict)):
            raise ValueError('Expected species ID or build object')
        sid = item if isinstance(item, str) else item['species_id']
        if cup and sid in catalog.species and sid not in allowed:
            excluded.append(sid)
        else:
            builds.append(resolve(item))
    if len(set(builds)) != len(builds):
        raise ValueError('Duplicate box build')
    baseline_builds = set(builds)
    fallback = None
    if isinstance(args.add, str) and args.add not in kits and args.add in catalog.species:
        options = catalog.move_sets(args.add)
        if options:
            kit = options[0]
            kits[args.add] = dict(species_id=args.add, fast_move=kit.fast_move,
                                  charged_moves=list(kit.charged_moves))
            fallback = 'First catalog kit. Supply an explicit build to test other moves.'
    added = resolve(args.add) if args.add is not None else None
    if added and added not in builds:
        builds.append(added)
    total = sum(foes.values())
    ranked = []
    original = []
    for team in orders(catalog, builds):
        wins = ties = 0
        own = team_json(team)
        for foe, weight in foes.items():
            key = digest(['battle', context, own, team_json(foe)])
            cell = cached_battle_result(cache, key, max_turns=CAP)
            if cell is None:
                cell = battle_cell(catalog, team, foe, POLICY, REPLY, 0, BATTLE_CMP_TIE,
                                   CAP, cpms, ruleset=rules, own_replacement='first')
                validate_battle_result(cell, max_turns=CAP)
                cache.put(key, cell)
            if cell['utility'] is None:
                raise ValueError('Unresolved battle: ' + cell['reason'])
            wins += weight * (cell['utility'] == 1)
            ties += weight * (cell['utility'] == .5)
        ranked.append(dict(team=own, wins=wins, ties=ties, losses=total-wins-ties,
                           score=(wins + ties/2)/total))
        if baseline_builds.issuperset(team):
            original.append(ranked[-1])
    original.sort(key=lambda r: -r['score'])
    ranked.sort(key=lambda r: -r['score'])
    if not original:
        raise ValueError('No legal baseline trio')
    result = dict(format=fmt, season=SEASON, dependencies=deps, panel_key=panel_key,
                  cup=cup.cup_id if cup else None, excluded=excluded, ruleset=FORMATS[fmt],
                  policy=POLICY, reply=REPLY, seed=0, opponents=len(foes), weight=total,
                  box=team_json(builds[:len(baseline_builds)]), baseline_orders=len(original), baseline=original[:args.top])
    if added:
        forced = [r for r in ranked if added.json() in r['team']]
        if not forced:
            raise ValueError('No legal trio with addition')
        result.update(kit_warning=fallback, addition=added.json(), with_addition=forced[:args.top],
                      expanded_best=ranked[0], delta_pp=round(100*(ranked[0]['score']-original[0]['score']), 6))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('format', choices=FORMATS)
    parser.add_argument('--box', type=Path, default=EXAMPLES / 'roster.json')
    parser.add_argument('--meta', type=Path)
    parser.add_argument('--cup', type=Path)
    parser.add_argument('--add', '--trade', help='species ID or JSON build object')
    parser.add_argument('--top', type=int, default=5)
    parser.add_argument('--cache', type=Path, default=ROOT.parent / 'countercurrent-private/box.sqlite3')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.top < 1 or (args.cup and not args.meta):
            parser.error('Positive --top required. Cups require --meta.')
        if args.add and args.add.startswith('{'):
            args.add = json.loads(args.add)
        with ExperimentCache(args.cache) as cache:
            result = run(args, cache)
            print(f'Cache hits {cache.hits}, misses {cache.misses}', file=sys.stderr)
        report = json.dumps(result, indent=2) + '\n'
        if args.output:
            args.output.write_text(report)
        print(report, end='')
    except (ValueError, KeyError, OSError, SpecialMechanicRequired) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
