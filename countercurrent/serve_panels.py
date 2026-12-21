"""Read-only summaries for the loopback workspace. Never start a sync or simulation."""

from collections import Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from . import sync
from .experiments import obj
from .review_log import parse_review_log


LOGS = Path(__file__).resolve().parents[1] / "data" / "battle_logs"
CACHE = Path("build/sync")
LIMIT = 20


def _summary(rows):
    counts = Counter(row["result"] for row in rows)
    return dict(battles=len(rows), wins=counts["W"], losses=counts["L"], ties=counts["T"],
                recent=rows[-LIMIT:][::-1])


def recent_battles():
    """Use reported order for undated sessions without assigning a battle date."""
    rows = []
    skipped = 0
    if LOGS.is_symlink() or LOGS.parent.is_symlink():
        return dict(_summary([]), skipped=1)
    for path in sorted(LOGS.glob("*.csv")):
        if path.is_symlink() or not path.is_file():
            continue
        try:
            with path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                if "battle_id" not in (reader.fieldnames or ()):
                    continue  # Session notes and aggregate set records.
                for row in reader:
                    if row.get("result") not in ("W", "L", "T"):
                        skipped += 1
                        continue
                    rows.append(dict(result=row["result"], league=row.get("league"), cup=row.get("cup"),
                                     dates=row.get("date_time_local"), reported=row.get("reported_date"),
                                     opponents=[row.get("opp_" + slot) for slot in ("lead", "second", "third")]))
        except (OSError, UnicodeError, csv.Error):
            skipped += 1
    rows.sort(key=lambda row: row["dates"] or row["reported"] or "")
    return dict(_summary(rows), skipped=skipped)


def _saved_review(report):
    counts = {key: report.get(key) for key in ("battles", "wins", "losses", "ties")}
    reviews = report.get("reviews")
    if (any(type(value) is not int or value < 0 for value in counts.values())
            or counts["battles"] != counts["wins"] + counts["losses"] + counts["ties"]
            or not isinstance(reviews, list) or len(reviews) != counts["losses"]):
        raise ValueError("Expected a review-log JSON report with consistent battle totals")
    recent = []
    for row in reviews[-LIMIT:][::-1]:
        if not isinstance(row, dict):
            raise ValueError("Invalid review entry")
        opponents = row.get("opponent_team")
        if (not isinstance(opponents, list) or len(opponents) != 3
                or any(v is not None and not isinstance(v, str) for v in
                       [*opponents, row.get("league"), row.get("dates"), row.get("observed_lead")])
                or not isinstance(row.get("status"), str)):
            raise ValueError("Invalid review fields")
        recent.append(dict(result="L", league=row.get("league"), dates=row.get("dates"),
                           opponents=opponents, lead=row.get("observed_lead"), status=row["status"]))
    return dict(counts, recent=recent, losses_only=True)


def review_file(data):
    obj(data, {"log"}, {"log"})
    if not isinstance(data["log"], str):
        raise ValueError("Supply a text log or review-log JSON")
    source = data["log"].lstrip("\ufeff").strip()
    if source.startswith("{"):
        return _saved_review(json.loads(source))
    _, entries = parse_review_log(source)
    if not entries:
        raise ValueError("No W/L/T battles found in the log")
    return _summary([dict(result=e.battle.result, league=e.league, dates=e.dates,
                          opponents=e.battle.opponents, lead=e.battle.lead) for e in entries])


def snapshot_status():
    """Verify local snapshots without returning data, paths or origin identifiers."""
    snapshots = []
    if CACHE.is_symlink() or CACHE.parent.is_symlink():
        return {"snapshots": [], "unavailable": True}
    for path in sorted(CACHE.glob("*.json")):
        name = path.name.partition("-")[0]
        if name not in sync.SOURCES or not re.fullmatch(r"[a-z]+-[0-9a-f]{64}\.json", path.name):
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            doc = sync.read_snapshot(path, name)
            modified = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
            scope = doc["scope"]
            snapshots.append(dict(source=name, status="validated", modified=modified,
                                  league=scope.get("league") if scope.get("league") in sync.LEAGUES else None,
                                  season=scope.get("season") if type(scope.get("season")) is int else None,
                                  sha256=doc["sha256"],
                                  counts={k: len(v) for k, v in doc["data"].items() if isinstance(v, (list, dict))}))
        except sync.INPUT_ERRORS + (TypeError, KeyError, OverflowError):
            snapshots.append(dict(source=name, status="invalid"))
    return {"snapshots": snapshots}
