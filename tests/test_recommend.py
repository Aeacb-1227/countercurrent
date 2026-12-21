"""Tests for the standalone owned-collection recommendation workflow."""

from contextlib import chdir, redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from countercurrent import box, recommend
from countercurrent.catalog import Catalog, battle_stats, best_legal_level
from countercurrent.pokegenie_storage import Projections, read_scans
from countercurrent.rulesets import ruleset_preflight


FIELDS = ("Index", "Name", "Pokemon", "CP", "HP", "Atk IV", "Def IV", "Sta IV",
          "Level Min", "Level Max", "Fast Move", "Charge Move", "Charge Move 2")


class RecommendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season=box.SEASON)
        cls.projections = Projections(cls.catalog)
        cls.rules = ruleset_preflight(dict(format_id="great", ruleset_id=box.FORMATS["great"]),
                                      catalog=cls.catalog)
        cls.reference = box.reference_kits("great")

    def csv_text(self, *species_ids, near_cap=False):
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for index, sid in enumerate(species_ids, 1):
            record = self.catalog.species[sid]
            stats = (best_legal_level(record, (0, 15, 15), self.projections.cpms) if near_cap else
                     battle_stats(record, (0, 15, 15), 15, self.projections.cpms))
            writer.writerow(dict(zip(FIELDS, (index, record["speciesName"], record["dex"],
                                               stats.cp, stats.hp, 0, 15, 15, stats.level, stats.level))))
        return stream.getvalue()

    def test_pool_uses_exact_specimens_and_declares_saved_kits(self):
        scans = read_scans(StringIO(self.csv_text("talonflame", "azumarill", "clodsire")))
        ranked = {"azumarill": self.reference["azumarill"]}
        pool, excluded, total = recommend.scan_pool(scans, self.projections, self.rules,
                                                    None, None, ranked, self.reference, 3)
        self.assertEqual(total, 3)
        self.assertEqual(excluded, {})
        _, build, index, basis = pool[0]
        self.assertEqual((build.species_id, build.ivs, build.level, index, basis),
                         ("azumarill", (0, 15, 15), 15, "2", "saved kit"))

    def test_csv_moves_take_precedence_and_bad_slots_are_excluded(self):
        source = list(csv.DictReader(StringIO(self.csv_text("azumarill", "clodsire"))))
        source[0].update({"Fast Move": "Bubble", "Charge Move": "Play Rough"})
        source[1].update({"Fast Move": "Poison Sting"})
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(source)
        pool, excluded, _ = recommend.scan_pool(read_scans(StringIO(stream.getvalue())),
            self.projections, self.rules, None, None, {}, self.reference, 5)
        _, build, _, basis = pool[0]
        self.assertEqual((build.fast_move, build.charged_moves, basis), ("BUBBLE", ("PLAY_ROUGH",), "csv"))
        self.assertEqual(excluded, {"ineligible build or unsupported moves": 1})

    def test_panel_blend_is_equal_mass_and_preserves_relative_weights(self):
        baseline = [dict(team=["a", "b", "c"], weight=4), dict(team=["a", "c", "b"], weight=2)]
        local = [dict(team=["d", "e", "f"], weight=5)]
        self.assertEqual([row["weight"] for row in recommend.blend_panel(baseline, local)],
                         [20, 10, 30])
        self.assertEqual(recommend.blend_panel(baseline, []), baseline)
        with self.assertRaisesRegex(ValueError, "positive integer"):
            recommend.blend_panel([dict(team=[], weight=True)], local)

    def test_recovery_rank_skips_no_evidence_and_duplicate_trios(self):
        def row(ids, score, wins, losses):
            return dict(team=[{"species_id": sid} for sid in ids], score=score,
                        recovery_wins=wins, lead_losses=losses,
                        recovery_rate=wins/losses if losses else None)
        strong = row(("azumarill", "talonflame", "clodsire"), .7, 3, 5)
        rows = [row(("altaria", "cradily", "melmetal"), 1, 0, 0),
                row(("azumarill", "altaria", "clodsire"), .9, 1, 5),
                strong, row(("talonflame", "azumarill", "clodsire"), .75, 2, 5)]
        chosen = recommend.recovery_rank(rows, self.catalog)
        self.assertEqual(len(chosen), 2)
        self.assertEqual(chosen[0]["team"], strong["team"])

    def test_real_box_workflow_uses_local_log_and_reports_exclusions(self):
        panel = [{"team": ["altaria", "melmetal", "clodsire"], "weight": 2},
                 {"team": ["tinkaton", "dunsparce", "azumarill"], "weight": 3}]
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            inventory, sample, log = (root / name for name in ("box.csv", "meta.json", "log.txt"))
            inventory.write_text(self.csv_text("azumarill", "talonflame", "clodsire", "melmetal", near_cap=True))
            sample.write_text(json.dumps(panel))
            log.write_text("Altaria / Melmetal / Clodsire L\nAltaria / ? / Clodsire W\n")
            report = recommend.recommend(inventory, "great", panel=sample, log=log, limit=4)
        self.assertEqual(report["local_meta"]["used_battles"], 1)
        self.assertEqual(report["local_meta"]["excluded"]["incomplete opponent lineup"], 1)
        self.assertEqual(report["historical_share"], .5)
        self.assertEqual(report["tested_orders"], 24)
        self.assertGreater(report["weighted_panel_size"], 5)
        self.assertTrue(report["teams"])
        for row in report["teams"]:
            self.assertGreater(row["recovery_wins"], 0)
            self.assertTrue(all(member["scan_index"] for member in row["team"]))

    def test_little_league_uses_its_bundled_cup_preset(self):
        with patch.object(recommend, "scan_pool", return_value=([], {}, 0)) as pool:
            with TemporaryDirectory() as temporary:
                path = Path(temporary) / "collection.csv"
                path.write_text(self.csv_text("azumarill"))
                (path.parent / "little").write_text("Unrelated local file")
                with chdir(path.parent), self.assertRaisesRegex(ValueError, "no legal trio"):
                    recommend.recommend(path, "little")
        self.assertEqual(pool.call_args.args[3].cup_id, "little")
        self.assertTrue(pool.call_args.args[4])

    def test_interactive_entry_point_and_cup_scope(self):
        output = StringIO()
        with patch("builtins.input", side_effect=["/tmp/scans.csv", "holiday", ""]), \
                patch.object(recommend, "recommend", return_value={"teams": []}) as run, \
                redirect_stdout(output):
            recommend.main(["--interactive"])
        self.assertEqual(run.call_args.args, (Path("/tmp/scans.csv"), "great"))
        self.assertEqual(run.call_args.kwargs["cup"].cup_id, "holiday")
        self.assertEqual(json.loads(output.getvalue()), {"teams": []})


if __name__ == "__main__":
    unittest.main()
