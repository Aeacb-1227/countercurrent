"""Season 29 CupSpec rules and reproducible offline Box report contracts."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

from countercurrent import box, box_query
from countercurrent.cup_config import banned_species_ids, eligible_species, load_cup, species_name_index
from countercurrent.experiments import modeled_stats, parse_build, parse_team, team_json
from countercurrent.rulesets import is_mega_form, ruleset_preflight

ROOT = Path(__file__).resolve().parents[1]
PRESETS = {
    "fighting": ("fighting", "flying psychic ghost", False),
    "jungle": ("normal grass electric bug flying poison ground dark", "", False),
    "championship": ("electric rock poison ice dark", "grass ground fighting steel fairy", True),
}
CHAMPIONSHIP_BANS = {
    "nidorina", "grimer", "grimer_alolan", "lanturn", "magcargo", "sableye", "sableye_mega",
    "pachirisu", "drapion", "crustle", "malamar", "malamar_mega", "dragalge", "charjabug",
    "minior_core", "minior_meteor", "carkol", "coalossal",
}


class Season29CupPresets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = box.Catalog.pinned(season=box.SEASON)
        cls.cups = {name: load_cup(box_query.PRESETS[name]) for name in PRESETS}
        cls.eligible = {name: {r["speciesId"] for r in eligible_species(cls.catalog, cup)[0]}
                        for name, cup in cls.cups.items()}

    def test_official_inclusive_and_exclusive_types(self):
        for name, (allowed, blocked, mega) in PRESETS.items():
            with self.subTest(name=name):
                cup = self.cups[name]
                self.assertEqual((cup.league, cup.cp_cap, cup.allow_megas),
                                 ("great", 1500, mega))
                self.assertTrue(cup.allow_shadows)
                self.assertEqual(cup.eligibility, "source_released")
                self.assertIn("pokemongo.com/en/news/go-battle-league-daydream-destinations",
                              cup.sources[0]["url"])
                rules = {r["op"]: set(r["types"]) for r in cup.rules if "types" in r}
                self.assertEqual(rules.get("allow_types"), set(allowed.split()))
                self.assertEqual(rules.get("ban_types", set()), set(blocked.split()))
                for sid in self.eligible[name]:
                    species = self.catalog.species[sid]
                    self.assertTrue(species["released"])
                    self.assertTrue(set(species["types"]) & set(allowed.split()))
                    self.assertFalse(set(species["types"]) & set(blocked.split()))

    def test_championship_species_bans_cover_explicit_and_derived_forms(self):
        cup = self.cups["championship"]
        bans = banned_species_ids(self.catalog, cup.rules, species_name_index(self.catalog))
        banned_dex = {self.catalog.species[sid]["dex"] for sid in CHAMPIONSHIP_BANS}
        expected = {sid for sid, r in self.catalog.species.items() if r["dex"] in banned_dex}
        self.assertEqual(bans, expected)
        self.assertTrue(bans.isdisjoint(self.eligible["championship"]))
        self.assertIn("grimer_alolan_shadow", bans)
        self.assertIn("sableye_mega_purified", bans)
        self.assertIn("malamar_mega", bans)

    def test_dual_types_and_mega_rules(self):
        examples = {
            "fighting": ({"hakamo_o", "toxicroak", "poliwrath", "machamp_shadow"},
                         {"hawlucha", "medicham", "annihilape", "lucario_mega", "azumarill"}),
            "jungle": ({"talonflame", "gastrodon", "drapion", "golisopod", "forretress"},
                       {"feraligatr", "jellicent", "beedrill_mega"}),
            "championship": ({"beedrill_mega", "aerodactyl_mega", "glalie_mega", "overqwil", "greninja", "morpeko_full_belly"},
                             {"venusaur_mega", "clodsire", "dedenne",
                              "corviknight", "toxicroak"}),
        }
        for name, (included, excluded) in examples.items():
            with self.subTest(name=name):
                self.assertTrue(included <= self.eligible[name], included - self.eligible[name])
                self.assertTrue(excluded.isdisjoint(self.eligible[name]), excluded & self.eligible[name])

    def test_saved_screens_match_the_panel_roster_and_exact_builds(self):
        inventory = {(row["name"], row["mode"]): row for row in box_query.inventory()}
        cpms = box.load_reference_cpm()
        for name, cup in self.cups.items():
            fmt = "great-mega" if cup.allow_megas else "great"
            ruleset = box.FORMATS[fmt]
            rules = ruleset_preflight({"format_id": fmt, "ruleset_id": ruleset}, catalog=self.catalog)
            builds = {item["species_id"]: item for item in box.read(box.EXAMPLES / f"{name}-kits.json")}
            panel = box.read(box.EXAMPLES / f"{name}.json")
            box_ids = set(box.read(box.EXAMPLES / f"{name}-box.json")["great"])
            panel_ids = {sid for row in panel for sid in row["team"]}
            self.assertEqual(set(builds), box_ids | panel_ids)
            self.assertLessEqual(set(builds), self.eligible[name])
            self.assertTrue(all(type(row["weight"]) is int and row["weight"] > 0 for row in panel))
            for row in panel:
                parse_team(self.catalog, [builds[sid] for sid in row["team"]])
            for raw in builds.values():
                build = parse_build(self.catalog, raw)
                stats = modeled_stats(self.catalog.species[build.species_id], build, cpms, rules)
                self.assertLessEqual(stats.cp, 1500)
                self.assertLessEqual(stats.level, cup.max_level)
            for mode, folder, ids in (("box", "baselines", box_ids), ("meta", "meta", panel_ids)):
                with self.subTest(name=name, mode=mode):
                    report = box.read(box.EXAMPLES / folder / f"{name}.json")
                    self.assertEqual((report["format"], report["cup"], report["ruleset"], report["mode"]),
                                     (fmt, name, ruleset, mode))
                    self.assertEqual(report["weight"], sum(row["weight"] for row in panel))
                    self.assertEqual(report["opponents"], len(panel))
                    self.assertEqual(report["excluded"], [])
                    self.assertEqual({raw["species_id"] for raw in report["box"]}, ids)
                    for raw in report["box"]:
                        self.assertEqual(raw, parse_build(self.catalog, builds[raw["species_id"]]).json())
                    rows = box_query.saved_rows(report)
                    self.assertEqual(len(rows), report["baseline_orders"])
                    if mode == "box":
                        parsed = [parse_build(self.catalog, raw) for raw in report["box"]]
                        self.assertEqual({tuple(raw["species_id"] for raw in row["team"]) for row in rows},
                                         {tuple(raw["species_id"] for raw in team_json(ordered))
                                          for ordered in box.orders(self.catalog, parsed)})
                    for row in rows:
                        team = parse_team(self.catalog, row["team"])
                        self.assertLessEqual(sum(is_mega_form(self.catalog.species[b.species_id])
                                                 for b in team), int(cup.allow_megas))
                    self.assertEqual(inventory[name, mode]["status"], "saved")
                    self.assertEqual(inventory[name, mode]["orders"], len(rows))

    def test_cli_reads_each_saved_screen_without_simulator_or_sockets(self):
        guard = """
import runpy
import sys
def audit(event, _):
    if event.startswith("socket.") or event in {"subprocess.Popen", "sqlite3.connect"}:
        raise AssertionError(event)
sys.addaudithook(audit)
sys.argv = ["countercurrent.box", *sys.argv[1:]]
try:
    runpy.run_module("countercurrent.box", run_name="__main__")
except SystemExit as exc:
    if exc.code is not None:
        raise
assert "countercurrent.experiments" not in sys.modules
"""
        for name in PRESETS:
            for mode in ("box", "meta"):
                with self.subTest(name=name, mode=mode):
                    actual = subprocess.check_output(
                        [sys.executable, "-c", guard, "query", name, "--mode", mode],
                        cwd=ROOT, text=True, timeout=10)
                    report = box.read(box.EXAMPLES / ("meta" if mode == "meta" else "baselines")
                                      / f"{name}.json")
                    self.assertEqual(json.loads(actual), box_query.query(report, top=1))
