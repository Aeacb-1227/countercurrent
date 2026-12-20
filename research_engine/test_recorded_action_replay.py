import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move, ordinary_damage
from ordinary_team_battle import Member, SideState, run_battle
from recorded_action_replay import TurnAction, TurnFrame, run_recorded_actions, frames_from_json
from phase_trace_parity import capture_phase, compare_phase_traces
from scenario_policy_battery import Policy


FAST = Move("FAST", "normal", 5, energy_gain=10, turns=2)
CHARGE = Move("CHARGE", "normal", 65, energy_cost=30)
NUKE = Move("NUKE", "normal", 110, energy_cost=60)


def side(prefix, *, energy=0, hp=350, attack=100, shields=0):
    return SideState(tuple(Member(
        Combatant(prefix + str(i), ("normal",), attack, 100., hp, hp,
                  energy=energy if i == 0 else 0),
        FAST, (CHARGE, NUKE)) for i in range(3)), shields=shields)


def action(mode, **kwargs):
    return TurnAction(mode, **kwargs)


def frame(i, aa="fast", bb="fast", **kwargs):
    a = aa if isinstance(aa, TurnAction) else action(aa)
    b = bb if isinstance(bb, TurnAction) else action(bb)
    return TurnFrame(i, a, b, **kwargs)


