"""Paired own-input sensitivity for frozen teams/policies, not skill calibration."""
from __future__ import annotations

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from dataclasses import asdict
from itertools import product
import json
from pathlib import Path

from .catalog import Catalog, load_reference_cpm
from .experiment_cache import (ExperimentCache, cached_battle_result, dependencies, digest, engine_fingerprint,
                               validate_battle_result)
from .experiments import (EXPERIMENT_CELL_VERSION, DEFAULT_OPPONENT_POLICIES, opponent_weights, _LOADED_ENGINE_SHA256, _bounds, battle_cell, check_cancelled, count, obj,
                          parse_request_scenarios, parse_team, policy_names, text_id)
from .validation import freeze_discovery
from .rulesets import ruleset_preflight
from .strategy_space import battle_charge_moves, mask_json, phase_json, validate_phases
from research_engine.execution_inputs import ExecutionProfile


def _profiles(request):
    obj(request, {'profiles', 'execution_seeds', 'max_cells'}, {'profiles'})
    profiles = request['profiles']
    if type(profiles) is not list or not 1 <= len(profiles) <= 5:
        raise ValueError('profiles must contain 1..5 explicitly hypothetical execution profiles')
    result, seen = [], set()
    fields = set(ExecutionProfile.__dataclass_fields__)
    for raw in profiles:
        obj(raw, fields | {'id'}, {'id'})
        identity = text_id(raw['id'])
        if identity == 'ideal' or identity in seen:
            raise ValueError('Execution profile IDs must be distinct and cannot use reserved ideal')
        seen.add(identity)
        result.append((identity, ExecutionProfile(**{k: v for k, v in raw.items() if k != 'id'})))
    seeds = request.get('execution_seeds', [0, 1, 2])
    if type(seeds) is not list or not 1 <= len(seeds) <= 10 or any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError('execution_seeds must contain 1..10 distinct integer seeds')
    for seed in seeds:
        count(seed, 0, 2**31 - 1, 'execution seed')
    budget = count(request.get('max_cells', 20000), 1, 100000, 'max_cells')
    return result, seeds, budget


def _execution_worker(task):
    from .experiments import _WORKER_CATALOG, _WORKER_CPMS
    args, kwargs = task
    return battle_cell(_WORKER_CATALOG, *args, _WORKER_CPMS, **kwargs)


def evaluate_execution(catalog, discovery, request, *, cache=None, cancelled=None, progress=None):
    # Worker count is performance configuration, never a battle assumption.
    # Freeze it from discovery; serial and parallel paths share cell identities.
    from .experiments import _init_battle_worker
    catalog = Catalog.snapshot(catalog)
    discovery, request = deepcopy(discovery), deepcopy(request)
    if type(discovery) is not dict:
        raise ValueError('Discovery report is missing or belongs to stale source/engine dependencies')
    workers = count(discovery.get('workers', 1), 1, 256, 'workers')
    if workers == 1:
        return _evaluate_execution(catalog, discovery, request, cache=cache,
                                   cancelled=cancelled, progress=progress, workers=workers)
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_battle_worker,
                             initargs=(catalog, load_reference_cpm())) as executor:
        return _evaluate_execution(catalog, discovery, request, cache=cache,
                                   cancelled=cancelled, progress=progress,
                                   workers=workers, executor=executor)


