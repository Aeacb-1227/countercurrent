import json
import unittest
from pathlib import Path

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.cup_config import load_cup
from countercurrent.laic_field import load_web_teams

ROOT = Path(__file__).resolve().parents[1]


class LaicWebTeamTests(unittest.TestCase):
    def test_published_moves_resolve_and_cramorant_is_not_scored(self):
        catalog = Catalog.pinned()
        cup = load_cup(ROOT / "data/cups/2026-go-laic.json")
        ready, skipped = load_web_teams(
            catalog, load_reference_cpm(), cup, ROOT / "docs/laic_2026_web_teams.json",
        )
        self.assertEqual(len(ready), 9)
        self.assertEqual([row["id"] for row in skipped], ["doctor-5"])
        payload = json.loads((ROOT / "docs/laic_2026_web_teams.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["sources_checked"][1]["credibility"], "absent")


if __name__ == "__main__":
    unittest.main()
