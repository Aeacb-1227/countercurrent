"""Section 4 audit: global Update meta, live pieces, picker contracts, persistence."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.app import Application
from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import dependencies, digest
from countercurrent.live_catalog import (
    apply_live_overlay, build_live_overlay, catalog_from_raw, dashboard_base_raw,
    load_dashboard_catalog,
)
from countercurrent.meta_refresh import meta_status, update_meta
from countercurrent.meta_resilience import _format_id
from countercurrent.season_schedule import schedule
from countercurrent.shared_store import SqliteSharedStore, open_shared_store


FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures/sync"
ROOT = Path(__file__).resolve().parents[1]


def _live_from_dashboard():
    raw, _ = dashboard_base_raw()
    live = {
        "timestamp": "2026-12-28 00:00:00",
        "pokemon": deepcopy(raw["pokemon"]),
        "moves": deepcopy(raw["moves"]),
    }
    return raw, live, json.dumps(live, sort_keys=True).encode()


def _released_form(species_id, **extra):
    template = deepcopy(next(row for row in dashboard_base_raw()[0]["pokemon"] if row["speciesId"] == "quagsire"))
    template.update(speciesId=species_id, speciesName=species_id, released=True,
                    eliteMoves=[], legacyMoves=[], extraChargedMoves=[], **extra)
    return template


class LiveCatalogOverlayTests(unittest.TestCase):
    def test_dashboard_catalog_uses_season_overlay_and_keeps_preview_megas_out(self):
        catalog = load_dashboard_catalog()
        self.assertTrue(catalog.species["pyukumuku"]["released"])
        self.assertIn("SOAK", catalog.species["pyukumuku"]["fastMoves"])
        self.assertIn("ICE_BEAM_PLUS", catalog.moves)
        self.assertNotIn("froslass_mega", catalog.species)
        self.assertNotIn("ARMOR_CANNON", catalog.moves)

    def test_live_overlay_adds_released_pieces_and_filters_previews_and_duplicates(self):
        raw, live, live_bytes = _live_from_dashboard()
        live["pokemon"].append(_released_form("auditmon"))
        live["moves"].append({
            "moveId": "AUDIT_PULSE", "name": "Audit Pulse", "type": "normal",
            "power": 50, "energy": 35, "energyGain": 0, "turns": 1,
        })
        live["pokemon"][-1]["fastMoves"] = ["MUD_SHOT"]
        live["pokemon"][-1]["chargedMoves"] = ["AUDIT_PULSE", "STONE_EDGE"]
        froslass = _released_form("froslass_mega", tags=["mega", "supermega"])
        live["pokemon"].append(froslass)
        duplicate = _released_form("swalotm", tags=["duplicate"])
        live["pokemon"].append(duplicate)
        live["moves"].append({
            "moveId": "ARMOR_CANNON", "name": "Armor Cannon", "type": "fire",
            "power": 90, "energy": 40, "energyGain": 0, "turns": 1,
        })
        overlay = build_live_overlay(raw, live, live_bytes, today=date(2026, 12, 28))
        self.assertEqual([row["speciesId"] for row in overlay["species_added"]], ["auditmon"])
        self.assertEqual([row["moveId"] for row in overlay["moves_added"]], ["AUDIT_PULSE"])
        self.assertIn("froslass_mega", overlay["held_species"])
        self.assertIn("swalotm", overlay["held_species"])
        self.assertIn("ARMOR_CANNON", overlay["held_moves"])
        apply_live_overlay(raw, overlay)
        catalog = catalog_from_raw(raw)
        self.assertIn("auditmon", catalog.species)
        self.assertIn("AUDIT_PULSE", catalog.moves)
        self.assertNotIn("froslass_mega", catalog.species)
        self.assertNotIn("swalotm", catalog.species)
        self.assertNotIn("ARMOR_CANNON", catalog.moves)

    def test_held_preview_enters_after_its_ship_date_when_released(self):
        raw, live, live_bytes = _live_from_dashboard()
        live["pokemon"].append(_released_form("froslass_mega", tags=["mega"]))
        overlay = build_live_overlay(raw, live, live_bytes, today=date(2027, 1, 9))
        self.assertEqual([row["speciesId"] for row in overlay["species_added"]], ["froslass_mega"])

    def test_malformed_live_feed_does_not_build_an_overlay(self):
        raw, _, _ = _live_from_dashboard()
        with self.assertRaises(ValueError):
            build_live_overlay(raw, {"pokemon": [], "moves": []}, b"{}", today=date(2026, 12, 28))

    def test_overlay_changes_catalog_fingerprint(self):
        before = load_dashboard_catalog()
        raw, live, live_bytes = _live_from_dashboard()
        live["pokemon"].append(_released_form("auditmon"))
        overlay = build_live_overlay(raw, live, live_bytes, today=date(2026, 12, 28))
        after = load_dashboard_catalog(overlay)
        self.assertNotEqual(dependencies(before)["catalog_sha256"], dependencies(after)["catalog_sha256"])
        self.assertEqual(digest(before.raw) == digest(after.raw), False)


class MetaUpdatePipelineTests(unittest.TestCase):
    def test_offline_update_refreshes_every_supported_league_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("countercurrent.meta_refresh._sync_league", return_value={"ok": True, "sources": {}}) as mocked:
                result = update_meta(tmp, offline=True, input_dir=FIXTURES, season=28, cooldown_seconds=0)
            self.assertTrue(result["ok"], result)
            self.assertEqual(set(result["available_leagues"]),
                             {"great", "great-mega", "ultra", "ultra-mega", "master", "master-mega"})
            self.assertEqual({call.args[1] for call in mocked.call_args_list}, set(result["available_leagues"]))
            self.assertFalse(result["promotes_pinned_catalog"])

    def test_live_pieces_persist_globally_and_invalidate_cached_fingerprint(self):
        raw, live, live_bytes = _live_from_dashboard()
        live["pokemon"].append(_released_form("auditmon"))
        with tempfile.TemporaryDirectory() as tmp:
            app = Application(tmp)
            try:
                before = app.loaded_dependencies["catalog_sha256"]
                result = update_meta(
                    tmp, league="great", offline=True, input_dir=FIXTURES, season=28, cooldown_seconds=0,
                    live_fetch=lambda: (live, live_bytes), today=date(2026, 12, 28),
                )
                self.assertTrue(result["ok"], result)
                self.assertTrue(result["catalog_changed"])
                self.assertIn("auditmon", result["overlay"]["species_added"])
                self.assertTrue(app.refresh_live_catalog())
                self.assertIn("auditmon", app.catalog.species)
                self.assertNotEqual(app.loaded_dependencies["catalog_sha256"], before)
                store = open_shared_store(tmp)
                try:
                    saved = store.get("catalog_overlay")
                finally:
                    store.close()
                self.assertIn("auditmon", [row["speciesId"] for row in saved["species_added"]])
            finally:
                app.close()

    def test_failed_live_fetch_keeps_previous_overlay_and_snapshots(self):
        raw, live, live_bytes = _live_from_dashboard()
        live["pokemon"].append(_released_form("auditmon"))
        with tempfile.TemporaryDirectory() as tmp:
            first = update_meta(
                tmp, league="great", offline=True, input_dir=FIXTURES, season=28, cooldown_seconds=0,
                live_fetch=lambda: (live, live_bytes), today=date(2026, 12, 28),
            )
            self.assertTrue(first["ok"], first)
            def boom():
                raise ValueError("upstream unavailable")
            second = update_meta(
                tmp, league="great", offline=True, input_dir=FIXTURES, season=28, cooldown_seconds=0,
                live_fetch=boom, today=date(2026, 12, 28),
            )
            self.assertFalse(second["ok"])
            self.assertIn("upstream unavailable", second["error"])
            status = meta_status(tmp)
            self.assertIn("auditmon", status["overlay"]["species_added"])
            catalog = load_dashboard_catalog(open_shared_store(tmp).get("catalog_overlay"))
            self.assertIn("auditmon", catalog.species)

    def test_cooldown_and_lock_reject_duplicate_fetches(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = update_meta(tmp, league="great", offline=True, input_dir=FIXTURES, season=28, cooldown_seconds=45)
            self.assertTrue(first["ok"], first)
            second = update_meta(tmp, league="great", offline=True, input_dir=FIXTURES, season=28, cooldown_seconds=45)
            self.assertFalse(second["ok"])
            self.assertEqual(second["status"], "meta_update_cooldown")
            store = open_shared_store(tmp)
            try:
                self.assertTrue(store.try_lock("meta_update", "holder", 30))
                blocked = update_meta(
                    tmp, league="great", offline=True, input_dir=FIXTURES, season=28,
                    cooldown_seconds=0,
                )
                self.assertFalse(blocked["ok"])
                self.assertEqual(blocked["status"], "meta_update_in_progress")
            finally:
                store.unlock("meta_update", "holder")
                store.close()

    def test_malformed_saved_overlay_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SqliteSharedStore(Path(tmp) / "shared.sqlite3")
            store.put("catalog_overlay", {"schema_version": 1, "sha256": "nope"})
            store.close()
            with self.assertRaises(ValueError):
                Application(tmp)


class PickerAndFormatContractTests(unittest.TestCase):
    def test_master_mega_week_defaults_mega_for_master_only(self):
        view = schedule(date(2026, 12, 28))
        self.assertTrue(view["mega_default"].get("master"))
        self.assertFalse(view["mega_default"].get("great"))
        self.assertTrue(any(row["id"] == "holiday" and row["cup"] for row in view["current"]))

    def test_battle_log_and_flex_formats_include_ultra_and_master_mega(self):
        html = (ROOT / "countercurrent/web/index.html").read_text()
        self.assertIn('value="ultra-mega"', html)
        self.assertIn('value="master-mega"', html)
        self.assertEqual(_format_id("ultra-mega"), "ultra-mega")
        self.assertEqual(_format_id("master-mega"), "master-mega")
        js = (ROOT / "countercurrent/web/app.js").read_text()
        self.assertNotIn("{league:'great'}", js)
        self.assertIn("mega_default", js)
        self.assertIn("selectCup", js)

    def test_shared_store_roundtrip_and_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SqliteSharedStore(Path(tmp) / "shared.sqlite3")
            store.put("demo", {"ok": True})
            self.assertEqual(store.get("demo"), {"ok": True})
            store.connection.execute("UPDATE documents SET payload=? WHERE key=?", ('{"ok":false}', "demo"))
            store.connection.commit()
            with self.assertRaisesRegex(ValueError, "Corrupted"):
                store.get("demo")
            store.close()

    def test_api_meta_update_does_not_require_great_league(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Application(tmp, catalog=Catalog.pinned())
            try:
                with patch("countercurrent.meta_refresh.update_meta", return_value={
                    "ok": True, "catalog_changed": False, "last_updated": "now",
                }) as mocked:
                    result = app.call("/api/meta-update", {})
                mocked.assert_called_once()
                self.assertIsNone(mocked.call_args.kwargs.get("league"))
                self.assertTrue(result["ok"])
            finally:
                app.close()
