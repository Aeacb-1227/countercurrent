import unittest

from countercurrent.shield_duel import choose_charged, duel, fight_three, make_fighter, should_shield
from research_engine.battle_state_core import Move


class ShieldKnowledgeReviewTests(unittest.TestCase):
    def fighters(self, equipped, public):
        fast = Move("FAST", "normal", 1, energy_gain=1, turns=5)
        actor = make_fighter(
            "actor", ("normal",), 100, 100, 100, False, fast, equipped,
            public_charged=public,
        )
        defender = make_fighter(
            "defender", ("normal",), 90, 100, 100, False, fast,
            (Move("SLOW", "normal", 1, energy_cost=100),),
        )
        return actor, defender

    def test_r6_nonlethal_damage_does_not_spend_a_fraction_based_shield(self):
        for shields in (1, 2):
            with self.subTest(shields=shields):
                self.assertFalse(should_shield(99, 100, shields))

    def test_r6_a_public_nuke_only_threatens_after_its_energy_is_reached(self):
        bait = Move("BAIT", "normal", 5, energy_cost=35)
        nuke = Move("NUKE", "normal", 200, energy_cost=80)
        actor, defender = self.fighters((bait,), (bait, nuke))
        early = duel(actor, defender, 0, 2, turn_cap=1, start_energy_a=35)
        credible = duel(actor, defender, 0, 2, turn_cap=1, start_energy_a=80)
        self.assertEqual(early.shields_left_b, 2)
        self.assertEqual(credible.shields_left_b, 1)
        self.assertEqual(credible.charged_throws_a, ("BAIT",))

    def test_r6_shield_choice_does_not_read_the_private_queued_charge(self):
        bait = Move("BAIT", "normal", 5, energy_cost=35)
        nuke = Move("NUKE", "normal", 200, energy_cost=80)
        outcomes = []
        for equipped in ((bait,), (nuke,)):
            actor, defender = self.fighters(equipped, (bait, nuke))
            outcomes.append(duel(actor, defender, 0, 2, turn_cap=1, start_energy_a=80))
        self.assertEqual([r.shields_left_b for r in outcomes], [1, 1])
        self.assertEqual([r.hp_b for r in outcomes], [99, 99])

    def test_r6_unknown_moves_are_recorded_and_do_not_get_a_fabricated_bound(self):
        bait = Move("BAIT", "normal", 5, energy_cost=35)
        actor, defender = self.fighters((bait,), None)
        result = duel(actor, defender, 0, 2, turn_cap=1, start_energy_a=35)
        self.assertEqual(result.shield_knowledge_b, "unknown_moves_conservative_shield")
        self.assertEqual(result.shields_left_b, 1)
        sequence = fight_three((actor,) * 3, (defender,) * 3, 0, 2, turn_cap=1)
        self.assertEqual(sequence["shield_knowledge_b"], "unknown_moves_conservative_shield")

    def test_r6_bank_reaches_the_public_lethal_threat_before_attempting_a_bait(self):
        bait = Move("BAIT", "normal", 5, energy_cost=35)
        nuke = Move("NUKE", "normal", 200, energy_cost=80)
        actor, defender = self.fighters((bait, nuke), (bait, nuke))
        from dataclasses import replace
        actor = replace(actor, fast_gain=10, fast_turns=1)
        early = choose_charged(actor, 35, 0, defender, 100, 0, 2, policy="bank")
        ready = choose_charged(actor, 80, 0, defender, 100, 0, 2, policy="bank")
        self.assertIsNone(early)
        self.assertEqual(ready.move_id, "BAIT")

    def test_r6_field_builds_expose_the_source_pool_instead_of_private_equipment(self):
        from pathlib import Path
        from countercurrent.catalog import Catalog, load_reference_cpm
        from countercurrent.cup_config import load_cup
        from countercurrent.laic_field import build_member

        root = Path(__file__).resolve().parent.parent
        catalog = Catalog.pinned()
        member = build_member(catalog, load_reference_cpm(),
                              load_cup(root / "data/cups/2026-go-laic.json"),
                              "blastoise", "WATER_GUN", ("HYDRO_CANNON",),
                              ivs=(0, 15, 15), level=20)
        self.assertEqual({m.move_id for m in member.fighter.public_charges},
                         set(catalog.species["blastoise"]["chargedMoves"]))
        self.assertGreater(len(member.fighter.public_charges), len(member.fighter.charges))


if __name__ == "__main__":
    unittest.main()
