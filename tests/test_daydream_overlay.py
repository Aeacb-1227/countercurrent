from pathlib import Path
from unittest import TestCase

from countercurrent.catalog import Catalog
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
        self.assertEqual(self.old.moves.keys(), self.new.moves.keys())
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
