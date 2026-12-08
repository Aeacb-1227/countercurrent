"""Synthetic bad-lead, pivot and closer regret against the exhaustive policy battery.

The three bodies are typed stand-ins, not species from a meta snapshot and not a
recommended team. Discovery and later opponents are fixed before any policy is
selected. Regret on the later split is reported after that freeze. Oracle
lethal-shield and catch policies stay inside the exhaustive battery and are
labeled. Nothing here is a ladder rate or a strategic ranking.
"""
from itertools import permutations

if __package__:
    from .battle_state_core import Combatant, Move
    from .opponent_belief import BLOCKED_EVIDENCE
    from .ordinary_team_battle import Member, SideState, run_battle
    from .scenario_policy_battery import Policy, policies
else:
    from battle_state_core import Combatant, Move
    from opponent_belief import BLOCKED_EVIDENCE
    from ordinary_team_battle import Member, SideState, run_battle
    from scenario_policy_battery import Policy, policies


CANONICAL_ORDER = ('synth_fire_bad_lead', 'synth_grass_pivot', 'synth_ground_closer')


def _mon(name, typing, hp, fast_power, charge_power, gain, turns, cost):
    fast = Move(name + '_FAST', typing, fast_power, energy_gain=gain, turns=turns)
    cheap = Move(name + '_CHEAP', typing, charge_power, energy_cost=cost)
    # The second listed attack is a fixture dial, not a pinned-source move.
    strong = Move(name + '_STRONG', typing, max(charge_power, 10), energy_cost=min(100, cost + 25))
    return Member(Combatant(name, (typing,), 100, 100, hp, hp), fast, (cheap, strong))


def _bodies():
    """Typed stand-ins. Attack, HP and duration are fixture dials, not source species."""
    return {
        'synth_fire_bad_lead': _mon('synth_fire_bad_lead', 'fire', 55, 5, 18, 8, 1, 70),
        'synth_grass_pivot': _mon('synth_grass_pivot', 'grass', 70, 14, 90, 30, 1, 45),
        'synth_ground_closer': _mon('synth_ground_closer', 'ground', 45, 6, 20, 10, 2, 50),
        'synth_water_pressure': _mon('synth_water_pressure', 'water', 60, 12, 90, 25, 1, 50),
        'synth_ghost_back_a': _mon('synth_ghost_back_a', 'ghost', 70, 10, 55, 20, 1, 45),
        'synth_ghost_back_b': _mon('synth_ghost_back_b', 'ghost', 70, 10, 55, 20, 1, 45),
        'synth_ice_pressure': _mon('synth_ice_pressure', 'ice', 110, 12, 100, 20, 1, 45),
        'synth_ice_back_a': _mon('synth_ice_back_a', 'ice', 30, 6, 15, 10, 1, 40),
        'synth_ice_back_b': _mon('synth_ice_back_b', 'ice', 30, 6, 15, 10, 1, 40),
    }


def _side(order, bodies, shields=0):
    return SideState(tuple(bodies[name] for name in order), shields=shields)


def _utility(record, label):
    if record.eligible_for_strategic_ranking:
        raise RuntimeError('Synthetic regret fixture must not open strategic ranking')
    if record.reason != 'faint' or record.winner not in {'a', 'b', None}:
        raise RuntimeError(label + ' did not resolve by faint: ' + record.reason + ' turns=' + str(record.turns))
    if record.winner == 'a':
        return 1
    if record.winner == 'b':
        return 0
    return 0.5


def _policy_json(policy):
    return {'shield': policy.shield, 'charge': policy.charge, 'farm': policy.farm,
            'switch': policy.switch, 'undercharge': policy.undercharge,
            'cmp_tie': policy.cmp_tie, 'replacement': policy.replacement}


def _select(rows):
    """Highest discovery utility, then the earliest order and policy index.

    Later-split utilities are not an input.
    """
    return max(rows, key=lambda row: (row['discovery_utility'], -row['order_index'], -row['policy_index']))


