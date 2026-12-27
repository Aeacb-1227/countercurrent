import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache, engine_fingerprint
from countercurrent.experiments import source_pool
from countercurrent.rulesets import ruleset_preflight
from countercurrent.season_schedule import schedule
from datetime import date


class PreparedCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_ui_module_change_does_not_change_engine_fingerprint(self):
        original = engine_fingerprint()
        read = Path.read_bytes

        def changed(path):
            data = read(path)
            return data + (b"\n#ui" if path.name == "app.py" else b"")

        with patch.object(Path, "read_bytes", changed):
            self.assertEqual(engine_fingerprint(), original)

    def test_cached_pool_keeps_group_order(self):
        ruleset = ruleset_preflight({"format_id": "great-hypothesis", "ruleset_id": "ordinary_great_1500_v1"}, catalog=self.catalog)
        fresh = source_pool(self.catalog, eligibility="source_released", ruleset=ruleset)
        with tempfile.TemporaryDirectory() as directory:
            with ExperimentCache(Path(directory) / "cache.sqlite") as cache:
                source_pool(self.catalog, eligibility="source_released", ruleset=ruleset, cache=cache)
                cached = source_pool(self.catalog, eligibility="source_released", ruleset=ruleset, cache=cache)
        self.assertEqual(list(fresh[0]), list(cached[0]))
        self.assertEqual(
            [[build.json() for build in fresh[0][dex]] for dex in fresh[0]],
            [[build.json() for build in cached[0][dex]] for dex in cached[0]],
        )

    def test_holiday_cup_is_current_on_december_27_and_not_runnable(self):
        view = schedule(date(2026, 12, 27))
        holiday = next(row for row in view["current"] if row["id"] == "holiday")
        self.assertFalse(holiday["supported"])
        self.assertTrue(any(row["id"] == "fighting" for row in view["upcoming"]))
        self.assertEqual(view["past"][0]["id"], "mega-halloween")
