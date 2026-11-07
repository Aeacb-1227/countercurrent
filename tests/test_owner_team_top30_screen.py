"""Small regression tests for the disclosed owner-team 1v1 meta screen."""
from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import modeled_member, parse_team
from countercurrent.rulesets import ruleset_preflight
from scripts.owner_team_top30_screen import (
    DEFAULT_TEAM, META_CSV, RULESET_INPUT, duel, render, screen, solo_side, top_opponents,
    load_opponent_kits, render_variants, source_first_build,
)


class OwnerTeamTop30ScreenTests(unittest.TestCase):
    def test_current_snapshot_selects_top_30_of_2000_plus_meta_only(self):
        result = top_opponents(META_CSV)
        self.assertEqual(len(result), 30)
        self.assertEqual(result[:3], [("mimikyu", 46), ("azumarill", 35),
                                       ("cramorant", 33)])
        self.assertIn(("marowak", 18), result)
        self.assertEqual(len(set(name for name, _ in result)), 30)
        self.assertEqual([n for _, n in result], sorted((n for _, n in result), reverse=True))

    def test_usage_slice_not_leads_and_stable_at_cutoff(self):
        header = "source,league,cup,rating_floor,section,pokemon,value,value_kind\n"
        prefix = "GO Battle Log,great,Mega,2000,meta,"
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "meta.csv"
            path.write_text(header + prefix + "a,5,count\n" +
                            prefix + "b,5,count\n" +
                            prefix + "c,4,count\n" +
                            "GO Battle Log,great,Mega,2000,lead,d,99,count\n" +
                            "GO Battle Log,great,Mega,0,meta,e,99,count\n",
                            encoding="utf-8")
            self.assertEqual(top_opponents(path, 2), [("a", 5), ("b", 5)])

    def test_exact_iv_loadouts_and_native_battle_with_only_one_living_member(self):
        catalog = Catalog.pinned()
        team = parse_team(catalog, DEFAULT_TEAM)
        self.assertEqual([p.ivs for p in team],
                         [(0, 9, 4), (10, 14, 15), (2, 11, 0)])
        self.assertEqual(set(team[2].charged_moves),
                         {"DOUBLE_IRON_BASH", "DYNAMIC_PUNCH"})
        cpms = load_reference_cpm()
        ruleset = ruleset_preflight(RULESET_INPUT, catalog=catalog)
        member = modeled_member(catalog, team[0], cpms, ruleset=ruleset)
        self.assertEqual(len(solo_side(member, 0).remaining), 1)
        self.assertEqual(len(solo_side(member, 2).remaining), 1)
        self.assertEqual(solo_side(member, 2).shields, 2)
        enemy = source_first_build(catalog, "azumarill")
        result = duel(catalog, team[0], enemy, cpms, ruleset, 1)
        self.assertEqual(len(result), 2)
        self.assertTrue(set(result) <= set("WLD?"))

    def test_report_does_not_rank_unknown_outcomes_as_losses(self):
        def row(name, state, usage):
            cells = tuple((state, state, state) for _ in (0, 1, 2))
            return {"pokemon": name, "usage": usage, "cells": cells,
                    "counts": Counter(state * 9)}
        output = render([row("hard", "LL", 9), row("unknown", "??", 20),
                         row("easy", "WW", 5)])
        self.assertIn("1. hard: 0 W / 18 L / 0 D", output)
        self.assertNotIn(". unknown:", output)
        self.assertIn("Unranked: 1", output)

    def test_explicit_kits_preserve_dunsparce_fast_move_variants(self):
        catalog = Catalog.pinned()
        team = parse_team(catalog, DEFAULT_TEAM)
        path = META_CSV.parent.parent / "research" / "great_mega_2026_11_06_opponent_kits.json"
        opponents = top_opponents(META_CSV)
        kits = load_opponent_kits(catalog, path, opponents)
        self.assertEqual({b.fast_move for b in kits["dunsparce"]}, {"ROLLOUT", "BITE", "ASTONISH"})
        rows = screen(catalog, team, [("dunsparce", 19)], opponent_kits=kits)
        self.assertEqual(len(rows), 3)
        self.assertEqual({sum(r["counts"].values()) for r in rows}, {18})
        output = render_variants(rows)
        for b in kits["dunsparce"]:
            self.assertIn(b.fast_move, output)
        self.assertIn("across 3 kit(s)", output)

    def test_exact_kit_file_rejects_missing_and_duplicate_builds(self):
        catalog = Catalog.pinned()
        b = {"fast_move": "BITE", "charged_moves": ["DRILL_RUN", "ROCK_SLIDE"]}
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "kits.json"
            path.write_text(json.dumps({"schema_version": 1, "opponents": {}}))
            with self.assertRaisesRegex(ValueError, "Missing"):
                load_opponent_kits(catalog, path, [("dunsparce", 19)])
            payload = {"schema_version": 1, "opponents": {
                "dunsparce": [b, {**b, "charged_moves": list(reversed(b["charged_moves"]))}],
            }}
            path.write_text(json.dumps(payload))
            with self.assertRaisesRegex(ValueError, "Repeated equivalent"):
                load_opponent_kits(catalog, path, [("dunsparce", 19)])


if __name__ == "__main__":
    unittest.main()
