import json
import tempfile
import unittest
from pathlib import Path

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.cup_config import load_cup
from countercurrent.exhaustive_search import build_pool
from countercurrent.laic_field import build_member
from countercurrent.shield_duel import duel, make_fighter
from research_engine.battle_state_core import Combatant, Move, ordinary_damage
from research_engine.special_mechanics_state import MiniorFormStats


class MiniorDuelReviewTests(unittest.TestCase):
    def pair(self):
        # Synthetic stat lines isolate the form transition from CP/IV selection.
        self.stats = MiniorFormStats(200, 50, 50, 200)
        self.fast = Move("TEST_FAST", "normal", 10, energy_gain=1, turns=1)
        charge = Move("TEST_CHARGE", "normal", 10, energy_cost=100)
        shell = make_fighter("minior_core", ("rock", "flying"), 200, 50, 100,
                             False, self.fast, (charge,), minior_stats=self.stats)
        foe = make_fighter("test_foe", ("normal",), 100, 100, 500,
                           False, self.fast, (charge,))
        return shell, foe

    def damage(self, attack, defense):
        return ordinary_damage(Combatant("a", ("normal",), attack, 100, 500, 500),
                               Combatant("b", ("rock", "flying"), 100, defense, 100, 100),
                               self.fast)

    def test_r15_minior_cannot_be_scored_without_both_form_stat_lines(self):
        fast = Move("TEST_FAST", "normal", 10, energy_gain=1, turns=1)
        charge = Move("TEST_CHARGE", "normal", 10, energy_cost=100)
        with self.assertRaisesRegex(ValueError, "both core and meteor"):
            make_fighter("minior_core", ("rock", "flying"), 200, 50, 100,
                         False, fast, (charge,))

    def test_r15_entry_uses_meteor_defense_and_exact_half_hp_keeps_the_shell(self):
        shell, foe = self.pair()
        meteor_hit = self.damage(100, self.stats.meteor_defense)
        result = duel(shell, foe, turn_cap=1, start_hp_a=50 + meteor_hit)
        self.assertEqual(result.hp_a, 50)
        self.assertEqual(result.form_a, "meteor")

    def test_r15_next_hit_uses_both_core_stats_and_the_form_survives_a_new_pairing(self):
        shell, foe = self.pair()
        meteor_hit = self.damage(100, self.stats.meteor_defense)
        core_hit = self.damage(100, self.stats.core_defense)
        first = duel(shell, foe, turn_cap=1, start_hp_a=49 + meteor_hit)
        self.assertEqual(first.hp_a, 49)
        self.assertEqual(first.form_a, "core")
        resumed = duel(shell, foe, turn_cap=1, start_hp_a=first.hp_a,
                       start_hp_b=first.hp_b, start_form_a=first.form_a)
        expected_outgoing = ordinary_damage(
            Combatant("minior_core", ("rock", "flying"), self.stats.core_attack,
                      self.stats.core_defense, 100, 49),
            Combatant("test_foe", ("normal",), 100, 100, 500, first.hp_b), self.fast,
        )
        self.assertEqual(resumed.hp_a, 49 - core_hit)
        self.assertEqual(resumed.hp_b, first.hp_b - expected_outgoing)
        self.assertEqual(resumed.form_a, "core")
        mirrored = duel(foe, shell, turn_cap=2, start_hp_b=49 + meteor_hit)
        self.assertEqual((mirrored.hp_a, mirrored.hp_b), (resumed.hp_b, resumed.hp_a))
        self.assertEqual(mirrored.form_b, "core")

    def test_r15_search_scores_the_two_supported_source_form_entries(self):
        catalog = Catalog.pinned()
        body = {
            "cup_id": "review-r15", "title": "Synthetic form-entry pool",
            "league": "great", "cp_cap": 1500,
            "allow_shadows": False, "allow_megas": False,
            "rules": [{"op": "allow_species_ids", "ids":
                       ["minior_core", "cramorant", "mimikyu"]}],
            "sources": [{"title": "test fixture", "url": "https://example.invalid/r15"}],
            "observed_format_ids": [],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cup.json"
            path.write_text(json.dumps(body))
            pool, excluded, _counts = build_pool(catalog, load_cup(path), load_reference_cpm())
        self.assertEqual({item.species_id for item in pool}, {"minior_core", "cramorant"})
        self.assertTrue(all(item.fighter.minior_stats is not None
                            for item in pool if item.species_id == "minior_core"))
        self.assertEqual({item["species_id"] for item in excluded}, {"mimikyu"})

    def test_r15_a_charge_breaks_the_shell_before_its_slower_cmp_reply(self):
        shell, foe = self.pair()
        attack = foe.charges[0]
        move = Move(attack.move_id, attack.move_type, attack.power, energy_cost=attack.energy)
        incoming = ordinary_damage(
            Combatant("test_foe", ("normal",), 100, 100, 500, 500),
            Combatant("minior_core", ("rock", "flying"), self.stats.meteor_attack,
                      self.stats.meteor_defense, 100, 100), move,
        )
        result = duel(shell, foe, turn_cap=1, start_energy_a=100, start_energy_b=100,
                      start_hp_a=49 + incoming)
        reply = ordinary_damage(
            Combatant("minior_core", ("rock", "flying"), self.stats.core_attack,
                      self.stats.core_defense, 100, 49),
            Combatant("test_foe", ("normal",), 100, 100, 500, 500), move,
        )
        self.assertEqual(result.hp_a, 49)
        self.assertEqual(result.hp_b, 500 - reply)
        self.assertEqual(result.form_a, "core")

    def test_r15_field_builder_supplies_the_pinned_form_configuration(self):
        root = Path(__file__).resolve().parent.parent
        catalog = Catalog.pinned()
        pokemon = catalog.species["minior_core"]
        member = build_member(catalog, load_reference_cpm(),
                              load_cup(root / "data/cups/2026-go-laic.json"),
                              "minior_core", pokemon["fastMoves"][0],
                              tuple(pokemon["chargedMoves"][:2]), allow_form_change=True)
        self.assertIsInstance(member.fighter.minior_stats, MiniorFormStats)
        self.assertEqual(member.fighter.minior_stats.core_attack, member.fighter.attack)
        self.assertNotEqual(member.fighter.minior_stats.meteor_defense, member.fighter.defense)


if __name__ == "__main__":
    unittest.main()