def _evaluate_execution(catalog, discovery, request, *, cache=None, cancelled=None, progress=None,
                        workers=1, executor=None):
    """Freeze discovery order/policies; pair identical teams, batteries and game seeds.

    Only own-side command execution varies. No policy is selected on disturbed
    results; all frozen candidates and every paired cell remain returned.
    """
    if engine_fingerprint() != _LOADED_ENGINE_SHA256:
        raise ValueError('Engine files changed after import; restart Python before running execution sensitivity')
    catalog = Catalog.snapshot(catalog)
    discovery, request = deepcopy(discovery), deepcopy(request)
    profiles, execution_seeds, budget = _profiles(request)
    frozen = freeze_discovery(catalog, discovery)
    native = discovery['request']
    ruleset = ruleset_preflight(native, catalog=catalog)
    from .verified_meta import scenario_rulesets
    scenarios = parse_request_scenarios(catalog, native)
    opposing_rules = scenario_rulesets(catalog, discovery.get('verified_meta'), ruleset)
    opponent_policies = policy_names(native.get('opponent_policies', DEFAULT_OPPONENT_POLICIES))
    from .opponent_moveset_pool import expand_scenarios
    scenarios, moveset_pool = expand_scenarios(catalog, scenarios, frozen['opponent_moveset_pool'],
                                              preselected=bool(opposing_rules))
    pool_identity = ({k: v for k, v in moveset_pool.items() if k != 'variants'}
                     if opposing_rules else moveset_pool)
    weights = opponent_weights(opponent_policies, native.get('opponent_policy_weights'))
    # Identical effective settings/expanded battery to discovery, before errors.
    from .experiments import parse_shield_tree
    tree_config = parse_shield_tree(frozen['shield_tree'])
    errors = frozen['shield_error_rates']
    game_seeds = native.get('seeds', [0, 1])
    if (type(game_seeds) is not list or not game_seeds or
            any(type(x) is not int or not 0 <= x <= 2**31 - 1 for x in game_seeds) or
            len(set(game_seeds)) != len(game_seeds)):
        raise ValueError('Frozen game seeds are malformed')
    cap = count(native.get('max_turns', 900), 1, 10000, 'max_turns')
    base_cells = len(frozen['teams']) * len(scenarios) * len(opponent_policies) * len(game_seeds) * 2
    planned = base_cells * (1 + len(profiles) * len(execution_seeds))
    if planned > budget:
        raise ValueError(f'Complete paired execution battery requires {planned} cells, exceeding max_cells={budget}')
    cpms = load_reference_cpm()
    deps = dependencies(catalog)
    total_weight = sum(s[2] for s in scenarios)
    base_count = len(opponent_policies) * len(game_seeds) * 2
    rows, done = [], 0
    for frozen_row in frozen['teams']:
        own = parse_team(catalog, frozen_row['team'])
        policy = frozen_row['policy']
        allowed = frozen_row.get('charge_allowlists')
        phases = frozen_row.get('charge_phases')
        if allowed is not None and phases is not None:
            raise ValueError('Frozen execution cannot combine a static allowlist with shield phases')
        equipped = battle_charge_moves(catalog, own, ruleset=ruleset)
        full = mask_json(equipped)
        restricted = allowed is not None and allowed != full
        phase_tuple = validate_phases(own, phases, equipped=equipped) if phases is not None else None
        ideal, disturbed = [], {identity: [] for identity, _ in profiles}
        deltas, examples = {identity: [] for identity, _ in profiles}, {identity: [] for identity, _ in profiles}
        specs, pending, tasks, bundles, aliases = [], [], [], [], []
        # Construct the full frozen battery before execution. The parent alone
        # validates/writes cache records and reports each completed cell once.
        for (sid, opponent, weight, basis), opponent_policy, game_seed, tie in product(
                scenarios, opponent_policies, game_seeds, ('a', 'b')):
            check_cancelled(cancelled)
            base_key = {'cell_version': EXPERIMENT_CELL_VERSION, 'dependencies': deps, 'own': frozen_row['team'],
                        'opponent': [b.json() for b in opponent], 'pa': policy, 'pb': opponent_policy,
                        'seed': game_seed, 'tie': tie, 'cap': cap, 'ruleset_id': ruleset['ruleset_id'],
                        'shield_tree': tree_config, 'shield_error_rates': errors,
                        'opponent_policy_weights': weights, 'opponent_moveset_pool': pool_identity}
            opposing = opposing_rules.get(moveset_pool['variants'][sid]['original_scenario_id'])
            battle_kwargs = {'opponent_ruleset': opposing}
            if opposing:
                base_key['opponent_ruleset_id'] = opposing['ruleset_id']
            if phase_tuple is not None:
                base_key['charge_phases'] = phase_json(phase_tuple)
                battle_kwargs['charge_phases'] = phase_tuple
            elif restricted:
                base_key['charge_allowlists'] = allowed
                battle_kwargs['charge_allowlists'] = tuple(tuple(moves) for moves in allowed)
            descriptor = {'scenario_id': sid, 'opponent_policy': opponent_policy,
                          'game_seed': game_seed, 'cmp_tie': tie}
            base_weight = weight / total_weight / base_count * len(opponent_policies) * weights[opponent_policy]
            choices = [(None, None, 0), *((identity, profile, seed) for identity, profile in profiles
                                        for seed in execution_seeds)]
            indexes = []
            for profile_id, profile, execution_seed in choices:
                check_cancelled(cancelled)
                key = dict(base_key)
                if profile is not None:
                    key.update(execution_profile=asdict(profile), execution_seed=execution_seed)
                identity = digest(key)
                value = cached_battle_result(cache, identity, max_turns=cap)
                index = len(specs)
                indexes.append(index)
                specs.append(dict(profile_id=profile_id, execution_seed=execution_seed, result=value))
                if value is not None:
                    done += 1
                    if progress is not None:
                        progress(done, planned)
                elif profile == ExecutionProfile():
                    # A zero-error controller cannot alter the native trajectory;
                    # its independent seed is inert. Keep each declared cell/key,
                    # but reuse the exactly equivalent nominal simulation.
                    aliases.append((index, identity, indexes[0]))
                else:
                    pending.append((index, identity))
                    tasks.append(((own, opponent, policy, opponent_policy, game_seed, tie, cap),
                                  dict(execution_profile=profile, execution_seed=execution_seed,
                                       ruleset=ruleset, shield_tree=tree_config,
                                       shield_error_rates=errors, **battle_kwargs)))
            bundles.append((descriptor, base_weight, indexes))
        evaluated = (executor.map(_execution_worker, tasks) if executor is not None else
                     (battle_cell(catalog, *args, cpms, **kwargs) for args, kwargs in tasks))
        for (index, identity), value in zip(pending, evaluated):
            check_cancelled(cancelled)
            validate_battle_result(value, max_turns=cap)
            specs[index]['result'] = value
            if cache is not None:
                cache.put(identity, value)
            done += 1
            if progress is not None:
                progress(done, planned)
        for index, identity, nominal_index in aliases:
            check_cancelled(cancelled)
            value = deepcopy(specs[nominal_index]['result'])
            validate_battle_result(value, max_turns=cap)
            specs[index]['result'] = value
            if cache is not None:
                cache.put(identity, value)
            done += 1
            if progress is not None:
                progress(done, planned)
        for descriptor, base_weight, indexes in bundles:
            nominal = specs[indexes[0]]['result']
            ideal.append({**descriptor, 'weight': base_weight, 'result': nominal})
            for index in indexes[1:]:
                spec = specs[index]
                identity, execution_seed, actual = spec['profile_id'], spec['execution_seed'], spec['result']
                paired_weight = base_weight / len(execution_seeds)
                disturbed[identity].append({**descriptor, 'execution_seed': execution_seed,
                    'weight': paired_weight, 'result': actual})
                au, nu = actual['utility'], nominal['utility']
                low = (au if au is not None else 0) - (nu if nu is not None else 1)
                high = (au if au is not None else 1) - (nu if nu is not None else 0)
                deltas[identity].append((paired_weight, low, high))
                if nu is not None and au is not None and au < nu and len(examples[identity]) < 3:
                    examples[identity].append({**descriptor, 'execution_seed': execution_seed,
                        'ideal_utility': nu, 'disturbed_utility': au,
                        'execution_events': [e for e in actual['events'] if ':execution:' in e],
                        'ideal_events': nominal['events'], 'disturbed_events': actual['events']})
        profile_rows = []
        for identity, profile in profiles:
            cells = disturbed[identity]
            events = Counter(e.split(':execution:', 1)[1].split(':', 1)[0]
                             for c in cells for e in c['result']['events'] if ':execution:' in e)
            profile_rows.append({'profile_id': identity, 'assumptions': asdict(profile),
                'utility_bounds': _bounds(cells),
                'paired_delta_bounds_vs_ideal': [sum(row[0] * row[index + 1] for row in deltas[identity]) for index in (0, 1)],
                'resolved_cells': sum(c['result']['utility'] is not None for c in cells),
                'total_cells': len(cells), 'input_error_events': dict(events),
                'loss_of_utility_examples': examples[identity], 'cells': cells})
        rows.append({'team_id': frozen_row['team_id'], 'team': frozen_row['team'],
                     'frozen_policy': policy, 'ideal_utility_bounds': _bounds(ideal),
                     'ideal_cells': ideal, 'profiles': profile_rows})
        if phase_tuple is not None:
            rows[-1]['frozen_charge_phases'] = phase_json(phase_tuple)
        elif allowed is not None:
            rows[-1]['frozen_charge_allowlists'] = deepcopy(allowed)
    if dependencies(catalog) != deps:
        raise ValueError('Dependencies changed during execution sensitivity')
    return {'status': 'paired_hypothetical_own_execution_sensitivity', 'workers': workers,
            'format_id': frozen['format_id'], 'discovery_run_id': frozen['discovery_run_id'],
            'dependencies': deps, 'request': request, 'cell_visits_including_cache_reuse': done,
            'teams_in_frozen_discovery_order': rows, 'policy_reselected': False,
            'opponent_execution_disturbed': False, 'game_rng_shared_with_execution_rng': False,
            'human_execution_calibrated': False, 'eligible_for_strategic_ranking': False,
            'limits': ['Profile probabilities are caller-specified hypothetical per-command rates, not measured human skill.',
                       'Charge delay permits ordinary fast attacks while waiting; misses suppress legal intended inputs.',
                       'Wrong-charge errors choose uniformly among other affordable equipped buttons, including moves excluded by the intended move-use commitment; they do not create throws while the policy waits.',
                       'Forced replacement delay, counting errors, unaffordable-button presses, wrong switch targets, latency distributions and adaptation remain unmodeled.',
                       'Game effects retain their own seed stream; changed command sequences can change which game-chance draws occur.',
                       'Policies and discovery ordering remain frozen; no disturbed-result selection, difficulty score or ladder win-rate claim.',
                       'Paired unknown outcomes retain lower/upper bounds; synthetic checks do not establish live game parity.']}


