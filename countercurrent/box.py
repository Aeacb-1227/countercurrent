"""Rank ordered, equipped box teams on a reusable weighted battle panel."""
import sys
from . import box_query

# Dispatch before importing the engine, its fingerprint or the cache.
if __name__ == '__main__' and sys.argv[1:2] and sys.argv[1] in box_query.COMMANDS:
    raise SystemExit(box_query.COMMANDS[sys.argv[1]](sys.argv[2:]))

import argparse
import csv
from fractions import Fraction
from math import lcm
from random import Random
from itertools import combinations, permutations
import json
from pathlib import Path

from .catalog import Catalog, load_reference_cpm
from .cup_config import eligible_species, load_cup
from .experiment_cache import (ExperimentCache, cached_battle_result, dependencies,
                               digest, validate_battle_result)
from .experiments import (BATTLE_CMP_TIE, battle_cell, modeled_stats, parse_build,
                          parse_team, species_key, team_json)
from .lead_duel import duel
from .rulesets import is_mega_form, require_format_forms, require_released, ruleset_preflight
from research_engine.battle_state_core import SpecialMechanicRequired

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / 'examples/box'
FORMATS = box_query.FORMATS
SEASON = 'daydream-destinations'
POLICY = 'revealed_matchup_protect'
REPLY = 'public_threat_pressure'
CAP = 900


def read(path):
    return json.loads(path.read_text())


_GENERATED_KITS = None
_MEGA_KIT_FORMAT = {'great': 'great-mega', 'ultra': 'ultra-mega', 'master': 'master-mega'}


def _generated_kit_formats():
    global _GENERATED_KITS
    if _GENERATED_KITS is None:
        _GENERATED_KITS = read(ROOT / 'data/reference/pvpoke_reference_kits.json')['formats']
    return _GENERATED_KITS


def reference_kits(league):
    """PvPoke overall recommended kits, generated from the ranking snapshot."""
    formats = _generated_kit_formats()
    if league not in formats and league not in ('little', 'great', 'ultra', 'master'):
        raise ValueError('Unknown kit league or format: ' + str(league))
    source = league if league in formats else {
        'little': 'little', 'great': 'great', 'ultra': 'ultra', 'master': 'master',
    }[league]
    kits = {sid: dict(row) for sid, row in formats[source]['kits'].items()}
    mega_format = _MEGA_KIT_FORMAT.get(league)
    if mega_format:
        for sid, row in formats[mega_format]['kits'].items():
            if sid not in kits or 'mega' in sid or sid.endswith('_primal') or '_mega_' in sid:
                kits[sid] = dict(row)
    if league == 'little':
        # Keep the reviewed Little Cup preparation kits for the historical panel.
        kits.update({row['species_id']: row for row in read(EXAMPLES / 'little-kits.json')})
    return kits


def load_sample(path):
    if path.suffix != '.csv':
        data = read(path)
        if (isinstance(data, dict) and data.get('schema') == 'opponent-sample-v1'
                and isinstance(data.get('teams'), list)):
            return data['teams']
        return data
    with path.open(newline='') as stream:
        return [dict(team=row['species_ids'].split('/'), weight=int(row['count']))
                for row in csv.DictReader(stream)]


def mixed_sample(sample, fmt, catalog, resolve):
    """Turn marginal usage into labeled, deterministic lead-first stress lines."""
    if not isinstance(sample, dict):
        return sample, 0
    if set(sample) - {'format', 'usage', 'teams'} or sample.get('format', fmt) != fmt:
        raise ValueError('Expected matching format, usage and teams')
    rows = sample.get('teams', [])
    usage = sample.get('usage', {})
    if not isinstance(rows, list) or not isinstance(usage, dict):
        raise ValueError('Expected teams array and usage mapping')
    if not usage:
        return rows, 0
    weights = {}
    for sid, value in usage.items():
        if type(value) not in (float, int) or value <= 0:
            raise ValueError('Usage weights must be positive numbers')
        weights[resolve(sid)] = Fraction(str(value))
    # Preserve relative weights across both sources without rounding percentages.
    scale = lcm(*(w.denominator for w in weights.values()))
    combined = []
    for row in rows:
        if not isinstance(row, dict) or type(row.get('weight', 1)) is not int:
            raise ValueError('Expected observed team with integer weight')
        combined.append(dict(row, weight=row.get('weight', 1)*scale))
    pool = sorted(weights, key=lambda b: (-weights[b], b.species_id))
    for i, lead in enumerate(pool):
        ring = pool[i:] + pool[:i]
        team = next((t for t in orders(catalog, ring) if t[0] == lead), None)
        if team is None:
            raise ValueError(f'Usage needs legal partners for {lead.species_id}')
        combined.append(dict(team=team_json(team), weight=int(weights[lead]*scale)))
    return combined, len(pool)


