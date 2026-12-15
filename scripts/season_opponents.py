"""Offline, opt-in seasonal evidence. See docs/SEASON_OPPONENTS.md."""
import argparse
import csv
import hashlib
import io
import json
import math
from collections import Counter
from datetime import UTC, date, datetime, time
from pathlib import Path

from countercurrent.catalog import Catalog
from countercurrent.meta_opponent_log import known_name
from countercurrent.meta_weights import _form_resolver

START = datetime(2026, 12, 1, 21, tzinfo=UTC)
KINDS = {"battle", "community", "party", "usage"}


def instant(value, end=False):
    if not value:
        raise ValueError("missing observation time")
    if len(value) == 10:
        return datetime.combine(date.fromisoformat(value), time.max if end else time.min, UTC)
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("timestamp needs UTC offset")
    return stamp.astimezone(UTC)


def required(row, key):
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing " + key)
    return value.strip()


def observation(row, src, cutoff, resolve):
    kind = src["kind"]
    for field in ("season", "format_id", "league", "cup", "source", "rating_floor"):
        if row.get(field) and row[field] != str(src.get("league_label" if field == "league" and "league_label" in src else field)):
            raise ValueError("different " + field)
    if src["season"] != 29:
        raise ValueError("different season")
    if row.get("reported_date") and instant(row["reported_date"]) > cutoff:
        raise ValueError("future report")
    if kind in {"battle", "community"}:
        when = row.get("observed_date", row.get("date_time_local"))
        start, end = instant(when), instant(when, True)
    else:
        start = instant(row.get("window_start", src.get("window_start")))
        end = instant(row.get("window_end", src.get("window_end")), True)
    if not START <= start <= end <= cutoff:
        raise ValueError("outside season or cutoff")
    result = dict(start=start.isoformat(), end=end.isoformat())
    if kind == "usage":
        if row.get("section", "pick_rate") not in {"meta", "most_used", "pick_rate"}:
            raise ValueError("different usage section")
        names = [required(row, "pokemon")]
        unit = required(row, "value_kind")
        value = float(required(row, "value"))
        if unit == "pct" and 0 <= value <= 100:
            rate = value / 100
        elif unit == "count" and value.is_integer() and int(row["battles"]) > 0 and 0 <= value <= int(row["battles"]):
            rate = value / int(row["battles"])
        else:
            raise ValueError("invalid usage")
        sample = int(row["battles"]) if row.get("battles") else None
        if sample is not None and sample <= 0:
            raise ValueError("invalid sample")
        result.update(rate=rate, value=value, unit=unit, battles=sample)
    elif kind == "party":
        names = required(row, "species_ids").split("/")
        count = int(required(row, "count"))
        if len(names) != 3 or count <= 0:
            raise ValueError("invalid party")
        result.update(count=count)
    else:
        names = [row[key] for key in ("opp_lead", "opp_second", "opp_third")]
        result.update(battle_id=required(row, "battle_id"), count=1)
    ids = [resolve(name) if known_name(name) else None for name in names]
    if any(known_name(name) and not sid for name, sid in zip(names, ids)):
        raise ValueError("unresolved form")
    seen = [sid for sid in ids if sid]
    if not seen or len(set(seen)) != len(seen) or (kind == "party" and None in ids):
        raise ValueError("missing or repeated species")
    return dict(result, species_ids=ids)
