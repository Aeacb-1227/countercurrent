"""Synthetic checks for the opt-in public-rollout switch policy."""
from dataclasses import replace
from itertools import product
import unittest
from unittest.mock import Mock, patch

from battle_state_core import Combatant, Move
from elapsed_clock import ElapsedClockModel
from public_battle_history import PublicHistory
import ordinary_team_battle as otb
from ordinary_team_battle import (Member, PublicRolloutInputs, SideState, PUBLIC_ROLLOUT_DECIDING_LEVELS, PUBLIC_ROLLOUT_OPPONENTS,
                                  PUBLIC_ROLLOUT_SEED, PUBLIC_ROLLOUT_TURNS, public_opponent_completions,
                                  public_rollout_switch, run_battle)
from scenario_policy_battery import Policy

BASE = Policy('protect', 'cheap', 'throw_ready', 'stay', False, 'a')
SWITCHER = replace(BASE, switch='public_rollout')


def fast(kind, power=6):
    return Move('F_' + kind, kind, power, energy_gain=4, turns=1)


def member(name, kinds, attack_type, hp=120, energy=0, power=6):
    return Member(Combatant(name, kinds, 100, 100, 120, hp, energy),
                  fast(attack_type, power), (Move('C_' + attack_type, attack_type, 40, energy_cost=40),))


def own_team(hp=120):
    return SideState((member('grass', ('grass',), 'grass', hp), member('water', ('water',), 'water'),
                      member('fire', ('fire',), 'fire')), shields=1)


def foe_team(lead='fire', bench=('dragon', 'ice')):
    return SideState(tuple(member(k, (k,), k) for k in (lead, *bench)), shields=1)


def last_foe(lead='fire', energy=40):
    return SideState((member(lead, (lead,), lead, energy=energy),
                      member('dragon', ('dragon',), 'dragon', hp=0),
                      member('ice', ('ice',), 'ice', hp=0)), shields=1)


def source_member(seen):
    return member(seen.species_id, seen.types, seen.types[0])


SOURCE = PublicRolloutInputs(source_member)


def capture(a, b, turns=4):
    seen = []

    def spy(side, view, policy, forecast, *, after_charge=False):
        seen.append((side, view, after_charge))
        return None

    with patch('ordinary_team_battle.public_rollout_switch', side_effect=spy):
        run_battle(a, b, SWITCHER, BASE, max_turns=turns, public_rollout_member=source_member)
    return seen


def enumerate_options(side, view, policy, after_charge):
    """Independent enumeration of the same legal opening actions."""
    opponents = public_opponent_completions(view.public_opponent, view.opponent_shields, SOURCE)
    rollout = replace(policy, switch='stay')
    scores = {}
    for option in (None, *[i for i in side.remaining if i != side.active]):
        start = side.swap(option) if after_charge and option is not None else side
        worst = None
        for opponent, model in product(opponents, PUBLIC_ROLLOUT_OPPONENTS):
            record = run_battle(start, opponent, rollout, model,
                                max_turns=PUBLIC_ROLLOUT_TURNS, chance_seed=PUBLIC_ROLLOUT_SEED,
                                _opening_switch=None if after_charge else option, _start_after_charge=after_charge)
            levels = record.objective('a', opponent_starting_shields=opponent.shields).levels()
            worst = levels if worst is None else min(worst, levels)
        scores[option] = worst[:PUBLIC_ROLLOUT_DECIDING_LEVELS]
    best = max(scores.values())
    return scores, [o for o, s in scores.items() if s == best]