def lost_opening(events):
    """Only a unilateral forced replacement before either lead switches counts."""
    for i, event in enumerate(events):
        if event.startswith(('a:forced_swap:', 'b:forced_swap:')):
            turn = event.rsplit(':', 1)[-1]
            return event.startswith('a:') and not any(
                other.startswith('b:forced_swap:') and other.endswith(':' + turn)
                for other in events[i+1:])
        if event.startswith(('a:swap:', 'b:swap:', 'a:post_charge_swap:', 'b:post_charge_swap:')):
            return False
    return False


def rank_key(row):
    return (-row['score'], -row['recovery_wins'], -row['opening_recoveries'])


def meta_orders(catalog, builds, limit):
    """Sample legal ordered backlines independently per lead, without replacement."""
    if not limit:
        yield from orders(catalog, builds)
        return
    rng = Random(0)
    for lead in builds:
        partners = [b for b in builds if b != lead]
        pairs = list(permutations(partners, 2))
        rng.shuffle(pairs)
        count = 0
        for pair in pairs:
            team = (lead, *pair)
            if next(orders(catalog, team), None) is not None:
                yield team
                count += 1
                if count == limit:
                    break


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
        # Resolve extra kits only from bundled presets, never from a caller's cup ID.
        if cup.cup_id in box_query.PRESETS and args.cup == box_query.PRESETS[cup.cup_id] and cup.cup_id != league:
            extra = EXAMPLES / (cup.cup_id + '-kits.json')
            if extra.is_file():
                kits.update({row['species_id']: row for row in read(extra)})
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
    rows, synthetic = mixed_sample(sample, fmt, catalog, resolve)
    context = digest([deps, fmt, read(args.cup) if cup else None])
    panel_key = digest(['panel', context, kits, sample])
    foes = panel(cache, panel_key, rows, resolve, catalog)
    if args.mode == 'meta':
        pool = team_json(dict.fromkeys(b for team in foes for b in team))
    else:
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
    prepared_foes = tuple((foe, weight, team_json(foe)) for foe, weight in foes.items())
    # A voluntary switch often prevents either lead from fainting in the opening.
    # Test the isolated matchup once per pair, independent of both backlines.
    def bad_matchup(lead, enemy):
        key = digest(['lead-duel', context, lead.json(), enemy.json()])
        entry = cache.get(key)
        if entry is None:
            entry = {'outcome': duel(catalog, lead, enemy, cpms, rules, 1)}
            cache.put(key, entry)
        outcome = entry.get('outcome')
        if not isinstance(outcome, str) or len(outcome) != 2 or set(outcome) - set('WLD'):
            raise ValueError(f'Unresolved lead duel for {lead.species_id} vs {enemy.species_id}')
        return outcome == 'LL'

    matchups = {}
    ranked = []
    original = []
    candidates = (meta_orders(catalog, builds, args.orders_per_lead)
                  if args.mode == 'meta' else orders(catalog, builds))
    for team in candidates:
        lost = recovered = opening_losses = opening_wins = 0
        wins = ties = 0
        own = team_json(team)
        for foe, weight, foe_json in prepared_foes:
            key = digest(['battle', context, own, foe_json])
            cell = cached_battle_result(cache, key, max_turns=CAP)
            if cell is None:
                cell = battle_cell(catalog, team, foe, POLICY, REPLY, 0, BATTLE_CMP_TIE,
                                   CAP, cpms, ruleset=rules, own_replacement='first')
                validate_battle_result(cell, max_turns=CAP)
                cache.put(key, cell)
            if cell['utility'] is None:
                raise ValueError('Unresolved battle: ' + cell['reason'])
            pair = team[0], foe[0]
            if pair not in matchups:
                matchups[pair] = bad_matchup(*pair)
            opening = lost_opening(cell['events'])
            if opening:
                opening_losses += weight
                opening_wins += weight * (cell['utility'] == 1)
            if opening or matchups[pair]:
                lost += weight
                recovered += weight * (cell['utility'] == 1)
            wins += weight * (cell['utility'] == 1)
            ties += weight * (cell['utility'] == .5)
        ranked.append(dict(team=own, wins=wins, ties=ties, losses=total-wins-ties,
                           opening_knockouts=opening_losses, opening_recoveries=opening_wins,
                           lead_losses=lost, recovery_wins=recovered,
                           recovery_rate=recovered/lost if lost else None,
                           score=(wins + ties/2)/total))
        if baseline_builds.issuperset(team):
            original.append(ranked[-1])
    original.sort(key=rank_key)
    ranked.sort(key=rank_key)
    if not original:
        raise ValueError('No legal baseline trio')
    result = dict(format=fmt, mode=args.mode, synthetic_lines=synthetic,
                  orders_per_lead=args.orders_per_lead if args.mode == 'meta' else None,
                  lead_loss_rule='opening_knockout_or_one_shield_loss_both_cmp',
                  season=SEASON, dependencies=deps, panel_key=panel_key,
                  cup=cup.cup_id if cup else None, excluded=excluded, ruleset=FORMATS[fmt],
                  policy=POLICY, reply=REPLY, seed=0, opponents=len(foes), weight=total,
                  box=team_json(builds[:len(baseline_builds)]), baseline_orders=len(original), baseline=original[:args.top])
    result['index_fields'] = list(box_query.FIELDS)
    result['order_index'] = box_query.index_orders(result['box'], original)
    if added:
        forced = [r for r in ranked if added.json() in r['team']]
        if not forced:
            raise ValueError('No legal trio with addition')
        result.update(kit_warning=fallback, addition=added.json(), with_addition=forced[:args.top],
                      expanded_best=ranked[0], delta_pp=round(100*(ranked[0]['score']-original[0]['score']), 6))
    return result


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in box_query.COMMANDS:
        return box_query.COMMANDS[argv[0]](argv[1:])
    parser = argparse.ArgumentParser(description=__doc__, epilog='List saved reports with status or read individual teams with query --help.')
    parser.add_argument('format', choices=box_query.SCREEN_NAMES)
    parser.add_argument('--mode', choices=['box', 'meta'], default='box')
    parser.add_argument('--orders-per-lead', type=int, help='Meta only, default 6, zero for exhaustive')
    parser.add_argument('--box', type=Path)
    parser.add_argument('--meta', type=Path)
    parser.add_argument('--cup', type=Path)
    parser.add_argument('--add', '--trade', help='species ID or JSON build object')
    parser.add_argument('--top', type=int, default=5)
    parser.add_argument('--cache', type=Path, default=ROOT.parent / 'countercurrent-private/box.sqlite3')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.mode == 'meta' and (args.box or args.add is not None):
            parser.error('Meta mode is independent of --box and --add')
        if args.orders_per_lead is not None and (args.mode != 'meta' or args.orders_per_lead < 0):
            parser.error('--orders-per-lead requires meta mode and a nonnegative integer')
        if args.orders_per_lead is None:
            args.orders_per_lead = 6
        if args.format in box_query.PRESETS:
            if args.cup:
                parser.error('A preset already supplies its cup rules')
            name = args.format
            args.cup = box_query.PRESETS[name]
            cup = load_cup(args.cup)
            if cup.cup_id != name:
                parser.error('Preset filename must match cup_id')
            args.format = cup.league + ('-mega' if cup.allow_megas else '')
            if args.format not in FORMATS:
                parser.error('Unsupported preset league')
            args.meta = args.meta or EXAMPLES / (name + '.json')
            args.box = args.box or EXAMPLES / (name + '-box.json')
        args.box = args.box or EXAMPLES / 'roster.json'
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
