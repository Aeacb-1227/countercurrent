"""Refresh live meta snapshots and newly released battle pieces.

One Update meta click refreshes every supported league snapshot and checks
live PvPoke for newly released species, moves, and Mega+ additions. Unreleased
previews stay out. A failed or malformed upstream fetch leaves the previous
snapshots and overlay untouched.
"""
from __future__ import annotations

from argparse import Namespace
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import time

from .live_catalog import (
    OVERLAY_KEY, build_live_overlay, dashboard_base_raw, fetch_live_gamemaster,
    overlay_changed, public_overlay_summary, validate_overlay,
)
from .shared_store import open_shared_store, utc_now
from .sync import LEAGUES, SOURCES, run as sync_run

META_KEY = "meta_snapshots"
LOCK_NAME = "meta_update"
LOCK_TTL_SECONDS = 120
COOLDOWN_SECONDS = 45
CURRENT_SEASON = 29


def _cache_dir(data_dir):
    path = Path(data_dir) / "sync"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _stamp(path):
    if not path.is_file():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()


def _local_sources(data_dir):
    cache = Path(data_dir) / "sync"
    sources = []
    latest = None
    if cache.is_dir():
        for path in sorted(cache.glob("*.json")):
            stamp = _stamp(path)
            row = {"file": path.name, "updated_at": stamp, "bytes": path.stat().st_size}
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
                row["source"] = doc.get("source")
                row["scope"] = doc.get("scope")
                row["sha256"] = doc.get("sha256")
            except (OSError, ValueError):
                row["status"] = "unreadable"
            sources.append(row)
            if stamp and (latest is None or stamp > latest):
                latest = stamp
    return sources, latest


def _restore_snapshots(data_dir, bundle):
    if not bundle:
        return
    cache = _cache_dir(data_dir)
    for name, doc in (bundle.get("files") or {}).items():
        if type(name) is not str or "/" in name or type(doc) is not dict:
            continue
        path = cache / name
        if not path.is_file():
            path.write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")


def _snapshot_bundle(data_dir):
    cache = Path(data_dir) / "sync"
    files = {}
    if cache.is_dir():
        for path in sorted(cache.glob("*.json")):
            try:
                files[path.name] = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
    sources, latest = _local_sources(data_dir)
    return {"schema_version": 1, "last_updated": latest, "sources": sources, "files": files}


def meta_status(data_dir):
    store = open_shared_store(data_dir)
    try:
        bundle = store.get(META_KEY)
        overlay = store.get(OVERLAY_KEY)
        if bundle:
            _restore_snapshots(data_dir, bundle)
        sources, latest = _local_sources(data_dir)
        if bundle and bundle.get("last_updated") and (latest is None or bundle["last_updated"] > latest):
            latest = bundle["last_updated"]
            sources = bundle.get("sources") or sources
        return {
            "status": "meta_snapshot_status",
            "cache_present": bool(sources),
            "last_updated": latest,
            "sources": sources,
            "overlay": public_overlay_summary(overlay),
            "promotes_pinned_catalog": False,
            "shared_store": "postgres" if __import__("os").environ.get("DATABASE_URL", "").strip() else "sqlite",
            "note": (
                "Update meta refreshes live league snapshots and newly released "
                "species, moves, and Mega+ pieces. Unreleased previews stay out. "
                "The historical pin is unchanged."
            ),
        }
    finally:
        store.close()


def _sync_league(data_dir, league, *, offline=False, input_dir=None, season=None):
    cache = _cache_dir(data_dir)
    args = Namespace(
        diff=None,
        cap=None,
        source=None,
        league=league,
        season=season,
        event=None,
        tournament_url=None,
        input_dir=Path(input_dir) if input_dir else None,
        cache_dir=cache,
        offline=offline,
    )
    return sync_run(args)


def _cooldown_remaining(store, now, cooldown):
    previous = store.get(META_KEY) or {}
    stamp = previous.get("completed_at_unix")
    if type(stamp) not in (int, float):
        return 0
    remaining = cooldown - (now - stamp)
    return remaining if remaining > 0 else 0