def summarize_execution(catalog, result):
    lines = ['# Countercurrent paired execution sensitivity', '',
             'Hypothetical own-input profiles; policies and discovery order remain frozen.',
             'Rates are assumptions, not calibrated human error rates or ladder probabilities.', '']
    for row in result['teams_in_frozen_discovery_order']:
        names = [catalog.species[m['species_id']]['speciesName'] for m in row['team']]
        lines.extend(['## ' + ' / '.join(names), 'Team ID: ' + row['team_id']])
        for slot, member in enumerate(row['team'], 1):
            moves = [catalog.moves[mid].get('name', mid)
                     for mid in [member['fast_move'], *member['charged_moves']]]
            level = f"; effective level: {member['level']}" if 'level' in member else ''
            lines.append(f"{slot}. {member['species_id']}: {' / '.join(moves)}; IVs: {member.get('ivs', 'source reference')}{level}")
        lines.extend(['Frozen policy: ' + row['frozen_policy'],
                      'Ideal battery bounds: ' + str(row['ideal_utility_bounds'])])
        if 'frozen_charge_phases' in row:
            lines.append('Intended shield-phase moves by slot: ' + json.dumps(row['frozen_charge_phases']))
        elif 'frozen_charge_allowlists' in row:
            lines.append('Intended allowed charged moves by slot: ' + json.dumps(row['frozen_charge_allowlists']))
        for profile in row['profiles']:
            lines.extend([f"{profile['profile_id']}: bounds={profile['utility_bounds']}; paired change={profile['paired_delta_bounds_vs_ideal']}; resolved={profile['resolved_cells']}/{profile['total_cells']}",
                          'Declared input assumptions: ' + json.dumps(profile['assumptions'], sort_keys=True),
                          'Executed input errors: ' + str(profile['input_error_events'])])
        lines.append('')
    lines.extend(['## Remaining scope', *['- ' + x for x in result['limits']]])
    return '\n'.join(lines) + '\n'


