"""Refresh review-only meta snapshots for the local dashboard.

This calls the existing sync adapters. It never promotes a candidate into the
pinned Game Master, never changes cup eligibility, and never weights a search.
"""
from __future__ import annotations

from argparse import Namespace
from datetime import datetime, timezone
import json
from pathlib import Path

from .sync import SOURCES, run as sync_run
from .today_log import _private_path


def _cache_dir(data_dir):
    path = Path(data_dir) / "sync"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _stamp(path):
    if not path.is_file():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()


def meta_status(data_dir):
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
    return {
        "status": "meta_snapshot_status",
        "cache_present": bool(sources),
        "last_updated": latest,
        "sources": sources,
        "promotes_pinned_catalog": False,
        "note": (
            "Snapshots are review candidates. Updating them does not change the pinned "
            "Game Master or live cup eligibility."
        ),
    }


def update_meta(data_dir, *, league="great", offline=False, input_dir=None, season=None):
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
    try:
        result = sync_run(args)
    except Exception as exc:
        status = meta_status(data_dir)
        return {
            "ok": False,
            "status": "meta_update_failed",
            "error": str(exc) or "Meta update failed",
            "last_updated": status["last_updated"],
            "sources": status["sources"],
            "promotes_pinned_catalog": False,
        }
    status = meta_status(data_dir)
    failed = [name for name, row in (result.get("sources") or {}).items()
              if row.get("status") == "missing"]
    return {
        "ok": bool(result.get("ok")) and not failed,
        "status": "meta_updated" if result.get("ok") and not failed else "meta_update_incomplete",
        "sync": result,
        "failed_sources": failed,
        "last_updated": status["last_updated"],
        "sources": status["sources"],
        "promotes_pinned_catalog": False,
        "available_feeds": list(SOURCES),
        "error": None if result.get("ok") and not failed else (
            "Could not refresh "
            + (", ".join({
                "pokeminers": "Game Master",
                "gobattlelog": "GoBattleLog league history",
                "pokeshiori": "PokéSHIORI party table",
                "tournament": "PvPoke tournament group",
            }.get(name, name) for name in failed) if failed else "one or more meta sources")
            + ". Check the network connection and try again. Existing snapshots were kept when available."
        ),
    }
