"""Both engines against final HP from PvPoke's own battle code.

The fixture was made with scripts/pvpoke_parity (PvPoke commit in the file).
The floors are the agreement measured with PvPoke's post-charge rule on
2026-11-22. See docs/2026_TURN_MECHANICS_PARITY.md for the sourced rule
and the one remaining final HP mismatch.
"""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from scripts.pvpoke_parity.parity import _duel_result, _research_result

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "reference" / "pvpoke_parity_2026-11-22.json"
GM = ROOT / "data" / "pvpoke" / "gamemaster.json"
FLOOR_SAME_HP = 434
FLOOR_SAME_WINNER = 435


class PvPokeParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.catalog = Catalog.pinned(source_only=True)
        cls.cpms = load_reference_cpm()

    def test_fixture_matches_the_pinned_game_master(self):
        self.assertEqual(
            sha256(GM.read_bytes()).hexdigest(), self.fixture["gamemaster_sha256"],
            "The pinned Game Master changed. Re-run scripts/pvpoke_parity and replace the fixture.")

    def test_fixture_stats_match_the_cp_formula(self):
        for side in self.fixture["pokemon"]:
            stats = battle_stats(self.catalog.species[side["species_id"]], tuple(side["ivs"]),
                                 side["level"], self.cpms)
            self.assertEqual(stats.hp, side["hp"], side["species_id"])
            self.assertAlmostEqual(stats.attack, side["attack"], places=9)
            self.assertLessEqual(stats.cp, self.fixture["cp_cap"])

    def _assert_zero_shield_parity(self, simulate):
        pokemon = self.fixture["pokemon"]
        same_hp = same_winner = 0
        for a, b, shields, (hp_a, hp_b) in self.fixture["cases"]:
            ours_a, ours_b, winner = simulate(self.catalog, pokemon[a], pokemon[b], shields)
            same_hp += (ours_a, ours_b) == (hp_a, hp_b)
            theirs = "a" if hp_a > 0 >= hp_b else "b" if hp_b > 0 >= hp_a else None
            same_winner += winner == theirs
        total = len(self.fixture["cases"])
        self.assertEqual(total, 435)
        self.assertGreaterEqual(same_hp, FLOOR_SAME_HP, f"same final HP {same_hp}/{total}")
        self.assertGreaterEqual(same_winner, FLOOR_SAME_WINNER, f"same winner {same_winner}/{total}")

    def test_zero_shield_parity_does_not_get_worse(self):
        self._assert_zero_shield_parity(_duel_result)

    def test_research_engine_zero_shield_parity_does_not_get_worse(self):
        self._assert_zero_shield_parity(_research_result)

    def test_shadow_ninetales_keeps_63_hp_against_whimsicott(self):
        builds = {p["species_id"]: p for p in self.fixture["pokemon"]}
        ninetales, whimsicott = builds["ninetales_shadow"], builds["whimsicott"]
        self.assertEqual((ninetales["fast_move"], ninetales["charged_moves"]), ("EMBER", ["SOLAR_BEAM"]))
        self.assertEqual((whimsicott["fast_move"], whimsicott["charged_moves"]), ("RAZOR_LEAF", ["HURRICANE"]))
        for simulate in (_duel_result, _research_result):
            with self.subTest(engine=simulate.__name__):
                hp_a, hp_b, winner = simulate(self.catalog, ninetales, whimsicott, (0, 0))
                self.assertEqual(hp_a, 63)
                self.assertEqual((hp_b, winner), (0, "a"))


if __name__ == "__main__":
    unittest.main()
