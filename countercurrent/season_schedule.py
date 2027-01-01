"""Season 29 cup windows for the WinCon league picker."""
from datetime import date, datetime, time
import json
from pathlib import Path
from zoneinfo import ZoneInfo

_PATH = Path(__file__).resolve().parents[1] / "data" / "season29_schedule.json"
_PACIFIC = ZoneInfo("America/Los_Angeles")


def _as_pacific(when):
    if when is None:
        return datetime.now(_PACIFIC)
    if isinstance(when, datetime):
        return when.astimezone(_PACIFIC) if when.tzinfo else when.replace(tzinfo=_PACIFIC)
    if isinstance(when, date):
        return datetime.combine(when, time(0, 0), tzinfo=_PACIFIC)
    raise TypeError("schedule() expects a date, datetime, or None")


def _window_bounds(window, changeover):
    start = datetime.combine(date.fromisoformat(window["start"]), changeover, tzinfo=_PACIFIC)
    end = datetime.combine(date.fromisoformat(window["end"]), changeover, tzinfo=_PACIFIC)
    return start, end


def schedule(today=None):
    when = _as_pacific(today)
    raw = json.loads(_PATH.read_text())
    hour, minute = (int(part) for part in raw.get("changeover_local", "13:00").split(":"))
    changeover = time(hour, minute)
    current, upcoming = [], []
    for window in raw["windows"]:
        start, end = _window_bounds(window, changeover)
        for item in window["formats"]:
            row = {**item, "start": window["start"], "end": window["end"]}
            if start <= when < end:
                current.append(row)
            elif start > when:
                upcoming.append(row)
    mega_default = {row["league"]: True for row in current if row.get("mega")}
    return {
        "season_name": raw["season_name"],
        "today": when.date().isoformat(),
        "now": when.isoformat(),
        "current": current,
        "upcoming": upcoming,
        "past": raw["past"],
        "mega_default": mega_default,
        "source": raw["source"],
        "changeover_local": raw.get("changeover_local", "13:00"),
        "timezone": "America/Los_Angeles",
    }
