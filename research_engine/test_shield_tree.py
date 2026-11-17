"""Outcome-tree regression fixtures; synthetic teams, never ladder evidence."""
import os
import unittest
from dataclasses import replace
from random import Random

try:
    from .battle_state_core import Combatant, Move
    from .ordinary_team_battle import Member, SideState, run_battle
    from .scenario_policy_battery import Policy
except ImportError:
    from battle_state_core import Combatant, Move
    from ordinary_team_battle import Member, SideState, run_battle
    from scenario_policy_battery import Policy

FAST = Move('FAST', 'normal', 5, energy_gain=10, turns=2)
CHIP = Move('CHIP', 'normal', 10, energy_cost=30)
NUKE = Move('NUKE', 'normal', 100, energy_cost=60)
STAY = Policy('outcome_tree', 'cheap', 'throw_ready', 'stay', False, 'a')


def tree_module():
    if __package__:
        from . import shield_tree
    else:
        import shield_tree
    return shield_tree


def side(prefix, hp=(80, 80, 80), energy=60, shields=2, moves=(CHIP, NUKE)):
    return SideState(tuple(Member(Combatant(prefix + str(i), ('normal',), 100, 100,
                                             100, n, energy=energy if i == 0 else 0),
                                  FAST, moves) for i, n in enumerate(hp)), shields=shields)


def scripted_battle(a, b, policy_a, policy_b, *, shield_a=False, shield_b=False, **kwargs):
    """Replay known button presses; None selects the real outcome tree on a side.

    Mechanics fixtures previously abused selectable preserve/protect policies.
    This test-only driver supplies recorded inputs through the existing native
    hook, including in every continuation of an unscripted opposing tree.
    """
    st = tree_module()
    native = run_battle
    config = kwargs.pop('shield_tree_config', st.ShieldTreeConfig())
    def wrap(hook):
        def decide(actor, defender, incoming, label, turn, view, catches=()):
            answer = shield_a if label == 'a' else shield_b
            if answer is not None:
                return incoming, bool(answer and defender.shields), None
            return hook(actor, defender, incoming, label, turn, view, catches)
        return decide
    if shield_a is not None and shield_b is not None:
        return native(a,b,policy_a,policy_b,**kwargs,_shield_tree_hook=wrap(None))
    driver = st.ShieldTree(lambda hook,state=None: native(
        a,b,policy_a,policy_b,**kwargs,_shield_tree_hook=wrap(hook),
        _resume_state=state,_checkpoint=driver.checkpoint), config, kwargs.get('chance_seed') or 0)
    record = native(a,b,policy_a,policy_b,**kwargs,
                    _shield_tree_hook=wrap(driver.decide),_checkpoint=driver.checkpoint)
    return replace(record, shield_tree=driver.report())


