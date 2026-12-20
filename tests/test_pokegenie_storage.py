import csv
from datetime import date
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from countercurrent.catalog import Catalog, battle_stats
from countercurrent.experiment_cache import ExperimentCache, canonical
from countercurrent.pokegenie_storage import Projections, private_path, read_scans
from countercurrent.storage_actions import analyze, finalize_distinct, search_groups
from countercurrent.storage_matchups import Matchups


class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season="daydream-destinations")
        cls.projections = Projections(cls.catalog)
        cls.empty = Matchups(cls.projections, [], date(2026, 12, 8))

    def scans(self, *specs):
        stream = StringIO()
        columns = (
            "Index", "Name", "Form", "Pokemon", "Gender", "CP", "HP", "Atk IV",
            "Def IV", "Sta IV", "Level Min", "Level Max", "Name (G)", "Catch Date",
            "Quick Move", "Charge Move", "Shadow/Purified", "Favorite",
        )
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for i, spec in enumerate(specs, 1):
            sid, ivs, level = spec
            record = self.catalog.species[sid]
            stats = battle_stats(record, ivs, level, self.projections.cpms)
            writer.writerow(dict(zip(columns, (
                i, record["speciesName"], "", record["dex"], "", stats.cp, stats.hp,
                *ivs, level - .5, level, "A different evolved name", "2026-11-25",
                "A fast move", "A charged move", "", "False",
            ))))
        stream.seek(0)
        return list(read_scans(stream))

    def test_sex_dependent_evolutions_and_exported_forms(self):
        for sid, gender, allowed, blocked in (
            ("lechonk", "female", "oinkologne_female", "oinkologne"),
            ("lechonk", "male", "oinkologne", "oinkologne_female"),
            ("espurr", "female", "meowstic_female", "meowstic"),
            ("basculin", "male", "basculegion_male", "basculegion_female"),
            ("snorunt", "male", "glalie", "froslass"),
            ("kirlia", "female", "gardevoir", "gallade"),
        ):
            with self.subTest(species=sid, gender=gender):
                reachable, issues = self.projections.reachable(sid, gender, (1, 2, 3))
                self.assertIn(allowed, reachable)
                self.assertNotIn(blocked, reachable)
                self.assertFalse(issues)
        female, male = self.scans(("oinkologne_female", (1, 2, 3), 12),
                                  ("oinkologne", (1, 2, 3), 12))
        for scan, form, sid in ((female, "Female", "oinkologne_female"),
                                (male, "Male", "oinkologne")):
            scan = replace(scan, raw={**scan.raw, "Name": "Oinkologne", "Form": form, "Gender": form})
            self.assertEqual(self.projections.identify(scan), sid)

    def test_branching_gender_mega_and_status(self):
        p = self.projections
        sites, issues = p.reachable("ralts", "male", (1, 2, 3))
        self.assertFalse(issues)
        self.assertTrue({"ralts", "kirlia", "gallade", "gardevoir", "gallade_mega"} <= set(sites))
        self.assertNotIn("gallade", p.reachable("ralts", "female", (1, 2, 3))[0])
        self.assertEqual(set(p.reachable("espurr", "female", (1, 2, 3))[0]),
                         {"espurr", "meowstic_female"})
        self.assertNotIn("charizard_mega_x_purified", p.reachable("charizard", None, (1, 2, 3))[0])
        self.assertIn("charizard_mega_x_purified",
                      p.reachable("charizard_purified", None, (1, 2, 3))[0])

    def test_exact_projection_ignores_league_name_and_reconciles_range(self):
        scan, = self.scans(("charmander", (0, 13, 15), 12))
        sid, levels, builds, issues = self.projections.project(scan)
        self.assertEqual((sid, levels, issues), ("charmander", (12,), ()))
        build = next(b for b in builds if b["species_id"] == "charizard"
                     and b["league"] == "Great League" and b["max_level"] == 50)
        stats = build["stats"]
        self.assertEqual(stats, battle_stats(self.catalog.species["charizard"], scan.ivs,
                                              stats.level, self.projections.cpms))
        self.assertLessEqual(stats.cp, 1500)
        self.assertGreater(battle_stats(self.catalog.species["charizard"], scan.ivs,
                                        stats.level + .5, self.projections.cpms).cp, 1500)

    def test_cp_uses_unrounded_stamina_while_battle_hp_floors(self):
        # Level 45 Azumarill has 195.671997... stamina. Using battle HP
        # in the CP product would give 1487 instead of the observed 1490.
        csv_text = (
            "\ufeff Index ,Name,Pokemon,CP,HP,Atk IV,Def IV,Sta IV,Level Min,Level Max\n"
            "1,Azumarill,184,1490,195,0,15,15,44.5,45.5\n"
        )
        scan, = read_scans(StringIO(csv_text))
        sid, levels, _, issues = self.projections.project(scan, leagues=())
        self.assertEqual((sid, levels, issues), ("azumarill", (45,), ()))
        stats = self.projections.best(sid, scan.ivs, "Great League", 50, 1)
        self.assertEqual((stats.level, stats.cp, stats.hp), (45.5, 1499, 196))

    def test_csv_form_spellings_and_numeric_or_named_status(self):
        columns = ("Index", "Name", "Form", "Pokemon", "Gender", "Shadow/Purified",
                   "CP", "HP", "Atk IV", "Def IV", "Sta IV", "Level Min", "Level Max")
        cases = (
            ("vulpix_alolan_shadow", "Vulpix", "Alola", "", "1"),
            ("vulpix_alolan_purified", "Alolan Vulpix", "Alolan", "", "2"),
            ("zigzagoon_galarian", "Galarian Zigzagoon", "Galar", "", "Normal"),
            ("qwilfish_hisuian", "Qwilfish", "Hisui", "", "0"),
            ("wooper_paldean", "Paldean Wooper", "", "", ""),
            ("tauros_blaze", "Tauros", "Paldean Blaze Breed", "M", ""),
            ("darmanitan_standard", "Darmanitan", "Standard", "", ""),
            ("darmanitan_galarian_zen", "Darmanitan", "Galarian Zen Mode", "", ""),
            ("charizard_mega_x", "Mega Charizard X", "Mega X", "", ""),
            ("charizard_mega_y_purified", "Charizard", "Purified Mega Y", "", "2"),
            ("kyogre_primal", "Primal Kyogre", "", "", "0"),
            ("groudon_primal_purified", "Groudon", "Primal", "", "Purified"),
            ("zacian_crowned_sword", "Zacian", "Crowned Sword", "", ""),
            ("zamazenta_crowned_shield", "Crowned Shield Zamazenta", "", "", ""),
            ("necrozma_dawn_wings", "Necrozma (Dawn Wings)", "Dawn Wings", "", ""),
            ("necrozma_dusk_mane", "Necrozma", "Dusk Mane", "", ""),
            ("dialga_origin", "Dialga (Origin Forme)", "", "", ""),
            ("landorus_therian", "Landorus", "Therian Forme", "", ""),
            ("giratina_altered_shadow", "Shadow Giratina (Altered Forme)", "", "", ""),
            ("nidoran_female_shadow", "Nidoran♀ (Shadow)", "♀", "F", ""),
            ("oinkologne_female", "Oinkologne", "", "Female", ""),
        )
        raw = StringIO()
        writer = csv.writer(raw)
        writer.writerow(columns)
        for i, (sid, name, form, gender, status) in enumerate(cases):
            record = self.catalog.species[sid]
            stats = battle_stats(record, (4, 5, 6), 25, self.projections.cpms)
            writer.writerow((i, name, form, record["dex"], gender, status,
                             stats.cp, stats.hp, 4, 5, 6, 24.5, 25.5))
        raw.seek(0)
        for scan, (sid, *_) in zip(read_scans(raw), cases, strict=True):
            with self.subTest(sid=sid):
                actual, levels, _, _ = self.projections.project(scan, leagues=())
                self.assertEqual((actual, levels), (sid, (25,)))

    def test_ambiguous_or_conflicting_identity_is_not_guessed(self):
        cases = (
            ("charizard", "Mega Charizard", "", "", ""),
            ("charizard", "Charizard (Mega X)", "Mega Y", "", ""),
            ("charizard", "Shadow Charizard", "Purified", "", ""),
            ("charizard", "Charizard", "Shadow", "", "0"),
            ("wooper", "Wooper (Paldean)", "Johtonian", "", ""),
            ("tauros", "Tauros", "Paldean", "", ""),
            ("necrozma", "Necrozma (Dawn Wings)", "Dusk Mane", "", ""),
            ("nidoran_female", "Nidoran♂", "", "", ""),
            ("meowstic", "Meowstic (Female)", "", "M", ""),
        )
        for species, name, form, gender, status in cases:
            with self.subTest(name=name, form=form, gender=gender, status=status):
                scan, = self.scans((species, (1, 2, 3), 25))
                raw = dict(scan.raw, Name=name, Form=form, Gender=gender,
                           **{"Shadow/Purified": status})
                self.assertIsNone(self.projections.identify(replace(scan, raw=raw)))

    def test_every_exact_catalog_label_round_trips(self):
        for sid, record in self.catalog.species.items():
            with self.subTest(sid=sid):
                scan, = self.scans((sid, (1, 2, 3), 25))
                self.assertEqual(self.projections.identify(scan), sid)

    def test_duplicate_csv_headers_are_rejected_after_normalization(self):
        csv_text = ("Index,Name,Pokemon,CP,HP,Atk IV,Def IV,Sta IV,Level Min,Level Max, CP \n"
                    "1,Azumarill,184,1490,195,0,15,15,45,45,1490\n")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            list(read_scans(StringIO(csv_text)))

    def test_duplicate_protection_and_search_collision(self):
        scans = self.scans(("magikarp", (1, 2, 3), 10), ("magikarp", (1, 2, 3), 10),
                           ("magikarp", (0, 0, 0), 10), ("magikarp", (15, 15, 15), 10))
        rows = analyze(scans, self.projections, self.empty, {})
        self.assertEqual([row["action"] for row in rows], ["keep"] * 4)
        rows[1].update(action="transfer", league_tag=None)
        searches = search_groups(scans, rows, "Bozo")
        self.assertEqual(set(searches["collision_indices"]), {"1", "2"})
        self.assertTrue(all(group["action"] != "transfer" for group in searches["groups"]))

    def test_protected_copy_is_keep_without_league_call(self):
        scan, = self.scans(("garchomp", (15, 15, 15), 50))
        row, = analyze([scan], self.projections, self.empty, {"1": ["Great League"]})
        self.assertEqual((row["action"], row["league_tag"]), ("keep", None))

    def test_real_panel_reports_duel_and_damage_comparisons(self):
        panel = {"name": "Fixture", "source": "Synthetic unit test",
                 "observed_from": "2026-12-01", "observed_through": "2026-12-02",
                 "ruleset_id": "ordinary_great_1500_v1",
                 "opponents": [{"species_id": "caterpie", "ivs": [0, 0, 0], "level": 50,
                                "fast_move": "BUG_BITE", "charged_moves": ["STRUGGLE"]}]}
        matchups = Matchups(self.projections, [panel], date(2026, 12, 8))
        stats = self.projections.reference("talonflame", "Great League", 50)
        result = matchups.assess(stats, 50, matchups.panels[0])
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(len(result["wins"]), 6)
        self.assertEqual(result["breakpoints"][0]["opponent"], "caterpie")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "storage.sqlite"
            disk = ExperimentCache(path)
            try:
                first = Matchups(self.projections, [panel], date(2026, 12, 8), disk_cache=disk)
                self.assertEqual(canonical(first.assess(stats, 50, first.panels[0])), canonical(result))
                second = Matchups(self.projections, [panel], date(2026, 12, 8), disk_cache=disk)
                self.assertEqual(canonical(second.assess(stats, 50, second.panels[0])), canonical(result))
                self.assertEqual((disk.hits, disk.misses), (2, 2))
            finally:
                disk.close()

    def test_multiple_protected_copies_and_meaningful_wins_are_retained(self):
        scans = self.scans(("altaria", (0, 14, 15), 12), ("altaria", (0, 15, 14), 12),
                           ("altaria", (4, 13, 13), 12), ("altaria", (3, 14, 13), 12))

        scans = [replace(scan, raw=dict(scan.raw, **{"Rank % (G)": rank})) for scan, rank in zip(
            scans, ("100.00%", "99.95%", "98.00%", "99.70%"), strict=True)]

        def row(scan, s_rank, cells, cp):
            return {"index": scan.index, "species_id": "altaria", "ivs": scan.ivs,
                    "absolute_keep": False, "s_rank": s_rank, "action": "keep", "issues": [],
                    "league_tag": "Great League", "scan_levels": (12,), "reason": "qualified",
                    "builds": [{"species_id": "altaria", "league": "Great League", "s_rank": s_rank,
                                "max_level": 50, "stats": {"cp": cp}, "scan_levels": [12],
                                "matchups": [{"status": "qualified", "panel": "open", "wins": cells,
                                              "possible_wins": cells, "unresolved_cells": 0}]}]}
        a, b, c = (0, 0, 0), (1, 0, 0), (2, 0, 0)
        rows = [row(scans[0], True, [a, b], 1500), row(scans[1], True, [a, b], 1499),
                row(scans[2], False, [a, c], 1497), row(scans[3], True, [c], 1498)]
        finalize_distinct(scans, rows)
        self.assertEqual([r["action"] for r in rows], ["keep"] * 4)
        self.assertTrue(rows[2]["borderline"])
        self.assertIn("Repeatable meaningful win", rows[2]["reason"])

    def test_transfer_audit_respects_each_exported_league_and_form(self):
        from countercurrent.storage_actions import audit_retention

        scans = self.scans(*(('altaria', (1, 2, i), 12) for i in range(7)))
        columns = ({"Rank % (G)": "94%", "Rank % (U)": "97%"},
                   {"Rank % (G)": "98%"}, {"Rank % (U)": "99.49%"},
                   {"Rank % (L)": "99.1%"}, {"Rank % (L)": "99.50%", "Shadow/Purified": "Shadow"},
                   {"Stat Product (U)": "99.50%"}, {"Rank % (G)": "91%"})
        scans = [replace(s, raw={**s.raw, **raw}) for s, raw in zip(scans, columns, strict=True)]
        rows = [{"index": s.index, "species_id": "altaria", "scan_levels": s.levels,
                 "action": "transfer", "league_tag": None, "reason": "Cup role"}
                for s in scans]
        rows[0].update(action="keep", league_tag="Great League")
        audit_retention(scans, rows)
        self.assertEqual([r["action"] for r in rows], ["keep"] * 6 + ["transfer"])
        self.assertIn("exceeds an assigned copy", rows[1]["reason"])
        self.assertIn("Ultra League rank", rows[2]["reason"])
        self.assertIn("Little League rank", rows[3]["reason"])
        self.assertIn("S-rank protection", rows[4]["reason"])
        self.assertIn("S-rank protection", rows[5]["reason"])
        self.assertEqual(sum(r["borderline"] for r in rows), 5)

    def test_transfer_requires_one_better_comparable_copy(self):
        from countercurrent.storage_actions import finalize_simple_decisions

        scans = self.scans(("altaria", (1, 2, 3), 12), ("altaria", (1, 2, 4), 12))
        scans = [replace(scan, raw={**scan.raw, "Rank % (G)": rank})
                 for scan, rank in zip(scans, ("95%", "96%"), strict=True)]
        wins = [(0, 0, 0), (0, 0, 1)]

        def row(scan, action, cells):
            return {"index": scan.index, "species_id": "altaria", "ivs": scan.ivs,
                    "scan_levels": scan.levels, "issues": [], "action": action,
                    "builds": [{"stats": {"level": 12, "cp": 1499}, "species_id": "altaria",
                                "league": "Great League", "s_rank": False, "scan_levels": scan.levels,
                                "matchups": [{"panel": "open", "wins": cells, "possible_wins": cells,
                                              "robust_wins": cells, "robust_reference_wins": wins}]}]}
        rows = [row(scans[0], "transfer", wins), row(scans[1], "keep", wins)]
        finalize_simple_decisions(scans, rows)
        self.assertEqual(rows[0]["action"], "transfer")
        self.assertEqual(rows[0]["transfer_audit"][0]["replacement_index"], "2")
        for replacement_wins, expected in (([], "keep"),
                                           (wins + [(1, 0, 0), (1, 0, 1)], "transfer")):
            rows = [row(scans[0], "transfer", wins), row(scans[1], "keep", replacement_wins)]
            finalize_simple_decisions(scans, rows)
            self.assertEqual(rows[0]["action"], expected)

    def test_grouped_output_verifies_source_and_shows_only_keep_or_transfer(self):
        from countercurrent.storage_actions import grouped_decisions, scan_identity, REVIEW_TAG

        scans = self.scans(("altaria", (1, 2, 3), 12), ("altaria", (1, 2, 4), 12),
                           ("altaria", (1, 2, 5), 12))
        rows = [{**scan_identity(scan), "index": scan.index, "action": "keep",
                 "league_tag": REVIEW_TAG, "reason": "Unresolved comparison"} for scan in scans]
        rows[2].update(action="transfer", league_tag=None, reason="Equivalent copy")
        report = grouped_decisions(scans, rows)
        self.assertIn("2 keep, 1 transfer", report)
        self.assertIn("Altaria: keep 1/2/3", report)
        self.assertIn("; keep 1/2/4", report)
        self.assertIn("unless you have a reason to keep it", report)
        for key, bad in (("ivs", (1, 2, 6)), ("cp", -1), ("form", "incorrect"),
                         ("shadow_or_purified", "Shadow"), ("name", "different"),
                         ("exported_ranks", {})):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "do not match"):
                grouped_decisions(scans, [{**rows[0], key: bad}, *rows[1:]])
        with self.assertRaisesRegex(ValueError, "do not match"):
            grouped_decisions(scans, rows[:2])

    def test_no_panel_win_does_not_extinguish_a_species(self):
        scan, = self.scans(("altaria", (1, 14, 15), 12))
        row = {"index": scan.index, "species_id": "altaria", "ivs": scan.ivs,
               "absolute_keep": False, "action": "keep", "issues": [],
               "league_tag": "PvP Review", "scan_levels": (12,), "reason": "",
               "builds": [{"species_id": "altaria", "league": "Great League", "s_rank": False,
                           "max_level": 50, "stats": {"cp": 1498}, "scan_levels": [12],
                           "matchups": [{"status": "no_panel_win", "panel": "open", "wins": [],
                                         "possible_wins": [], "unresolved_cells": 0}]}],
               "s_rank": False}
        finalize_distinct([scan], [row])
        self.assertEqual(row["action"], "keep")

    def test_season_panels_load_all_core_scopes_and_reviewed_cup(self):
        from countercurrent.storage_panels import season29_panels

        day = date(2026, 12, 8)
        declared = season29_panels(self.projections, day)
        panels = Matchups(self.projections, declared, day).panels
        self.assertEqual({p.league for p in panels},
                         {"Great League", "Ultra League", "Master League", "Little League"})
        self.assertIn("2026-go-laic", {p.name for p in panels})
        self.assertTrue(all(p.observed_through <= day and p.opponents for p in panels))

    def test_unassessed_mega_is_missing_coverage(self):
        from countercurrent.storage_actions import score_builds

        panel = {"name": "Open only", "source": "Synthetic unit test",
                 "observed_from": "2026-12-01", "observed_through": "2026-12-01",
                 "ruleset_id": "ordinary_great_1500_v1",
                 "opponents": [{"species_id": "caterpie", "ivs": [0, 0, 0], "level": 40,
                                "fast_move": "BUG_BITE", "charged_moves": ["STRUGGLE"]}]}
        matchups = Matchups(self.projections, [panel], date(2026, 12, 8))
        stats = self.projections.best("altaria_mega", (1, 14, 15), "Great League", 50, 1)
        builds = [{"league": "Great League", "stats": stats, "max_level": 50, "s_rank": False}]
        score_builds(builds, matchups)
        self.assertTrue(builds[0]["coverage_missing"])
        self.assertFalse(builds[0]["matchups"])

    def test_numeric_status_gender_symbol_and_exported_little_s_rank(self):
        scan, = self.scans(("nidoran_male", (1, 2, 3), 10))
        scan = replace(scan, raw=dict(scan.raw, Name="Nidoran♂", **{"Shadow/Purified": "1"}))
        self.assertEqual(self.projections.identify(scan), "nidoran_male_shadow")
        self.assertEqual(self.projections.identify(replace(scan, raw=dict(
            scan.raw, **{"Shadow/Purified": "2"}))), "nidoran_male_purified")
        original, duplicate = self.scans(("magikarp", (1, 2, 3), 10), ("magikarp", (1, 2, 3), 10))
        duplicate = replace(duplicate, raw=dict(duplicate.raw, **{
            "Stat Product (L)": "99.50%", "Rank % (G)": "100.00%", "Name (L)": "Gyarados",
        }))
        rows = analyze([original, duplicate], self.projections, self.empty, {})
        self.assertTrue(rows[1]["exported_s_rank"])
        self.assertEqual(rows[1]["action"], "keep")
        self.assertFalse(replace(duplicate, raw={"Stat Product (L)": "99.49%"}).exported_s_rank)

    def test_name_preserves_shadow_and_purified_with_blank_or_missing_status(self):
        for sid in ("machamp_shadow", "machamp_purified", "vulpix_alolan_shadow", "vulpix_alolan_purified"):
            scan, = self.scans((sid, (4, 5, 6), 25))
            for status in ("", None):
                with self.subTest(sid=sid, status=status):
                    raw = dict(scan.raw)
                    if status is None:
                        del raw["Shadow/Purified"]
                    self.assertEqual(self.projections.identify(replace(scan, raw=raw)), sid)

    def test_name_and_status_must_agree_before_storage_decisions(self):
        scan, = self.scans(("machamp", (4, 5, 6), 25))
        for suffix, matching, opposite in (("Shadow", "1", "Purified"), ("Purified", "2", "Shadow")):
            named = {**scan.raw, "Name": f"Machamp ({suffix.upper()})"}
            for status in (matching, suffix):
                with self.subTest(suffix=suffix, status=status):
                    entry = replace(scan, raw={**named, "Shadow/Purified": status})
                    self.assertEqual(self.projections.identify(entry), f"machamp_{suffix.lower()}")
            for status in (opposite, "0", "Normal"):
                with self.subTest(suffix=suffix, status=status):
                    entry = replace(scan, raw={**named, "Shadow/Purified": status})
                    row, = analyze([entry], self.projections, self.empty, {})
                    self.assertIsNone(row["species_id"])
                    self.assertEqual((row["action"], row["league_tag"]), ("keep", "PvP Review"))

    def test_normal_copy_cannot_replace_a_shadow_in_transfer_search(self):
        scans = list(read_scans(StringIO(
            "Index,Name,Pokemon,CP,HP,Atk IV,Def IV,Sta IV,Level Min,Level Max\n"
            "1,Machamp,68,1032,102,4,5,6,12.5,13\n"
            "2,Machamp (Shadow),68,952,98,4,5,6,11.5,12\n")))
        panels = [{"name": ruleset, "ruleset_id": ruleset, "source": "Synthetic unit test",
                   "observed_from": "2026-12-01", "observed_through": "2026-12-02",
                   "opponents": [{"species_id": "caterpie", "ivs": [0, 0, 0], "level": 50,
                                  "fast_move": "BUG_BITE", "charged_moves": ["STRUGGLE"]}]}
                  for ruleset in ("ordinary_great_1500_v1", "ordinary_ultra_2500_v1")]
        matchups = Matchups(self.projections, panels, date(2026, 12, 8), excluded_leagues=("Master League",))
        rows = analyze(scans, self.projections, matchups, {})
        self.assertEqual([(r["species_id"], r["action"]) for r in rows],
                         [("machamp", "keep"), ("machamp_shadow", "keep")])
        searches = search_groups(scans, rows, "Example")
        self.assertFalse(any(group["action"] == "transfer" for group in searches["groups"]))
        self.assertIsNone(searches["manual_transfer_group"])

    def test_dynamic_storage_uses_fixed_form_aware_duels(self):
        from unittest.mock import patch
        from countercurrent.form_duel import run_battle
        from research_engine.ordinary_team_battle import DEFAULT_OPPONENT

        matchups = self.empty
        own_stats = self.projections.reference("mimikyu", "Great League", 50)
        other_stats = self.projections.reference("altaria", "Great League", 50)
        own = matchups.fighter(own_stats, "SHADOW_CLAW", ("SHADOW_SNEAK", "PLAY_ROUGH"),
                               "Great League")
        foe = matchups.fighter(other_stats, "DRAGON_BREATH", ("SKY_ATTACK", "MOONBLAST"),
                               "Great League")
        self.assertIsNotNone(own.form_member)
        with patch("countercurrent.form_duel.run_battle", wraps=run_battle) as driver:
            cells = matchups.trajectories(own, foe, True)
        self.assertEqual(len(cells), 6)
        self.assertTrue(all(outcome != "unknown" for _, _, outcome in cells))
        for call in driver.call_args_list:
            self.assertFalse(call.kwargs["_exhaustive_duel"])
            self.assertEqual(call.kwargs["policy_a"], DEFAULT_OPPONENT)

    def test_ultra_cp_tiebreaker_matches_great(self):
        from countercurrent.storage_actions import nice_cp

        for cap, league in ((1500, "Great League"), (2500, "Ultra League")):
            self.assertEqual([nice_cp(cap - delta, league) for delta in range(4)], [0, -1, -2, -3])

    def test_meaningful_win_hp_energy_and_shield_boundary(self):
        from types import SimpleNamespace
        from countercurrent.storage_matchups import meaningful_win

        result = SimpleNamespace(reason="faint", winner="a", hp_a=3, energy_a=7, shields_a=0)
        self.assertFalse(meaningful_win(result))
        for field, value in (("hp_a", 4), ("energy_a", 8), ("shields_a", 1)):
            self.assertTrue(meaningful_win(SimpleNamespace(**(vars(result) | {field: value}))))

    def test_marginal_win_is_redundant_but_ready_copy_can_need_a_bridge(self):
        scans = self.scans(("altaria", (1, 2, 3), 42), ("altaria", (0, 14, 15), 12),
                           ("altaria", (2, 3, 4), 12))
        base = [(0, 0, seed) for seed in (0, 1)]
        extra = [(1, 0, seed) for seed in (0, 1)]

        def row(scan, wins, strong, level, s_rank=False):
            return {"index": scan.index, "species_id": "altaria", "ivs": scan.ivs,
                    "absolute_keep": False, "s_rank": s_rank, "action": "keep", "issues": (),
                    "league_tag": "Great League", "scan_levels": (max(scan.levels),),
                    "builds": [{"species_id": "altaria", "league": "Great League", "s_rank": s_rank,
                                "stats": {"cp": 1499, "level": level}, "scan_levels": [max(scan.levels)],
                                "matchups": [{"panel": "open", "wins": wins, "robust_wins": strong,
                                              "robust_reference_wins": base, "possible_wins": wins}]}]}

        rows = [row(scans[0], base, base, 42), row(scans[1], base, base, 42, True),
                row(scans[2], base + extra, base, 42)]
        finalize_distinct(scans, rows)
        self.assertEqual([r["action"] for r in rows], ["keep", "keep", "transfer"])
        rows = [row(scans[0], base, base, 42), row(scans[1], base + extra, base + extra, 42, True)]
        finalize_distinct(scans[:2], rows)
        self.assertEqual([r["action"] for r in rows], ["conditional_keep", "keep"])
        self.assertIn("row 2 at L42", rows[0]["reason"])
        self.assertIn("40 standard XL", rows[0]["reason"])

    def test_ignore_master_has_no_master_slots_or_tags(self):
        from countercurrent.storage_actions import score_builds
        stats = self.projections.reference("altaria", "Master League", 50)
        ignored = Matchups(self.projections, [], date(2026, 12, 8),
                           excluded_leagues=("Master League",))
        builds = [{"league": "Master League", "stats": stats, "max_level": 50}]
        self.assertEqual(score_builds(builds, ignored), ([], set()))
        self.assertTrue(builds[0]["decision_excluded"])

    def test_ties_use_rank_then_level_then_cp_in_either_input_order(self):
        from countercurrent.storage_actions import league_tiebreak
        original, = self.scans(("altaria", (1, 2, 3), 12))
        def scan(index, cp, level, rank):
            return replace(original, index=index, cp=cp, levels=(level,), raw=dict(
                original.raw, **{"Rank % (G)": rank, "Rank % (U)": rank}))
        scans = [
            scan("1", 1500, 48, "97.00%"), scan("2", 1490, 42, "99.00%"),
            scan("3", 1500, 41, "99.00%"), scan("4", 1499, 42, "99.00%")
        ]
        expected = ["4", "2", "3", "1"]
        for league in ("Great League", "Ultra League"):
            self.assertEqual([s.index for s in sorted(
                scans, key=lambda s: league_tiebreak(s, s.levels, league), reverse=True)], expected)
        def row(s):
            wins = [(0, 0, seed) for seed in (0, 1)]
            return {"index": s.index, "species_id": "altaria", "ivs": s.ivs,
                    "absolute_keep": False, "s_rank": False, "action": "keep", "issues": (),
                    "league_tag": "Great League", "scan_levels": s.levels,
                    "builds": [{"species_id": "altaria", "league": "Great League", "s_rank": False,
                                "stats": {"cp": 1499, "level": 50}, "scan_levels": s.levels,
                                "matchups": [{"panel": "open", "wins": wins, "robust_wins": wins,
                                              "robust_reference_wins": wins, "possible_wins": wins}]}]}
        for ordered in (scans, list(reversed(scans))):
            rows = [row(s) for s in ordered]
            finalize_distinct(ordered, rows)
            self.assertEqual([x["index"] for x in rows if x["action"] == "keep"], ["4"])
            for dropped in (x for x in rows if x["action"] == "transfer"):
                self.assertEqual(dropped["transfer_audit"][0]["replacement_index"], "4")

    def test_second_slot_ignores_wins_already_covered_by_the_first(self):
        original, = self.scans(("altaria", (1, 2, 3), 12))
        scans = [replace(original, index=str(i), raw=dict(original.raw, **{"Rank % (G)": str(rank)}))
                 for i, rank in enumerate((100, 99, 97), start=1)]
        def row(scan, opponents, locked=False):
            wins = [(i, 0, seed) for i in opponents for seed in (0, 1)]
            return {"index": scan.index, "species_id": "altaria", "ivs": scan.ivs,
                    "absolute_keep": locked, "s_rank": False, "action": "keep", "issues": (),
                    "league_tag": "Great League", "scan_levels": (12,),
                    "builds": [{"species_id": "altaria", "league": "Great League", "s_rank": False,
                                "stats": {"cp": 1499, "level": 50}, "scan_levels": [12],
                                "matchups": [{"panel": "open", "wins": wins, "robust_wins": wins,
                                              "robust_reference_wins": wins, "possible_wins": wins}]}]}
        rows = [row(scans[0], [0, 1], True), row(scans[1], [0, 2]), row(scans[2], [0, 1, 2])]
        finalize_distinct(scans, rows)
        self.assertEqual(rows[1]["tested_slots"][0]["slot"], "secondary")
        self.assertTrue(rows[2]["borderline"])
        self.assertIn("Repeatable meaningful win", rows[2]["reason"])

    def test_rejects_checkout_paths(self):
        with self.assertRaises(ValueError):
            private_path("private/export.csv")
