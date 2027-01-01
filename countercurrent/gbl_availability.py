"""Dated GBL availability bans that can be lifted without a code rewrite."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import json

_PATH = Path(__file__).resolve().parents[1] / "data" / "gbl_unavailable.json"


@lru_cache(maxsize=1)
def availability_record():
    return json.loads(_PATH.read_text(encoding="utf-8"))


def unavailable_ids(catalog=None):
    record = availability_record()
    if record.get("status") != "active":
        return frozenset()
    ids = set()
    prefixes = []
    for row in record.get("species") or ():
        ids.update(row.get("species_ids") or ())
        prefixes.extend(row.get("prefixes") or ())
    if catalog is not None:
        for sid in catalog.species:
            if any(sid == prefix or sid.startswith(prefix + "_") for prefix in prefixes):
                ids.add(sid)
    return frozenset(ids)


def is_unavailable(species_id, catalog=None):
    return species_id in unavailable_ids(catalog)


def team_available(team, catalog=None):
    banned = unavailable_ids(catalog)
    for item in team:
        sid = item if isinstance(item, str) else item.get("species_id")
        if sid in banned:
            return False
    return True


def filter_sample_rows(rows, catalog=None):
    kept = []
    skipped = []
    for row in rows:
        team = row["team"] if isinstance(row, dict) else row
        if team_available(team, catalog):
            kept.append(row)
        else:
            skipped.append(team)
    return kept, skipped
