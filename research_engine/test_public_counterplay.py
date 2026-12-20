"""Bounded public-only two-step best responses across actual three-member teams."""
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from battle_state_core import Combatant, Move, ordinary_damage
from observable_policy import OwnMember, PolicyView
from ordinary_team_battle import Member, SideState, _policy_view, _shield, run_battle
from public_battle_history import PublicHistory
from public_combat import PublicCombatOptions
from public_counterplay import (MAX_BRANCHES, PublicCounterplayContext, UnresolvedCounterplay, analyze_public_counterplay,
                                assess_public_counterplay_shield)
from scenario_policy_battery import Policy

FOE_FAST = Move("OP_FAST", "normal", 3, energy_gain=20, turns=1)
FOE_BAIT = Move("OP_BAIT", "normal", 8, energy_cost=35)
FOE_NUKE = Move("OP_NUKE", "normal", 160, energy_cost=60)
OWN_FAST = Move("OWN_FAST", "steel", 5, energy_gain=20, turns=1)
OWN_BAIT = Move("OWN_BAIT", "steel", 5, energy_cost=35)
OWN_NUKE = Move("OWN_NUKE", "steel", 120, energy_cost=60)
WEAK_FAST = Move("WEAK_FAST", "normal", 1, energy_gain=2, turns=5)
PUBLIC = PublicCombatOptions("foe0", (100., 130.), (100., 140.), (80, 120),
                             (FOE_FAST,), (FOE_BAIT, FOE_NUKE))
COUNTERPLAY = Policy("counterplay", "counterplay", "throw_ready",
                     "counterplay", False, "a", "counterplay")
SIMPLE = Policy("preserve", "cheap", "throw_ready", "stay", False, "a")


def own(name, hp, energy, *, types=("steel",), fast=OWN_FAST, charged=(OWN_BAIT, OWN_NUKE)):
    c = Combatant(name, types, 110, 130, 120, hp, energy=energy)
    return OwnMember(types, hp, 120, energy, fast, charged, combatant=c)


def view(*, energy=60, own_energy=60, shields=2, foe_shields=1,
         reserve_hp=120, switch_ready=True, opponent_switch_range=None,
         with_source=True, fast_seen=True, active_hp=65):
    members = (
        own("own0", active_hp, own_energy, fast=WEAK_FAST),
        own("own1", reserve_hp, 0),
        own("own2", 95, 50),
    )
    history = PublicHistory(initial_energy_known_zero=True,
                            initial_stages_known_zero=True)
    history.observe_active("foe0", ("normal",), (75, 76), 3, 0)
    if fast_seen:
        for turn in range(3):
            history.observe_fast(FOE_FAST.move_id, FOE_FAST.energy_gain, turn)
    snap = history.snapshot(3)
    p = snap.members[0]
    snap = replace(snap, members=(replace(p, energy_range=(energy, energy)),))
    if opponent_switch_range is not None:
        snap = replace(snap, switch_remaining_range=opponent_switch_range)
    return PolicyView(
        members, 0, ("normal",), foe_shields,
        opponent_fast_type="normal" if fast_seen else None,
        public_opponent=snap,
        opponent_combat_options=PUBLIC if with_source else None,
        own_shields=shields, own_switch_ready=switch_ready,
    )


BENCH_FAST = Move("BENCH_FAST", "electric", 120, energy_gain=12, turns=1)
BENCH_CHARGE = Move("BENCH_CHARGE", "electric", 140, energy_cost=45)
BENCH_SOURCE = PublicCombatOptions("foe1", (100., 130.), (95., 145.),
                                   (90, 130), (BENCH_FAST,), (BENCH_CHARGE,))


def revealed_bench_view(*, remaining=2, known_source=True, last_switch_turn=0,
                        snapshot_turn=91, bench_hp=90, bench_energy=0):
    """Fictional public sightings, never backfilled from the actual bench."""
    history = PublicHistory(initial_energy_known_zero=True,
                            initial_stages_known_zero=True)
    history.observe_active("foe1", ("electric",), (bench_hp, bench_hp),
                           remaining, 0)
    history.observe_fast(BENCH_FAST.move_id, BENCH_FAST.energy_gain, 0)
    history.observe_voluntary_switch(last_switch_turn)
    history.observe_active("foe0", ("normal",), (76, 76),
                           remaining, last_switch_turn)
    snap = history.snapshot(snapshot_turn)
    past = snap.members[0]
    snap = replace(snap, members=(replace(past, energy_range=(bench_energy,
                                                             bench_energy)),
                                  snap.members[1]))
    v = view(own_energy=40, energy=0, active_hp=100, foe_shields=0,
             switch_ready=True)
    return replace(v, public_opponent=snap,
                   opponent_revealed_combat_options=(
                       BENCH_SOURCE if known_source else None, PUBLIC),
                   opponent_fast_type=None)


