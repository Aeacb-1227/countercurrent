"""Private, complete-opponent-only GBL meta observations.

Never stores or uses the reporting player's team, battle result, ELO, shields,
or performance. No automatic uploads or claims of representative usage rates.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
from io import StringIO
import csv
import json
import os
from pathlib import Path
import tempfile

from .today_log import LoggedBattle, _private_path

FIELDS = ("source", "battle_id", "reported_date", "observed_date", "format_id",
          "league", "source_kind", "opp_lead", "opp_second", "opp_third")
SOURCE_KINDS = frozenset({"self_report", "firsthand", "crowdsourced", "published_footage", "tournament"})
UNKNOWN = frozenset({"", "?", "unknown", "unseen", "none", "null", "n/a", "na", "not seen"})


def known_name(value):
    return type(value) is str and bool(value.strip()) and " ".join(value.split()).casefold() not in UNKNOWN


def canonical_token(value):
    """Normalize cosmetic input only; unresolved aliases/forms stay distinct."""
    return " ".join(value.split()).casefold()


@dataclass(frozen=True)
class MetaOpponentTeam:
    source: str
    battle_id: str
    reported_date: date
    observed_date: date | None
    format_id: str
    league: str
    source_kind: str
    opponent_team: tuple[str, str, str]

    def __post_init__(self):
        if any(type(x) is not str or not x.strip() for x in
               (self.source, self.battle_id, self.format_id, self.league)):
            raise ValueError("Meta evidence requires source, battle, format and league identifiers")
        if type(self.reported_date) is not date or (self.observed_date is not None and
                                                   type(self.observed_date) is not date):
            raise ValueError("Meta dates must be valid calendar dates")
        if self.source_kind not in SOURCE_KINDS:
            raise ValueError("Invalid meta source kind")
        if (type(self.opponent_team) is not tuple or len(self.opponent_team) != 3 or
                not all(known_name(x) for x in self.opponent_team)):
            raise ValueError("Meta evidence requires all three observed opposing Pokémon")
        if len({canonical_token(x) for x in self.opponent_team}) != 3:
            raise ValueError("Opponent team cannot repeat identical Pokémon tokens")

    @property
    def identity(self):
        return self.source, self.battle_id

    def as_record(self):
        return dict(zip(FIELDS, (self.source, self.battle_id, self.reported_date.isoformat(),
                    self.observed_date.isoformat() if self.observed_date else "",
                    self.format_id, self.league, self.source_kind, *self.opponent_team)))

    @classmethod
    def from_record(cls, row):
        if type(row) is not dict or set(row) != set(FIELDS):
            raise ValueError("Meta record allows only opponent-team fields; no personal results or ELO")
        return cls(
            row["source"], row["battle_id"], date.fromisoformat(row["reported_date"]),
            date.fromisoformat(row["observed_date"]) if row["observed_date"] else None,
            row["format_id"], row["league"], row["source_kind"],
            (row["opp_lead"], row["opp_second"], row["opp_third"]),
        )


def project_private(row: LoggedBattle, *, source="local-personal-journal", league=None):
    """The only projection from private outcomes to meta; never reads result/own team."""
    if not isinstance(row, LoggedBattle):
        raise ValueError("Expected a validated private battle")
    if len(row.opponents_seen) != 3 or not all(known_name(x) for x in row.opponents_seen):
        return None
    if len({canonical_token(x) for x in row.opponents_seen}) != 3:
        raise ValueError("Opponent team cannot repeat identical Pokémon tokens")
    if row.league is not None and league is not None and row.league != league:
        raise ValueError("Explicit projection league conflicts with the saved journal league")
    league = row.league if row.league is not None else league
    if league is None:
        raise ValueError("Journal league is unknown; supply an explicit league before meta projection")
    return MetaOpponentTeam(source, row.battle_id, row.observed_date,
                            row.observed_date, row.format_id, league, "self_report",
                            row.opponents_seen)


def unique(rows):
    found = {}
    for row in rows:
        if not isinstance(row, MetaOpponentTeam):
            raise ValueError("Expected a complete opponent team")
        if row.identity in found and found[row.identity] != row:
            raise ValueError("Conflicting duplicate source/battle ID")
        found[row.identity] = row
    return tuple(found.values())


def parse_csv(content):
    reader = csv.DictReader(StringIO(content))
    if reader.fieldnames is None or tuple(reader.fieldnames) != FIELDS:
        raise ValueError("Meta CSV must have the exact opponent-only schema")
    return unique(MetaOpponentTeam.from_record(row) for row in reader)


def render_csv(rows):
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in unique(rows):
        writer.writerow(row.as_record())
    return stream.getvalue()


def read_jsonl(filename, *, diagnostics=None):
    path = _private_path(filename)
    if not path.exists():
        return ()
    if diagnostics is not None:
        found = {}
        with path.open(encoding="utf-8") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    row = MetaOpponentTeam.from_record(json.loads(line))
                except (ValueError, TypeError, KeyError):
                    diagnostics.append({"store": "opponent_meta", "line": number,
                                        "reason": "Invalid stored opponent team; inspect this line in a backed-up copy of the meta file."})
                    continue
                if row.identity in found and found[row.identity] != row:
                    diagnostics.append({"store": "opponent_meta", "line": number,
                                        "reason": "Conflicting source/battle identifier; excluded from meta."})
                    found[row.identity] = None
                    continue
                found[row.identity] = row
        return tuple(row for row in found.values() if row is not None)
    with path.open(encoding="utf-8") as stream:
        return unique(MetaOpponentTeam.from_record(json.loads(line))
                      for line in stream if line.strip())


def import_jsonl(filename, records):
    """Explicit local import. Never accept private outcomes, even if callers supply them."""
    path = _private_path(filename)
    incoming = unique(MetaOpponentTeam.from_record(item) for item in records)
    original = read_jsonl(path)
    combined = unique((*original, *incoming))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, path_tmp = tempfile.mkstemp(dir=path.parent, prefix="meta-import-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            for row in combined:
                stream.write(json.dumps(row.as_record(), sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(path_tmp, path)
    finally:
        Path(path_tmp).unlink(missing_ok=True)
    return {"status": "saved_locally", "added": len(combined) - len(original),
            "complete_team_count": len(combined), "personal_results_in_meta": False}


def report(rows, *, format_id, league="great", source_kind=None):
    if (type(format_id) is not str or not format_id.strip() or
            type(league) is not str or not league.strip() or
            (source_kind is not None and source_kind not in SOURCE_KINDS)):
        raise ValueError("Exact meta format, league and optional source kind required")
    selected = [row for row in unique(rows)
                if row.format_id == format_id and row.league == league and
                (source_kind is None or row.source_kind == source_kind)]
    canonical = [tuple(canonical_token(name) for name in row.opponent_team) for row in selected]
    teams = Counter(canonical)
    leads = Counter(team[0] for team in canonical)
    species = Counter(name for team in canonical for name in set(team))
    return {
        "format_id": format_id, "league": league, "source_kind": source_kind,
        "complete_opponent_teams": len(selected), "contributing_sources": len({x.source for x in selected}),
        "unknown_actual_battle_date": sum(x.observed_date is None for x in selected),
        "teams": [{"opponents": list(t), "count": n} for t, n in
                  sorted(teams.items(), key=lambda x: (-x[1], x[0]))],
        "leads": [{"species": t, "count": n} for t, n in
                  sorted(leads.items(), key=lambda x: (-x[1], x[0]))],
        "species": [{"species": t, "count": n} for t, n in
                    sorted(species.items(), key=lambda x: (-x[1], x[0]))],
        "note": "Only completely observed opposing teams; descriptive self-selected sample. "
                "Counts normalize casing and whitespace only; aliases and forms remain unresolved tokens. "
                "Outcomes, owner teams and ELO excluded. Contributor independence and "
                "population representativeness not verified.",
    }
