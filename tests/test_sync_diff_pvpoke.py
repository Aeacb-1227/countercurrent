"""Local PvPoke snapshot comparisons through the research CLI."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from countercurrent import cli


class PvPokeDiffTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.old = {
            "moves": [{"moveId": "SURF", "power": 65, "energy": 45},
                      {"moveId": "ICE_BEAM", "power": 90, "energy": 55}],
            "pokemon": [
                {"speciesId": "lapras", "types": ["water", "ice"], "chargedMoves": ["SURF"],
                 "baseStats": {"atk": 165, "def": 174, "hp": 277}},
                {"speciesId": "lapras_shadow", "types": ["water", "ice"], "tags": ["shadow"],
                 "chargedMoves": ["ICE_BEAM", "SURF"], "baseStats": {"atk": 165, "def": 174, "hp": 277}},
            ],
            "cups": [
                {"name": "frost", "include": [{"filterType": "type", "values": ["ice", "fire"]}],
                 "exclude": [{"filterType": "tag", "values": ["shadow"], "leagues": [1500]}]},
                {"name": "beam", "include": [{"filterType": "move", "values": ["ICE_BEAM"]}]},
            ],
        }
        self.new = deepcopy(self.old)

    def diff(self, *options):
        left, right = self.folder / "left.json", self.folder / "right.json"
        left.write_text(json.dumps(self.old), encoding="utf-8")
        right.write_text(json.dumps(self.new), encoding="utf-8")
        return cli.run(["sync", "--diff", str(left), str(right), *options])

    def test_battle_fields_and_added_removed_records(self):
        self.new["moves"][0].update(power=70, energy=40)
        self.new["moves"][1] = {"moveId": "BLIZZARD", "power": 130}
        self.new["pokemon"][0]["baseStats"]["hp"] = 278
        self.new["pokemon"][1].update(speciesId="lapras_costume", chargedMoves=["BLIZZARD"])
        self.new["cups"][1] = {"name": "open"}
        report = self.diff()
        self.assertTrue(report["changed"])
        self.assertEqual(report["moves"]["changed"]["SURF"], {
            "power": {"before": 65, "after": 70}, "energy": {"before": 45, "after": 40}})
        self.assertEqual(report["species"]["changed"]["lapras"],
                         {"baseStats": {"hp": {"before": 277, "after": 278}}})
        for section, added, removed in (("moves", "BLIZZARD", "ICE_BEAM"),
                                        ("species", "lapras_costume", "lapras_shadow"),
                                        ("cup_eligibility", "open", "beam")):
            self.assertEqual(list(report[section]["added"]), [added])
            self.assertEqual(list(report[section]["removed"]), [removed])

    def test_static_filters_recomputed_for_new_types_and_learnsets_at_requested_cap(self):
        self.new["pokemon"][0].update(types=["water"], chargedMoves=["ICE_BEAM"])
        self.new["pokemon"][1].update(types=["water"], chargedMoves=["SURF"])
        cups = self.diff()["cup_eligibility"]
        self.assertEqual(cups["status"], "source_filters_only")
        self.assertEqual(cups["changed"]["beam"],
                         {"gained": ["lapras"], "lost": ["lapras_shadow"], "rules": {}})
        self.assertEqual(cups["changed"]["frost"]["lost"], ["lapras"])
        ultra = self.diff("--cap", "2500")
        self.assertEqual(ultra["scope"]["cp_cap"], 2500)
        self.assertEqual(ultra["cup_eligibility"]["changed"]["frost"]["lost"],
                         ["lapras", "lapras_shadow"])

    def test_changed_rules_independent_of_species(self):
        self.new["cups"][0]["exclude"] = []
        change = self.diff()["cup_eligibility"]["changed"]["frost"]
        self.assertEqual(change["rules"]["exclude"]["after"], [])
        self.assertEqual(change["gained"], ["lapras_shadow"])

    def test_order_and_display_changes_are_ignored(self):
        self.new["pokemon"][1]["chargedMoves"].reverse()
        self.new["cups"][0]["include"][0]["values"].reverse()
        self.new["moves"][0]["name"] = "Localized name"
        for rows in self.new.values():
            rows.reverse()
        self.assertFalse(self.diff()["changed"])

    def test_malformed_fields_duplicate_ids_and_unknown_filters_are_rejected(self):
        for section, field, value in (("moves", "power", True), ("moves", "moveId", "ICE_BEAM"),
                                      ("pokemon", "baseStats", {"atk": 165}),
                                      ("pokemon", "chargedMoves", ["UNKNOWN"]),
                                      ("cups", "include", [{"filterType": "unknown", "values": []}]),
                                      ("cups", "name", "beam")):
            self.new = deepcopy(self.old)
            self.new[section][0][field] = value
            with self.subTest(section=section, field=field), self.assertRaises(ValueError):
                self.diff()

    def test_pinned_game_master_is_a_valid_local_input(self):
        pin = str(Path(__file__).resolve().parents[1] / "data/pvpoke/gamemaster.json")
        report = cli.run(["sync", "--offline", "--diff", pin, pin])
        self.assertEqual(report["source"], "pvpoke")
        self.assertFalse(report["changed"])
        self.assertEqual(report["cup_eligibility"]["status"], "source_filters_only")