class PublicCounterplayTests(unittest.TestCase):
    def test_reused_continuation_preserves_the_logical_branch_limit(self):
        context = PublicCounterplayContext.from_view(view())
        position = context.initial()
        first, cached = [0], [0]
        value = context.maximin(position, 1, first)
        self.assertGreater(first[0], 0)
        with patch.object(PublicCounterplayContext, "branch", side_effect=AssertionError("repeated search")):
            self.assertEqual(context.maximin(position, 1, cached), value)
            self.assertEqual(cached, first)
            with self.assertRaisesRegex(UnresolvedCounterplay, "branch_limit"):
                context.maximin(position, 1, [MAX_BRANCHES - first[0] + 1])

    def test_opponent_move_cache_uses_full_inputs_within_one_context(self):
        context = PublicCounterplayContext.from_view(view())
        position = context.initial()
        cases = (
            (position, FOE_BAIT, False),
            (replace(position, foe_shields=0), FOE_BAIT, False),
            (position, replace(FOE_BAIT, power=16), False),
            (position, FOE_BAIT, True),
        )
        for pos, move, shield in cases:
            with self.subTest(pos=pos, power=move.power, shield=shield):
                fresh = replace(context).after_opponent_move(pos, move, shield)
                first = context.after_opponent_move(pos, move, shield)
                self.assertEqual(first, fresh)
                self.assertIs(context.after_opponent_move(replace(pos), replace(move), shield), first)
        self.assertEqual(set(context._opponent_move_cache), set(cases))

        other = replace(context, enemy=replace(context.enemy, attack=260))
        self.assertEqual(other.initial(), position)
        self.assertNotEqual(other.after_opponent_move(*cases[0]), context.after_opponent_move(*cases[0]))

    def test_damage_reuses_combatants_at_matching_stages(self):
        snapshot = view()
        own = replace(snapshot.own[0], charge_multiplier=0.5)
        context = PublicCounterplayContext.from_view(replace(snapshot, own=(own, *snapshot.own[1:])))
        pos = context.initial()

        with patch("public_counterplay.ordinary_damage", wraps=ordinary_damage) as damage:
            self.assertEqual(context.incoming_damage(pos, FOE_BAIT),
                             ordinary_damage(context.enemy, own.combatant, FOE_BAIT))
            self.assertEqual(context.outgoing_damage(pos, OWN_NUKE),
                             ordinary_damage(own.combatant, context.target, OWN_NUKE, charge_multiplier=0.5))
        incoming, outgoing = damage.call_args_list
        self.assertIs(incoming.args[0], context.enemy)
        self.assertIs(incoming.args[1], own.combatant)
        self.assertIs(outgoing.args[0], own.combatant)
        self.assertIs(outgoing.args[1], context.target)

        staged = replace(pos, foe_attack_stage=1, foe_defense_stage=2,
                         own_attack_stages=(-1, 0, 0), own_defense_stages=(-2, 0, 0))
        self.assertEqual(context.incoming_damage(staged, FOE_BAIT), ordinary_damage(
            replace(context.enemy, attack_stage=1), replace(own.combatant, defense_stage=-2), FOE_BAIT))
        self.assertEqual(context.outgoing_damage(staged, OWN_NUKE), ordinary_damage(
            replace(own.combatant, attack_stage=-1), replace(context.target, defense_stage=2),
            OWN_NUKE, charge_multiplier=0.5))

    def test_known_revealed_bench_counter_switch_is_a_real_worst_response(self):
        v = revealed_bench_view()
        context = PublicCounterplayContext.from_view(v)
        self.assertEqual(context.opponent_switch_status,
                         "revealed_counter_switch_publicly_branched")
        state = context.initial()
        choice = ("switch", None, 1)
        counters = context.publicly_revealed_counter_switches(state, choice)
        self.assertEqual(len(counters), 1)
        label, opponent, projected = counters[0]
        self.assertIn("revealed_counter_switch_seen_0_foe1", label)
        self.assertEqual(opponent.options.species_id, "foe1")
        self.assertEqual(opponent.view.opponent_types, ("electric",))
        self.assertEqual(projected.foe_energy_upper, 0)
        self.assertEqual(projected.active, 1)
        self.assertFalse(projected.switch_ready)
        self.assertEqual(projected.hp, state.hp)
        self.assertEqual(projected.energy, state.energy)
        self.assertEqual(opponent.opponent_switch_status,
                         "opponent_switch_unavailable_in_public_window")
        worst, _ = context.worst_continuation(state, choice, 1, [0])
        self.assertTrue(worst.startswith(("revealed_counter_switch_",
                                         "opponent_")))
        self.assertIn(
            "revealed_counter_switch_publicly_branched",
            analyze_public_counterplay(v).opponent_switch_status)

    def test_public_counter_switch_preserves_known_bench_resources(self):
        v = revealed_bench_view()
        context = PublicCounterplayContext.from_view(v)
        state = context.initial()
        # A public counter-switch merely changes who is active. It cannot
        # replenish or erase the health/energy of the two known opponents.
        old_total = context.utility(state)
        label, switched, shifted = context.publicly_revealed_counter_switches(
            state, ("switch", None, 1))[0]
        after_total = switched.utility(shifted)
        self.assertAlmostEqual(after_total, old_total, places=7)

    def test_prior_damage_and_energy_do_not_reset_when_counter_switched_out(self):
        v = replace(revealed_bench_view(), opponent_shields=1)
        context = PublicCounterplayContext.from_view(v, forced_replacements=True)
        pos = context.initial()
        # The active foe has lost HP and gained energy after the public
        # snapshot. Its resource value must remain on the known bench
        # after a hypothetical reactive switch, rather than being
        # replenished from the original observed HP bar.
        pos = replace(pos, foe_hp=37, foe_energy_upper=66, foe_shields=0)
        _, swapped, projected = context.publicly_revealed_counter_switches(
            pos, ("switch", None, 1))[0]
        self.assertEqual(swapped.sidelined_resources, ((1, 37, 66),))
        self.assertAlmostEqual(
            context.utility(pos), swapped.utility(projected), places=7)
        self.assertEqual(projected.foe_hp,
                         (BENCH_SOURCE.max_hp_range[1] * 90 + 99) // 100)
        self.assertEqual(projected.foe_energy_upper, 0)
        self.assertEqual(projected.foe_shields, 0)

    def test_counter_switch_preserves_spent_shields_in_both_policy_modes(self):
        v = replace(revealed_bench_view(), opponent_shields=1)
        for forced_replacements in (False, True):
            with self.subTest(forced_replacements=forced_replacements):
                context = PublicCounterplayContext.from_view(
                    v, forced_replacements=forced_replacements)
                _, spent = context.own_charge_outcomes(
                    context.initial(), OWN_BAIT, opponent_shields=True)[0]

                _, counter, shifted = context.publicly_revealed_counter_switches(
                    spent, ("switch", None, 1))[0]
                self.assertEqual(shifted.foe_shields, 0)
                self.assertEqual(counter.view.opponent_shields, 0)
                self.assertAlmostEqual(context.utility(spent), counter.utility(shifted))

    def test_knockout_continues_against_revealed_reserve_even_when_switch_locked(self):
        v = revealed_bench_view(last_switch_turn=2, snapshot_turn=3, bench_energy=45)
        ctx = PublicCounterplayContext.from_view(v, forced_replacements=True)
        pos = replace(ctx.initial(), foe_hp=1, switch_ready=False)
        action = ("charge", OWN_BAIT, None)
        after_ko = ctx.own_charge_outcomes(pos, OWN_BAIT, False)[0][1]
        reserve = v.public_opponent.members[0]
        next_ctx, next_pos = ctx.project_opponent_entry(after_ko, reserve, forced=True)
        self.assertEqual(next_ctx.view.public_opponent.switch_remaining_range, (89, 89))
        self.assertEqual(next_ctx.view.public_opponent.remaining_count, 1)
        self.assertTrue(next_ctx.view.public_opponent.members[1].fainted)
        self.assertFalse(next_pos.switch_ready)
        self.assertEqual((next_pos.foe_hp, next_pos.foe_energy_upper), (117, 45))
        self.assertAlmostEqual(ctx.utility(after_ko), next_ctx.utility(next_pos))
        reason, score = ctx.worst_continuation(pos, action, 1, [0])
        self.assertIn("forced_replacement_seen_0_foe1", reason)
        self.assertLess(score, ctx.utility(after_ko))
        self.assertEqual(ctx.worst_continuation(pos, action, 0, [0])[1],
                         ctx.utility(after_ko))

    def test_forced_replacement_does_not_guess_unseen_or_source_missing_reserves(self):
        for kwargs, reason in (
            ({"remaining": 3}, "unseen_forced_replacement_unscored"),
            ({"known_source": False}, "revealed_reserve_source_missing"),
        ):
            with self.subTest(kwargs=kwargs):
                ctx = PublicCounterplayContext.from_view(revealed_bench_view(**kwargs), forced_replacements=True)
                pos = replace(ctx.initial(), foe_hp=1)
                label, score = ctx.worst_continuation(pos, ("charge", OWN_BAIT, None), 1, [0])
                self.assertIn(reason, label)
                self.assertEqual(score, ctx.utility(ctx.own_charge_outcomes(
                    pos, OWN_BAIT, False)[0][1]))

    def test_fast_knockout_keeps_possible_trade_and_blind_replacements(self):
        ctx = PublicCounterplayContext.from_view(revealed_bench_view(), forced_replacements=True)
        pos = replace(ctx.initial(), hp=(1, 120, 95), foe_hp=1)
        branches = ctx.branch(pos, ("fast", None, None))
        self.assertTrue(any(state.foe_hp == 0 and state.hp[0] > 0
                            for _, state in branches))
        label, after = next((label, state) for label, state in branches
                            if state.foe_hp == state.hp[0] == 0)
        reason, score = ctx.continue_reply(label, after, 1, [0])
        self.assertIn("simultaneous_replacements_unscored", reason)
        self.assertEqual(score, ctx.utility(after))

    def test_fainted_members_cannot_contribute_banked_energy(self):
        ctx = PublicCounterplayContext.from_view(revealed_bench_view(), forced_replacements=True)
        pos = replace(ctx.initial(), hp=(0, 120, 95), foe_hp=0)
        unspendable = replace(pos, energy=(100, *pos.energy[1:]), foe_energy_upper=100)
        self.assertEqual(ctx.utility(pos), ctx.utility(unspendable))

    def test_lookahead_cannot_use_a_pivot_that_root_excludes(self):
        ctx = PublicCounterplayContext.from_view(view(
            active_hp=2, energy=0, own_energy=0, shields=0), forced_replacements=True)
        pos = ctx.initial()
        stays = ctx.worst_continuation(pos, ("fast", None, None), 0, [0])[1]
        pivot = ctx.worst_continuation(pos, ("switch", None, 1), 0, [0])[1]
        self.assertGreater(pivot, stays)
        self.assertEqual(ctx.maximin(pos, 1, [0]), stays)

    def test_projected_own_replacement_retains_matchup_fallback_with_unseen_foe(self):
        ctx = PublicCounterplayContext.from_view(view(), forced_replacements=True)
        pos = replace(ctx.initial(), hp=(0, 30, 95))
        self.assertEqual(ctx.actions(pos), (("replace", None, 2),))

    def test_unknown_or_missing_source_prevents_optimistic_pivot(self):
        for kwargs, expected in (
            ({"remaining": 3}, "possible_unknown_opponent_counter_switch_not_scored"),
            ({"known_source": False}, "revealed_counter_switch_source_missing_not_scored"),
            ({"last_switch_turn": 90, "snapshot_turn": 91},
             "opponent_switch_unavailable_in_public_window"),
        ):
            with self.subTest(kwargs=kwargs):
                v = revealed_bench_view(**kwargs)
                c = PublicCounterplayContext.from_view(v)
                self.assertEqual(c.opponent_switch_status, expected)
                self.assertEqual(
                    c.publicly_revealed_counter_switches(
                        c.initial(), ("switch", None, 1)), ())
                plan = analyze_public_counterplay(v)
                if expected.endswith("not_scored"):
                    self.assertNotEqual(plan.action, "switch")
                # Every diagnostic status is based on public evidence
                # and does not read an actual unrevealed team member.

    def test_two_distinct_previously_seen_counter_switches_are_both_considered(self):
        h = PublicHistory(initial_energy_known_zero=True,
                          initial_stages_known_zero=True)
        h.observe_active("foe2", ("grass",), (51, 52), 3, 0)
        h.observe_voluntary_switch(1)
        h.observe_active("foe1", ("electric",), (90, 90), 3, 1)
        h.observe_voluntary_switch(91)
        h.observe_active("foe0", ("normal",), (76, 76), 3, 91)
        snap = h.snapshot(181)
        src2 = replace(PUBLIC, species_id="foe2")
        v = replace(view(own_energy=40, energy=0, active_hp=100,
                         foe_shields=0), public_opponent=snap,
                    opponent_fast_type=None,
                    opponent_revealed_combat_options=(src2, BENCH_SOURCE, PUBLIC))
        ctx = PublicCounterplayContext.from_view(v)
        self.assertEqual(ctx.opponent_switch_status,
                         "revealed_counter_switch_publicly_branched")
        counters = ctx.publicly_revealed_counter_switches(
            ctx.initial(), ("switch", None, 1))
        self.assertEqual([entry[0] for entry in counters], [
            "revealed_counter_switch_seen_0_foe2",
            "revealed_counter_switch_seen_1_foe1",
        ])
        self.assertEqual({entry[1].options.species_id for entry in counters},
                         {"foe2", "foe1"})
        # Each branch uses its own previously seen HP/resource envelope,
        # not the currently active foe0, a fabricated unknown or a copy of
        # whichever earlier opponent happened to be revealed first.
        self.assertEqual(
            [p.foe_hp for _, _, p in counters],
            [(src2.max_hp_range[1] * 52 + 99) // 100,
             (BENCH_SOURCE.max_hp_range[1] * 90 + 99) // 100])
        self.assertTrue(all(not p.switch_ready for _, _, p in counters))
        ctx = PublicCounterplayContext.from_view(v, forced_replacements=True)
        ko_pos = replace(ctx.initial(), foe_hp=1, switch_ready=False)
        label, _ = ctx.worst_continuation(ko_pos, ("charge", OWN_BAIT, None), 1, [0])
        self.assertIn("forced_replacement_seen_1_foe1", label)
        plan = analyze_public_counterplay(v)
        self.assertEqual(plan.opponent_switch_status,
                         "revealed_counter_switch_publicly_branched")
        self.assertTrue(any(c.action == "switch" for c in plan.candidates))

    def test_revealed_counter_switch_uses_last_public_hp_and_energy(self):
        v = revealed_bench_view(bench_hp=10, bench_energy=45)
        context = PublicCounterplayContext.from_view(v)
        _, opponent, projected = context.publicly_revealed_counter_switches(
            context.initial(), ("switch", None, 2))[0]
        self.assertEqual(projected.foe_hp,
                         (BENCH_SOURCE.max_hp_range[1] * 10 + 99) // 100)
        self.assertEqual(projected.foe_energy_upper, 45)
        self.assertTrue(any(m.move_id == BENCH_CHARGE.move_id
                            for m in opponent.charge))
        self.assertTrue(
            any("opponent_charge_BENCH_CHARGE" in label
                for label, _ in opponent.enemy_replies(projected, "waiting")))

    def test_public_view_exposes_only_previously_seen_sources_not_actual_hidden_species(self):
        known = revealed_bench_view(remaining=3)
        self_team = SideState(tuple(
            Member(m.combatant, m.fast, m.charged) for m in known.own))
        active = Member(Combatant("foe0", ("normal",), 110, 115, 100, 100),
                        FOE_FAST, (FOE_BAIT, FOE_NUKE))
        hidden_a = Member(Combatant("secretA", ("grass",), 180, 110, 100, 100),
                          FOE_FAST, (FOE_BAIT,))
        hidden_b = Member(Combatant("secretB", ("water",), 90, 160, 100, 100),
                          FOE_FAST, (FOE_NUKE,))
        bench = Member(Combatant("foe1", ("electric",), 130, 110, 100, 100),
                       BENCH_FAST, (BENCH_CHARGE,))
        other_a = SideState((active, bench, hidden_a))
        other_b = SideState((active, bench, hidden_b))
        public_source = {
            "foe0": PUBLIC, "foe1": BENCH_SOURCE,
            "secretA": replace(PUBLIC, species_id="secretA"),
            "secretB": replace(PUBLIC, species_id="secretB")}
        va = _policy_view(
            self_team, other_a, public_opponent=known.public_opponent,
            public_combat=public_source)
        vb = _policy_view(
            self_team, other_b, public_opponent=known.public_opponent,
            public_combat=public_source)
        self.assertEqual(va, vb)
        self.assertEqual(
            tuple(m.species_id if m else None
                  for m in va.opponent_revealed_combat_options),
            ("foe1", "foe0"))
        self.assertEqual(va.opponent_revealed_combat_options,
                         (BENCH_SOURCE, PUBLIC))
        # No content in this public decision may depend on the secret
        # identity, energy, equipped charged moves or actual opponent IVs.
        self.assertEqual(analyze_public_counterplay(va),
                         analyze_public_counterplay(vb))

    def test_known_counter_switch_worsens_switch_projection_for_bad_alignment(self):
        ready = revealed_bench_view(remaining=2)
        locked = revealed_bench_view(
            remaining=2, last_switch_turn=90, snapshot_turn=91)
        ctx_ready = PublicCounterplayContext.from_view(ready)
        ctx_locked = PublicCounterplayContext.from_view(locked)
        action = ("switch", None, 1)
        ready_worst, ready_value = ctx_ready.worst_continuation(
            ctx_ready.initial(), action, 1, [0])
        locked_worst, locked_value = ctx_locked.worst_continuation(
            ctx_locked.initial(), action, 1, [0])
        self.assertLessEqual(ready_value, locked_value + 1e-9)
        self.assertIn("publicly_branched", ctx_ready.opponent_switch_status)
        self.assertEqual(ctx_locked.opponent_switch_status,
                         "opponent_switch_unavailable_in_public_window")

    def test_revealed_bench_source_is_not_unknown_backline_oracle(self):
        v = revealed_bench_view(remaining=3)
        first = analyze_public_counterplay(v)
        # Giving the caller a *different actual hidden Pokémon* is
        # impossible through PolicyView: the unrevealed member is absent.
        # A source map containing entries for that hidden species must not
        # alter anything when only the previously seen entries are passed.
        wrong = replace(v, opponent_revealed_combat_options=(
            BENCH_SOURCE, PUBLIC, None))
        self.assertIn("public_revealed_source_count_conflict",
                      analyze_public_counterplay(wrong).reason)
        self.assertEqual(first.opponent_switch_status,
                         "possible_unknown_opponent_counter_switch_not_scored")

    def test_enumerates_fast_cheap_nuke_and_available_switches(self):
        plan = analyze_public_counterplay(view())
        labels = {(c.action, c.move_id, c.target) for c in plan.candidates}
        self.assertIn(("fast", None, None), labels)
        self.assertIn(("charge", "OWN_BAIT", None), labels)
        self.assertIn(("charge", "OWN_NUKE", None), labels)
        self.assertIn(("switch", None, 1), labels)
        self.assertIn(("switch", None, 2), labels)
        self.assertNotEqual(plan.action, "switch")  # opponent counter-switch unknown
        self.assertIn(plan.action, {"fast", "charge", "switch"})
        self.assertIn("counter_switch_not_scored", plan.opponent_switch_status)
        event = json.loads(plan.event())
        self.assertEqual(event["depth"], 2)
        self.assertFalse(event["human_probabilities_used"])
        self.assertTrue(event["opponent_intent_hidden"])
        self.assertEqual(len(event["candidate_worst_responses"]), 5)

    def test_public_credible_charge_can_interrupt_unearned_fast(self):
        base = view(energy=40, own_energy=0)
        context = PublicCounterplayContext.from_view(base)
        state = context.initial()
        # A source-wide 60-energy nuke is not a legal reply to 40 energy.
        self.assertEqual([m.move_id for m in context.charge
                          if m.energy_cost <= state.foe_energy_upper], ["OP_BAIT"])
        self.assertEqual({m.move_id for m in context.charge},
                         {"OP_BAIT", "OP_NUKE"})
        self.assertFalse(any("opponent_charge_OP_NUKE" in label
                             for label, _ in context.enemy_replies(state, "waiting")))
        # But one observed Fast Attack can carry the public upper energy
        # from 40 to 60, making the source-possible nuke legal on the next
        # decision. Freezing the initial affordable set omits that threat.
        advanced = context.after_opponent_move(state, FOE_FAST, False)
        self.assertEqual(advanced.foe_energy_upper, 60)
        narrow = PublicCounterplayContext.from_view(replace(
            base, opponent_combat_options=replace(PUBLIC, charged=(FOE_NUKE,))))
        no_nuke = narrow.initial()
        self.assertFalse(any("opponent_charge_OP_NUKE" in label
                             for label, _ in narrow.enemy_replies(no_nuke, "waiting")))
        after_fast = narrow.after_opponent_move(no_nuke, FOE_FAST, False)
        self.assertTrue(any("opponent_charge_OP_NUKE" in label
                            for label, _ in narrow.enemy_replies(after_fast, "waiting")))
        branches = context.branch(state, ("fast", None, None))
        delayed = [p for label, p in branches
                   if label.startswith("possible_charge_before_fast_completion")]
        self.assertTrue(delayed)
        self.assertTrue(all(p.energy[state.active] == state.energy[state.active]
                            for p in delayed))
        self.assertEqual(
            {m.move_id for m in PublicCounterplayContext.from_view(
                view(energy=60)).charge},
            {"OP_BAIT", "OP_NUKE"},
        )

    def test_cmp_priority_uses_public_attack_bounds_not_hidden_attack(self):
        source = view(own_energy=80, energy=60, shields=0, foe_shields=0)
        ranges = [
            ((90., 100.), ("own_first",)),
            ((120., 140.), ("opponent_first",)),
            ((100., 130.), ("own_first", "opponent_first")),
            ((110., 110.), ("own_first", "opponent_first")),
        ]
        for attack_range, expected in ranges:
            with self.subTest(attack_range=attack_range):
                v = replace(source, opponent_combat_options=replace(
                    PUBLIC, attack_range=attack_range))
                ctx = PublicCounterplayContext.from_view(v)
                self.assertEqual(ctx.cmp_orders(ctx.initial()), expected)

    def test_cmp_winner_ko_cancels_second_throw_without_spending_energy(self):
        overkill = replace(OWN_NUKE, power=500)
        initial = view(own_energy=80, energy=60, shields=0, foe_shields=0,
                       active_hp=1)
        own0 = replace(initial.own[0], charged=(overkill,))
        src = replace(initial, own=(own0, *initial.own[1:]))
        # Attack range entirely below our known unmodified Attack.
        winning = replace(src, opponent_combat_options=replace(
            PUBLIC, attack_range=(90., 100.)))
        ctx = PublicCounterplayContext.from_view(winning)
        pos = ctx.initial()
        resolved = ctx.enemy_replies(pos, "charged", overkill)
        cmp_branches = [(label, state) for label, state in resolved
                        if label.startswith("simultaneous_cmp_")]
        self.assertTrue(cmp_branches)
        self.assertTrue(all("cmp_own_first" in label and
                            "foe_charge_canceled_by_ko" in label
                            for label, _ in cmp_branches))
        self.assertTrue(all(state.foe_hp == 0 and state.hp[0] == 1 and
                            state.energy[0] == 20 and
                            state.foe_energy_upper == pos.foe_energy_upper
                            for _, state in cmp_branches))

        # A stronger public source range guarantees the opponent fires first.
        # Their first charge KOs at 1 HP; our unthrown charged move remains
        # fully banked (and does not spend a shield of the opposing player).
        losing = replace(src, opponent_combat_options=replace(
            PUBLIC, attack_range=(140., 155.)))
        ctx = PublicCounterplayContext.from_view(losing)
        pos = ctx.initial()
        cmp_branches = [(label, state) for label, state in
                        ctx.enemy_replies(pos, "charged", overkill)
                        if label.startswith("simultaneous_cmp_")]
        self.assertTrue(cmp_branches)
        self.assertTrue(all("cmp_opponent_first" in label and
                            "own_charge_canceled_by_ko" in label and
                            state.hp[0] == 0 and state.energy[0] == 80
                            for label, state in cmp_branches))

    def test_uncertain_cmp_keeps_both_priorities_and_hidden_shield_commitment(self):
        v = view(own_energy=80, energy=60, shields=2, foe_shields=1)
        ctx = PublicCounterplayContext.from_view(v)
        pos = ctx.initial()
        branches = ctx.enemy_replies(pos, "charged", OWN_NUKE)
        simultaneous = [label for label, _ in branches
                        if label.startswith("simultaneous_cmp_")]
        self.assertTrue(any("cmp_own_first" in label for label in simultaneous))
        self.assertTrue(any("cmp_opponent_first" in label for label in simultaneous))
        # Both affordable hidden throws must receive the same shield/call
        # commitment. This is an actual information limit, not merely a
        # string naming convention for a probability model.
        choices = {
            ("own_shield1" in label)
            for label in simultaneous
            if "foe_move_OP_" in label
        }
        self.assertEqual(len(choices), 1)
        self.assertIn("same_turn_cmp", analyze_public_counterplay(v).event())

    def test_cmp_cancellation_matches_native_battle_resolver(self):
        # This is a concrete same-turn, three-member comparison against the
        # repository's already-implemented ordinary CMP resolver, not a claim
        # of independent 2026 footage parity.
        lethal = replace(OWN_NUKE, power=500)
        our_policy = Policy("preserve", "expensive", "throw_ready", "stay", False, "a")
        their_policy = Policy("preserve", "expensive", "throw_ready", "stay", False, "b")
        def trio(prefix, attack, hp, energy, fast, charge, types):
            return SideState(tuple(
                Member(Combatant(f"{prefix}{i}", types, attack, 130, 120,
                                 hp if i == 0 else 120,
                                 energy=energy if i == 0 else 0),
                       fast, (charge,))
                for i in range(3)))
        ours = trio("own", 110, 1, 80, WEAK_FAST, lethal, ("steel",))
        for foe_attack, our_charge_fires in ((90, True), (140, False)):
            foe = trio("foe", foe_attack, 100, 60, FOE_FAST,
                       FOE_NUKE, ("normal",))
            native = run_battle(
                ours, foe, our_policy, their_policy,
                max_turns=1)
            with self.subTest(foe_attack=foe_attack):
                self.assertEqual(native.reason, "turn_cap")
                self.assertEqual(
                    native.a.members[0].combatant.energy,
                    20 if our_charge_fires else 80)
                self.assertEqual(
                    native.b.members[0].combatant.energy,
                    60 if our_charge_fires else 0)
                self.assertEqual(
                    native.a.members[0].combatant.hp,
                    1 if our_charge_fires else 0)
                self.assertEqual(
                    native.b.members[0].combatant.hp,
                    0 if our_charge_fires else 100)
                self.assertEqual(
                    any("a:charge:OWN_NUKE:" in e for e in native.events),
                    our_charge_fires)
                self.assertEqual(
                    any("b:charge:OP_NUKE:" in e for e in native.events),
                    not our_charge_fires)

    def test_cmp_ignores_combat_stage_changes_to_underlying_attack(self):
        high_stage = view(own_energy=80, energy=60)
        lead = high_stage.own[0]
        high_stage = replace(high_stage, own=(
            replace(lead, combatant=replace(lead.combatant,
                                           attack_stage=4)),
            *high_stage.own[1:]),
            opponent_combat_options=replace(PUBLIC, attack_range=(120., 130.)))
        context = PublicCounterplayContext.from_view(high_stage)
        self.assertEqual(context.cmp_orders(context.initial()), ("opponent_first",))

    def test_opponent_fast_completion_after_charge_is_optional_and_ordered(self):
        v = view(own_energy=40, energy=0, foe_shields=0,
                 shields=0, active_hp=65)
        ctx = PublicCounterplayContext.from_view(v)
        pos = ctx.initial()
        branches = ctx.enemy_replies(pos, "charged", OWN_BAIT)
        no_fast = [state for label, state in branches
                   if "no_fast_completion" in label]
        completed = [state for label, state in branches
                     if "public_fast_completion_OP_FAST" in label]
        self.assertTrue(no_fast)
        self.assertTrue(completed)
        self.assertEqual({state.energy[0] for state in no_fast}, {5})
        self.assertEqual({state.energy[0] for state in completed}, {5})
        self.assertEqual({state.foe_energy_upper for state in no_fast}, {0})
        self.assertEqual({state.foe_energy_upper for state in completed}, {20})
        self.assertLess(completed[0].hp[0], no_fast[0].hp[0])
        self.assertEqual(completed[0].foe_hp, no_fast[0].foe_hp)

        # No post-charge Fast Attack completion is granted if the
        # first Charged Attack fainted its user.
        strong = replace(OWN_NUKE, power=500)
        v = view(own_energy=80, energy=0, foe_shields=0, shields=0)
        v = replace(v, own=(replace(v.own[0], charged=(strong,)),
                            *v.own[1:]))
        ctx = PublicCounterplayContext.from_view(v)
        finished = ctx.enemy_replies(ctx.initial(), "charged", strong)
        self.assertTrue(finished)
        self.assertFalse(any("public_fast_completion_" in label
                             for label, _ in finished))

    def test_fast_completion_after_our_charge_matches_native_scheduler(self):
        # This is an internal consistency check for ordinary 2026-style
        # charged-before-fast resolution, not a video-observed timing proof.
        our_policy = Policy("preserve", "cheap", "throw_ready", "stay", False, "a")
        their_policy = Policy("preserve", "cheap", "throw_ready", "stay", False, "b")

        def team(prefix, fast, move, energy, *, hp=120, types=("steel",)):
            return SideState(tuple(Member(
                Combatant(f"{prefix}{i}", types, 110, 130, 120,
                          hp if i == 0 else 120, energy if i == 0 else 0),
                fast, (move,)) for i in range(3)))

        ours = team("a", WEAK_FAST, OWN_BAIT, 40, hp=65)
        foe = team("b", FOE_FAST, FOE_BAIT, 0, hp=100,
                   types=("normal",))
        native = run_battle(ours, foe, our_policy, their_policy,
                            max_turns=1)
        self.assertEqual(native.a.members[0].combatant.energy, 5)
        self.assertEqual(native.b.members[0].combatant.energy, 20)
        self.assertLess(native.a.members[0].combatant.hp, 65)
        self.assertLess(native.b.members[0].combatant.hp, 100)

        stronger = team("a", WEAK_FAST, replace(OWN_NUKE, power=500),
                        80, hp=65)
        canceled = run_battle(stronger, foe, our_policy, their_policy,
                              max_turns=1)
        self.assertEqual(canceled.b.members[0].combatant.hp, 0)
        self.assertEqual(canceled.b.members[0].combatant.energy, 0)
        self.assertEqual(canceled.a.members[0].combatant.hp, 65)

    def test_stage_effect_from_cmp_winner_alters_losers_damage(self):
        debuff = replace(OWN_BAIT, buff_apply_chance=1.,
                         buff_target="opponent", buffs_opponent=(-2, 0))
        v = view(own_energy=80, energy=60, foe_shields=0, shields=0)
        own0 = replace(v.own[0], charged=(debuff,))
        v = replace(v, own=(own0, *v.own[1:]),
                    opponent_combat_options=replace(PUBLIC, attack_range=(90., 100.)))
        ctx = PublicCounterplayContext.from_view(v)
        pos = ctx.initial()
        cmp_first = ctx.simultaneous_charge_outcomes(
            pos, debuff, FOE_NUKE, False, False, "own_first")
        self.assertTrue(cmp_first)
        self.assertTrue(all(state.foe_attack_stage == -2
                            for _, state in cmp_first))
        post_debuff_hp = cmp_first[0][1].hp[0]
        neutral = replace(debuff, buff_apply_chance=0., buffs_opponent=(0, 0))
        unchanged = ctx.simultaneous_charge_outcomes(
            pos, neutral, FOE_NUKE, False, False, "own_first")
        self.assertGreater(post_debuff_hp, unchanged[0][1].hp[0])

    def test_rollout_veto_breaks_only_exact_attack_ties(self):
        # The active can afford both charged moves. All three attacks have
        # equal worst-case utility after the rollout declines a switch.
        v = view(active_hp=120, own_energy=60, reserve_hp=5, shields=0)
        team = SideState(tuple(Member(m.combatant, m.fast, m.charged) for m in v.own), shields=0)
        foe = Member(Combatant("foe0", ("normal",), 110, 115, 100, 76),
                     FOE_FAST, (FOE_BAIT, FOE_NUKE))
        fainted = tuple(replace(foe, combatant=replace(foe.combatant, species_id=sid, hp=0))
                        for sid in ("foe1", "foe2"))
        opponent = SideState((foe, *fainted), shields=0)
        for switch, expected in (("public_rollout", ("fast", None)),
                                 ("public_rollout_reconciled", ("charge", "OWN_BAIT"))):
            with self.subTest(switch=switch):
                policy = replace(COUNTERPLAY, switch=switch, replacement="revealed_matchup")
                result = run_battle(team, opponent, policy, SIMPLE, public_combat={"foe0": PUBLIC},
                                    max_turns=1)
                prefix = "a:counterplay:turn=0:"
                plan, = [json.loads(e.removeprefix(prefix)) for e in result.events if e.startswith(prefix)]
                candidates = plan["candidate_worst_responses"]
                self.assertEqual([c["action"] for c in candidates], ["fast", "charge", "charge"])
                self.assertEqual(len({c["utility"] for c in candidates}), 1)
                self.assertEqual((plan["action"], plan["move_id"]), expected)

    def test_switch_clock_gate_and_bench_are_real_own_resources(self):
        locked = analyze_public_counterplay(view(switch_ready=False))
        self.assertFalse(any(c.action == "switch" for c in locked.candidates))
        open_plan = analyze_public_counterplay(view(switch_ready=True, reserve_hp=1))
        self.assertEqual({c.target for c in open_plan.candidates if c.action == "switch"}, {1, 2})
        # The same external view and source with a fainted teammate changes
        # the legal action set and the value of future shield expenditures.
        v = view()
        no_reserve = replace(v, own=(v.own[0], replace(v.own[1],
            hp=0, combatant=replace(v.own[1].combatant, hp=0)), v.own[2]))
        no = analyze_public_counterplay(no_reserve)
        self.assertEqual({c.target for c in no.candidates if c.action == "switch"}, {2})

    def test_no_ability_to_know_actual_queued_attack_or_hidden_stats(self):
        v = view()
        decision = assess_public_counterplay_shield(v)
        defender = SideState(tuple(Member(m.combatant, m.fast, m.charged)
                                   for m in v.own), shields=v.own_shields)
        for hidden_move in (FOE_BAIT, FOE_NUKE):
            for attack in (50, 1000):
                with self.subTest(hidden=hidden_move.move_id, attack=attack):
                    foe = Combatant("foe0", ("normal",), attack, 100, 100, 100)
                    self.assertEqual(_shield(defender, COUNTERPLAY, hidden_move,
                                             defender.current.combatant, foe,
                                             defender_view=v), decision.shield)
        self.assertIn(decision.reason, {"counterplay_maximin_shield",
                                       "counterplay_maximin_call"})

    def test_both_shields_may_be_kept_and_missing_source_abstains(self):
        v = view(active_hp=1, shields=2)
        decision = assess_public_counterplay_shield(v)
        self.assertFalse(decision.shield)
        self.assertEqual(decision.reason, "shield_chip_would_faint_active")
        unknown = analyze_public_counterplay(view(with_source=False))
        self.assertTrue(unknown.reason.startswith("unknown_public_continuation_baseline:"))
        self.assertEqual(unknown.opponent_switch_status, "unresolved")
        self.assertIn("counterplay_unresolved_keep_public_reserve:",
                      assess_public_counterplay_shield(view(with_source=False)).reason)

    def test_stage_debuff_and_chance_branches_are_publicly_valued(self):
        effects = replace(FOE_BAIT, buff_apply_chance=1.,
                          buff_target="opponent", buffs_opponent=(0, -1))
        supported = replace(view(), opponent_combat_options=replace(
            PUBLIC, charged=(effects, FOE_NUKE)))
        context = PublicCounterplayContext.from_view(supported)
        pos = context.initial()
        options = context.effect_options(pos, effects, own_attacking=False)
        self.assertEqual(len(options), 1)
        self.assertEqual(options[0][1].own_defense_stages[0], -1)
        plan = analyze_public_counterplay(supported)
        self.assertTrue(plan.candidates)
        self.assertIn("stage_effects", plan.event())
        chance = replace(effects, buff_apply_chance=.5)
        outcomes = context.effect_options(pos, chance, own_attacking=False)
        self.assertEqual({key for key, _ in outcomes},
                         {"effect_none", "effect_applies"})
        self.assertEqual({state.own_defense_stages[0] for _, state in outcomes},
                         {0, -1})

    def test_unresolved_both_target_source_does_not_fake_stage_math(self):
        unverified = replace(FOE_BAIT, buff_apply_chance=1.,
                             buff_target="both", buffs=(0, -1))
        v = replace(view(), opponent_combat_options=replace(
            PUBLIC, charged=(unverified, FOE_NUKE)))
        plan = analyze_public_counterplay(v)
        self.assertEqual(plan.candidates, ())
        self.assertIn("unresolved_stage_vector", plan.reason)
        shield = assess_public_counterplay_shield(v)
        self.assertIn("counterplay_unresolved_keep_public_reserve", shield.reason)

    def test_counterplay_respects_actual_fresh_three_pokemon_scheduler(self):
        enemy = SideState(tuple(Member(Combatant(
            "foe" + str(i), ("normal",), 110, 115, 100, 100),
            FOE_FAST, (FOE_BAIT, FOE_NUKE)) for i in range(3)), shields=1)
        self_team = SideState(tuple(Member(Combatant(
            "own" + str(i), ("steel",), 110, 130, 120, 120),
            OWN_FAST, (OWN_BAIT, OWN_NUKE)) for i in range(3)))
        sources = {f"foe{i}": replace(PUBLIC, species_id=f"foe{i}")
                   for i in range(3)}
        with patch("ordinary_team_battle.analyze_public_counterplay",
                   wraps=analyze_public_counterplay) as analyze:
            record = run_battle(self_team, enemy, COUNTERPLAY, SIMPLE,
                                public_combat=sources, fresh_battle=True, max_turns=35)
        # Charge and switch selection share the same pre-action view. A new
        # view after the charged sequence still gets its own analysis.
        views = [call.args[0] for call in analyze.call_args_list]
        self.assertGreater(len(views), 1)
        self.assertEqual(len(views), len({id(v) for v in views}))
        self.assertTrue(any("a:counterplay:turn=" in e for e in record.events),
                        record.events)
        self.assertEqual(record.oracle_assumptions, ())
        self.assertFalse(record.eligible_for_strategic_ranking)
        self.assertIn(record.reason, ("faint", "turn_cap"))

    def test_native_forced_choice_uses_banked_charge_and_preserves_clock(self):
        own_members = (
            own("spent", 0, 100),
            own("fast_specialist", 30, 0, fast=replace(OWN_FAST, power=70)),
            own("closer", 20, 60, fast=WEAK_FAST, charged=(replace(OWN_NUKE, power=360),)),
        )
        ours = SideState(tuple(Member(m.combatant, m.fast, m.charged)
                               for m in own_members), shields=0, switch_clock=60)
        fast = replace(FOE_FAST, power=100)
        enemy = SideState(tuple(Member(Combatant(
            f"foe{i}", ("normal",), 100, 100, 100, 100 if i == 0 else 0),
            fast, (FOE_NUKE,)) for i in range(3)), shields=0)
        source = PublicCombatOptions("foe0", (100, 100), (100, 100), (100, 100),
                                     (fast,), (FOE_NUKE,))
        kwargs = {"public_combat": {"foe0": source}, "max_turns": 8}
        legacy = run_battle(ours, enemy, replace(COUNTERPLAY, replacement="revealed_matchup"),
                            SIMPLE, **kwargs)
        ready = []
        record = run_battle(ours, enemy, COUNTERPLAY, SIMPLE, **kwargs,
                            state_observer=lambda a, b, turn: ready.append(
                                (turn, a.active, a.switch_clock)))
        self.assertIn("a:forced_swap:1:turn=0", legacy.events)
        self.assertEqual((legacy.winner, legacy.a.remaining), ("a", (2,)))
        self.assertIn("a:forced_swap:2:turn=0", record.events)
        self.assertEqual((record.winner, record.a.remaining), ("a", (1, 2)))
        self.assertEqual(ready[0], (0, 2, 60))
        trace = next(e for e in record.events if e.startswith("a:forced_counterplay:turn=0:"))
        self.assertEqual(json.loads(trace.split(":", 3)[3])["action"], "replace")

        # With a surviving unseen opponent, the local matchup can mislead
        # alignment. Keep the same fallback the original scheduler used.
        with_hidden_reserve = replace(enemy, members=(
            enemy.members[0],
            replace(enemy.members[1], combatant=replace(enemy.members[1].combatant, hp=100)),
            enemy.members[2],
        ))
        unknown = run_battle(ours, with_hidden_reserve, COUNTERPLAY, SIMPLE, **kwargs)
        self.assertIn("a:forced_swap:1:turn=0", unknown.events)
        trace = next(e for e in unknown.events if e.startswith("a:forced_counterplay:turn=0:"))
        self.assertIn("own_replacement_alignment_unresolved", json.loads(trace.split(":", 3)[3])["reason"])

    def test_native_simultaneous_replacements_keep_blind_slot_order(self):
        def side(prefix):
            return SideState(tuple(Member(Combatant(
                prefix + str(i), ("normal",), 100, 100, 100, 1 if i == 0 else 100),
                FOE_FAST, (FOE_NUKE,)) for i in range(3)), shields=0)

        a, b = side("a"), side("b")
        sources = {m.combatant.species_id: PublicCombatOptions(
            m.combatant.species_id, (100, 100), (100, 100), (100, 100),
            (FOE_FAST,), (FOE_NUKE,)) for m in (*a.members, *b.members)}
        record = run_battle(a, b, COUNTERPLAY, COUNTERPLAY, public_combat=sources,
                            fresh_battle=True, max_turns=1)
        for prefix in ("a", "b"):
            self.assertIn(f"{prefix}:forced_swap:1:turn=1", record.events)
            trace = next(e for e in record.events
                         if e.startswith(f"{prefix}:forced_counterplay:turn=1:"))
            decision = json.loads(trace.split(":", 3)[3])
            self.assertEqual(decision["target"], 1)
            self.assertEqual(decision["opponent_switch_status"], "unresolved")

if __name__ == "__main__":
    unittest.main()
