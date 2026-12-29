"""Offline, fictional scans. No player export is needed for these checks."""
import csv
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from countercurrent import trade_list as trade
from countercurrent.box_query import FIELDS
from countercurrent.catalog import battle_stats, load_reference_cpm
from countercurrent.pokegenie_storage import read_scans


# Fictional scans for the public example. The final two rows use the Machamp
# fixture from test_pokegenie_storage with new indices and empty optional fields.
SAMPLE_CSV = """Index,Name,Pokemon,CP,HP,Atk IV,Def IV,Sta IV,Level Min,Level Max,Shiny,Shadow/Purified
1,Corviknight,823,1097,129,1,14,15,17,17,No,
2,Mimikyu,778,700,74,0,13,15,12,12,No,
3,Azumarill,184,1200,175,0,15,15,30,30,No,
4,Marowak (Shadow),105,580,78,3,15,14,12,12,No,
5,Ho-Oh,250,2759,152,15,15,15,25,25,No,
6,Kyogre,382,2916,146,14,14,14,25,25,Yes,
7,Kyogre,382,2878,146,12,11,14,25,25,No,
8,Lugia,249,2066,147,12,13,12,20,20,No,
9,Machamp (Shadow),68,1045,102,15,14,15,12,12,No,
10,Mew,151,1353,123,10,11,14,15,15,No,
11,Groudon,383,2933,146,15,15,14,25,25,No,
12,Greninja,658,1365,108,15,15,15,18,18,No,
13,Machamp,68,1032,102,4,5,6,12.5,13,,
14,Machamp (Shadow),68,952,98,4,5,6,11.5,12,,
"""


def screen(fmt, pool, *teams):
    def builds(ids):
        return [{"species_id": sid} for sid in ids]

    return {"format": fmt, "mode": "meta", "ruleset": trade.FORMATS[fmt], "box": builds(pool),
            "baseline": [{"team": builds(team), "score": 1 - i / 10}
                         for i, team in enumerate(teams or (pool[:3],))]}


POOLS = {
    "great": ["melmetal", "azumarill", "corviknight", "marowak_shadow"],
    "great-mega": ["melmetal", "azumarill", "corviknight", "marowak_shadow"],
    "ultra": ["feraligatr", "registeel", "cobalion", "talonflame"],
    "ultra-mega": ["swampert_mega", "feraligatr", "registeel", "cobalion"],
    "master": ["zekrom", "kyogre", "ho_oh", "mew"],
    "master-mega": ["zekrom", "kyogre", "ho_oh", "mew"],
}


def reports():
    return {fmt: screen(fmt, POOLS[fmt]) for fmt in trade.FORMATS}


def target(plan, sid, league="master"):
    return next(r for r in plan["priorities"] if (r["league"], r["species_id"]) == (league, sid))


class TradeListTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = trade.Catalog.pinned(season=trade.SEASON)
        cls.cpms = load_reference_cpm()

    def row(self, sid, index="1", ivs=(15, 15, 15), level=15, **fields):
        record = self.catalog.species[sid]
        stats = battle_stats(record, ivs, level, self.cpms)
        row = {"Index": index, "Name": record["speciesName"], "Form": "", "Pokemon": record["dex"],
               "CP": stats.cp, "HP": stats.hp, "Atk IV": ivs[0], "Def IV": ivs[1], "Sta IV": ivs[2],
               "Level Min": level, "Level Max": level, "Shadow/Purified": "", "Shiny": "",
               "Gender": "", "Name (G)": "Ignore me", "Favorite": ""}
        row.update(fields)
        return row

    def csv(self, *rows):
        stream = StringIO()
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
        return stream.getvalue()

    def plan(self, *rows, screens=None):
        return trade.generate(read_scans(StringIO(self.csv(*rows))), screens or reports(),
                              catalog=self.catalog)

    def test_last_gap_ranks_first_and_merges_appearances_across_formats(self):
        plan = self.plan(self.row("ho_oh"), self.row("kyogre", "2"))
        first = plan["priorities"][0]
        self.assertEqual(first["species_id"], "zekrom")
        self.assertEqual(first["action"], "missing")
        self.assertEqual(first["formats"], ["master", "master-mega"])
        self.assertEqual([t["one_short"] for t in first["teams"]], [True, True])
        self.assertEqual(plan["trade_requests"][0], {"species_id": "zekrom", "ranks": [1]})
        self.assertEqual(target(plan, "mew")["teams"], [])
        self.assertLess(first["rank"], target(plan, "mew")["rank"])
        self.assertIn("ho_oh", trade.markdown(plan))

    def test_same_trio_different_order_or_kit_counts_once(self):
        data = reports()
        trio = ["ho_oh", "kyogre", "zekrom"]
        data["master"] = screen("master", trio, trio, trio[::-1])
        data["master"]["box"].append({"species_id": "ho_oh", "fast_move": "INCINERATE"})
        plan = self.plan(self.row("pikachu"), screens=data)
        self.assertEqual(plan["reports"]["master"]["distinct_trios"], 1)
        self.assertEqual(plan["reports"]["master"]["forms"], 3)
        self.assertEqual([t["rank"] for t in target(plan, "ho_oh")["teams"]], [1, 1])

    def test_full_index_exposes_upgrade_outside_shortlist_on_same_panel(self):
        data = reports()
        data["master"] = screen("master", ["zekrom", "kyogre", "ho_oh", "lugia", "groudon", "mew"])
        data["master"].update(weight=10, baseline_orders=4, index_fields=list(FIELDS),
                              order_index={"0,1,2": [10, 0, 0, 0, 0, 0], "3,1,2": [8, 2, 0, 0, 0, 0],
                                           "4,1,2": [6, 0, 0, 0, 0, 0], "5,1,2": [5, 0, 0, 0, 0, 0]})
        plan = self.plan(self.row("kyogre"), self.row("ho_oh", "2"), self.row("groudon", "3"),
                         screens=data)
        self.assertEqual(plan["reports"]["master"]["best_available"]["score"], .6)
        self.assertEqual(target(plan, "lugia")["teams"], [])
        self.assertEqual(target(plan, "lugia")["upgrades"][0]["gain_pp"], 30)
        self.assertEqual(target(plan, "mew")["upgrades"][0]["gain_pp"], 0)
        self.assertEqual([r["species_id"] for r in plan["priorities"][:2]], ["zekrom", "lugia"])
        self.assertIsNone(plan["reports"]["master-mega"]["best_available"])
        self.assertIsNone(target(plan, "zekrom")["upgrades"][1]["gain_pp"])
        self.assertIn("+30.0 pp", trade.markdown(plan))

    def test_incomplete_or_contradictory_index_is_rejected(self):
        data = reports()
        data["master"].update(weight=10, baseline_orders=2, index_fields=list(FIELDS),
                              order_index={"0,1,2": [9, 0, 0, 0, 0, 0]})
        with self.assertRaisesRegex(ValueError, "index"):
            self.plan(self.row("kyogre"), screens=data)
        data["master"]["baseline_orders"] = 1
        with self.assertRaisesRegex(ValueError, "disagrees"):
            self.plan(self.row("kyogre"), screens=data)

    def test_two_branches_of_one_evolution_do_not_complete_two_slots(self):
        data = reports()
        data["great"] = screen("great", ["vaporeon", "jolteon", "azumarill"])
        for count in (1, 2):
            plan = self.plan(*(self.row("eevee", str(i), level=5) for i in range(count)), screens=data)
            row = target(plan, "azumarill", "great")
            self.assertEqual(row["teams"][0]["one_short"], count == 2)

    def test_remote_mythical_exceptions_and_nontradeable_forms(self):
        for sid in ("meltan", "melmetal", "kyogre", "marowak_purified"):
            self.assertTrue(trade.remote_tradeable(self.catalog.species[sid]), sid)
        for sid in ("mew", "shaymin_sky", "hoopa_confined", "keldeo_resolute", "zygarde_complete",
                    "marowak_shadow", "kyogre_primal", "kyurem_white", "zacian_crowned_sword"):
            self.assertFalse(trade.remote_tradeable(self.catalog.species[sid]), sid)
        plan = self.plan(self.row("pikachu"))
        self.assertEqual(target(plan, "melmetal", "great")["trade_for"], ["melmetal", "meltan"])
        self.assertFalse(target(plan, "mew")["trade_for"])
        self.assertFalse(target(plan, "marowak_shadow", "great")["trade_for"])

    def test_mega_and_primal_use_the_base_and_preserve_identity(self):
        data = reports()
        data["master-mega"] = screen("master-mega", ["kyogre_primal", "ho_oh", "zekrom"])
        missing = self.plan(self.row("kyogre_shadow"), screens=data)
        self.assertEqual(target(missing, "kyogre_primal")["trade_for"], ["kyogre"])
        plan = self.plan(self.row("kyogre"), screens=data)
        primal = target(plan, "kyogre_primal")
        self.assertEqual(primal["action"], "max")
        self.assertEqual(primal["copies"][0]["source"], "kyogre")
        self.assertFalse(primal["direct_remote_trade"])
        self.assertCountEqual(plan["shared_choices"]["1"], [primal["rank"], target(plan, "kyogre")["rank"]])

    def test_fusion_parts_do_not_count_as_an_owned_fusion(self):
        data = reports()
        data["master"] = screen("master", ["kyurem_white", "ho_oh", "lugia", "zacian_crowned_sword"])
        scans = [self.row("ho_oh"), self.row("lugia", "2")]
        plan = self.plan(*scans, screens=data)
        fusion = target(plan, "kyurem_white")
        self.assertEqual(fusion["trade_for"], ["kyurem", "reshiram"])
        self.assertFalse(fusion["teams"][0]["one_short"])
        self.assertEqual(target(plan, "zacian_crowned_sword")["trade_for"], ["zacian_hero"])
        scans.append(self.row("kyurem", "3"))
        fusion = target(self.plan(*scans, screens=data), "kyurem_white")
        self.assertEqual(fusion["trade_for"], ["reshiram"])
        self.assertTrue(fusion["teams"][0]["one_short"])
        scans.append(self.row("reshiram", "4"))
        fusion = target(self.plan(*scans, screens=data), "kyurem_white")
        self.assertEqual((fusion["action"], fusion["copies"], fusion["trade_for"]), ("review", [], []))
        self.assertFalse(fusion["teams"][0]["one_short"])

    def test_best_copy_and_investment_flags(self):
        plan = self.plan(self.row("kyogre", "2", (14, 15, 15), Shiny="Yes"),
                         self.row("kyogre", "1"), self.row("kyogre", "3", (13, 15, 15), Shiny="1"),
                         self.row("ho_oh", "4", (14, 15, 15), Favorite="True"),
                         self.row("zekrom", "5", (14, 14, 14), Shiny="TRUE"))
        copies = target(plan, "kyogre")["copies"]
        self.assertEqual([c["index"] for c in copies], ["1", "2", "3"])
        self.assertTrue(copies[0]["hundo"])
        self.assertTrue(copies[1]["good_shiny"])
        self.assertEqual(copies[2]["quality"], "replaceable")
        self.assertFalse(target(plan, "kyogre")["trade_for"])
        self.assertEqual(target(plan, "ho_oh")["action"], "replaceable")
        self.assertEqual(target(plan, "zekrom")["action"], "max")
        self.assertIn("shiny", trade.markdown(plan))

    def test_fusion_donor_cannot_also_fill_another_team_slot(self):
        data = reports()
        data["master"] = screen("master", ["kyurem_white", "reshiram", "ho_oh"])
        for count in (1, 2):
            scans = [self.row("reshiram", str(i)) for i in range(count)]
            plan = self.plan(*scans, self.row("ho_oh", "3"), screens=data)
            self.assertEqual(target(plan, "kyurem_white")["teams"][0]["one_short"], count == 2)

    def test_level_specific_functional_hundo_is_form_specific(self):
        data = reports()
        data["master-mega"] = screen("master-mega", ["kyogre_primal", "chandelure", "ho_oh"])
        plan = self.plan(self.row("kyogre", ivs=(15, 15, 14)),
                         self.row("chandelure", "2", (15, 15, 14)), screens=data)
        for sid, levels in (("kyogre", [50, 51]), ("kyogre_primal", [51]), ("chandelure", [50])):
            self.assertEqual(target(plan, sid)["copies"][0]["matches_hundo_at"], levels)
            self.assertFalse(target(plan, sid)["trade_for"])
        self.assertEqual(target(plan, "kyogre_primal")["action"], "review")
        self.assertEqual(target(plan, "kyogre")["action"], "max")

    def test_shadow_purified_and_normal_never_substitute(self):
        data = reports()
        data["master"] = screen("master", ["kyogre_shadow", "zekrom", "ho_oh", "kyogre_purified"])
        plan = self.plan(self.row("kyogre_shadow", ivs=(14, 14, 14)),
                         self.row("kyogre_purified", "2", (10, 12, 11)), screens=data)
        self.assertEqual(target(plan, "kyogre")["action"], "missing")
        self.assertEqual(target(plan, "kyogre_purified")["action"], "replaceable")
        shadow = target(plan, "kyogre_shadow")
        self.assertTrue(shadow["copies"][0]["good_shadow"])
        self.assertEqual(shadow["action"], "max")
        self.assertFalse(shadow["trade_for"])
        weak = self.plan(self.row("kyogre_shadow", ivs=(1, 2, 3)), screens=data)
        self.assertEqual(target(weak, "kyogre_shadow")["action"], "replaceable")
        self.assertFalse(target(weak, "kyogre_shadow")["trade_for"])

    def test_over_cap_and_capped_mega_scaling_are_separate(self):
        data = reports()
        data["great"] = screen("great", ["swampert", "melmetal", "azumarill"])
        data["great-mega"] = screen("great-mega", ["swampert_mega", "melmetal", "azumarill"])
        plan = self.plan(self.row("swampert", level=50), screens=data)
        normal = target(plan, "swampert", "great")
        self.assertEqual((normal["action"], normal["over_cap"]), ("over_cap", ["1"]))
        mega = target(plan, "swampert_mega", "great")
        self.assertLessEqual(mega["copies"][0]["projected_cp"], 1500)
        self.assertNotEqual(mega["action"], "max")

    def test_gl_uses_target_stats_and_reachable_evolutions(self):
        plan = self.plan(self.row("meltan", level=5),
                         self.row("azumarill", "2", (0, 15, 15), level=28))
        self.assertEqual(target(plan, "melmetal", "great")["copies"][0]["source"], "meltan")
        azu = target(plan, "azumarill", "great")
        self.assertEqual(azu["action"], "covered")
        self.assertGreaterEqual(azu["copies"][0]["stat_product_pct"], 99.5)
        self.assertFalse(azu["trade_for"])

    def test_unknown_gender_and_unresolved_scans_never_grant_ownership(self):
        data = reports()
        data["master"] = screen("master", ["gallade", "zekrom", "ho_oh"])
        plan = self.plan(self.row("ralts"), self.row("zekrom", "2", HP=10),
                         self.row("ho_oh", "3", Name="Not this form"),
                         self.row("kyogre_shadow", "4", **{"Shadow/Purified": "Purified"}), screens=data)
        self.assertEqual(len(plan["review_scans"]), 4)
        for sid in ("gallade", "zekrom", "ho_oh", "kyogre"):
            self.assertEqual(target(plan, sid)["action"], "missing")

    def test_already_maxed_and_off_pool_copies(self):
        plan = self.plan(self.row("ho_oh", level=50), self.row("pikachu", "2"),
                         self.row("machamp_shadow", "3", (0, 5, 5)))
        self.assertEqual(target(plan, "ho_oh")["action"], "maxed")
        self.assertCountEqual([c["index"] for c in plan["outside_master"]], ["2", "3"])

    def test_stable_across_reordered_csv_and_mapping_with_escaped_indices(self):
        rows = [self.row("kyogre", index) for index in ("3", "1|\n<4>", "2")]
        plan = self.plan(*rows)
        other = self.plan(*reversed(rows), screens=dict(reversed(reports().items())))
        self.assertEqual(json.dumps(plan), json.dumps(other))
        self.assertEqual(trade.markdown(plan), trade.markdown(other))
        self.assertNotIn("1|\n<4>", trade.markdown(plan))

    def test_invalid_input_and_mismatched_report_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.plan(self.row("kyogre"), self.row("ho_oh"))
        with self.assertRaisesRegex(ValueError, "No Poké"):
            trade.generate([], reports(), catalog=self.catalog)
        broken = reports()
        del broken["master"]
        with self.assertRaises(ValueError):
            self.plan(self.row("pikachu"), screens=broken)
        missing_ultra = reports()
        del missing_ultra["ultra"]
        with self.assertRaisesRegex(ValueError, "ultra"):
            self.plan(self.row("pikachu"), screens=missing_ultra)
        for patch in ({"format": "great"}, {"ruleset": "wrong"}, {"baseline": []},
                      {"box": ["unknown"]}, {"mode": "invalid"}, {"cup": "custom"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                data = reports()
                data["master"].update(patch)
                self.plan(self.row("pikachu"), screens=data)
        for score in (-1, float("nan"), 2, True):
            with self.subTest(score=score), self.assertRaises(ValueError):
                data = reports()
                data["great"]["baseline"][0]["score"] = score
                self.plan(self.row("pikachu"), screens=data)

    def test_cli_saved_reports_privacy_and_reproducible_output(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "private.csv"
            source.write_text(self.csv(self.row("ho_oh"), self.row("kyogre", "2")), encoding="utf-8-sig")
            for folder in ("run1", "run2"):
                trade.main(["--input", str(source), "--output-dir", str(root / folder), "--sample"])
            for name in ("trade-list.md", "trade-list.json"):
                path = root / "run1" / name
                self.assertEqual(path.read_bytes(), (root / "run2" / name).read_bytes())
                self.assertNotIn(str(root), path.read_text())
                self.assertEqual(path.stat().st_mode & 0o077, 0)
            plan = json.loads((root / "run1/trade-list.json").read_text())
            self.assertEqual(set(plan["reports"]), set(trade.FORMATS))
            self.assertEqual(set(plan["reports"]),
                             {"great", "great-mega", "ultra", "ultra-mega", "master", "master-mega"})
            self.assertIn("Example only", (root / "run1/trade-list.md").read_text())
            self.assertIn("| UL |", (root / "run1/trade-list.md").read_text())
            self.assertIn("| UL Mega |", (root / "run1/trade-list.md").read_text())
            self.assertTrue(target(plan, "zekrom")["teams"][0]["one_short"])
            self.assertTrue(any(row["league"] == "ultra" for row in plan["priorities"]))
            with self.assertRaisesRegex(ValueError, "already exists"):
                trade.write_reports(plan, root / "run1")
            with self.assertRaisesRegex(ValueError, "outside"):
                trade.write_reports(plan, Path(__file__).resolve().parent)

    def test_custom_report_directory_and_single_override(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "custom.csv"
            source.write_text(SAMPLE_CSV, encoding="utf-8")
            for key, value in reports().items():
                (root / (key + ".json")).write_text(json.dumps(value))
            special = root / "custom.json"
            special.write_text(json.dumps(screen("master-mega", ["lugia", "metagross", "groudon"])))
            trade.main(["--csv", str(source), "--output-dir", str(root / "result"),
                        "--reports-dir", str(root), "--master-mega", str(special)])
            plan = json.loads((root / "result/trade-list.json").read_text())
            self.assertFalse(plan["sample"])
            self.assertEqual(target(plan, "lugia")["formats"], ["master-mega"])
            self.assertEqual(target(plan, "zekrom")["formats"], ["master"])

    def test_public_fixture_reports_are_consistent_and_labelled(self):
        folder = Path(__file__).resolve().parents[1] / "examples/trade-list"
        plan = json.loads((folder / "trade-list.json").read_text(encoding="utf-8"))
        view = (folder / "trade-list.md").read_text(encoding="utf-8")
        self.assertTrue(plan["sample"])
        self.assertEqual(plan["scan_count"], len(list(read_scans(StringIO(SAMPLE_CSV)))))
        self.assertEqual(view, trade.markdown(plan))
        self.assertIn("Example only", view)
        self.assertIn("Hunt or check special access", view)
        self.assertIn("Replaceable for these Master roles", view)
        self.assertIn("Kyogre / Kyogre (Primal)", view)
        self.assertEqual(target(plan, "melmetal", "great")["trade_for"], ["melmetal", "meltan"])
        self.assertFalse(target(plan, "mew")["trade_for"])
        self.assertIn("| UL |", view)
        self.assertIn("| UL Mega |", view)
        self.assertIn("ultra", plan["reports"])
        self.assertIn("ultra-mega", plan["reports"])
        self.assertTrue(any(row["league"] == "ultra" for row in plan["priorities"]))

    def test_unsafe_second_output_is_rejected_before_writing_first(self):
        plan = self.plan(self.row("ho_oh"))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "trade-list.json").symlink_to(root / "absent")
            with self.assertRaisesRegex(ValueError, "already exists"):
                trade.write_reports(plan, root)
            self.assertFalse((root / "trade-list.md").exists())
            self.assertFalse((root / "absent").exists())

    def test_ordinary_format_and_team_contract(self):
        for team in (["kyogre", "kyogre_primal", "lugia"], ["ho_oh"] * 3,
                     ["kyogre", "lugia"], ["kyogre", "lugia", "mewtwo_mega_x"]):
            with self.subTest(team=team), self.assertRaises(ValueError):
                data = reports()
                data["master"] = screen("master", team)
                self.plan(self.row("ho_oh"), screens=data)
        for team in (["feraligatr", "swampert_mega", "registeel"],
                     ["swampert_mega", "steelix_mega", "feraligatr"]):
            with self.subTest(team=team), self.assertRaises(ValueError):
                data = reports()
                fmt = "ultra" if "steelix_mega" not in team else "ultra-mega"
                data[fmt] = screen(fmt, team)
                self.plan(self.row("feraligatr"), screens=data)

    def test_ultra_uses_2500_cap_and_keeps_great_league_separate(self):
        data = reports()
        data["great"] = screen("great", ["swampert", "melmetal", "azumarill"])
        data["ultra"] = screen("ultra", ["swampert", "feraligatr", "registeel"])
        data["ultra-mega"] = screen("ultra-mega", ["swampert_mega", "feraligatr", "registeel"])
        # Level 25 Swampert is over Great League and still legal in Ultra League.
        plan = self.plan(self.row("swampert", level=25), screens=data)
        great = target(plan, "swampert", "great")
        ultra = target(plan, "swampert", "ultra")
        self.assertEqual((great["action"], great["over_cap"]), ("over_cap", ["1"]))
        self.assertEqual(ultra["over_cap"], [])
        self.assertTrue(ultra["copies"])
        self.assertLessEqual(ultra["copies"][0]["projected_cp"], 2500)
        self.assertGreater(ultra["copies"][0]["projected_cp"], 1500)
        self.assertEqual(ultra["formats"], ["ultra"])
        self.assertNotEqual(ultra["action"], "max")
        mega = target(plan, "swampert_mega", "ultra")
        self.assertLessEqual(mega["copies"][0]["projected_cp"], 2500)
        self.assertEqual(mega["trade_for"], ["swampert"] if mega["action"] != "covered" else [])
        view = trade.markdown(plan)
        self.assertIn("UL", view)
        if ultra["action"] == "covered":
            self.assertIn("Keep for UL", view)
        over = self.plan(self.row("swampert", level=50), screens=data)
        self.assertEqual(target(over, "swampert", "ultra")["action"], "over_cap")
        self.assertEqual(target(over, "swampert", "ultra")["over_cap"], ["1"])

    def test_ultra_only_form_is_not_treated_as_unneeded(self):
        plan = self.plan(self.row("pikachu"))
        feraligatr = target(plan, "feraligatr", "ultra")
        self.assertEqual(feraligatr["action"], "missing")
        self.assertEqual(feraligatr["formats"], ["ultra", "ultra-mega"])
        self.assertEqual(feraligatr["trade_for"], ["feraligatr"])
        self.assertNotIn("feraligatr", {row["species_id"] for row in plan["priorities"]
                                       if row["league"] in ("great", "master")})
        self.assertIn("feraligatr", trade.markdown(plan))
