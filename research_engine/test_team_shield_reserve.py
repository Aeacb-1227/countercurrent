"""Public-only whole-team shield opportunity cost, including two-shield calls."""
from dataclasses import replace
import unittest

from battle_state_core import Combatant, Move
from observable_policy import OwnMember, PolicyView
from ordinary_team_battle import Member, SideState, _shield, run_battle
from public_battle_history import PublicHistory
from public_combat import PublicCombatOptions
from public_team_shield import assess_team_reserve_shield
from public_counterplay import assess_public_counterplay_shield
from scenario_policy_battery import Policy

FAST = Move("VISIBLE_FAST", "normal", 1, energy_gain=20, turns=1)
SLOW = Move("SLOW", "normal", 1, energy_gain=1, turns=5)
BENCH_FAST = Move("BENCH_FAST", "steel", 10, energy_gain=20, turns=1)
CHEAP = Move("CHEAP", "normal", 1, energy_cost=35)
NUKE = Move("NUKE", "normal", 100, energy_cost=60)
LATE = Move("LATE", "normal", 80, energy_cost=80)
BENCH_CHARGE = Move("BENCH_CHARGE", "steel", 90, energy_cost=35)
SOURCE = PublicCombatOptions(
    "enemy0", (100., 160.), (100., 100.), (100, 100),
    (FAST,), (CHEAP, NUKE),
)
SHIELD_RESERVE = Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a")
SHIELD_PUBLIC = replace(SHIELD_RESERVE, shield="outcome_tree")
ATTACK = Combatant("enemy0", ("normal",), 160, 100, 100, 100)


def own_member(name, types, hp, max_hp, defense, energy, fast, charged):
    combatant = Combatant(name, types, 100, defense, max_hp, hp, energy=energy)
    return OwnMember(types, hp, max_hp, energy, fast, charged, combatant=combatant)


def view(*, shields=2, active_hp=30, active_energy=40, bench_hp=120,
         bench_types=("steel",), active_types=("normal",), fast_revealed=True, source=SOURCE):
    own = (
        own_member("active", active_types, active_hp, 120, 100, active_energy, SLOW, (LATE,)),
        own_member("bench", bench_types, bench_hp, 120, 200, 0, BENCH_FAST, (BENCH_CHARGE,)),
        own_member("fainted", ("normal",), 0, 120, 100, 0, SLOW, (LATE,)),
    )
    history = PublicHistory(initial_energy_known_zero=True, initial_stages_known_zero=True)
    history.observe_active("enemy0", ("normal",), (100, 100), 3, 0)
    if fast_revealed:
        for turn in range(3):
            history.observe_fast(FAST.move_id, FAST.energy_gain, turn)
    snapshot = history.snapshot(3)
    if not fast_revealed:
        public = snapshot.members[0]
        snapshot = replace(snapshot, members=(replace(public, energy_range=(60, 60)),))
    return PolicyView(own, 0, ("normal",), 2,
                      opponent_fast_type="normal" if fast_revealed else None,
                      public_opponent=snapshot, opponent_combat_options=source,
                      own_shields=shields)


def side_from_view(v, *, shields=None):
    members = tuple(Member(m.combatant, m.fast, m.charged) for m in v.own)
    return SideState(members, shields=v.own_shields if shields is None else shields)


class TeamReserveShieldTests(unittest.TestCase):
    def test_will_preserve_both_shields_at_first_credible_lethal_throw(self):
        v = view(shields=2)
        public = __import__("public_shield_threat").assess_public_shield(v)
        self.assertTrue(public.shield)
        decision = assess_team_reserve_shield(v)
        self.assertFalse(decision.shield)
        self.assertEqual(decision.reason, "dominant_reserve_survives_public_threat")
        self.assertEqual(decision.credible_lethal_moves, ("NUKE",))
        self.assertFalse(decision.human_probability_used)
        self.assertIn("shield=0", decision.event())
        for hidden_move in (CHEAP, NUKE):
            for hidden_attack in (40, 900):
                with self.subTest(move=hidden_move.move_id, attack=hidden_attack):
                    attacker = replace(ATTACK, attack=hidden_attack)
                    self.assertEqual(assess_public_counterplay_shield(v).shield, _shield(side_from_view(v), SHIELD_RESERVE,
                                             hidden_move, v.own[0].combatant, attacker,
                                             defender_view=v))

    def test_no_final_shield_gate_and_bench_feasibility(self):
        self.assertFalse(assess_team_reserve_shield(view(shields=1)).shield)
        self.assertTrue(assess_team_reserve_shield(view(bench_hp=35)).shield)
        self.assertTrue(assess_team_reserve_shield(view(active_types=("steel",), bench_types=("normal",))).shield)
        self.assertTrue(assess_team_reserve_shield(view(fast_revealed=False)).shield)
        self.assertTrue(assess_team_reserve_shield(view(active_energy=85)).shield)
        self.assertFalse(assess_team_reserve_shield(view(shields=0)).shield)

    def test_unknown_and_stat_effects_keep_existing_protection(self):
        buff = replace(NUKE, buff_apply_chance=1.0, buff_target="opponent", buffs_opponent=(0, -1))
        self.assertTrue(assess_team_reserve_shield(
            view(source=replace(SOURCE, charged=(CHEAP, buff)))).shield)
        self.assertTrue(assess_team_reserve_shield(view(source=None)).shield)
        chip = assess_team_reserve_shield(view(active_hp=1))
        self.assertFalse(chip.shield)
        self.assertEqual(chip.reason, "shield_chip_would_faint_active")

    def test_three_pokemon_battle_records_two_shield_call(self):
        enemies = tuple(Member(
            Combatant("enemy" + str(i), ("normal",), 160, 100, 100, 100),
            FAST, (NUKE,),
        ) for i in range(3))
        enemy = SideState(enemies)
        own = side_from_view(view(active_energy=0))
        result = run_battle(
            enemy, own, replace(SHIELD_RESERVE, shield="outcome_tree", charge="expensive"),
            SHIELD_RESERVE, max_turns=5, fresh_battle=True,
            public_combat={"enemy0": SOURCE},
        )
        throws = [x for x in result.events if x.startswith("a:charge:NUKE:")]
        self.assertEqual(len(throws), 1, result.events)
        # Full-game comparison may spend here; the internal reserve heuristic
        # no longer mandates a call. Preserve its separate unit assertions.
        self.assertIn("shield=1", throws[0])
        self.assertGreater(result.shield_tree['actual']['tree'], 0)
        self.assertEqual(result.b.shields, 1)
        self.assertEqual(result.oracle_assumptions, ())
        self.assertFalse(result.eligible_for_strategic_ranking)


if __name__ == "__main__":
    unittest.main()
