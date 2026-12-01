"""Reviewed Twilight Trails GBL rotations through the December 1 transition.

The schedule uses published format names and independently reviewed November
boundaries. See docs/OFFICIAL_FORMAT_GATE.md for the source discrepancies.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json

OFFICIAL_SOURCE = "https://pokemongo.com/news/go-battle-league-twilight-trails"
REVIEWED_SOURCE_DATE = "2026-11-25"
BOUNDARY_ZONE = "1 PM Los Angeles time (20:00 UTC before November 1 and 21:00 UTC after)"

# Exact OFFICIAL schedule names, plus narrow format and participation metadata.
FORMATS = {
    "great_mega": ("Great League: Mega Edition", 1500, True),
    "ultra_mega": ("Ultra League: Mega Edition", 2500, True),
    "master_mega": ("Master League: Mega Edition", None, True),
    "great": ("Great League", 1500, False),
    "ultra": ("Ultra League", 2500, False),
    "master": ("Master League", None, False),
    "willpower": ("Willpower Cup: Great League Edition", 1500, False),
    "retro": ("Retro Cup: Great League Edition", 1500, False),
    "mega_color": ("Mega Color Cup: Great League Edition", 1500, True),
    "little": ("Little Cup", 500, False),
    "fantasy": ("Fantasy Cup: Great League Edition", 1500, False),
    "mega_halloween": ("Mega Halloween Cup: Great League Edition", 1500, True),
    "laic_2026": ("2026 GO LAIC Cup", 1500, False),
    "mega_catch": ("Mega Catch Cup: Great League Edition", 1500, True),
}
SPECIAL_CUPS = {"willpower", "retro", "mega_color", "little", "fantasy", "mega_halloween",
                "laic_2026", "mega_catch"}
_ROTATIONS = (
    ("2026-09-08", "2026-09-15", ("great_mega", "ultra_mega", "master_mega")),
    ("2026-09-15", "2026-09-22", ("great", "ultra_mega", "willpower")),
    ("2026-09-22", "2026-09-29", ("ultra", "master_mega", "retro")),
    ("2026-09-29", "2026-10-06", ("master", "mega_color")),
    ("2026-10-06", "2026-10-13", ("great_mega", "ultra_mega", "master_mega")),
    ("2026-10-13", "2026-10-20", ("great", "ultra_mega", "little")),
    ("2026-10-20", "2026-10-27", ("ultra", "master_mega", "fantasy")),
    ("2026-10-27", "2026-11-03", ("master", "mega_halloween")),
    ("2026-11-03", "2026-11-10", ("great_mega", "ultra_mega", "master_mega")),
    ("2026-11-10", "2026-11-17", ("great", "ultra_mega", "laic_2026")),
    # Published November 18–25 conflicts with the adjacent windows.
    # The November 17–24 rotation is corroborated as documented in the gate guide.
    ("2026-11-17", "2026-11-24", ("ultra", "master_mega", "laic_2026")),
    ("2026-11-24", "2026-12-01", ("master", "mega_catch")),
)


@dataclass(frozen=True)
class Rotation:
    start: datetime
    end: datetime
    format_ids: tuple[str, ...]

    def __post_init__(self):
        if (self.start.tzinfo is None or self.end.tzinfo is None or
                not self.start < self.end or not self.format_ids or
                any(fid not in FORMATS for fid in self.format_ids)):
            raise ValueError("Malformed published GBL window")


def _start(day: str) -> datetime:
    # One PM Pacific time. Daylight Saving Time ends on November 1, 2026.
    # No interval is silently extended beyond the two explicitly reviewed offsets.
    hour = "21" if day >= "2026-11-01" else "20"
    return datetime.fromisoformat(day + "T" + hour + ":00:00+00:00")


SCHEDULE = tuple(Rotation(_start(s), _start(e), ids) for s, e, ids in _ROTATIONS)


def verify_rotation_integrity() -> dict:
    seen = set()
    for i, window in enumerate(SCHEDULE):
        if i and SCHEDULE[i - 1].end != window.start:
            raise ValueError("Published schedule has an unaccounted gap or overlap")
        if len(window.format_ids) != len(set(window.format_ids)):
            raise ValueError("Duplicate format in one rotation")
        if (window.start.date().isoformat(), window.end.date().isoformat()) in seen:
            raise ValueError("Duplicate official schedule window")
        seen.add((window.start.date().isoformat(), window.end.date().isoformat()))
    return {
        "status": "reviewed_partial_official_published_schedule",
        "reviewed_source_date": REVIEWED_SOURCE_DATE,
        "windows": len(SCHEDULE),
        "from_inclusive_utc": SCHEDULE[0].start.isoformat(),
        "through_exclusive_utc": SCHEDULE[-1].end.isoformat(),
        "historical_date_boundaries_consistent": True,
        "outside_schedule_must_fail_closed": True,
        "real_time_in_game_verified": False,
    }


def format_window(at: datetime) -> dict:
    """Resolve an aware instant to exactly one transcribed published rotation."""
    if type(at) is not datetime or at.tzinfo is None or at.utcoffset() is None:
        raise ValueError("Offset-aware date-time required; local naive clock is unsafe")
    verify_rotation_integrity()
    instant = at.astimezone(timezone.utc)
    for row in SCHEDULE:
        if row.start <= instant < row.end:
            formats = []
            for fid in row.format_ids:
                label, cap, mega = FORMATS[fid]
                formats.append({
                    "format_id": fid,
                    "official_name": label,
                    "cp_limit": cap,
                    "mega_eligible_official_schedule": mega,
                    "special_cup": fid in SPECIAL_CUPS,
                    "special_cup_eligibility_not_implemented": fid in SPECIAL_CUPS and fid != "mega_halloween",
                    "live_releases_moves_and_runtime_not_verified": True,
                })
            return {
                "status": "published_official_rotation_not_live_game_verification",
                "as_of_utc": instant.isoformat(),
                "window_start_inclusive_utc": row.start.isoformat(),
                "window_end_exclusive_utc": row.end.isoformat(),
                "official_source_url": OFFICIAL_SOURCE,
                "reviewed_source_date": REVIEWED_SOURCE_DATE,
                "published_time_basis": BOUNDARY_ZONE,
                "formats": formats,
                "ready_for_live_legal_team_recommendations": False,
                "warning": ("Reviewed 2026 schedule with independently cross-checked November boundaries. "
                            "Mega CP scaling, true release/move legality, exceptional "
                            "mechanics and limited cups need live verification. "
                            "If Niantic changes the schedule, review source first."),
            }
    raise ValueError(
        "Unreviewed schedule interval; do not infer an active format. "
        "Consult the official current GBL announcement: " + OFFICIAL_SOURCE
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Published GBL format gate; fails closed outside reviewed interval")
    parser.add_argument("--at", required=True,
                        help="Exact ISO date/time with UTC offset, e.g. 2026-10-10T20:00:00-04:00")
    args = parser.parse_args(argv)
    try:
        at = datetime.fromisoformat(args.at)
    except ValueError:
        parser.error("A complete ISO timestamp with an offset is required")
    print(json.dumps(format_window(at), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
