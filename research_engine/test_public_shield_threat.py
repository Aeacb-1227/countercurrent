"""Publicly plausible charge threat shielding, not a calibrated human prior."""
import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move
from observable_policy import OwnMember, PolicyView
from ordinary_team_battle import Member, SideState, _shield, run_battle
from public_battle_history import PublicHistory
from public_combat import PublicCombatOptions
from public_shield_threat import assess_public_shield
from scenario_policy_battery import Policy
from special_mechanics_state import MimikyuState

FAST = Move("VISIBLE_FAST", "normal", 1, energy_gain=20, turns=1)
DEF_FAST = Move("DEF_FAST", "normal", 1, energy_gain=1, turns=5)
CHEAP = Move("CHEAP", "normal", 1, energy_cost=35)
NUKE = Move("NUKE", "normal", 500, energy_cost=60)
BASE = Policy("preserve", "cheap", "throw_ready", "stay", False, "a")
DEFEND = replace(BASE, shield="public_threat")
PUBLIC_SOURCE = PublicCombatOptions(
    "enemy", (100., 160.), (100., 100.), (100, 100),
    (FAST,), (CHEAP, NUKE),
)


def view_at_energy(amount, *, hp=65, shields=2, disguise=False, source=PUBLIC_SOURCE):
    owner = Combatant("own", ("normal",), 100, 100, hp, hp)
    member = OwnMember(("normal",), hp, hp, 0, DEF_FAST, (CHEAP,),
                       combatant=owner, disguise_intact=disguise)
    history = PublicHistory(initial_energy_known_zero=True, initial_stages_known_zero=True)
    history.observe_active("enemy", ("normal",), (100, 100), 3, 0)
    public = history.snapshot(0)
    public = replace(public, members=(
        replace(public.members[0], energy_range=(amount, amount)),))
    return PolicyView((member,), 0, ("normal",), 2,
                      public_opponent=public,
                      opponent_combat_options=source, own_shields=shields)


def side(name, *, fast, charged, shields=2, hp=65, special=False):
    return SideState(tuple(Member(
        Combatant(name + str(i), ("normal",), 100, 100, hp, hp),
        fast, charged,
        special_state=MimikyuState() if special and i == 0 else None,
    ) for i in range(3)), shields=shields)


