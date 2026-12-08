"""Separate equipped charged moves from a bounded, non-oracle move-use search."""
from __future__ import annotations

from copy import deepcopy
from itertools import product
import json
from pathlib import Path

from .catalog import Catalog, load_reference_cpm
from .experiment_cache import (ExperimentCache, cached_battle_result, dependencies, digest,
                               engine_fingerprint, validate_battle_result)
from .experiments import (BATTLE_CMP_TIE, _LOADED_ENGINE_SHA256, _bounds, battle_cell,
                          check_cancelled, count, modeled_member, obj,
                          parse_scenarios, parse_team, policy_names, team_json)
from .rulesets import require_released, ruleset_preflight
from .strategy_space import battle_charge_moves, charge_masks, describe_commitment


def _prepare(catalog, request):
    obj(request, {'schema_version', 'format_id', 'cp_cap', 'ruleset_id', 'eligibility_mode', 'team',
                  'restricted_charged_moves', 'scenarios', 'own_policies',
                  'opponent_policies', 'seeds', 'max_turns', 'max_cells', 'charge_strategy_mode'},
        {'schema_version', 'format_id', 'team', 'restricted_charged_moves', 'scenarios'})
    mode = request.get('charge_strategy_mode', 'all_subsets')
    if mode not in ('all_subsets', 'shield_phases'):
        raise ValueError('Charge-strategy comparison mode must be all_subsets or shield_phases')
    if type(request['schema_version']) is not int or request['schema_version'] != 1:
        raise ValueError('Charge-strategy request schema_version must be 1')
    ruleset = ruleset_preflight(request, catalog=catalog)
    team = parse_team(catalog, request['team'])
    restricted = request['restricted_charged_moves']
    if (type(restricted) is not list or len(restricted) != 3 or
            any(type(row) is not list or not row or
                any(type(mid) is not str for mid in row) or len(set(row)) != len(row)
                for row in restricted)):
        raise ValueError('restricted_charged_moves must contain three nonempty arrays of distinct exact move IDs')
    restricted = tuple(tuple(sorted(row)) for row in restricted)
    full = battle_charge_moves(catalog, team, ruleset=ruleset)
    for moves, allowed in zip(full, restricted):
        if not set(allowed) <= set(moves):
            raise ValueError('Restricted moves must be equipped in their corresponding member slot')
    scenarios = parse_scenarios(catalog, request['scenarios'])
    require_released(catalog, [b.species_id for b in (*team, *(b for _, t, *_ in scenarios for b in t))], ruleset['eligibility_mode'], context='Charge-strategy battery')
    own_policies = policy_names(request.get('own_policies', ['protect_cheap', 'bank_then_throw']), own=True)
    opponent_policies = policy_names(request.get('opponent_policies', ['protect_cheap', 'preserve_expensive']))
    seeds = request.get('seeds', [0, 1])
    if (type(seeds) is not list or not 1 <= len(seeds) <= 20 or
            any(type(seed) is not int for seed in seeds) or len(set(seeds)) != len(seeds)):
        raise ValueError('seeds must contain 1..20 distinct integer chance seeds')
    for seed in seeds:
        count(seed, 0, 2**31 - 1, 'chance seed')
    cap = count(request.get('max_turns', 900), 1, 1800, 'max_turns')
    budget = count(request.get('max_cells', 20000), 1, 100000, 'max_cells')
    masks = charge_masks(team, mode, equipped=full)
    planned = len(masks) * len(own_policies) * len(scenarios) * len(opponent_policies) * len(seeds)
    if planned > budget:
        raise ValueError(f'Complete charge-strategy battery requires {planned} cells, exceeding max_cells={budget}')
    cpms = load_reference_cpm()
    # Refuse unsupported equipment before any scored cell. This does not certify
    # release/cup legality; exceptional adapters remain unavailable.
    for build in (*team, *(build for _, opposing, *_ in scenarios for build in opposing)):
        modeled_member(catalog, build, cpms, ruleset=ruleset)
    return team, restricted, masks, scenarios, own_policies, opponent_policies, seeds, cap, planned, cpms, mode


def _objective(row):
    return row['robust_tested_strategy_lower_bound'], row['battery_utility_bounds'][0]