class PublicRolloutSwitchTests(unittest.TestCase):
    def test_unrevealed_reserves_do_not_reach_the_model(self):
        a, b = own_team(), foe_team()
        other = replace(b, members=(b.members[0], member('secret', ('steel',), 'steel'),
                                    member('secret2', ('ghost',), 'ghost')))
        for (_, v1, _), (_, v2, _) in zip(capture(a, b), capture(a, other)):
            self.assertEqual(v1.public_opponent, v2.public_opponent)
            self.assertFalse(public_opponent_completions(v1.public_opponent, v1.opponent_shields, SOURCE))
            self.assertFalse(public_opponent_completions(v2.public_opponent, v2.opponent_shields, SOURCE))

    def test_public_hp_and_energy_come_from_the_visible_estimate(self):
        _, view, _ = capture(own_team(), last_foe())[-1]
        public = view.public_opponent
        model, = public_opponent_completions(public, view.opponent_shields, SOURCE)
        seen = next(m for m in public.members if m.species_id == 'fire')
        low, high = seen.hp_percent_range
        self.assertEqual(model.members[0].combatant.energy, seen.energy_range[1])
        self.assertEqual(model.members[0].combatant.hp, max(1, round(120 * (low + high) / 200)))
        self.assertEqual(model.shields, view.opponent_shields)
        self.assertEqual(model.pending_fast, 0)
        staged = replace(public, members=tuple(replace(m, attack_stage_range=(1, 1), defense_stage_range=(-2, 0))
                                               for m in public.members))
        projected, = public_opponent_completions(staged, view.opponent_shields, SOURCE)
        self.assertEqual((projected.current.combatant.attack_stage, projected.current.combatant.defense_stage),
                         (1, -1))
        unknown = replace(public, members=tuple(replace(m, attack_stage_range=(-4, 4)) for m in public.members))
        projected, = public_opponent_completions(unknown, view.opponent_shields, SOURCE)
        self.assertEqual(projected.current.combatant.attack_stage, 0)
        self.assertEqual(model.remaining, (0,))

    def test_switch_timer_and_pending_fast_block_the_choice(self):
        side, view, _ = capture(own_team(), last_foe())[-1]
        with patch.object(otb, 'public_opponent_completions') as project:
            for busy in (replace(side, switch_clock=1), replace(side, pending_fast=1)):
                self.assertIsNone(public_rollout_switch(busy, view, SWITCHER, SOURCE))
            project.assert_not_called()

    def test_switch_reuses_stay_rollout_when_only_one_opponent_survives(self):
        own = own_team()
        for reserve_hp, after_charge in product((0, 120), (False, True)):
            with self.subTest(reserve_hp=reserve_hp, after_charge=after_charge):
                foe = last_foe()
                reserve = replace(foe.members[1], combatant=replace(foe.members[1].combatant, hp=reserve_hp))
                foe = replace(foe, members=(foe.current, reserve, foe.members[2]))
                history = PublicHistory()
                for turn, index in enumerate(reversed(foe.remaining)):
                    seen = foe.members[index]
                    history.observe_active(seen.combatant.species_id, seen.combatant.types,
                                           (100, 100), len(foe.remaining), turn)
                    history.observe_fast(seen.fast.move_id, seen.fast.energy_gain, turn)
                    history.observe_charge(seen.charged[0].move_id, seen.charged[0].energy_cost, turn)
                view = otb._policy_view(own, foe, public_opponent=history.snapshot(len(foe.remaining)))

                with patch.object(otb, '_run_public_rollout', wraps=otb._run_public_rollout) as play:
                    choice = public_rollout_switch(own, view, SWITCHER, SOURCE, after_charge=after_charge)
                _, best = enumerate_options(own, view, SWITCHER, after_charge)
                self.assertEqual(choice, best[0])
                policies = PUBLIC_ROLLOUT_OPPONENTS if reserve_hp else (otb.PUBLIC_ROLLOUT_RESPONDER,)
                played = {None: [], 1: [], 2: []}
                for call in play.call_args_list:
                    option = (call.args[0].active or None) if after_charge else call.kwargs["opening_switch"]
                    played[option].append(call.args[3])
                self.assertEqual(played[None], list(policies))
                for option in (1, 2):
                    self.assertTrue(played[option])
                    self.assertEqual(played[option], list(policies[:len(played[option])]))

                if not reserve_hp:
                    for call in play.call_args_list:
                        start, opponent, rollout, _, forecast = call.args
                        records = [otb._run_public_rollout(start, opponent, rollout, model, forecast, **call.kwargs)
                                   for model in PUBLIC_ROLLOUT_OPPONENTS]
                        self.assertEqual(*records)

    def test_switch_rollouts_enforce_own_commitments_for_both_opponent_models(self):
        own = own_team()
        # The shielded attack is cheaper, so unrestricted play keeps choosing it.
        shielded = Move('SHIELDED', 'normal', 20, energy_cost=40)
        opened = Move('OPEN', 'normal', 20, energy_cost=45)
        own = replace(own, members=tuple(replace(
            m, charged=(shielded, opened),
            combatant=replace(m.combatant, energy=100)) for m in own.members))
        foe = foe_team()
        view = capture(own, foe)[0][1]
        for after_charge, phased in product((False, True), repeat=2):
            with self.subTest(after_charge=after_charge, phased=phased):
                forecast = (replace(SOURCE, charge_phases=(((shielded.move_id,), (opened.move_id,)),) * 3)
                            if phased else replace(SOURCE, charge_allowlists=((opened.move_id,),) * 3))
                play = otb._run_public_rollout
                records = []

                def record(*args, **kwargs):
                    result = play(*args, **kwargs)
                    records.append((args[3], result))
                    return result

                with (patch.object(otb, 'public_opponent_completions', return_value=(foe,)),
                      patch.object(otb, '_run_public_rollout', side_effect=record)):
                    public_rollout_switch(own, view, SWITCHER, forecast, after_charge=after_charge)

                models_seen = {model for model, _ in records}
                self.assertEqual(models_seen, set(PUBLIC_ROLLOUT_OPPONENTS))
                for _, result in records:
                    charges = [event.split(':')[2] for event in result.events
                               if event.startswith('a:charge:')]
                    self.assertTrue(charges)
                    if phased:
                        self.assertEqual(charges[0], shielded.move_id)
                        self.assertIn(opened.move_id, charges)
                        first_open = charges.index(opened.move_id)
                        self.assertEqual(set(charges[first_open:]), {opened.move_id})
                    else:
                        self.assertEqual(set(charges), {opened.move_id})

    def test_live_post_charge_switch_passes_each_sides_own_commitment(self):
        a, b = own_team(), foe_team()
        a = replace(a, members=(replace(a.current, combatant=replace(a.current.combatant, energy=40)),
                                *a.members[1:]))
        static = tuple((m.charged[0].move_id,) for m in a.members)
        phased = tuple(((m.charged[0].move_id,), (m.charged[0].move_id,)) for m in b.members)
        with patch.object(otb, 'public_rollout_switch', return_value=None) as forecast:
            run_battle(a, b, SWITCHER, SWITCHER, charge_allowlists_a=static,
                       charge_phases_b=phased, max_turns=2)
        calls = {call.args[0].current.combatant.species_id: call.args[3]
                 for call in forecast.call_args_list if call.kwargs.get('after_charge')}
        self.assertEqual((calls['grass'].charge_allowlists, calls['grass'].charge_phases),
                         (static, None))
        self.assertEqual((calls['fire'].charge_allowlists, calls['fire'].charge_phases),
                         (None, phased))

    def test_choice_matches_brute_force_over_all_options_and_ties_stay(self):
        checked = switched = 0
        for lead, hp, foe_energy in product(('fire', 'water', 'grass', 'normal'), (30, 70, 120), (0, 20, 40)):
            a = own_team(hp)
            reserves = tuple(replace(m, combatant=replace(m.combatant, hp=hp))
                             for m, hp in zip(a.members[1:], (50, 5)))
            a = replace(a, members=(a.current, *reserves))
            b = last_foe(lead, foe_energy)
            for side, view, after_charge in capture(a, b, turns=18):
                if not side.switch_ready or side.pending_fast:
                    continue
                if not public_opponent_completions(view.public_opponent, view.opponent_shields, SOURCE):
                    continue
                choice = public_rollout_switch(side, view, SWITCHER, SOURCE, after_charge=after_charge)
                scores, best = enumerate_options(side, view, SWITCHER, after_charge)
                self.assertIn(choice, best)
                if None in best:
                    self.assertIsNone(choice)
                self.assertEqual(choice, best[0])
                checked += 1
                switched += choice is not None
        self.assertGreater(checked, 50)
        self.assertGreater(switched, 0)

    def test_post_charge_switch_uses_the_same_choice(self):
        a, b = own_team(), last_foe()
        for side, view, after_charge in capture(a, b):
            if not side.switch_ready or side.pending_fast:
                continue
            expected = public_rollout_switch(side, view, SWITCHER, SOURCE, after_charge=True)
            moved, target = otb._post_charged_switch(side, SWITCHER, view, forecast=SOURCE)
            self.assertEqual(target, expected)
            self.assertEqual(moved, side if expected is None else side.swap(expected))
        with self.assertRaises(ValueError):
            otb._post_charged_switch(a, SWITCHER, None, forecast=SOURCE)

    def test_replacement_matches_brute_force_and_ignores_hidden_reserves(self):
        replacer = replace(BASE, replacement='public_rollout')
        seen = []
        real = otb.public_rollout_replacement
        def spy(side, view, policy, forecast, *, after_charge):
            choice = real(side, view, policy, forecast, after_charge=after_charge)
            seen.append((side, view, policy, choice, after_charge))
            return choice
        cases = 0
        for lead, hp in product(('fire', 'water', 'grass', 'normal'), (30, 120)):
            a, b = own_team(hp), last_foe(lead)
            with patch('ordinary_team_battle.public_rollout_replacement', side_effect=spy):
                run_battle(a, b, replacer, BASE, max_turns=600, public_rollout_member=source_member)
        for side, view, policy, choice, after_charge in seen:
            public = view.public_opponent
            options = [i for i in side.remaining if i != side.active]
            opponents = public_opponent_completions(public, view.opponent_shields, SOURCE)
            if len(options) == 1:
                self.assertEqual(choice, options[0])
                continue
            if not opponents:
                self.assertEqual(choice, otb.choose_matchup_replacement(view))
                continue
            rollout = otb._rollout_policy(policy)
            scores = {}
            for o in options:
                values = []
                for model in opponents:
                    rec = run_battle(side.swap(o, forced=True), model, rollout, otb.PUBLIC_ROLLOUT_OPPONENT,
                                     max_turns=PUBLIC_ROLLOUT_TURNS, chance_seed=PUBLIC_ROLLOUT_SEED,
                                     _start_after_charge=after_charge)
                    u = 1.0 if rec.winner == 'a' else 0.0 if rec.winner == 'b' else 0.5 if rec.reason == 'faint' else 0.0
                    values.append((u, sum(m.combatant.hp for m in rec.a.members) - sum(m.combatant.hp for m in rec.b.members)))
                scores[o] = min(values)
            best = max(scores.values())
            self.assertEqual(choice, next(o for o in options if scores[o] == best))
            cases += 1
        self.assertGreater(cases, 0)
        self.assertEqual(otb._rollout_policy(replacer).replacement, 'typed_pressure')

    def test_double_knockout_waits_for_an_active_reveal(self):
        history = PublicHistory()
        history.observe_active('fire', ('fire',), (0, 0), 2, 0)
        self.assertFalse(public_opponent_completions(history.snapshot(0), 1, SOURCE))

    def test_full_battles_are_not_oracle(self):
        record = run_battle(own_team(), foe_team('fire'), SWITCHER, BASE, max_turns=600, public_rollout_member=source_member)
        self.assertFalse(record.oracle_assumptions)

    def test_hidden_moves_and_stats_do_not_change_a_first_forced_replacement(self):
        own = own_team(0)
        foe = foe_team()
        original = foe.current
        changed = replace(original, charged=(Move('HIDDEN', 'electric', 150, energy_cost=35),),
                          combatant=replace(original.combatant, attack=187, defense=86, hp=153, max_hp=153))
        alt = replace(foe, members=(changed, *foe.members[1:]))
        policy = replace(BASE, replacement='public_rollout')
        first = [run_battle(own, opposite, policy, BASE, chance_seed=0, fresh_battle=True,
                            public_rollout_member=source_member).events[0] for opposite in (foe, alt)]
        self.assertTrue(first[0].startswith('a:forced_swap:'))
        self.assertEqual(first[0], first[1])

    def test_forecast_leaves_unrevealed_reserves_unknown(self):
        history = PublicHistory()
        history.observe_active('fire', ('fire',), (100, 100), 2, 0)
        history.observe_fast('F_fire', 4, 0)
        history.observe_charge('C_fire', 40, 1)
        public = history.snapshot(2)
        prior = Mock(return_value=[(1.0, (member('guess', ('dragon',), 'dragon'),))])
        for forecast in (SOURCE, replace(SOURCE, reserve_prior=prior)):
            with self.subTest(forecast=forecast):
                self.assertFalse(otb.public_opponent_completions(public, 1, forecast))
        prior.assert_not_called()

    def test_both_forecasts_consider_an_unobserved_fast_queue(self):
        a, b = own_team(), foe_team()
        lead = replace(b.current, fast=replace(b.current.fast, turns=3))
        history = PublicHistory()
        history.observe_active('fire', ('fire',), (100, 100), 1, 0)
        history.observe_fast(lead.fast.move_id, lead.fast.energy_gain, 4)
        history.observe_charge(lead.charged[0].move_id, lead.charged[0].energy_cost, 8)
        forecast = PublicRolloutInputs(lambda seen: lead)
        ready, = public_opponent_completions(history.snapshot(9), 1, forecast)
        self.assertEqual(ready.pending_fast, 0)
        snapshot = history.snapshot(12)
        forced = own_team(0)
        for side, policy, choose in (
            (a, SWITCHER, public_rollout_switch),
            (forced, replace(BASE, replacement='public_rollout'), otb.public_rollout_replacement),
        ):
            with self.subTest(policy=policy), patch.object(otb, 'run_battle', wraps=run_battle) as play:
                view = otb._policy_view(side, b, public_opponent=snapshot)
                choose(side, view, policy, forecast)
                self.assertEqual({call.args[1].pending_fast for call in play.call_args_list}, {0, 1, 2})

    def test_forecast_uses_observed_turn_and_elapsed_switch_lockouts(self):
        history = PublicHistory()
        history.observe_active('fire', ('fire',), (100, 100), 1, 0)
        history.observe_voluntary_switch(0, elapsed_ms=0)
        history.observe_fast('F_fire', 4, 1)
        history.observe_charge('C_fire', 40, 2)
        proxy, = public_opponent_completions(history.snapshot(3), 1, SOURCE)
        self.assertEqual(proxy.switch_clock, 87)
        self.assertFalse(proxy.switch_ready)
        clock = ElapsedClockModel(9501)
        actual = history.snapshot(3, elapsed_ms=10001)
        projected, = public_opponent_completions(actual, 1, replace(SOURCE, elapsed_clock_model=clock))
        self.assertEqual(projected.switch_remaining_ms, 34999)
        self.assertFalse(projected.switch_ready)
        view = otb._policy_view(own_team(), last_foe(), public_opponent=actual)
        with patch.object(otb, 'run_battle', wraps=run_battle) as play:
            public_rollout_switch(own_team(), view, SWITCHER, replace(SOURCE, elapsed_clock_model=clock))
            self.assertGreater(play.call_count, 0)
            self.assertTrue(all(call.kwargs['elapsed_clock_model'] == clock for call in play.call_args_list))
        for policy, own in ((SWITCHER, own_team()), (replace(BASE, replacement='public_rollout'), own_team(0))):
            with self.subTest(policy=policy):
                record = run_battle(own, foe_team(), policy, BASE, max_turns=5, chance_seed=0,
                                    public_rollout_member=source_member, elapsed_clock_model=clock)
                self.assertGreater(record.elapsed_real_ms, 0)

    def test_actual_quick_swap_loses_when_the_preswapped_forecast_wins(self):
        own = SideState((member('lead', ('grass',), 'grass', 2, power=1),
                         member('pivot', ('water',), 'water', 5, power=40),
                         member('dead', ('ghost',), 'ghost', 0)), shields=0)
        lead = member('fire', ('fire',), 'fire', 20, power=18)
        lead = replace(lead, combatant=replace(lead.combatant, max_hp=20))
        foe = SideState((lead, member('dead1', ('dark',), 'dark', 0),
                         member('dead2', ('ice',), 'ice', 0)), shields=0)
        ready = run_battle(own.swap(1), foe, BASE, BASE)
        quick = run_battle(own, foe, replace(BASE, switch='swap_first'), BASE)
        self.assertEqual((ready.winner, quick.winner), ('a', 'b'))
        history = PublicHistory(initial_energy_known_zero=True, initial_switch_known_ready=True)
        history.observe_active('fire', ('fire',), (100, 100), 1, 0)
        for turn in range(10):
            history.observe_fast('F_fire', 4, turn)
        history.observe_charge('C_fire', 40, 10)
        view = otb._policy_view(own, foe, public_opponent=history.snapshot(12))
        with patch.object(otb, 'run_battle', wraps=run_battle) as play:
            self.assertIsNone(public_rollout_switch(own, view, SWITCHER, PublicRolloutInputs(lambda seen: lead)))
            self.assertIn(1, {call.kwargs['_opening_switch'] for call in play.call_args_list})

    def test_forecast_cmp_uses_live_battle_labels_for_each_side(self):
        charge = Move("LETHAL", "normal", 200, energy_cost=40)

        def ready(name, attack=100):
            lead = member(name, ("normal",), "normal", hp=30, energy=40)
            lead = replace(lead, combatant=replace(lead.combatant, attack=attack), charged=(charge,))
            return SideState((lead, member(name + "2", ("normal",), "normal", hp=0),
                              member(name + "3", ("normal",), "normal", hp=0)), shields=0)

        for tie in ("a", "b", "simultaneous"):
            with self.subTest(tie=tie):
                policy_a = replace(SWITCHER, cmp_tie=tie)
                # Live CMP uses policy A, even when policy B has another setting.
                policy_b = replace(SWITCHER, cmp_tie="a")
                a, b = ready("a"), ready("b")
                live = run_battle(a, b, policy_a, policy_b, max_turns=1)
                with patch.object(otb, "public_rollout_switch", return_value=None) as switch:
                    run_battle(own_team(), foe_team(), policy_a, policy_b, max_turns=1)
                self.assertEqual(live.winner, None if tie == "simultaneous" else tie)
                calls = {call.args[0].current.combatant.species_id: call.args
                         for call in switch.call_args_list}
                for label, lead, side, opponent, prior in (
                        ("a", "grass", a, b, policy_a), ("b", "fire", b, a, policy_b)):
                    _, _, policy, forecast = calls[lead]
                    self.assertEqual(policy, prior)
                    result = otb._run_public_rollout(
                        side, opponent, otb._rollout_policy(policy), BASE, forecast)
                    expected = None if live.winner is None else "a" if live.winner == label else "b"
                    self.assertEqual(result.winner, expected)
                    self.assertEqual(result.reason, "faint")

    def test_policy_is_opt_in(self):
        self.assertEqual(Policy('protect', 'cheap', 'throw_ready', 'stay', False, 'a').switch, 'stay')


if __name__ == '__main__':
    unittest.main()
