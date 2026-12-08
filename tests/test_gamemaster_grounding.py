"""Engine numbers that can be checked against the pinned Game Master."""
import json
import unittest
from pathlib import Path

from research_engine.battle_state_core import ENERGY_CAP, Move, _SUPER as CORE_SUPER
from research_engine.gamemaster_settings import BUFF_DIVISOR, MAX_BUFF_STAGES
from research_engine.live_battle_data_adapter import _SUPER as ADAPTER_SUPER
from research_engine.pinned_pvpoke_scalars import DAMAGE_WINDOW
from research_engine.type_chart import DEEP, RESIST, SUPER, TYPES

ROOT = Path(__file__).resolve().parents[1]
GM = ROOT / "data" / "pvpoke" / "gamemaster.json"


class GameMasterGroundingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads(GM.read_text(encoding="utf-8"))

    def test_stage_cap_and_divisor_come_from_settings(self):
        settings = self.raw["settings"]
        self.assertEqual(MAX_BUFF_STAGES, settings["maxBuffStages"])
        self.assertEqual(BUFF_DIVISOR, settings["buffDivisor"])

    def test_damage_window_is_the_pvpoke_one_half(self):
        self.assertEqual(DAMAGE_WINDOW, 0.5)

    def test_one_type_chart_is_shared(self):
        self.assertIs(CORE_SUPER, SUPER)
        self.assertIs(ADAPTER_SUPER, SUPER)
        self.assertEqual(set(SUPER), set(TYPES))
        for attack in TYPES:
            self.assertFalse(SUPER[attack] & RESIST[attack])
            self.assertFalse(SUPER[attack] & DEEP.get(attack, set()))
            self.assertFalse(RESIST[attack] & DEEP.get(attack, set()))

    def test_damage_type_chart_is_immutable_at_both_levels(self):
        for name, chart in (("SUPER", SUPER), ("RESIST", RESIST), ("DEEP", DEEP)):
            with self.subTest(chart=name):
                attack = next(iter(chart))
                with self.assertRaises(TypeError):
                    chart[attack] = chart[attack]
                self.assertTrue(all(isinstance(types, frozenset) for types in chart.values()))

    def test_every_species_and_move_type_is_on_the_chart(self):
        missing = []
        for pokemon in self.raw["pokemon"]:
            for typing in pokemon["types"]:
                if typing != "none" and typing not in TYPES:
                    missing.append((pokemon["speciesId"], typing))
        for move in self.raw["moves"]:
            typing = move.get("type")
            if typing not in TYPES and typing != "none":
                missing.append((move["moveId"], typing))
        self.assertEqual(missing, [])

    def test_move_fields_round_trip_and_cooldown_matches_turns(self):
        for move in self.raw["moves"]:
            self.assertEqual(move["cooldown"], move["turns"] * 500, move["moveId"])
            parsed = Move.from_gm(move)
            self.assertEqual(parsed.power, float(move.get("power") or 0))
            self.assertEqual(parsed.energy_cost, int(move.get("energy") or 0))
            self.assertEqual(parsed.energy_gain, int(move.get("energyGain") or 0))
            self.assertEqual(parsed.turns, move["turns"])
            self.assertEqual(parsed.move_type, move["type"])
            energy = move.get("energy") or 0
            gain = move.get("energyGain") or 0
            self.assertGreaterEqual(energy, 0)
            self.assertLessEqual(energy, ENERGY_CAP)
            self.assertGreaterEqual(gain, 0)
            self.assertLessEqual(gain, ENERGY_CAP)
        muddy = next(move for move in self.raw["moves"] if move["moveId"] == "MUDDY_WATER")
        self.assertEqual(muddy["turns"], 2)
        self.assertEqual(muddy["cooldown"], 1000)


if __name__ == "__main__":
    unittest.main()
