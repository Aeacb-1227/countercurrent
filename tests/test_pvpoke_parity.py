"""Shield duel against final HP from PvPoke's own battle code.

The fixture was made with scripts/pvpoke_parity (PvPoke commit in the file).
It is a simulator reference, not the live game. The floors below are the
agreement measured on 2026-11-22. They stop a change from making parity
worse. Known gap: after a Charged Attack, PvPoke blocks new actions for one
turn and lands any Fast Attack in progress; the shield duel does not, so
some final HP values differ (see docs/AUDIT_2026-11-22_PRE_SEASON.md).
Raise the floors when that gap is closed.
"""
from hashlib import sha256
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.shield_duel import duel, make_fighter
from research_engine.battle_state_core import Move

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data" / "reference" / "pvpoke_parity_2026-11-22.json"
GM = ROOT / "data" / "pvpoke" / "gamemaster.json"
FLOOR_SAME_HP = 349
FLOOR_SAME_WINNER = 432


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

    def test_zero_shield_parity_does_not_get_worse(self):
        fighters = []
        for side in self.fixture["pokemon"]:
            fighters.append(make_fighter(
                side["species_id"], tuple(side["types"]), side["attack"], side["defense"],
                side["hp"], side["shadow"], Move.from_gm(self.catalog.moves[side["fast_move"]]),
                tuple(Move.from_gm(self.catalog.moves[m]) for m in side["charged_moves"])))
        same_hp = same_winner = 0
        for a, b, shields, (hp_a, hp_b) in self.fixture["cases"]:
            ours = duel(fighters[a], fighters[b], *shields)
            same_hp += ours.hp_a == hp_a and ours.hp_b == hp_b
            theirs = "a" if hp_a > 0 >= hp_b else "b" if hp_b > 0 >= hp_a else None
            same_winner += ours.winner == theirs
        total = len(self.fixture["cases"])
        self.assertEqual(total, 435)
        self.assertGreaterEqual(same_hp, FLOOR_SAME_HP, f"same final HP {same_hp}/{total}")
        self.assertGreaterEqual(same_winner, FLOOR_SAME_WINNER, f"same winner {same_winner}/{total}")


if __name__ == "__main__":
    unittest.main()
