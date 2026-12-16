import csv
from pathlib import Path
import unittest

from scripts import season_opponents as intake

FIX = Path(__file__).parent / "fixtures/season"


class SeasonTests(unittest.TestCase):
    def test_boundary_unknown_partial_future(self):
        with (FIX / "log.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        src = dict(kind="battle", season=29)
        cutoff = intake.instant("2026-12-04")
        def read(row):
            return intake.observation(row, src, cutoff, str.lower)
        self.assertEqual(read(rows[0])["start"], intake.START.isoformat())
        self.assertIsNone(read(rows[4])["species_ids"][1])
        for index in (2, 3, 5):
            with self.assertRaises(ValueError):
                read(rows[index])
        with self.assertRaises(ValueError):
            read(dict(rows[1], season="28"))

    def setUp(self):
        self.config = intake.json.loads((FIX / "manifest.json").read_text())

    def test_duplicate_provenance_and_mass(self):
        report = intake.collect(self.config, FIX)
        self.assertEqual(len(report["records"]), 5)
        self.assertEqual(report["sources"]["log"]["accepted"], 3)
        self.assertEqual(report["sources"]["party"]["duplicates"], 1)
        self.assertEqual(report["sources"]["report"]["duplicates"], 1)
        self.assertEqual(len(report["records"][0]["provenance"]), 2)
        self.assertEqual(report["records"][2]["weight"], 0)
        self.assertEqual(report["pick_rates"], {"altaria": .25})
        self.assertEqual(sum(report["sources"]["rates"]["excluded"].values()), 3)
        self.assertAlmostEqual(report["team_weights"]["altaria/talonflame/clodsire"], 2/3)
        self.config["sources"].reverse()
        reverse = intake.collect(self.config, FIX)
        self.assertEqual(report["team_weights"], reverse["team_weights"])

    def test_fail_closed(self):
        src = self.config["sources"][0]
        for changes in (dict(authorized=False), dict(confidence=float("nan")),
                        dict(confidence=2), dict(format_id="other")):
            self.config["sources"][0] = dict(src, **changes)
            with self.assertRaises(ValueError):
                intake.collect(self.config, FIX)

    def test_overlap_and_conflict(self):
        party = self.config["sources"][2]
        self.config["sources"].append(dict(party, id="overlap", window_end="2026-12-02"))
        with self.assertRaisesRegex(ValueError, "overlapping aggregate"):
            intake.collect(self.config, FIX)
        self.config["sources"].pop()
        self.config["sources"][1].update(path="conflict.csv")
        with self.assertRaisesRegex(ValueError, "conflicting duplicate"):
            intake.collect(self.config, FIX)

    def test_usage_blend(self):
        src = self.config["sources"][-1]
        self.config["sources"].append(dict(src, id="other", origin="other", path="percent.csv",
                                           confidence=.2))
        report = intake.collect(self.config, FIX)
        self.assertAlmostEqual(report["pick_rates"]["altaria"], .3)
        self.assertEqual(len(report["team_weights"]), 2)

    def test_separate_rotations_do_not_multiply_provider_mass(self):
        party = self.config["sources"][2]
        party.update(window_end="2026-12-02")
        self.config["sources"].append(dict(party, id="later", window_start="2026-12-03",
                                            window_end="2026-12-03"))
        report = intake.collect(self.config, FIX)
        self.assertAlmostEqual(report["team_weights"]["clodsire/altaria/talonflame"], 1/3)
        self.assertEqual(report["sources"]["later"]["accepted"], 1)

    def test_real_preseason_owner_logs_and_summaries(self):
        root = FIX.parents[2]
        config = dict(self.config, league="master", format_id="master-mega", sources=[])
        for folder, suffix, extra in [
            ("battle_logs", "", dict(league_label="Master League", cup="Mega Edition")),
            ("meta", "-opponents", dict(source="owner_2026_12_01_mega_master")),
        ]:
            path = f"data/{folder}/2026-12-01-owner-mega-master{suffix}.csv"
            config["sources"].append(dict(self.config["sources"][0], id=folder, path=path,
                                          league="master", format_id="master-mega", **extra))
        result = intake.collect(config, root)
        self.assertEqual(result["records"], [])
        for source in result["sources"].values():
            self.assertGreater(source["excluded"]["outside season or cutoff"], 0)

    def test_opt_in_projection(self):
        request = intake.json.loads((FIX.parents[2] / "examples/agent-open.json").read_text())
        report = intake.collect(self.config, FIX)
        with self.assertRaisesRegex(ValueError, "scope mismatch"):
            intake.reweight(request, report, 0, .2)
        request["request"]["experiment"]["format_id"] = "great"
        with self.assertRaisesRegex(ValueError, "no matching"):
            intake.reweight(request, report, .3, 0)
        report["team_weights"] = {"melmetal/altaria/jumpluff": .5, "a/b/c": .5}
        result = intake.reweight(request, report, .4, .2)
        self.assertAlmostEqual(result["retained_prior"], .6)
        scenarios = result["request"]["request"]["experiment"]["scenarios"]
        self.assertAlmostEqual(sum(s["weight"] for s in scenarios), 1)
        self.assertGreater(scenarios[0]["weight"], .2)
        self.assertEqual(scenarios[0]["team"], request["request"]["experiment"]["scenarios"][0]["team"])