def update_meta(data_dir, *, league=None, offline=False, input_dir=None, season=None,
                live_fetch=None, today=None, cooldown_seconds=None, now=None):
    store = open_shared_store(data_dir)
    owner = secrets.token_hex(8)
    clock = time.time() if now is None else now
    cooldown = COOLDOWN_SECONDS if cooldown_seconds is None else cooldown_seconds
    previous_overlay = None
    try:
        previous_overlay = store.get(OVERLAY_KEY)
        remaining = _cooldown_remaining(store, clock, cooldown) if cooldown else 0
        if remaining:
            status = meta_status(data_dir)
            return {
                "ok": False,
                "status": "meta_update_cooldown",
                "error": f"Meta was updated recently. Try again in {int(remaining) + 1} seconds.",
                "retry_after_seconds": remaining,
                "last_updated": status["last_updated"],
                "sources": status["sources"],
                "overlay": status["overlay"],
                "promotes_pinned_catalog": False,
            }
        if not store.try_lock(LOCK_NAME, owner, LOCK_TTL_SECONDS):
            status = meta_status(data_dir)
            return {
                "ok": False,
                "status": "meta_update_in_progress",
                "error": "A meta update is already running. Existing snapshots were kept.",
                "last_updated": status["last_updated"],
                "sources": status["sources"],
                "overlay": status["overlay"],
                "promotes_pinned_catalog": False,
            }
        leagues = (league,) if league else LEAGUES
        season = CURRENT_SEASON if season is None and not offline else season
        league_results = {}
        failed = []
        try:
            for name in leagues:
                result = _sync_league(data_dir, name, offline=offline, input_dir=input_dir, season=season)
                league_results[name] = result
                failed.extend(
                    f"{name}:{source}" for source, row in (result.get("sources") or {}).items()
                    if row.get("status") == "missing"
                )
        except Exception as exc:
            status = meta_status(data_dir)
            return {
                "ok": False,
                "status": "meta_update_failed",
                "error": str(exc) or "Meta update failed",
                "last_updated": status["last_updated"],
                "sources": status["sources"],
                "overlay": public_overlay_summary(previous_overlay),
                "promotes_pinned_catalog": False,
            }

        overlay = previous_overlay
        catalog_changed = False
        pieces_error = None
        try:
            if live_fetch is not None:
                live, live_bytes = live_fetch()
            elif offline:
                live = live_bytes = None
            else:
                live, live_bytes = fetch_live_gamemaster()
            if live is not None:
                base, _ = dashboard_base_raw()
                overlay = build_live_overlay(base, live, live_bytes, today=today)
                catalog_changed = overlay_changed(previous_overlay, overlay)
                # Validate by applying onto a throwaway catalog before saving.
                from .live_catalog import apply_live_overlay, catalog_from_raw
                probe = json.loads(json.dumps(base))
                apply_live_overlay(probe, overlay)
                catalog_from_raw(probe)
        except Exception as exc:
            pieces_error = str(exc) or "Live Game Master update failed"
            overlay = previous_overlay
            catalog_changed = False

        sources, latest = _local_sources(data_dir)
        bundle = _snapshot_bundle(data_dir)
        bundle["completed_at_unix"] = clock
        bundle["updated_at"] = utc_now()
        # Persist snapshots even when pieces fail, but never replace a valid
        # overlay with a malformed one.
        if any(result.get("ok") for result in league_results.values()):
            store.put(META_KEY, bundle)
        if overlay is not None and pieces_error is None:
            validate_overlay(overlay)
            store.put(OVERLAY_KEY, overlay)
        status = meta_status(data_dir)
        any_snapshot = any(result.get("ok") for result in league_results.values())
        ok = pieces_error is None and any_snapshot
        error = None
        if not any_snapshot:
            error = (
                "Could not refresh meta sources. Check the network "
                "connection and try again. Existing snapshots were kept when available."
            )
        elif pieces_error:
            error = "Live pieces were not updated: " + pieces_error + ". Existing catalog overlay was kept."
        elif failed:
            error = (
                "Some league snapshots could not be refreshed. Existing snapshots "
                "were kept for those formats."
            )
            ok = True
        return {
            "ok": ok,
            "status": "meta_updated" if ok else "meta_update_incomplete",
            "sync": league_results,
            "failed_sources": failed,
            "last_updated": status["last_updated"] or latest,
            "sources": status["sources"] or sources,
            "overlay": public_overlay_summary(overlay),
            "catalog_changed": catalog_changed and pieces_error is None,
            "promotes_pinned_catalog": False,
            "available_feeds": list(SOURCES),
            "available_leagues": list(LEAGUES),
            "error": error,
        }
    finally:
        try:
            store.unlock(LOCK_NAME, owner)
        except Exception:
            pass
        store.close()