class ShieldTreeTests(unittest.TestCase):
    def test_case_5_one_hp_never_shields(self):
        st = tree_module()
        self.assertEqual(st.closed_form(side('a'), side('b', (1, 80, 80))), (False, 'case5'))

    def test_case_4_last_member_lethal_shields(self):
        st = tree_module()
        self.assertEqual(st.closed_form(side('a'), side('b', (20, 0, 0))), (True, 'case4'))

    def test_case_1_no_lethal_no_flip_calls(self):
        st = tree_module()
        self.assertEqual(st.closed_form(side('a', moves=(CHIP,)), side('b')), (False, 'case1'))

    def test_case_6_pending_fast_finishes_nonlethal(self):
        st = tree_module()
        a = side('a', (1, 80, 80), moves=(CHIP,))
        b = replace(side('b'), pending_fast=2)
        self.assertEqual(st.closed_form(a, b), (False, 'case6'))

    def test_flip_and_special_states_go_to_tree(self):
        st = tree_module()
        debuff = replace(CHIP, buff_apply_chance=1, buffs_opponent=(0, -1))
        self.assertIsNone(st.closed_form(side('a', moves=(debuff,)), side('b')))
        # Nonlethal chip followed by a lethal Fast Attack is a compare case.
        self.assertIsNone(st.closed_form(side('a', moves=(CHIP,)), side('b', (8, 80, 80))))

    def test_terminal_hp_tiebreak_and_disguise_lethality(self):
        st = tree_module()
        if __package__:
            from .ordinary_team_battle import BattleRecord
            from .special_mechanics_state import MimikyuState
        else:
            from ordinary_team_battle import BattleRecord
            from special_mechanics_state import MimikyuState
        a, b = side('a'), side('b')
        metric = st.terminal_metric(BattleRecord(None, 'turn_cap', 1, a, b, ()))
        self.assertEqual(metric, (0, 0, .8, .8))
        b = side('b', (20, 0, 0))
        b = b.replace_member(replace(b.current, special_state=MimikyuState()))
        self.assertEqual(st.damage(a, b, NUKE), 1)
        self.assertIsNone(st.closed_form(a, b))

    def test_thrower_models_keep_bait_and_nuke(self):
        st = tree_module()
        a, b = side('a'), side('b')
        experienced = st.throw_weights(a, b, st.ShieldTreeConfig())
        bait = st.throw_weights(a, b, st.ShieldTreeConfig(thrower_model='bait_heavy'))
        self.assertAlmostEqual(sum(w for _, w in experienced), 1)
        self.assertGreater(dict((m.move_id, w) for m, w in experienced)['NUKE'], .5)
        self.assertGreater(dict((m.move_id, w) for m, w in bait)['CHIP'], .5)
        self.assertEqual(len(experienced), 2)
        self.assertEqual(len(st.throw_weights(a.replace_current(replace(a.current.combatant, energy=30)), b,
                                             st.ShieldTreeConfig())), 1)

    def test_deterministic_memo_on_off_and_depth_fallback(self):
        st = tree_module()
        tree = replace(STAY, shield='outcome_tree')
        for seed in range(3):
            rng = Random(seed)
            a = side('a', tuple(rng.randint(5, 80) for _ in range(3)))
            b = side('b', tuple(rng.randint(5, 80) for _ in range(3)))
            one = run_battle(a, b, tree, tree, chance_seed=seed, max_turns=100,
                             shield_tree_config=st.ShieldTreeConfig(max_depth=2))
            two = run_battle(a, b, tree, tree, chance_seed=seed, max_turns=100,
                             shield_tree_config=st.ShieldTreeConfig(max_depth=2, memo=False))
            self.assertEqual((one.winner, one.a, one.b), (two.winner, two.a, two.b))
            self.assertEqual(one, run_battle(a, b, tree, tree, chance_seed=seed, max_turns=100,
                                            shield_tree_config=st.ShieldTreeConfig(max_depth=2)))
        capped = run_battle(side('a'), side('b', (30, 80, 80)), tree, tree, chance_seed=0,
                            shield_tree_config=st.ShieldTreeConfig(max_depth=0))
        self.assertGreater(capped.shield_tree['actual']['cap_fallback'], 0)

    def test_configuration_validation(self):
        st = tree_module()
        for kwargs in ({'max_depth': 5}, {'epsilon': -1}, {'epsilon': float('nan')},
                       {'thrower_model': 'mystery'}, {'memo_limit': 0}):
            with self.assertRaises(ValueError):
                st.ShieldTreeConfig(**kwargs)

    def test_record_reports_approximation_and_configuration(self):
        st = tree_module()
        r = run_battle(side('a'), side('b'), replace(STAY, shield='outcome_tree'), STAY,
                       chance_seed=0, shield_tree_config=st.ShieldTreeConfig(epsilon=.1))
        self.assertIn('perfect_information_equipment_and_state', r.shield_tree['assumptions'])
        self.assertEqual(r.shield_tree['configuration']['epsilon'], .1)
        self.assertFalse(r.eligible_for_strategic_ranking)


    def test_doomed_lead_calls_lethal_to_win_whole_game(self):
        st = tree_module()
        a, b = fixture('sacrifice')
        protect = replace(STAY, shield='outcome_tree')
        baseline = scripted_battle(a, b, protect, protect, chance_seed=0, shield_a=True, shield_b=True)
        tree = scripted_battle(a, b, protect, replace(STAY, shield='outcome_tree'), chance_seed=0, shield_a=True, shield_b=None)
        self.assertIsNone(st.closed_form(a, b))
        self.assertEqual((baseline.winner, tree.winner), ('a', 'b'))
        first = next(e for e in tree.events if e.startswith('a:charge:'))
        self.assertIn('shield=0', first)
        self.assertGreater(tree.shield_tree['rollout']['terminal_faint'], 0)
        self.assertGreater(tree.shield_tree['rollout']['tree'], 1)
        self.assertEqual(tree.reason, 'faint')

    def test_shield_needed_to_win_whole_game(self):
        tree_module()
        a, b = fixture('shield')
        protect = replace(STAY, shield='outcome_tree')
        baseline = scripted_battle(a, b, protect, STAY, chance_seed=0, shield_a=True, shield_b=False)
        tree = scripted_battle(a, b, protect, replace(STAY, shield='outcome_tree'), chance_seed=0, shield_a=True, shield_b=None)
        self.assertEqual((baseline.winner, tree.winner), ('a', 'b'))
        self.assertIn('shield=1', next(e for e in tree.events if e.startswith('a:charge:')))

    def test_hidden_actual_bait_and_nuke_have_identical_commitment(self):
        st = tree_module()
        a, b = side('a'), replace(side('b', (30, 80, 80)), switch_clock=90)
        policy = replace(STAY, shield='outcome_tree')
        cheap = run_battle(a, b, STAY, policy, max_turns=1, chance_seed=0)
        nuke = run_battle(a, b, replace(STAY, charge='expensive'), policy, max_turns=1, chance_seed=0)
        self.assertIn('a:charge:CHIP', cheap.events[0])
        self.assertIn('a:charge:NUKE', nuke.events[0])
        self.assertEqual(cheap.shield_tree['last_expected_metrics'], nuke.shield_tree['last_expected_metrics'])
        self.assertEqual('shield=1' in cheap.events[0], 'shield=1' in nuke.events[0])
        # Both children are capped here; neither is mislabeled a win.
        self.assertTrue(all(v[0] == 0 for v in cheap.shield_tree['last_expected_metrics'].values()))

    def test_epsilon_blends_expected_values_without_randomness(self):
        st = tree_module()
        a, b = fixture('sacrifice')
        protect = replace(STAY, shield='outcome_tree')
        policy = replace(STAY, shield='outcome_tree')
        exact = scripted_battle(a, b, protect, policy, chance_seed=0, shield_a=True, shield_b=None,
                           shield_tree_config=st.ShieldTreeConfig(epsilon=0))
        imperfect = scripted_battle(a, b, protect, policy, chance_seed=0, shield_a=True, shield_b=None,
                               shield_tree_config=st.ShieldTreeConfig(epsilon=.25))
        self.assertEqual(imperfect.shield_tree['configuration']['epsilon'], .25)
        # At a fixed prompt, epsilon blends the best and other branch values.
        from unittest.mock import patch
        driver = st.ShieldTree(None, st.ShieldTreeConfig(epsilon=.25))
        prompt = st._Prompt(a, b, 'b', None, (), 0)
        with patch.object(driver, 'evaluate', side_effect=lambda prefix, depth:
                          (1., 100., .2, .8) if prefix[-1][1] else (-1., -100., .8, .2)):
            shield, value = driver.solve(prompt, 0)
        self.assertEqual(shield, (False, None))
        for actual, expected in zip(value, (-.5, -50., .65, .35)):
            self.assertAlmostEqual(actual, expected)


    def test_swap_catch_uses_native_precharge_boundary(self):
        tree_module()
        a = side('a', moves=(NUKE,))
        b = side('b', (80, 1, 80), shields=0)
        # A no-shield compare with a living catcher must still enter the tree.
        # The 1 HP catcher is a legal absorb option, never filtered for bulk.
        tree = run_battle(a, b, STAY, replace(STAY, shield='outcome_tree'),
                          max_turns=1, chance_seed=0)
        self.assertTrue(any('tree_catch_attempt:1' in e for e in tree.events))
        self.assertEqual(tree.b.members[1].combatant.hp, 0)
        self.assertEqual(tree.b.members[0].combatant.hp, 80)
        self.assertEqual(tree.b.swaps_used, 1)


    def test_catch_requires_idle_fast_and_ready_clock(self):
        tree_module()
        a = side('a', moves=(NUKE,))
        b = side('b', (80, 1, 80), shields=0)
        for blocked in (replace(b, pending_fast=1), replace(b, switch_clock=2)):
            r = run_battle(a, blocked, STAY, replace(STAY, shield='outcome_tree'),
                           max_turns=1, chance_seed=0)
            self.assertFalse(any('tree_catch_attempt' in e for e in r.events))

    def test_catch_cancels_own_simultaneous_charge(self):
        tree_module()
        a = side('a', moves=(NUKE,))
        a = a.replace_current(replace(a.current.combatant, attack=200))
        b = side('b', (80, 1, 80), shields=0)
        r = run_battle(a, b, STAY, replace(STAY, shield='outcome_tree'), max_turns=1, chance_seed=0)
        self.assertTrue(any('tree_catch_attempt:1' in e for e in r.events))
        self.assertFalse(any(e.startswith('b:charge:') for e in r.events))
        self.assertEqual(r.b.members[0].combatant.energy, 60)

    def test_catch_respects_execution_switch_miss(self):
        st = tree_module()
        from unittest.mock import patch
        if __package__:
            from .execution_inputs import ExecutionProfile
        else:
            from execution_inputs import ExecutionProfile
        a = side('a', moves=(NUKE,))
        b = side('b', (80, 1, 80), shields=0)
        with patch.object(st.ShieldTree, 'solve', return_value=((False, 1), (0, 0, 0, 0))):
            r = run_battle(a, b, STAY, replace(STAY, shield='outcome_tree'), max_turns=1,
                           execution_b=ExecutionProfile(miss_switch_probability=1), chance_seed=0)
        self.assertFalse(any('tree_catch_attempt' in e for e in r.events))
        self.assertEqual(r.b.members[1].combatant.hp, 1)
        self.assertTrue(any('execution:miss_switch' in e for e in r.events))

    def test_low_hp_pruning_is_optional_and_never_overrides_last_member(self):
        st = tree_module()
        a, b = fixture('shield')
        p = replace(STAY, shield='outcome_tree')
        normal = scripted_battle(a, b, STAY, p, chance_seed=0, shield_a=True, shield_b=None)
        prune = scripted_battle(a, b, STAY, p, chance_seed=0, shield_a=True, shield_b=None,
                           shield_tree_config=st.ShieldTreeConfig(low_hp_prune_fraction=.2))
        self.assertIn('shield=1', next(e for e in normal.events if e.startswith('a:charge:')))
        self.assertIn('shield=0', next(e for e in prune.events if e.startswith('a:charge:')))
        self.assertGreater(prune.shield_tree['rollout']['low_hp_heuristic_prunes'], 0)
        self.assertEqual(st.closed_form(a, side('x', (14, 0, 0))), (True, 'case4'))