class PublicShieldThreatTests(unittest.TestCase):
    def test_early_bait_cannot_bluff_unearned_nuke(self):
        decision = assess_public_shield(view_at_energy(40))
        self.assertFalse(decision.shield)
        self.assertEqual(decision.reason, "no_affordable_source_charge_can_ko")
        self.assertEqual(decision.credible_lethal_moves, ())
        self.assertFalse(decision.human_probability_used)

    def test_reached_nuke_forces_conservative_shield_even_if_actual_bait(self):
        view = view_at_energy(60)
        decision = assess_public_shield(view)
        self.assertTrue(decision.shield)
        self.assertEqual(decision.credible_lethal_moves, ("NUKE",))
        self.assertIn("energy=60-60", decision.event())
        defender = side("own", fast=DEF_FAST, charged=(CHEAP,))
        for hidden_throw in (CHEAP, NUKE):
            for hidden_attack_stat in (40, 900):
                with self.subTest(move=hidden_throw.move_id, attack=hidden_attack_stat):
                    attacker = Combatant("enemy", ("normal",), hidden_attack_stat,
                                        100, 100, 100)
                    self.assertTrue(_shield(
                        defender, DEFEND, hidden_throw,
                        defender.current.combatant, attacker, defender_view=view))
        self.assertTrue(assess_public_shield(view).shield)

    def test_unthreatening_kit_and_zero_shields_do_not_waste_shield(self):
        weak = replace(PUBLIC_SOURCE, charged=(CHEAP, replace(NUKE, power=1)))
        self.assertFalse(assess_public_shield(view_at_energy(100, source=weak)).shield)
        self.assertFalse(assess_public_shield(view_at_energy(100, shields=0)).shield)

    def test_unknown_source_is_not_misreported_as_safe(self):
        decision = assess_public_shield(view_at_energy(40, source=None))
        self.assertTrue(decision.shield)
        self.assertEqual(decision.reason, "unknown_opponent_source_or_history")
        inconsistent = replace(PUBLIC_SOURCE, species_id="different")
        decision = assess_public_shield(view_at_energy(40, source=inconsistent))
        self.assertTrue(decision.shield)
        self.assertEqual(decision.reason, "inconsistent_public_source_or_reveals")

    def test_intact_disguise_absorbs_charge_without_a_shield(self):
        decision = assess_public_shield(view_at_energy(100, disguise=True))
        self.assertFalse(decision.shield)
        self.assertEqual(decision.reason, "intact_disguise_absorbs_first_charge")

    def test_fresh_battle_cheapest_throw_at_40_energy_is_called(self):
        attacker = side("enemy", fast=FAST, charged=(CHEAP,), shields=0)
        defender = side("own", fast=DEF_FAST, charged=(CHEAP,), shields=2)
        r = run_battle(attacker, defender, BASE, DEFEND, max_turns=3,
                       public_combat={"enemy0": replace(PUBLIC_SOURCE, species_id="enemy0")}, fresh_battle=True)
        throws = [x for x in r.events if x.startswith("a:charge:CHEAP:")]
        self.assertEqual(len(throws), 1)
        self.assertIn("shield=0", throws[0])
        self.assertIn("reason=no_affordable_source_charge_can_ko", throws[0])
        self.assertEqual(r.b.shields, 2)
        self.assertEqual(r.oracle_assumptions, ())
        self.assertFalse(r.eligible_for_strategic_ranking)

    def test_fresh_battle_nuke_at_60_energy_is_respected(self):
        attacker = side("enemy", fast=FAST, charged=(NUKE,), shields=0)
        defender = side("own", fast=DEF_FAST, charged=(CHEAP,), shields=2)
        r = run_battle(attacker, defender, replace(BASE, charge="expensive"), DEFEND,
                       max_turns=4, public_combat={"enemy0": replace(PUBLIC_SOURCE, species_id="enemy0")},
                       fresh_battle=True)
        throws = [x for x in r.events if x.startswith("a:charge:NUKE:")]
        self.assertEqual(len(throws), 1)
        self.assertIn("shield=1", throws[0])
        self.assertIn("reason=credible_lethal_charge_possible", throws[0])
        self.assertEqual(r.b.shields, 1)
        self.assertEqual(r.oracle_assumptions, ())

    def test_two_revealed_regular_moves_exclude_unseen_regular_nuke_only(self):
        other = replace(CHEAP, move_id="OTHER")
        extra = replace(NUKE, move_id="MEGA_NUKE", is_mega_move=True)
        source = replace(PUBLIC_SOURCE, charged=(CHEAP, other, NUKE, extra),
                         regular_charged_slots=2)
        view = view_at_energy(100, source=source)
        snapshot = view.public_opponent

        def assess(*revealed):
            member = replace(snapshot.members[0], charged_moves_seen=revealed)
            return assess_public_shield(replace(view, public_opponent=replace(snapshot, members=(member,))))

        self.assertEqual(assess("CHEAP", "MEGA_NUKE").credible_lethal_moves, ("MEGA_NUKE", "NUKE"))
        self.assertEqual(assess("CHEAP", "OTHER").credible_lethal_moves, ("MEGA_NUKE",))
        self.assertEqual(assess("CHEAP", "OTHER", "NUKE").reason, "inconsistent_public_source_or_reveals")
        source_without_mega = replace(source, charged=(CHEAP, other, NUKE))
        view = replace(view, opponent_combat_options=source_without_mega)
        self.assertFalse(assess("CHEAP", "OTHER").shield)

    def test_one_hp_active_keeps_shields_for_reserves(self):
        attacker = side("enemy", fast=FAST, charged=(NUKE,), shields=0)
        defender = side("own", fast=DEF_FAST, charged=(CHEAP,), hp=1)
        attacker = attacker.replace_current(attacker.current.combatant.with_energy_delta(60))
        result = run_battle(
            attacker, defender, BASE, DEFEND, max_turns=1,
            public_combat={"enemy0": replace(PUBLIC_SOURCE, species_id="enemy0")},
        )
        throw = next(event for event in result.events if event.startswith("a:charge:NUKE:"))
        self.assertIn("shield=0", throw)
        self.assertIn("reason=shield_chip_would_faint_active", throw)
        self.assertEqual(result.b.members[0].combatant.hp, 0)
        self.assertEqual(result.b.shields, 2)

    def test_validation_rejects_missing_view_instead_of_using_hidden_move(self):
        defender = side("own", fast=DEF_FAST, charged=(CHEAP,))
        attacker = Combatant("enemy", ("normal",), 100, 100, 100, 100)
        with self.assertRaisesRegex(ValueError, "public-information view"):
            _shield(defender, DEFEND, CHEAP, defender.current.combatant, attacker)


if __name__ == "__main__":
    unittest.main()