def compare_charge_strategies(catalog, request, *, cache=None, progress=None, cancelled=None):
    """Exhaust nonempty per-member move subsets × explicitly named policies.

    Select one strategy against the entire discovery battery, never the best
    move subset per opponent/scenario/seed. Retain every strategy and trajectory.
    This is an exact finite search, not an optimal contingent or human policy.
    """
    if engine_fingerprint() != _LOADED_ENGINE_SHA256:
        raise ValueError('Engine files changed after import; restart Python before running charge strategies')
    catalog = Catalog.snapshot(catalog)
    request = deepcopy(request)
    check_cancelled(cancelled)
    team, restricted, masks, scenarios, policies, opposing_policies, seeds, cap, planned, cpms, mode = _prepare(catalog, request)
    ruleset = ruleset_preflight(request, catalog=catalog)
    deps = dependencies(catalog)
    full = battle_charge_moves(catalog, team, ruleset=ruleset)
    total_weight = sum(s[2] for s in scenarios)
    cells_per_scenario = len(opposing_policies) * len(seeds)
    rows, done = [], 0
    for allowed, policy in product(masks, policies):
        described = describe_commitment(allowed, full)
        static = described['static_moves']
        cells = []
        for (sid, opponent, weight, basis), opponent_policy, seed in product(
                scenarios, opposing_policies, seeds):
            check_cancelled(cancelled)
            key = {'dependencies': deps, 'own': team_json(team), 'opponent': team_json(opponent),
                   'pa': policy, 'pb': opponent_policy, 'seed': seed, 'tie': BATTLE_CMP_TIE, 'cap': cap,
                   'ruleset_id': ruleset['ruleset_id'], **described['cache']}
            identity = digest(key)
            result = cached_battle_result(cache, identity, max_turns=cap)
            if result is None:
                result = battle_cell(catalog, team, opponent, policy, opponent_policy, seed, BATTLE_CMP_TIE, cap, cpms,
                                     ruleset=ruleset, cancelled=cancelled, **described['kwargs'])
                validate_battle_result(result, max_turns=cap)
                if cache is not None:
                    cache.put(identity, result)
            cells.append({'scenario_id': sid, 'opponent_policy': opponent_policy,
                          'seed': seed, 'cmp_tie': BATTLE_CMP_TIE, 'weight': weight / total_weight / cells_per_scenario,
                          'result': result})
            done += 1
            if progress is not None:
                progress(done, planned)
        bounds_by_policy = {pb: _bounds([c for c in cells if c['opponent_policy'] == pb])
                            for pb in opposing_policies}
        if static is None:
            restricted_flag = all(set(part) <= set(limit) for pair, limit in zip(allowed, restricted) for part in pair)
            equipped_flag = False
        else:
            restricted_flag = all(set(row) <= set(old) for row, old in zip(static, restricted))
            equipped_flag = static == full
        row = {'strategy_id': digest({'policy': policy, **described['identity']}),
               'policy': policy,
               'allowed_charged_moves': None if static is None else [list(part) for part in static],
               'restricted_comparator_strategy': restricted_flag,
               'all_equipped_moves_available_to_policy': equipped_flag,
               'battery_utility_bounds': _bounds(cells), 'opponent_policy_bounds': bounds_by_policy,
               'robust_tested_strategy_lower_bound': min(b[0] for b in bounds_by_policy.values()),
               'resolved_cells': sum(c['result']['utility'] is not None for c in cells),
               'total_cells': len(cells), 'cells': cells}
        if static is None:
            row['charge_phases'] = described['identity']['charge_phases']
        rows.append(row)
    def best(selected):
        def rank(row):
            if mode != 'shield_phases':
                return (*_objective(row), row['strategy_id'])
            contingent = bool(row.get('charge_phases'))
            if contingent:
                width = sum(len(set(slot['shielded']) | set(slot['open'])) for slot in row['charge_phases'])
            else:
                width = sum(len(moves) for moves in row['allowed_charged_moves'])
            # Keep a static commitment when the tested bounds tie.
            return (*_objective(row), 0 if contingent else 1, width, row['strategy_id'])
        return max(selected, key=rank)
    restricted_best = best([r for r in rows if r['restricted_comparator_strategy']])
    full_best = best([r for r in rows if r['all_equipped_moves_available_to_policy']])
    expanded_best = best(rows)
    fixed_pairs = []
    for policy in policies:
        old = next(r for r in rows if r['policy'] == policy and r.get('allowed_charged_moves') == [list(row) for row in restricted])
        new = next(r for r in rows if r['policy'] == policy and r['all_equipped_moves_available_to_policy'])
        paired = [[0.0, 0.0] if old['strategy_id'] == new['strategy_id'] else
                  [b['weight'] * ((b['result']['utility'] if b['result']['utility'] is not None else edge)
                   - (a['result']['utility'] if a['result']['utility'] is not None else 1 - edge)) for edge in (0, 1)]
                  for a, b in zip(old['cells'], new['cells'])]
        fixed_pairs.append({'policy': policy, 'restricted_strategy_id': old['strategy_id'],
                            'all_equipped_strategy_id': new['strategy_id'],
                            'paired_delta_bounds_same_policy': [sum(row[i] for row in paired) for i in (0, 1)]})
    if dependencies(catalog) != deps:
        raise ValueError('Dependencies changed during charge-strategy comparison')
    static_rows = [row for row in rows if not row.get('charge_phases')]
    report = {'status': 'experimental_charge_strategy_comparison', 'schema_version': 1,
            'run_id': digest({'request': request, 'dependencies': deps}),
            'dependencies': deps, 'request': request, 'team': team_json(team),
            'battle_charged_moves': [list(moves) for moves in full],
            'restricted_charged_moves': [list(row) for row in restricted],
            'equipped_move_subsets': len(masks), 'evaluated_strategies': len(rows),
            'cell_visits_including_cache_reuse': done, 'strategy_results': rows,
            'restricted_best_strategy_id': restricted_best['strategy_id'],
            'all_equipped_best_policy_strategy_id': full_best['strategy_id'],
            'expanded_best_strategy_id': expanded_best['strategy_id'],
            'expanded_objective_not_worse_than_restricted': _objective(expanded_best) >= _objective(restricted_best),
            'fixed_policy_comparisons': fixed_pairs,
            'objective': ['worst_opponent_policy_utility_lower_bound', 'battery_utility_lower_bound'],
            'strategy_frozen_across_battery': True, 'finite_declared_strategy_space_exhausted': True,
            'charge_strategy_mode': mode,
            'shield_phase_commitments_exhausted': mode == 'shield_phases',
            'contingent_strategy_space_exhausted': False, 'build_costs_modeled': False,
            'human_behavior_calibrated': False, 'live_format_legality_verified': False,
            'eligible_for_strategic_ranking': False,
            'limits': ['One move-use commitment and named policy is selected across the entire discovery battery, not per opponent.',
                       'Static nonempty subsets remain available, including ignoring each additional move; equipped stats and slots are retained.',
                       'Shield-phase mode also tests one shielded subset and one open subset per member. It does not search bait counts, catches, farms, endgames, or optimal human play.',
                       'The best lower-bound objective cannot worsen when its restricted strategy set remains feasible; raw fixed-policy losses are retained.',
                       'Exactness applies only to this finite declared strategy space.',
                       'Inputs and weights are declared hypotheses unless independent evidence is supplied; utilities are not ladder win rates.',
                       'No cost, move acquisition, live eligibility or independent mechanics parity is established.']}
    if mode == 'shield_phases' and static_rows:
        report['shield_phase_objective_not_worse_than_static'] = _objective(expanded_best) >= _objective(best(static_rows))
    return report