def fixture(name):
    rows = {
        'sacrifice': (
            ((16,100,100,15,3,10,80,60,60), (96,100,100,15,3,15,80,40,0), (65,100,100,3,3,15,80,30,0)),
            ((31,140,100,3,3,15,80,60,0), (89,140,140,15,3,10,40,30,0), (72,140,100,8,2,5,120,30,0))),
        'shield': (
            ((76,70,70,8,2,10,120,40,60), (38,140,70,15,3,5,80,30,0), (98,140,140,8,3,5,80,30,0)),
            ((14,100,140,15,1,5,40,60,0), (66,70,100,8,2,15,80,60,0), (43,70,140,3,1,5,80,30,0))),
    }[name]
    result = []
    for label, team in zip(('a', 'b'), rows):
        members = []
        for i, (hp, attack, defense, power, turns, gain, charge, cost, energy) in enumerate(team):
            members.append(Member(Combatant(label+str(i), ('normal',), attack, defense, 100, hp, energy=energy),
                                  Move('F'+label+str(i), 'normal', power, energy_gain=gain, turns=turns),
                                  (Move('C'+label+str(i), 'normal', charge, energy_cost=cost),)))
        result.append(SideState(tuple(members), shields=1, switch_clock=90))
    return tuple(result)


if __name__ == '__main__':
    unittest.main()
