"""Controlled public-information survival decisions, not ladder observations."""
from dataclasses import FrozenInstanceError, replace
import json
import unittest
from unittest.mock import patch

from battle_state_core import Combatant, Move
from observable_policy import OwnMember, PolicyView, choose_banked_charge
from ordinary_team_battle import Member, SideState, _policy_view, run_battle
from public_battle_history import PublicHistory
from public_combat import PublicCombatOptions
from public_energy import PublicMoveOptions
from public_endgame import analyze_public_endgame
from public_survival import analyze_survival, incoming_forecast, outgoing_bounds, MAX_HORIZON
from scenario_policy_battery import Policy
from test_shield_tree import scripted_battle
from special_mechanics_state import MimikyuState, MorpekoState

FAST = Move('OWN_FAST', 'normal', 1, energy_gain=10, turns=1)
ENEMY_FAST = Move('ENEMY_FAST', 'normal', 1, energy_gain=1, turns=2)
CHEAP = Move('CHEAP', 'normal', 1, energy_cost=30)
NUKE = Move('NUKE', 'normal', 200, energy_cost=60)
ENEMY_CHARGE = Move('ENEMY_CHARGE', 'normal', 1, energy_cost=100)
BASE = Policy('outcome_tree', 'cheap', 'throw_ready', 'stay', False, 'a')
BANK = replace(BASE, charge='bank_for_coverage')
SURVIVAL = replace(BASE, charge='survival')


def fixture(*, own_hp=100, own_attack=100, energy=30, enemy_energy=0,
            enemy_hp=(100, 100), fast=ENEMY_FAST, charged=(ENEMY_CHARGE,), shields=0,
            own_fast=FAST, own_charged=(CHEAP, NUKE)):
    combatant = Combatant('own', ('normal',), own_attack, 100, own_hp, own_hp, energy=energy)
    own = OwnMember(('normal',), own_hp, own_hp, energy, own_fast, own_charged, combatant=combatant)
    history = PublicHistory(initial_energy_known_zero=True, initial_stages_known_zero=True)
    history.observe_active('enemy', ('normal',), enemy_hp, 3, 0)
    public = history.snapshot(1)
    public = replace(public, members=(replace(public.members[0], energy_range=(enemy_energy, enemy_energy)),))
    options = PublicCombatOptions('enemy', (100., 100.), (100., 100.), (100, 100), (fast,), charged)
    moves = PublicMoveOptions('enemy', ((fast.move_id, fast.energy_gain, fast.turns),),
                               tuple((m.move_id, m.energy_cost) for m in charged))
    return PolicyView((own,), 0, ('normal',), 0, public_opponent=public,
                      opponent_move_options=moves, opponent_combat_options=options, own_shields=shields)