def summarize_comparison(catalog, result):
    by_id = {row['strategy_id']: row for row in result['strategy_results']}
    lines = ['# Countercurrent charged-move strategy comparison', '',
             'Experimental finite strategy search; no optimal-human or live win-rate claim.',
             f"Evaluated {result['evaluated_strategies']} strategies / {result['cell_visits_including_cache_reuse']} cell visits.", '',
             'Equipped team (unchanged across strategies):']
    for slot, member in enumerate(result['team'], 1):
        level = f"; effective level: {member['level']}" if 'level' in member else ''
        lines.append(f"{slot}. {member['species_id']}: {member['fast_move']} / {' / '.join(member['charged_moves'])}; IVs: {member.get('ivs', 'source reference')}{level}")
    for label, key in [('Restricted best', 'restricted_best_strategy_id'),
                       ('All equipped moves available: best named policy', 'all_equipped_best_policy_strategy_id'),
                       ('Expanded best, including ignore-move commitments', 'expanded_best_strategy_id')]:
        row = by_id[result[key]]
        lines.extend(['', label + ': ' + row['strategy_id'], 'Policy: ' + row['policy'],
                      'Shield phases by slot: ' + json.dumps(row['charge_phases']) if row.get('charge_phases') else
                      'Allowed charged moves by slot: ' + json.dumps(row['allowed_charged_moves']),
                      f"Robust lower bound: {row['robust_tested_strategy_lower_bound']}; battery bounds: {row['battery_utility_bounds']}; resolved: {row['resolved_cells']}/{row['total_cells']}"])
    lines.extend(['', 'Fixed-policy paired changes when all equipped moves become available:'])
    lines.extend(f"- {row['policy']}: {row['paired_delta_bounds_same_policy']}" for row in result['fixed_policy_comparisons'])
    lines.extend(['', 'Every strategy and cell is retained in report.json.', '', *['- ' + limit for limit in result['limits']]])
    return '\n'.join(lines) + '\n'


def main(argv=None):
    import argparse
    import sqlite3
    import sys
    from .run_search import _read, _save
    from .today_log import _private_path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--db', default=str(Path.home() / '.cache/countercurrent/experiments.sqlite3'))
    args = parser.parse_args(argv)
    try:
        catalog = Catalog.pinned(); request = _read(args.request)
        _prepare(catalog, request)
        directory = _private_path(Path(args.output_dir) / 'request.json').parent
        directory.mkdir(parents=True, mode=0o700, exist_ok=False)
        render = lambda value: json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n'
        _save(directory, 'request.json', render(request))
        _save(directory, 'manifest.json', render({'schema_version': 1, 'state': 'prepared'}))
        with ExperimentCache(args.db) as cache:
            result = compare_charge_strategies(catalog, request, cache=cache)
        _save(directory, 'report.json', render(result))
        summary = summarize_comparison(catalog, result)
        _save(directory, 'summary.md', summary)
        _save(directory, 'manifest.json', render({'schema_version': 1, 'state': 'complete',
            'dependencies': result['dependencies'], 'report_file': 'report.json', 'summary_file': 'summary.md'}))
        print(summary)
        return 0
    except sqlite3.Error as exc:
        print('Cache storage error: ' + str(exc) + '; use a fresh --db and new output directory.', file=sys.stderr)
        return 1
    except (ValueError, TypeError, KeyError, OSError, RuntimeError) as exc:
        print('Charge-strategy comparison failed: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