def main(argv=None):
    import argparse
    import sys
    import sqlite3
    from .run_search import _read, _save
    from .today_log import _private_path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--discovery', required=True)
    parser.add_argument('--request', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--db', default=str(Path.home() / '.cache/countercurrent/experiments.sqlite3'))
    args = parser.parse_args(argv)
    try:
        catalog = Catalog.pinned(); discovery = _read(args.discovery); request = _read(args.request)
        _profiles(request); freeze_discovery(catalog, discovery)
        directory = _private_path(Path(args.output_dir) / 'request.json').parent
        directory.mkdir(parents=True, mode=0o700, exist_ok=False)
        render = lambda value: json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n'
        _save(directory, 'request.json', render(request)); _save(directory, 'discovery.json', render(discovery))
        _save(directory, 'manifest.json', render({'schema_version': 1, 'state': 'prepared'}))
        with ExperimentCache(args.db) as cache:
            result = evaluate_execution(catalog, discovery, request, cache=cache)
        _save(directory, 'report.json', render(result))
        summary = summarize_execution(catalog, result)
        _save(directory, 'summary.md', summary)
        _save(directory, 'manifest.json', render({'schema_version': 1, 'state': 'complete',
            'dependencies': result['dependencies'], 'discovery_run_id': result['discovery_run_id'],
            'report_file': 'report.json', 'summary_file': 'summary.md'}))
        print(summary)
        return 0
    except sqlite3.Error as exc:
        print('Cache storage error: ' + str(exc) + '; use a fresh --db and new output directory.', file=sys.stderr)
        return 1
    except (ValueError, TypeError, KeyError, OSError) as exc:
        print('Execution sensitivity failed: ' + str(exc), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('Execution sensitivity interrupted; saved inputs and cached cells remain.', file=sys.stderr)
        return 130


if __name__ == '__main__':
    raise SystemExit(main())
