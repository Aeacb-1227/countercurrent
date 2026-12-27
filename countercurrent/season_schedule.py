"""Season 29 cup windows for the WinCon league picker."""
from datetime import date
import json
from pathlib import Path

_PATH = Path(__file__).resolve().parents[1] / "data" / "season29_schedule.json"


def schedule(today=None):
    today = today or date.today()
    raw = json.loads(_PATH.read_text())
    current, upcoming = [], []
    for window in raw["windows"]:
        start = date.fromisoformat(window["start"])
        end = date.fromisoformat(window["end"])
        for item in window["formats"]:
            row = {**item, "start": window["start"], "end": window["end"]}
            if start <= today <= end:
                current.append(row)
            elif start > today:
                upcoming.append(row)
    mega_default = {row["league"]: True for row in current if row.get("mega")}
    return {
        "season_name": raw["season_name"],
        "today": today.isoformat(),
        "current": current,
        "upcoming": upcoming,
        "past": raw["past"],
        "mega_default": mega_default,
        "source": raw["source"],
    }
