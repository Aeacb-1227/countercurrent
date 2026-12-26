"""Classify explicit battle-log notes. Unnoted losses stay unattributed."""
from __future__ import annotations

import re


CAUSE_PATTERNS = (
    ("lag", re.compile(r"(?i)\b(?:lag(?:ged|ging)?|game\s+lag(?:ged)?|lagged\s+out|lag\s+loss)\b")),
    ("execution", re.compile(
        r"(?i)\b(?:misclick|misplay|mistake|fat[\s-]?finger(?:ed)?|wrong\s+move|"
        r"execution(?:\s+error)?|small\s+mistake)\b")),
    ("missed_catch", re.compile(r"(?i)\b(?:missed\s+catch|failed\s+catch)\b")),
    ("missed_swap", re.compile(
        r"(?i)\b(?:missed\s+swap|late\s+swap|missed\s+switch|didn'?t\s+swap)\b")),
    ("shield_call", re.compile(
        r"(?i)\b(?:bad\s+shield|missed\s+shield|over[\s-]?shield(?:ed)?|shielded\s+wrong)\b")),
    ("bait_call", re.compile(r"(?i)\b(?:baited|took\s+the\s+bait)\b")),
    ("bad_lead", re.compile(r"(?i)\b(?:bad\s+lead|lost\s+lead)\b")),
)

CAUSE_LABELS = {
    "lag": "Lag",
    "execution": "Execution or small mistake",
    "missed_catch": "Missed catch",
    "missed_swap": "Missed or late swap",
    "shield_call": "Shield call",
    "bait_call": "Bait call",
    "bad_lead": "Bad lead, as noted",
    "unattributed": "Unattributed",
    "none": "No note",
}


def classify_note(text, *, lag=False):
    """Return explicit cause tags from a note. Never invent a missing reason."""
    causes = []
    blob = " ".join(part for part in (text or "", "lag" if lag else "") if part)
    for name, pattern in CAUSE_PATTERNS:
        if pattern.search(blob):
            causes.append(name)
    return tuple(causes)


def loss_attribution(result, causes):
    if result != "L":
        return None
    if causes:
        return causes[0] if len(causes) == 1 else "multiple_notes"
    return "unattributed"


def attribution_record(battle):
    note = battle.note or ""
    raw = battle.raw or ""
    causes = classify_note(" ".join(part for part in (note, raw) if part), lag=battle.lag)
    return {
        "causes": list(causes),
        "cause_labels": [CAUSE_LABELS[name] for name in causes],
        "loss_attribution": loss_attribution(battle.result, causes),
        "note": battle.note,
        "lag": battle.lag,
    }