class SurvivalForecastTests(unittest.TestCase):
    def test_fast_lethality_is_detected_without_a_charged_window(self):
        view = fixture(own_hp=10, fast=replace(ENEMY_FAST, power=10, turns=1))
        result = analyze_survival(view, protect=False)
        self.assertIsNone(choose_banked_charge(view))
        self.assertEqual(result.move, CHEAP)
        self.assertEqual(result.reason, 'throw_before_unsafe_or_unknown_bank')
        self.assertEqual(dict(result.forecasts)['bank'].status, 'cannot_exclude_knockout')

    def test_affordable_but_nonlethal_charge_does_not_force_a_throw(self):
        view = fixture(enemy_energy=100, charged=(replace(ENEMY_CHARGE, energy_cost=20),))
        old = analyze_public_endgame(view)
        result = analyze_survival(view, protect=False)
        self.assertEqual(old.move, CHEAP)
        self.assertIsNone(result.move)
        self.assertEqual(result.reason, 'survivable_coverage_bank')
        self.assertTrue(dict(result.forecasts)['bank'].survives_bound)

    def test_complete_bank_horizon_is_checked_instead_of_only_the_next_fast(self):
        view = fixture(own_hp=20, fast=replace(ENEMY_FAST, power=10, turns=1))
        self.assertTrue(incoming_forecast(view, 1, protect=False).survives_bound)
        result = analyze_survival(view, protect=False)
        self.assertEqual(result.move, CHEAP)
        self.assertEqual(dict(result.forecasts)['bank'].horizon_turns, 3)

    def test_unknown_fast_phase_includes_a_completion_on_the_next_turn(self):
        view = fixture(own_hp=5, fast=replace(ENEMY_FAST, power=10, turns=5))
        self.assertFalse(incoming_forecast(view, 1, protect=False).survives_bound)
        public = replace(view.public_opponent, turn=0)
        opening = incoming_forecast(replace(view, public_opponent=public), 1, protect=False)
        self.assertEqual(opening.hp_loss_upper, 0)

    def test_cmp_at_return_keeps_both_tie_branches_and_respects_higher_own_attack(self):
        fast = replace(ENEMY_FAST, energy_gain=100, power=10, turns=1)
        charge = replace(ENEMY_CHARGE, power=100)
        view = fixture(own_hp=500, own_attack=101, fast=fast, charged=(charge,))
        first = incoming_forecast(view, 1, protect=False)
        self.assertEqual(first.hp_loss_upper, 8)
        self.assertEqual(first.cmp_at_return, 'own_attack_strictly_higher')
        own = replace(view.own[0], combatant=replace(view.own[0].combatant, attack=100))
        tied = incoming_forecast(replace(view, own=(own,)), 1, protect=False)
        self.assertGreater(tied.hp_loss_upper, first.hp_loss_upper)
        self.assertEqual(tied.cmp_at_return, 'opponent_may_act_first')

    def test_shields_are_consumed_and_do_not_protect_every_possible_charge(self):
        fast = replace(ENEMY_FAST, power=0, turns=5)
        charge = replace(ENEMY_CHARGE, power=100, energy_cost=40)
        view = fixture(own_hp=100, fast=fast, charged=(charge,), enemy_energy=100, shields=2)
        two = incoming_forecast(view, 2, protect=True)
        one = incoming_forecast(replace(view, own_shields=1), 2, protect=True)
        none = incoming_forecast(view, 2, protect=False)
        self.assertLess(two.hp_loss_upper, one.hp_loss_upper)
        self.assertLess(one.hp_loss_upper, none.hp_loss_upper)

    def test_charged_effects_can_change_later_fast_lethality_even_through_a_shield(self):
        fast = replace(ENEMY_FAST, power=10, turns=1)
        charge = replace(ENEMY_CHARGE, energy_cost=100, power=0,
                         buffs=(-4, -4), buff_target='opponent', buff_apply_chance=1)
        view = fixture(own_hp=17, fast=fast, charged=(charge,), enemy_energy=100, shields=1)
        debuffed = incoming_forecast(view, 2, protect=True, returning_charge=False)
        ordinary = incoming_forecast(fixture(own_hp=17, fast=fast,
            charged=(replace(charge, buff_apply_chance=0),), enemy_energy=100, shields=1),
            2, protect=True, returning_charge=False)
        self.assertFalse(debuffed.survives_bound)
        self.assertTrue(ordinary.survives_bound)

    def test_unseen_charged_moves_remain_threats_after_one_move_is_seen(self):
        weak = replace(ENEMY_CHARGE, move_id='WEAK_SEEN', power=0)
        nuke = replace(ENEMY_CHARGE, move_id='UNSEEN_NUKE', power=1000)
        view = fixture(own_hp=100, enemy_energy=100, charged=(weak, nuke))
        member = replace(view.public_opponent.members[0], charged_moves_seen=('WEAK_SEEN',))
        view = replace(view, public_opponent=replace(view.public_opponent, members=(member,)))
        self.assertFalse(incoming_forecast(view, 1, protect=False).survives_bound)

    def test_unknown_conflicting_and_exhausted_forecasts_never_certify_safety(self):
        view = fixture()
        for changed in (replace(view, opponent_combat_options=None),
                        replace(view, opponent_combat_options=replace(view.opponent_combat_options, species_id='other'))):
            result = incoming_forecast(changed, 1, protect=False)
            self.assertIsNone(result.hp_loss_upper)
            self.assertFalse(result.survives_bound)
        long = incoming_forecast(view, MAX_HORIZON + 1, protect=False)
        self.assertEqual(long.status, 'horizon_limit')
        for bad in (True, -1, 1.5):
            with self.assertRaises(ValueError): incoming_forecast(view, bad, protect=False)

    def test_visible_hp_and_damage_intervals_control_ko_and_farm_decisions(self):
        view = fixture(enemy_hp=(0, 1), enemy_energy=0)
        result = analyze_survival(view, protect=False)
        self.assertIsNone(result.move)
        self.assertEqual(result.reason, 'survivable_guaranteed_fast_finish')
        payload = json.loads(result.event())
        self.assertTrue(payload['forecasts']['farm']['conditional_on_visible_opponent_staying'])
        self.assertFalse(payload['attacks'][0]['shields_can_block'])
        lethal = fixture(own_fast=replace(FAST, power=0), enemy_hp=(40, 41),
                          own_charged=(replace(CHEAP, power=80), NUKE))
        self.assertEqual(analyze_survival(lethal, protect=False).reason, 'ready_knockout')
        disguised = replace(lethal, opponent_disguise_intact=True)
        self.assertEqual(outgoing_bounds(disguised, lethal.own[0].charged[0]).damage_range, (1, 1))
        self.assertNotEqual(analyze_survival(replace(lethal, opponent_shields=1), protect=False).reason,
                            'ready_knockout')

    def test_state_exhaustion_returns_unknown_instead_of_a_partial_survival_claim(self):
        with patch('public_survival.MAX_STATES', 0):
            result = incoming_forecast(fixture(), 3, protect=False)
        self.assertEqual(result.status, 'state_limit')
        self.assertIsNone(result.hp_loss_upper)
        self.assertFalse(result.survives_bound)

    def test_deliberate_undercharge_does_not_inherit_a_full_power_ko(self):
        charge = replace(CHEAP, power=80)
        view = fixture(enemy_hp=(40, 41), own_charged=(charge, NUKE),
                       own_fast=replace(FAST, power=0))
        self.assertEqual(analyze_survival(view, protect=False).reason, 'ready_knockout')
        own = replace(view.own[0], charge_multiplier=.5)
        half = replace(view, own=(own,))
        self.assertFalse(outgoing_bounds(half, charge).unshielded_knockout_guaranteed)
        self.assertNotEqual(analyze_survival(half, protect=False).reason, 'ready_knockout')
        self.assertEqual(outgoing_bounds(view, own.fast), outgoing_bounds(half, own.fast))
        a, b = team('a', own=True, hp=100, energy=30), team('b', own=False, hp=100, energy=0)
        projected = _policy_view(a, b, own_charge_multiplier=.5)
        self.assertEqual(projected.own[0].charge_multiplier, .5)

    def test_disguise_and_its_defense_drop_are_part_of_the_wait(self):
        view = fixture(own_hp=200, enemy_energy=100,
                       fast=replace(ENEMY_FAST, power=20, turns=1),
                       charged=(replace(ENEMY_CHARGE, power=0, energy_cost=100),))
        own = replace(view.own[0], disguise_intact=True)
        disguised = incoming_forecast(replace(view, own=(own,)), 8, protect=False,
                                       returning_charge=False)
        ordinary = incoming_forecast(view, 8, protect=False, returning_charge=False)
        # A zero-power charge can break Disguise and make the next fast stronger;
        # independently doing two ordinary fasts also remains an available branch.
        self.assertGreater(disguised.hp_loss_upper, ordinary.hp_loss_upper)


