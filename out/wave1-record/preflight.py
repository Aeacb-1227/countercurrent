"""Read-only workload audit using the pinned runner's planning functions; no battles."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import subprocess
import sys
from time import monotonic

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from countercurrent.catalog import Catalog
from countercurrent.engine_contract import capabilities, normalize_request
from countercurrent.experiment_cache import dependencies, digest
from countercurrent.experiments import (search_candidates, parse_request_scenarios,
    own_policy_names, policy_names, DEFAULT_OPPONENT_POLICIES, battle_charge_moves)
from countercurrent.opponent_moveset_pool import expand_scenarios
from countercurrent.rulesets import ruleset_preflight
from countercurrent.run_search import budget_request
from countercurrent.strategy_space import strategy_mode
from countercurrent.verified_meta import resolve_opponents, scenario_rulesets

DEST = ROOT / 'out/wave1-record'
DEST.mkdir(parents=True, exist_ok=True)
started = monotonic()
original = json.loads((ROOT / 'examples/agent-open.json').read_text())
effective = budget_request(original, 'broad')
kind, native, schema = normalize_request(effective)
experiment = native['experiment']
catalog = Catalog.pinned()
print('Read-only preflight; no simulated battle cells are executed.', flush=True)
print('Resolving the unchanged pinned weighted opponent battery...', flush=True)
resolved, evidence = resolve_opponents(catalog, experiment)
rules = ruleset_preflight(resolved, catalog=catalog)
opponent_rules = scenario_rulesets(catalog, evidence, rules)
base_scenarios = parse_request_scenarios(catalog, resolved)
scenarios, pool = expand_scenarios(catalog, base_scenarios,
    resolved.get('opponent_moveset_pool'), preselected=bool(opponent_rules))
print('Planning candidate trios and their viable equipment/order combinations...', flush=True)
options = {}
candidates, coverage = search_candidates(catalog, resolved, trio_options=options,
    initial_teams=resolved.get('initial_teams'))
mode = strategy_mode(resolved)
trios = options['trios']
trio_rows = []
for trio in trios:
    kits = [{'species_id': key[0], 'viable_loadouts': len(trio.kits[key])}
            for key in trio.key]
    commitments = trio.commitments(mode,
        lambda build: battle_charge_moves(catalog, (build,), ruleset=rules)[0])
    trio_rows.append({'trio_id': trio.id, 'members': kits,
        'equipment_combinations_before_order': prod(row['viable_loadouts'] for row in kits),
        'orders': len(trio.orders), 'ordered_configurations': trio.combinations,
        'strategy_commitments': commitments})
own = own_policy_names(resolved)
opposing = policy_names(resolved.get('opponent_policies', DEFAULT_OPPONENT_POLICIES))
seeds = resolved.get('seeds', [0, 1])
strategy_count = sum(row['strategy_commitments'] for row in trio_rows)
cell_axes = len(scenarios) * len(own) * len(opposing) * len(seeds) * 2
plan = {
    'audit_kind': 'read_only_native_planning_no_battles',
    'created_at': datetime.now(timezone.utc).isoformat(),
    'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
    'source_tree': subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], text=True).strip(),
    'command': 'python3 -m countercurrent.run_search --request examples/agent-open.json --budget broad --top 10 --output-dir out/wave1 --db out/cells.sqlite3',
    'request_sha256': sha256((ROOT / 'examples/agent-open.json').read_bytes()).hexdigest(),
    'kind': kind, 'schema_version': schema, 'budget': 'broad',
    'dependencies': dependencies(catalog),
    'candidate_trios': len(candidates), 'trios': trio_rows,
    'modelable_species_stat_trios_in_pool': coverage['modelable_species_stat_trios'],
    'modelable_forms_in_pool': coverage['form_coverage']['eligible_modelable_forms'],
    'represented_forms_in_sample': coverage['form_coverage']['represented_forms'],
    'equipment_combinations_before_order': sum(row['equipment_combinations_before_order'] for row in trio_rows),
    'planned_ordered_configurations': sum(row['ordered_configurations'] for row in trio_rows),
    'strategy_mode': mode, 'strategy_commitments': strategy_count,
    'base_opponent_scenarios': len(base_scenarios),
    'expanded_opponent_scenarios': len(scenarios),
    'expanded_scenario_digest': digest([(sid, [b.json() for b in team], weight, basis)
        for sid, team, weight, basis in scenarios]),
    'own_policies': own, 'opponent_policies': opposing, 'seeds': seeds,
    'cmp_tie_branches': 2, 'cells_per_ordered_configuration': cell_axes,
    'planned_cell_visit_upper_bound': strategy_count * cell_axes,
    'search_sampling': coverage['method'],
    'exhaustive_within_declared_pool': coverage['exhaustive_in_declared_modelable_pool'],
    'all_movesets_used_for_ranked_forms': False,
    'ranked_form_viability_cutoff': 0.10,
    'unranked_forms_keep_all_modelable_kits': True,
    'built_in_best_combo_pruning': resolved.get('best_combo_pruning', True),
    'actual_cell_count_known_before_battles': False,
    'preflight_seconds': round(monotonic() - started, 6),
    'notes': [
        'This is the native pre-pruning plan, not completed results or an exhaustive Great League team search.',
        'Broad samples at most five distinct form/stat trios.',
        'Ranked exact forms retain the recommendation plus kits passing the native 10% simulation-use threshold.',
        'Built-in conservative screening can omit cells; no screening or search settings were changed.',
        'The CLI validates its output path before it calls the battle engine.',
    ],
}
render = lambda value: json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n'
(DEST / 'preflight.json').write_text(render(plan))
(DEST / 'input-request.json').write_bytes((ROOT / 'examples/agent-open.json').read_bytes())
(DEST / 'effective-request.json').write_text(render(effective))
(DEST / 'capabilities.json').write_text(render(capabilities(catalog)))
print(json.dumps(plan, indent=2, sort_keys=True, allow_nan=False), flush=True)
