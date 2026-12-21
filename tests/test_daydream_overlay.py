from pathlib import Path
from unittest import TestCase

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import Build, modeled_member
from countercurrent.experiment_cache import digest
from countercurrent.rulesets import ruleset_preflight
from countercurrent.season_overlay import DAYDREAM_DESTINATIONS, apply_season_overlay


class DaydreamOverlayTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = Catalog.pinned()
        cls.new = Catalog.pinned(season=DAYDREAM_DESTINATIONS)

    def test_published_pvp_values_and_only_those_numeric_changes(self):
        expected = {
            "ROCK_THROW": {"energyGain": 4}, "PSYSTRIKE": {"energy": 50},
            "ROCK_SLIDE": {"power": 70, "energy": 40},
            "MUD_BOMB": {"power": 75, "energy": 50},
            "SANDSEAR_STORM": {"power": 70}, "WILDBOLT_STORM": {"power": 70},
            "BLEAKWIND_STORM": {"power": 70}, "HEAT_WAVE": {"power": 85},
            "BRUTAL_SWING": {"power": 60}, "DIG": {"energy": 45},
            "TRIPLE_AXEL": {"energy": 40}, "CROSS_CHOP": {"power": 60},
            "SYNCHRONOISE": {"power": 65, "energy": 35},
        }
        self.assertEqual(self.new.moves.keys() - self.old.moves.keys(), {"CHILLING_WATER_PLUS"})
        for move_id, original in self.old.moves.items():
            self.assertEqual(self.new.moves[move_id], {**original, **expected.get(move_id, {})}, move_id)
        water = self.new.moves["CHILLING_WATER"]
        self.assertEqual((water["power"], water["energy"], water["buffs"], water["buffTarget"]),
                         (60, 45, [-1, 0], "opponent"))

    def test_complete_announced_learnsets_and_exact_form_scope(self):
        fast = dict(eelektrik="VOLT_SWITCH", flaaffy="THUNDER_SHOCK", boltund="VOLT_SWITCH",
                    electabuzz="KARATE_CHOP", sudowoodo="LOW_KICK", carracosta="LOW_KICK",
                    wartortle="WATERFALL")
        charged = dict(
            eelektrik="LUNGE AQUA_TAIL", eelektross="LUNGE PSYCHIC_FANGS",
            boltund="DIG PSYCHIC_FANGS", electabuzz="WILD_CHARGE CROSS_CHOP",
            golem_alolan="BRICK_BREAK ROCK_SLIDE", beartic="BRICK_BREAK",
            garganacl="DYNAMIC_PUNCH", carracosta="ROCK_SLIDE", staraptor="BLAZE_KICK",
            drampa="HEAT_WAVE", clefable="MYSTICAL_FIRE", graveler_alolan="EARTH_POWER ROCK_SLIDE",
            regice="ICE_BEAM", starmie="TRIPLE_AXEL", flamigo="TRIPLE_AXEL", litleo="SWIFT",
            pyroar="SWIFT", tyrunt="PSYCHIC_FANGS", regirock="METEOR_BEAM", armaldo="ROCK_SLIDE",
            hariyama="CHILLING_WATER", abomasnow="CHILLING_WATER", avalugg="CHILLING_WATER",
            palossand="CHILLING_WATER", omastar="SCALD",
        )
        self.assertEqual(len(fast.keys() | charged.keys()), 28)
        for slot, additions in (("fastMoves", fast), ("chargedMoves", charged)):
            for form, moves in additions.items():
                for move in moves.split():
                    self.assertNotIn(move, self.old.species[form][slot])
                    self.assertIn(move, self.new.species[form][slot])
        for form in ("starmie_shadow", "starmie_purified", "starmie_mega", "starmie_mega_purified"):
            self.assertIn("TRIPLE_AXEL", self.new.species[form]["chargedMoves"])
        self.assertNotIn("CHILLING_WATER", self.new.species["avalugg_hisuian"]["chargedMoves"])
        self.assertNotIn("BRICK_BREAK", self.new.species["golem"]["chargedMoves"])
        self.assertNotIn("SWIFT", self.new.species["pyroar"].get("eliteMoves", ()))

    def test_mega_clefable_is_released_only_in_daydream(self):
        species_id = "clefable_mega"
        self.assertIs(self.old.species[species_id]["released"], False)
        self.assertIs(self.new.species[species_id]["released"], True)
        self.assertFalse(self.old.move_sets(species_id, source_released_only=True))
        self.assertTrue(self.new.move_sets(species_id, source_released_only=True))

    def test_mega_slowbro_gets_a_separate_mega_attack_in_daydream(self):
        move_id = "CHILLING_WATER_PLUS"
        move = self.new.moves[move_id]
        self.assertEqual(
            (move["type"], move["power"], move["energy"], move["buffs"],
             move["buffTarget"], move["buffApplyChance"], move["isMegaMove"]),
            ("water", 45, 40, [-1, 0], "opponent", "1", True),
        )
        species_id = "slowbro_mega"
        old, new = self.old.species[species_id], self.new.species[species_id]
        self.assertNotIn("extraChargedMoves", old)
        self.assertEqual(new["chargedMoves"], old["chargedMoves"])
        self.assertEqual(new["extraChargedMoves"], [move_id])
        self.assertEqual(new["tags"], [*old["tags"], "supermega"])
        self.assertEqual(self.new.species["slowbro"], self.old.species["slowbro"])
        self.assertEqual(self.new.species["slowbro_mega_purified"]["extraChargedMoves"], [move_id])
        rules = ruleset_preflight({"format_id": "great-mega", "ruleset_id": "mega_great_1500_v1"},
                                  catalog=self.new)
        build = Build(species_id, "WATER_GUN", ("SURF", "ICE_BEAM"), mega_level=4)
        member = modeled_member(self.new, build, load_reference_cpm(), ruleset=rules)
        self.assertTrue(member.mega_third_enabled)
        self.assertEqual(tuple(move.move_id for move in member.charged), ("SURF", "ICE_BEAM", move_id))

    def test_pyukumuku_and_soak_are_available_in_daydream(self):
        species_id = "pyukumuku"
        self.assertIs(self.old.species[species_id]["released"], False)
        self.assertIs(self.new.species[species_id]["released"], True)
        self.assertEqual(self.new.species[species_id]["fastMoves"], ["COUNTER", "SOAK"])
        rules = ruleset_preflight({"format_id": "great-hypothesis"}, catalog=self.new)
        member = modeled_member(self.new, Build(species_id, "SOAK", ("MIRROR_COAT",)),
                                load_reference_cpm(), ruleset=rules)
        self.assertEqual((member.fast.power, member.fast.energy_gain, member.fast.turns), (6, 8, 2))

    def test_overlay_is_opt_in_and_report_metadata_identifies_it(self):
        default_hash = digest(self.old.raw)
        rules = ruleset_preflight({"format_id": "great-hypothesis"}, catalog=self.new)
        self.assertEqual(rules["release_manifest"]["season_overlay"], self.new.raw["season_overlay"])
        self.assertNotEqual(default_hash, digest(self.new.raw))
        self.assertEqual(default_hash, digest(Catalog.pinned().raw))
        with self.assertRaisesRegex(ValueError, "bundled battle catalog"):
            Catalog.pinned(Path("other.json"), season=DAYDREAM_DESTINATIONS)
        with self.assertRaisesRegex(ValueError, "reviewed Game Master base"):
            apply_season_overlay({}, b"wrong base", DAYDREAM_DESTINATIONS)
