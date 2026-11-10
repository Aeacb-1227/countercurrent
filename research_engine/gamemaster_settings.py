"""Battle settings read from the pinned Game Master.

``settings.maxBuffStages`` and ``settings.buffDivisor`` are the stage cap and
the stage formula divisor. They are not re-typed as the number 4 in the
damage code. CP multipliers are not in this JSON; they stay in
``data/reference/cpms_pvpoke.json``. The energy cap of 100 is not a settings
field either.
"""
from __future__ import annotations

import json
from pathlib import Path

_GAMMASTER = Path(__file__).resolve().parent.parent / "data" / "pvpoke" / "gamemaster.json"


def load_pinned_settings(path: Path = _GAMMASTER) -> dict:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    settings = raw.get("settings")
    if type(settings) is not dict:
        raise ValueError("Pinned Game Master is missing settings")
    for key in ("partySize", "maxBuffStages", "buffDivisor"):
        value = settings.get(key)
        if type(value) is not int or isinstance(value, bool) or value < 1:
            raise ValueError("Pinned Game Master settings." + key + " must be a positive integer")
    return dict(settings)


PINNED_SETTINGS = load_pinned_settings()
PARTY_SIZE = PINNED_SETTINGS["partySize"]
MAX_BUFF_STAGES = PINNED_SETTINGS["maxBuffStages"]
BUFF_DIVISOR = PINNED_SETTINGS["buffDivisor"]