def team(prefix, *, own, hp, energy):
    fast = replace(FAST, power=5) if own else replace(ENEMY_FAST, power=15, turns=3)
    charged = (replace(CHEAP, power=60), NUKE) if own else (ENEMY_CHARGE,)
    return SideState(tuple(Member(Combatant(prefix + str(i), ('normal',), 100, 100,
        hp, hp, energy=energy), fast, charged) for i in range(3)), shields=0)


class SurvivalBattleTests(unittest.TestCase):
    def test_throwing_before_a_lethal_bank_changes_a_complete_team_result(self):
        # Retain the old non-KO fixture as a negative control: the formerly
        # delayed opposing fast now resolves after the charge and KOs us.
        original_a = team('a', own=True, hp=10, energy=30)
        original_b = team('b', own=False, hp=50, energy=0)
        original_options = {m.combatant.species_id: PublicCombatOptions(m.combatant.species_id,
            (100., 100.), (100., 100.), (50, 100), (m.fast,), m.charged) for m in original_b.members}
        old_bank = run_battle(original_a, original_b, BANK, BASE, chance_seed=0)
        non_ko = run_battle(original_a, original_b, SURVIVAL, BASE, chance_seed=0,
                            public_combat=original_options)
        self.assertEqual((old_bank.winner, non_ko.winner), ('b', 'b'))
        self.assertTrue(any('deferred_fast:resolved_after_charge' in event for event in non_ko.events))
        # With the owner's charge/fast ordering a non-KO charge cannot dodge
        # this lethal fast. Make the synthetic ready charge KO (47 > 45).
        a, b = team('a', own=True, hp=10, energy=30), team('b', own=False, hp=45, energy=0)
        options = {m.combatant.species_id: PublicCombatOptions(m.combatant.species_id,
            (100., 100.), (100., 100.), (45, 100), (m.fast,), m.charged) for m in b.members}
        bank = run_battle(a, b, BANK, BASE, chance_seed=0)
        result = run_battle(a, b, SURVIVAL, BASE, chance_seed=0, public_combat=options)
        self.assertEqual((bank.winner, result.winner), ('b', 'a'))
        self.assertTrue(any(':survival:' in event for event in result.events))
        self.assertFalse(result.eligible_for_strategic_ranking)
        self.assertEqual(result.oracle_assumptions, ())

    def test_conservative_unknown_stats_can_cause_a_wrong_read_and_a_loss(self):
        a = team('a', own=True, hp=20, energy=30)
        a = replace(a, members=tuple(replace(m, fast=replace(m.fast, power=0), charged=(CHEAP, NUKE))
                                     for m in a.members))
        b = team('b', own=False, hp=100, energy=0)
        b = replace(b, members=tuple(replace(m, fast=replace(m.fast, power=4, turns=1),
                                             combatant=replace(m.combatant, attack=50)) for m in b.members))
        options = {m.combatant.species_id: PublicCombatOptions(m.combatant.species_id,
            (50., 100.), (100., 100.), (100, 100), (m.fast,), m.charged) for m in b.members}
        bank = run_battle(a, b, BANK, BASE, chance_seed=0)
        cautious = run_battle(a, b, SURVIVAL, BASE, chance_seed=0, public_combat=options)
        self.assertEqual((bank.winner, cautious.winner), ('a', 'b'))
        self.assertTrue(any('throw_before_unsafe_or_unknown_bank' in event for event in cautious.events))

    def test_public_envelope_bounds_short_scheduler_trajectories_across_phases_and_effects(self):
        # Full short trajectories, rather than a second implementation of the
        # dynamic program. Public source/energy assumptions deliberately match
        # these controlled fixtures. No own throws or opposing switches occur.
        for duration in (1, 2, 3, 4, 5):
            for energy in (0, 35, 100):
                for pending in (0, 1, duration):
                    for protect in (False, True):
                        fast = replace(ENEMY_FAST, power=10, turns=duration, energy_gain=8)
                        charge = replace(ENEMY_CHARGE, power=40, energy_cost=35,
                            buffs=(1, 0), buff_target='self', buff_apply_chance=.5)
                        view = fixture(own_hp=5000, enemy_energy=energy, fast=fast, charged=(charge,),
                            shields=2, energy=0, own_fast=replace(FAST, power=0, energy_gain=1, turns=5))
                        a = SideState(tuple(Member(replace(view.own[0].combatant, species_id='a'+str(i)),
                                                  view.own[0].fast, (NUKE,)) for i in range(3)))
                        b = SideState(tuple(Member(Combatant('b'+str(i), ('normal',), 100, 100,
                            5000, 5000, energy=energy), fast, (charge,)) for i in range(3)),
                            pending_fast=pending)
                        policy = BASE
                        bound = incoming_forecast(view, 4, protect=protect, returning_charge=False)
                        actual = scripted_battle(a, b, policy, BASE, max_turns=4, chance_seed=3, shield_a=protect)
                        with self.subTest(duration=duration, energy=energy, pending=pending, protect=protect):
                            self.assertGreaterEqual(bound.hp_loss_upper, 5000 - actual.a.members[0].combatant.hp)

    def test_stage_messages_keep_clamp_order_and_actual_aura_wheel_identity(self):
        fast = replace(FAST, energy_gain=100, power=0)
        up_self = replace(CHEAP, power=0, buffs=(0, 4), buff_target='self', buff_apply_chance=1)
        up_opponent = replace(up_self, move_id='UP_OPPONENT', buff_target='opponent')
        a, b = team('a', own=True, hp=100, energy=0), team('b', own=False, hp=100, energy=0)
        a = replace(a, members=tuple(replace(m, fast=fast, charged=(up_self,)) for m in a.members))
        a = a.replace_member(replace(a.current, special_state=MimikyuState()))
        b = replace(b, members=tuple(replace(m, fast=fast, charged=(up_opponent,)) for m in b.members))
        snapshots = []
        result = run_battle(a, b, BASE, BASE, fresh_battle=True, max_turns=2,
            public_observer=lambda phase, va, vb: snapshots.append((phase, va, vb)))
        after = [vb for phase, va, vb in snapshots if phase == 'after_charged'][-1]
        self.assertEqual(result.a.members[0].combatant.defense_stage, 3)
        self.assertEqual(after.members[0].defense_stage_range, (3, 3))

        electric = replace(CHEAP, move_id='AURA_WHEEL_ELECTRIC', move_type='electric')
        dark = replace(electric, move_id='AURA_WHEEL_DARK', move_type='dark')
        a = a.replace_member(replace(a.current, charged=(electric,), aura_wheel_dark=dark,
            special_state=MorpekoState('hangry'), combatant=replace(a.current.combatant, energy=100)))
        snapshots = []
        run_battle(a, b, BASE, BASE, max_turns=1,
            public_observer=lambda phase, va, vb: snapshots.append(vb))
        self.assertEqual(snapshots[-1].members[0].charged_moves_seen, ('AURA_WHEEL_DARK',))

    def test_initial_decision_cannot_read_hidden_stats_hp_energy_bench_or_pending(self):
        a, b = team('a', own=True, hp=100, energy=30), team('b', own=False, hp=100, energy=0)
        knowledge = {m.combatant.species_id: PublicCombatOptions(m.combatant.species_id,
            (50., 200.), (50., 200.), (10, 200), (m.fast,), m.charged) for m in b.members}
        public = fixture().public_opponent
        public = replace(public, members=(replace(public.members[0], species_id='b0'),))
        original = _policy_view(a, b, public_opponent=public, public_combat=knowledge)
        changed = b.replace_member(replace(b.current, combatant=replace(b.current.combatant,
            attack=999, defense=999, max_hp=999, hp=1, energy=100, attack_stage=4),
            fast=replace(b.current.fast, power=1000)))
        changed = replace(changed, pending_fast=2, members=(changed.current, a.members[1], a.members[2]))
        hidden = _policy_view(a, changed, public_opponent=public, public_combat=knowledge)
        self.assertEqual(original, hidden)
        self.assertEqual(analyze_survival(original, protect=False), analyze_survival(hidden, protect=False))

    def test_history_tracks_public_effect_vectors_without_reading_initial_stages(self):
        h = PublicHistory()
        h.observe_active('enemy', ('normal',), (100, 100), 3, 0)
        h.observe_stage_effect(1, -1, 1)
        self.assertEqual(h.snapshot(1).members[0].attack_stage_range, (-3, 4))
        self.assertEqual(h.snapshot(1).members[0].defense_stage_range, (-4, 3))
        before = h.snapshot(1)
        with self.assertRaises(ValueError): h.observe_stage_effect(True, 0, 2)
        self.assertEqual(before, h.snapshot(1))
        with self.assertRaises(FrozenInstanceError): before.members[0].attack_stage_range = (0, 0)


if __name__ == '__main__':
    unittest.main()
