"""Independent checks for typed combat profiles and discrete state transitions."""

import unittest

from battle_state_core import Combatant, SUPER_EFFECTIVE, type_effectiveness


class ObjectiveChainStateIntegrityTests(unittest.TestCase):
    def test_reject_invalid_defensive_type_profiles_before_damage(self):
        # A species has one or two distinct elemental types. `none` may only
        # appear as the source's second-slot placeholder, never an actual type.
        invalid_profiles = (
            (), ("none",), ("none", "fire"), ("fire", "fire"),
            ("fire", "none", "water"), ("fire", "water", "grass"),
        )
        for types in invalid_profiles:
            with self.subTest(types=types):
                with self.assertRaises(ValueError):
                    type_effectiveness("fire", types)
                with self.assertRaises(ValueError):
                    Combatant("bad", types, 100, 100, 100, 100)
        self.assertAlmostEqual(type_effectiveness("fire", ("grass",)),
                               SUPER_EFFECTIVE)
        self.assertAlmostEqual(type_effectiveness("fire", ("grass", "none")),
                               SUPER_EFFECTIVE)

    def test_pinned_species_profiles_remain_legal_for_every_attack_type(self):
        # A change that rejects source monotypes (including secondary "none")
        # would be a regression even if malformed profiles are rejected.
        import json
        from pathlib import Path
        gm = (Path(__file__).resolve().parent.parent / "data" / "pvpoke"
              / "gamemaster.json")
        species = json.loads(gm.read_text(encoding="utf-8"))["pokemon"]
        attack_types = (
            "normal", "fire", "water", "electric", "grass", "ice",
            "fighting", "poison", "ground", "flying", "psychic",
            "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy",
        )
        self.assertEqual(len(species), 1751)
        for form in species:
            types = tuple(form["types"])
            mon = Combatant(form["speciesId"], types, 100, 100, 100, 100)
            for attack in attack_types:
                self.assertGreater(type_effectiveness(attack, mon.types), 0)

    def test_finite_state_deltas_must_be_discrete_integers(self):
        mon = Combatant("normal", ("normal",), 100, 100, 100, 100,
                        energy=30, switch_cooldown_turns=80)
        for invalid in (0.5, -2.7, True, False, "5", float("nan"), float("inf")):
            for fn in (mon.with_hp_delta, mon.with_energy_delta, mon.tick_switch_clock):
                with self.subTest(delta=invalid, method=fn.__name__):
                    with self.assertRaises(ValueError):
                        fn(invalid)
        with self.assertRaises(ValueError):
            mon.tick_switch_clock(-1)
        self.assertEqual(mon.with_hp_delta(-5).hp, 95)
        self.assertEqual(mon.with_energy_delta(80).energy, 100)
        self.assertEqual(mon.tick_switch_clock(5).switch_cooldown_turns, 75)


if __name__ == "__main__":
    unittest.main()