class RecordedActionsTests(unittest.TestCase):
    def test_two_turn_fast_requires_explicit_continue(self):
        a, b = side("a"), side("b")
        seen = []
        report = run_recorded_actions(
            a, b, (frame(0), frame(1, "continue", "continue")),
            phase_observer=lambda phase, x, y, t:
                seen.append(capture_phase(phase, x, y, t)))
        self.assertEqual(report.reason, "recorded_actions_exhausted")
        self.assertIsNone(report.winner)
        self.assertEqual(report.a.current.combatant.energy, 10)
        self.assertEqual(report.b.current.combatant.energy, 10)
        self.assertEqual(report.turns, 2)
        self.assertFalse(report.eligible_for_strategic_ranking)
        self.assertTrue(any(x["phase"] == "after_fast_resolution" for x in seen))
        self.assertFalse(compare_phase_traces(
            seen, seen, source_kind="synthetic", source_reference="recorded-fixture"
        )["independently_certified_2026_game_parity"])

    def test_specific_charge_with_shield_and_rejected_unknown_undercharge(self):
        a = side("a", energy=100, shields=0)
        b = side("b", shields=2)
        out = run_recorded_actions(
            a, b, (frame(0, action("charge", move_id="NUKE"),
                         action("fast", shield=True)),))
        self.assertTrue(any("charge:NUKE" in e for e in out.events))
        self.assertEqual(out.a.current.combatant.energy, 40)
        self.assertEqual(out.b.shields, 1)
        self.assertEqual(out.b.current.combatant.hp, 349)
        self.assertEqual(out.b.pending_fast, 1)
        from battle_state_core import SpecialMechanicRequired
        with self.assertRaisesRegex(SpecialMechanicRequired, "undercharge"):
            TurnAction("charge", move_id="NUKE", undercharge=True)

    def test_explicit_charge_multiplier_reaches_resolver_and_keeps_energy_cost(self):
        a = side("a", energy=100)
        b = side("b")
        frames = frames_from_json({"schema_version": 1, "frames": [
            {"turn": 0, "a": {"mode": "charge", "move_id": "NUKE", "charge_multiplier": .25},
             "b": {"mode": "wait"}},
        ]})
        result = run_recorded_actions(a, b, frames)
        expected = ordinary_damage(a.current.combatant, b.current.combatant, NUKE, charge_multiplier=.25)
        self.assertEqual(result.b.current.combatant.hp, 350 - expected)
        self.assertEqual(result.a.current.combatant.energy, 40)
        shielded = run_recorded_actions(a, replace(b, shields=1), (
            frame(0, frames[0].a, action("wait", shield=True)),))
        self.assertEqual(shielded.b.current.combatant.hp, 349)
        for invalid in (True, .2, 1.1, float("nan"), float("inf"), "0.5"):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "Charge multiplier"):
                action("charge", move_id="NUKE", charge_multiplier=invalid)
        with self.assertRaisesRegex(ValueError, "charge strength"):
            action("wait", charge_multiplier=.75)
        with self.assertRaisesRegex(ValueError, "contradicts"):
            action("charge", move_id="NUKE", charge_multiplier=1, undercharge=True)

    def test_explicit_cmp_tie_priority(self):
        a, b = side("a", energy=30), side("b", energy=30)
        out = run_recorded_actions(a, b, (
            frame(0, action("charge", move_id="CHARGE"),
                     action("charge", move_id="CHARGE"), cmp_tie_winner="b"),
        ))
        order = [x.split(":")[0] for x in out.events if "recorded_charge:" in x]
        self.assertEqual(order, ["b", "a"])
        self.assertEqual(out.a.current.combatant.energy, 0)
        self.assertEqual(out.b.current.combatant.energy, 0)


    def test_cmp_tie_annotation_requires_equal_attack_after_forced_entry(self):
        a, b = side("a", energy=30, attack=100), side("b", energy=30, attack=100)
        dead = replace(a.current, combatant=replace(a.current.combatant, hp=0))
        entrant = replace(a.members[1], combatant=replace(a.members[1].combatant, attack=120, energy=30))
        a = replace(a, members=(dead, entrant, a.members[2]))
        charge = action("charge", move_id="CHARGE")
        with self.assertRaisesRegex(ValueError, "equal-Attack"):
            run_recorded_actions(a, b, (frame(0, charge, charge, forced_a_target=1,
                                              cmp_tie_winner="b"),))
        result = run_recorded_actions(a, b, (frame(0, charge, charge, forced_a_target=1),))
        casts = [event.split(":")[0] for event in result.events if "recorded_charge:" in event]
        self.assertEqual(casts, ["a", "b"])

    def test_action_observer_reports_only_executed_casts_after_cmp_ko(self):
        # Faster-side charge KOs the slower attacker; the latter is equipped
        # with and selected a charge but never actually performs the move.
        casts = []
        run_recorded_actions(
            side("a", hp=10, energy=30, attack=100),
            side("b", energy=30, attack=300),
            (frame(0, action("charge", move_id="CHARGE"),
                     action("charge", move_id="CHARGE")),),
            action_observer=lambda index, side, kind, move:
                casts.append((index, side, kind, move)),
        )
        self.assertEqual([(side, kind, move) for _, side, kind, move in casts],
                         [("b", "revealed_charged_move", "CHARGE")])
        self.assertEqual(casts[0][0], 2)

    def test_canceled_cmp_charge_has_no_shield_prompt(self):
        a = side("a", attack=300, energy=30, shields=1)
        b = side("b", hp=10, energy=30)
        charge = action("charge", move_id="CHARGE")
        spent = run_recorded_actions(a, b, (frame(0, charge, charge),))
        self.assertEqual(spent.a.shields, 1)
        self.assertEqual(spent.b.current.combatant.energy, 30)
        self.assertFalse(any(event.startswith("b:recorded_charge:") for event in spent.events))
        with self.assertRaisesRegex(ValueError, "Spurious shield answer"):
            run_recorded_actions(a, b, (frame(0, replace(charge, shield=False), charge),))

    def test_post_charge_swap_target_is_selected_not_first_bench(self):
        a = side("a", energy=30)
        b = side("b")
        trace = []
        out = run_recorded_actions(
            a, b, (frame(0,
                 action("charge", move_id="CHARGE", post_charge_target=2),
                 action("fast")),),
            phase_observer=lambda phase, x, y, t:
                trace.append(capture_phase(phase, x, y, t)))
        self.assertEqual(out.a.active, 2)
        self.assertEqual(out.a.switch_clock, 90)
        self.assertEqual(out.a.members[0].combatant.energy, 0)
        self.assertEqual(out.turns, 1)
        self.assertEqual(trace[-1]["phase"], "after_post_charge_swap")
        self.assertEqual(trace[-1]["a"]["active"], 2)

    def test_post_charge_action_gate_matches_native_queued_fast_completion(self):
        a = side("a", energy=100)
        b = side("b")
        long_fast = replace(FAST, turns=4)
        b = b.replace_member(replace(b.current, fast=long_fast))
        charge = action("charge", move_id="CHARGE")
        opening = frame(0, charge, action("fast"))
        played = run_recorded_actions(a, b, (opening, frame(1, "wait", "continue")))
        stay = Policy("preserve", "cheap", "throw_ready", "stay", False, "a")
        native = run_battle(a, b, stay, stay, max_turns=2)
        self.assertEqual((played.a, played.b), (native.a, native.b))
        self.assertEqual(played.b.pending_fast, 0)
        self.assertEqual(played.b.current.combatant.energy, long_fast.energy_gain)
        for illegal in ("fast", charge):
            with self.subTest(illegal=illegal), self.assertRaisesRegex(ValueError, "post-charge action turn"):
                run_recorded_actions(a, b, (opening, frame(1, illegal, "continue")))

    def test_forced_swap_requires_recorded_target(self):
        a = side("a", hp=40)
        b = side("b", energy=30, attack=300)
        opening = frame(0, action("wait"), action("charge", move_id="CHARGE"))
        next_turn = frame(1, "wait", "wait")
        with self.assertRaisesRegex(ValueError, "Missing recorded forced"):
            run_recorded_actions(a, b, (opening, next_turn))
        result = run_recorded_actions(a, b, (
            opening,
            frame(1, "wait", "wait", forced_a_target=2),
        ))
        self.assertEqual(result.a.active, 2)
        self.assertEqual(result.a.members[0].combatant.hp, 0)
        self.assertEqual(result.turns, 2)
        self.assertEqual(result.a.switch_clock, 0)

    def test_action_schedule_never_defaults_to_hypothetical_move(self):
        a = side("a", energy=60)
        b = side("b", shields=1)
        cases = [
            (frame(0, action("charge", move_id="UNKNOWN"),
                   action("fast", shield=True)), "not equipped"),
            (frame(0, action("charge", move_id="CHARGE"),
                   action("fast")), "Unknown shield"),
            (frame(0, action("fast", shield=True), action("fast")), "Spurious"),
            (frame(0, action("wait", post_charge_target=1), action("wait")),
             "Post-charge window"),
        ]
        for row, label in cases:
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, label):
                run_recorded_actions(a, b, (row,))
        insufficient = side("a", energy=10)
        with self.assertRaisesRegex(ValueError, "lacks energy"):
            run_recorded_actions(insufficient, side("b"), (
                frame(0, action("charge", move_id="CHARGE"), action("fast")),))

    def test_pending_fast_cannot_spontaneously_charge_or_swap(self):
        a = side("a")
        b = side("b")
        with self.assertRaisesRegex(ValueError, "pending"):
            run_recorded_actions(a, b, (
                frame(0),
                frame(1, action("swap", target=1), action("continue")),
            ))
        with self.assertRaisesRegex(ValueError, "without a pending"):
            run_recorded_actions(a, b, (frame(0, "continue", "fast"),))

    def test_ordinary_swap_costs_turn_not_post_charge_window(self):
        a = side("a")
        b = side("b")
        out = run_recorded_actions(a, b, (frame(
            0, action("swap", target=1), action("fast")),))
        self.assertEqual(out.a.active, 1)
        self.assertEqual(out.a.switch_clock, 89)
        self.assertEqual(out.b.current.combatant.energy, 0)
        self.assertEqual(out.b.pending_fast, 1)
        with self.assertRaisesRegex(ValueError, "clock"):
            run_recorded_actions(a, b, (
                frame(0, action("swap", target=1), action("fast")),
                frame(1, action("swap", target=2), action("continue")),
            ))

    def test_invalid_actions_and_script_gaps_fail_closed(self):
        for kwargs in (
            {"mode": "charge"},
            {"mode": "fast", "move_id": "CHARGE"},
            {"mode": "wait", "undercharge": True},
            {"mode": "swap", "target": 4},
            {"mode": "fast", "shield": "false"},
            {"mode": "charge", "move_id": "CHARGE", "target": 1},
            {"mode": "fast", "post_charge_target": True},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                TurnAction(**kwargs)
        with self.assertRaisesRegex(ValueError, "every turn"):
            run_recorded_actions(side("a"), side("b"), (frame(0), frame(2)))
        with self.assertRaisesRegex(ValueError, "integer"):
            run_recorded_actions(side("a"), side("b"), (frame(0),), chance_seed="1")

    def test_json_parser_requires_full_turn_contiguity_and_explicit_slots(self):
        raw = {
            "schema_version": 1,
            "frames": [
                {"turn": 0, "a": {"mode": "fast"}, "b": {"mode": "fast"}},
                {"turn": 1, "a": {"mode": "continue"}, "b": {"mode": "continue"}},
            ],
        }
        frames = frames_from_json(raw)
        self.assertEqual(len(frames), 2)
        played = run_recorded_actions(side("a"), side("b"), frames)
        self.assertEqual(played.a.current.combatant.energy, 10)
        for bad in (
            {**raw, "extra": "unknown"},
            {**raw, "schema_version": True},
            {"schema_version": 1, "frames": []},
            {"schema_version": 1, "frames": [
                {"turn": 0, "a": {"mode": "fast"}, "b": {"mode": "fast"}},
                {"turn": 2, "a": {"mode": "continue"}, "b": {"mode": "continue"}},
            ]},
            {"schema_version": 1, "frames": [
                {"turn": 0, "a": {"mode": "fast", "target": 1}, "b": {"mode": "fast"}},
            ]},
            {"schema_version": 1, "frames": [
                {"turn": 0, "a": {"mode": "fast", "hidden_third": "skeledirge"},
                 "b": {"mode": "fast"}},
            ]},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                frames_from_json(bad)

    def test_no_post_charge_choice_can_be_inferred_from_missing_frame(self):
        out = run_recorded_actions(
            side("a", energy=30), side("b"),
            (frame(0, action("charge", move_id="CHARGE"), action("fast")),),
        )
        self.assertEqual(out.a.active, 0)
        self.assertEqual(out.turns, 1)
        self.assertFalse(out.eligible_for_strategic_ranking)
        self.assertEqual(out.mechanics_parity_status,
                         "recorded_actions_experimental_not_game_replay_validated")

    def test_exact_cmp_tie_must_be_declared_by_reviewer(self):
        a, b = side("a", energy=30), side("b", energy=30)
        with self.assertRaisesRegex(ValueError, "CMP tie"):
            run_recorded_actions(a, b, (frame(
                0, action("charge", move_id="CHARGE"),
                action("charge", move_id="CHARGE")),))
        # Different Attack stats determine CMP without an arbitrary tie flip.
        a = side("a", energy=30, attack=130)
        b = side("b", energy=30, attack=100)
        report = run_recorded_actions(a, b, (frame(
            0, action("charge", move_id="CHARGE"),
            action("charge", move_id="CHARGE")),))
        self.assertTrue(report.events[0].startswith("a:recorded_charge"))

    def test_zero_shields_cannot_be_spent(self):
        with self.assertRaisesRegex(ValueError, "zero shields"):
            run_recorded_actions(
                side("a", energy=30), side("b", shields=0),
                (frame(0, action("charge", move_id="CHARGE"),
                       action("fast", shield=True)),))


if __name__ == "__main__":
    unittest.main()
