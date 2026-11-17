import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import source_pool
from countercurrent.rulesets import ruleset_preflight


ROOT = Path(__file__).resolve().parents[1]


class OpenGreatReleaseTests(unittest.TestCase):
    def test_open_examples_exclude_unreleased_form_from_pool_and_census(self):
        catalog = Catalog.pinned()
        for name in ("agent-open.json", "agent-open-verified.json"):
            with self.subTest(example=name):
                request = json.loads((ROOT / "examples" / name).read_text())
                ruleset = ruleset_preflight(request["request"]["experiment"])
                self.assertEqual(ruleset["eligibility_mode"], "source_released")
                groups, census = source_pool(
                    catalog, ["pecharunt", "altaria"], ruleset=ruleset
                )
                self.assertNotIn("pecharunt", {b.species_id for v in groups.values() for b in v})
                self.assertIn("altaria", {b.species_id for v in groups.values() for b in v})
                self.assertEqual(sum(row["modelable_loadouts"] > 0 for row in census), 1)

        groups, _ = source_pool(
            catalog, ["pecharunt", "altaria"], eligibility="source_all"
        )
        self.assertIn("pecharunt", {b.species_id for v in groups.values() for b in v})