def synthetic_bad_lead_pivot_closer_report():
    """Exhaust role order and the policy-battery product on one frozen later split."""
    bodies = _bodies()
    orders = tuple(permutations(CANONICAL_ORDER))
    battery = policies()
    # The opponent holds the stronger listed attack. This is one declared
    # hypothesis, not a population of human farm rates.
    opponent_policy = Policy('preserve', 'expensive', 'overfarm_one', 'stay', False, 'a')
    discovery = _side(('synth_water_pressure', 'synth_ghost_back_a', 'synth_ghost_back_b'), bodies)
    later = _side(('synth_ice_pressure', 'synth_ice_back_a', 'synth_ice_back_b'), bodies)
    rows = []
    for order_index, order in enumerate(orders):
        own = _side(order, bodies)
        for policy_index, policy in enumerate(battery):
            discovered = run_battle(own, discovery, policy, opponent_policy, max_turns=50,
                                    allow_oracle_policies=True)
            held = run_battle(own, later, policy, opponent_policy, max_turns=50,
                              allow_oracle_policies=True)
            label = order[0] + '/' + policy.switch + '/' + policy.charge
            rows.append({
                'order_index': order_index, 'order': list(order), 'policy_index': policy_index,
                'policy': _policy_json(policy), 'oracle': bool(discovered.oracle_assumptions),
                'discovery_utility': _utility(discovered, 'discovery ' + label),
                'later_utility': _utility(held, 'later ' + label),
            })
    selected = _select(rows)
    non_oracle = [row for row in rows if not row['oracle']]
    selected_non_oracle = _select(non_oracle)
    later_best = max(row['later_utility'] for row in rows)
    later_best_non_oracle = max(row['later_utility'] for row in non_oracle)
    belief = Policy('preserve', 'belief_action', 'throw_ready', 'belief_action', False, 'a', 'typed_pressure')
    own = _side(CANONICAL_ORDER, bodies)
    belief_discovery = run_battle(own, discovery, belief, opponent_policy, max_turns=50)
    belief_later = run_battle(own, later, belief, opponent_policy, max_turns=50)
    belief_discovery_utility = _utility(belief_discovery, 'belief discovery')
    belief_later_utility = _utility(belief_later, 'belief later')
    return {
        'schema_version': 1,
        'fixture': 'synthetic_bad_lead_pivot_closer',
        'roles': {'bad_lead': 'synth_fire_bad_lead', 'pivot': 'synth_grass_pivot',
                  'closer': 'synth_ground_closer'},
        'discovery_scenario_id': 'synthetic-discovery-water-pressure',
        'later_scenario_id': 'synthetic-later-ice-pressure',
        'opponent_policy': _policy_json(opponent_policy),
        'split_frozen_before_selection': True,
        'selection_used_later_split': False,
        'policy_battery': 'scenario_policy_battery.policies',
        'policy_count': len(battery),
        'order_count': len(orders),
        'rows': rows,
        'selected': selected,
        'selected_non_oracle': selected_non_oracle,
        'later_best_utility': later_best,
        'later_best_non_oracle_utility': later_best_non_oracle,
        'later_regret_vs_exhaustive_battery': later_best - selected['later_utility'],
        'later_regret_vs_non_oracle_battery': later_best_non_oracle - selected_non_oracle['later_utility'],
        'belief_policy': {
            'included_in_selection': False,
            'order': list(CANONICAL_ORDER),
            'discovery_utility': belief_discovery_utility,
            'later_utility': belief_later_utility,
            'later_regret_vs_exhaustive_battery': later_best - belief_later_utility,
            'oracle_assumptions': list(belief_discovery.oracle_assumptions),
            'eligible_for_strategic_ranking': False,
        },
        'eligible_for_strategic_ranking': False,
        'human_behavior_model_used': False,
        'blocked_items': [dict(item) for item in BLOCKED_EVIDENCE],
        'limits': [
            'Synthetic typed bodies and scripted opponents, not a dated meta or GBL sample.',
            'The later split was frozen before selection and was not used to choose the policy or order.',
            'Regret is win/tie/loss utility on that split against the best row in the same finite battery.',
            'The exhaustive battery includes labeled oracle lethal-shield and catch policies.',
            'Undercharge and both CMP ties are inside policies(). Both sides start with zero shields, so shield-policy branches do not change damage.',
            'The fixed opponent uses overfarm_one on its stronger listed attack. That is not a measured human farm rate.',
            'Issue #29 remains open, so eligible_for_strategic_ranking is false.',
        ],
    }
