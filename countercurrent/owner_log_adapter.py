"""Import the owner's reviewed GBL CSV without inventing unrevealed teams.

Even a row with a video reference is self-reported until a separate video
review explicitly verifies the evidence. A blank battle date stays blank.
A rating written after a set is not the rating at the start of each battle.
His own leads, when known only for the session, stay in the session file.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date, datetime
from io import StringIO
import json

from .meta_opponent_log import MetaOpponentTeam, canonical_token
from .observations import Observation
from .battle_log_details import details_from_csv, moves_from_csv

EXPECTED = frozenset({
    "battle_id", "date_time_local", "league", "cup", "elo_before",
    "opp_lead", "opp_second", "opp_third", "result",
    "video_file_ref", "reviewed",
})

# Session facts and ambiguous legacy aliases cannot assign a per-battle lead.
# The optional my_lead column is an explicitly recorded lead for THIS battle.
BATTLE_LEAD_COLUMNS = frozenset({
    "owner_lead", "your_lead", "your_team", "owner_team",
    "owner_team_named_order", "session_opening_lead", "session_later_lead",
    "lead_note", "lead_note_verbatim", "lead_clarification",
    "lead_switch_battle", "per_battle_lead",
})
TRAINER_NAME_COLUMNS = frozenset({
    "trainer", "trainer_name", "opponent_trainer", "opponent_name",
    "player", "player_name", "opp_trainer", "opp_name",
})
BATTLE_COLUMNS = (
    "battle_id", "date_time_local", "reported_date", "league", "cup",
    "cup_rotation", "elo_before", "rating_after_set", "opp_lead",
    "opp_second", "opp_third", "result", "video_file_ref", "reviewed",
)
SESSION_FIELDS = (
    "reported_date", "battle_date", "league", "cup", "cup_rotation",
    "owner_team_named_order", "session_opening_lead", "session_later_lead",
    "lead_switch_battle", "lead_switch_phrase", "lead_note_verbatim",
    "lead_clarification",
)
LEAGUE_NAMES = {
    "great league": "Great League",
    "ultra league": "Ultra League",
    "master league": "Master League",
}
LEAGUE_IDS = {"great league": "great", "ultra league": "ultra", "master league": "master"}


def _bool(value: str) -> bool:
    normalized = (value or "").strip().casefold()
    if normalized in {"true", "yes", "1"}:
        return True
    if normalized in {"false", "no", "0", ""}:
        return False
    raise ValueError(f"Invalid reviewed flag: {value!r}")


def _species(value: str) -> str | None:
    text = (value or "").strip()
    if not text or text.lower() in {"?", "unknown", "unseen"}:
        return None
    # Display names are retained verbatim; a later entity-resolution pass must
    # match exact forms against the verified mechanics catalog.
    return text


def _headers(reader: csv.DictReader) -> tuple[str, ...]:
    if reader.fieldnames is None:
        raise ValueError("Missing expected owner battle-log columns")
    headers = tuple((name or "").strip() for name in reader.fieldnames)
    if len(set(headers)) != len(headers) or any(not name for name in headers):
        raise ValueError("Duplicate or blank battle-log column")
    reader.fieldnames = list(headers)
    return headers


def _rating(value: str, *, row_number: int, label: str) -> int | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        rating = int(text)
    except ValueError as exc:
        raise ValueError(f"Unverified or invalid {label} in row {row_number}") from exc
    if type(rating) is not int or not 0 <= rating <= 5000:
        raise ValueError(f"Unverified or invalid {label} in row {row_number}")
    return rating


def _calendar(value: str, *, row_number: int, label: str) -> date | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError(f"Invalid {label} at row {row_number}") from exc


def parse_owner_log(csv_text: str, *, format_id: str, expected_cup: str,
                    source: str = "owner-gbl-log") -> tuple[Observation, ...]:
    if not format_id.strip() or not source.strip() or not expected_cup.strip():
        raise ValueError("Source, cup name, and exact format_id required")
    reader = csv.DictReader(StringIO(csv_text))
    headers = _headers(reader)
    if not EXPECTED.issubset(headers):
        raise ValueError("Missing expected owner battle-log columns")
    folded = {name.casefold() for name in headers}
    leaked_leads = BATTLE_LEAD_COLUMNS.intersection(folded)
    if leaked_leads:
        raise ValueError(
            "Session leads and the owner's team belong in the session file, "
            "not on a battle row: " + ", ".join(sorted(leaked_leads)))
    leaked_names = TRAINER_NAME_COLUMNS.intersection(folded)
    if leaked_names:
        raise ValueError(
            "Strip or hash other players' trainer names before saving a battle log: "
            + ", ".join(sorted(leaked_names)))
    records = {}
    for n, row in enumerate(reader, 2):
        if None in row or any(row[name] is None for name in EXPECTED):
            raise ValueError(f"Malformed CSV at row {n}; quote JSON cells with csv.DictWriter")
        if not _bool(row["reviewed"]):
            continue
        if canonical_token(row["cup"] or "") != canonical_token(expected_cup):
            continue
        identifier = (row["battle_id"] or "").strip()
        if not identifier:
            raise ValueError(f"Reviewed row {n} has no battle id")
        time = (row["date_time_local"] or "").strip()
        if time:
            try:
                battle_date = datetime.fromisoformat(time).date()
            except ValueError as exc:
                raise ValueError(f"Invalid recorded date at row {n}") from exc
        else:
            battle_date = None
        reported = _calendar(row.get("reported_date") or "", row_number=n,
                             label="receipt date")
        if battle_date is None and reported is None:
            raise ValueError(
                f"Row {n} needs a battle date or the date the note was received")
        league = (row["league"] or "").strip().casefold()
        if league not in LEAGUE_IDS:
            raise ValueError(f"Unrecognized league in row {n}: {league!r}")
        rating = _rating(row["elo_before"], row_number=n, label="rating")
        rating_after = _rating(row.get("rating_after_set") or "", row_number=n,
                               label="rating after the set")
        result = (row["result"] or "").strip().upper()
        mapped = {"W": "win", "L": "loss", "T": "tie", "": "unknown"}
        if result not in mapped:
            raise ValueError(f"Unknown result at row {n}")
        try:
            details = details_from_csv(row)
            moves = moves_from_csv(row)
        except ValueError as exc:
            raise ValueError(f"Invalid battle details at row {n}: {exc}") from exc
        seen = {_species(row[name]) for name in ("opp_lead", "opp_second", "opp_third")}
        if any(pokemon.strip().casefold() not in {s.casefold() for s in seen if s}
               for pokemon, _ in moves):
            raise ValueError(f"Observed move at row {n} must name a seen opponent")
        obs = Observation(
            source=source, battle_id=identifier, observed_date=battle_date,
            format_id=format_id, league=LEAGUE_IDS[league],
            source_kind="self_report",
            opponent_lead=_species(row["opp_lead"]),
            opponent_backline=(_species(row["opp_second"]), _species(row["opp_third"])),
            rating=rating, result=mapped[result] if result in {"W", "L", "T"} else None,
            reported_date=reported, rating_after_set=rating_after,
            cup_rotation=(row.get("cup_rotation") or "").strip(),
            opponent_moves_seen=moves, battle_details=details,
        )
        if obs.battle_id in records and records[obs.battle_id] != obs:
            raise ValueError(f"Conflicting duplicate battle id {obs.battle_id}")
        records[obs.battle_id] = obs
    return tuple(records.values())


def export_observations(rows: tuple[Observation, ...]) -> str:
    out = []
    for obs in rows:
        value = {
            "source": obs.source, "battle_id": obs.battle_id,
            "observed_date": obs.observed_date.isoformat() if obs.observed_date else None,
            "reported_date": obs.reported_date.isoformat() if obs.reported_date else None,
            "format_id": obs.format_id, "league": obs.league,
            "source_kind": obs.source_kind,
            "opponent_lead": obs.opponent_lead,
            "opponent_backline": list(obs.opponent_backline),
            "opponent_moves_seen": list(obs.opponent_moves_seen),
            "rating": obs.rating, "rating_after_set": obs.rating_after_set,
            "cup_rotation": obs.cup_rotation, "result": obs.result,
        }
        if obs.battle_details is not None:
            value["battle_details"] = obs.battle_details.as_record()
        out.append(json.dumps(value, sort_keys=True))
    return "\n".join(out) + "\n" if out else ""


def _battle_line(line: str, *, line_number: int) -> tuple[tuple[str, str, str], str]:
    parts = line.rsplit(None, 1)
    if len(parts) != 2 or parts[1].upper() not in {"W", "L", "T"}:
        raise ValueError(f"Unrecognized shorthand line {line_number}")
    names = tuple(piece.strip() for piece in parts[0].split(","))
    if len(names) != 3 or any(not name for name in names):
        raise ValueError(f"Shorthand line {line_number} needs three opponent names")
    return (names[0], names[1], names[2]), parts[1].upper()


def _shorthand_sets(text: str) -> tuple[tuple[int | None, tuple[tuple[tuple[str, str, str], str], ...]], ...]:
    """Opponent lines are `Name, Name, Name W`. `-2183` is the rating after that set.

    The hyphen is the owner's mark. The number is the rating, not a point loss.
    """
    groups = []
    current = []
    for line_number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("-"):
            number = line[1:].strip()
            if not number.isdecimal():
                raise ValueError(f"Unrecognized shorthand line {line_number}")
            rating = int(number)
            if not current:
                raise ValueError(f"Rating line {line_number} does not follow any battles")
            if not 0 <= rating <= 5000:
                raise ValueError(f"Unverified or invalid rating after the set on line {line_number}")
            groups.append((rating, tuple(current)))
            current = []
            continue
        current.append(_battle_line(line, line_number=line_number))
    if current:
        groups.append((None, tuple(current)))
    return tuple(groups)


def shorthand_to_csv(text: str, *, reported_date: date, league: str, cup: str,
                     cup_rotation: str = "") -> str:
    """Convert the owner's shorthand into battle rows.

    Does not read or write his own team or leads. Those belong on the session
    record. Does not turn the receipt date into a battle date, and does not
    turn the post-set rating into elo_before.
    """
    if type(reported_date) is not date:
        raise ValueError("The date the note was received is required")
    display = LEAGUE_NAMES.get((league or "").strip().casefold())
    if display is None:
        raise ValueError("League must be Great League, Ultra League, or Master League")
    cup_name = (cup or "").strip()
    if not cup_name:
        raise ValueError("Cup name is required")
    if type(cup_rotation) is not str:
        raise ValueError("Cup rotation must be text")
    rows = []
    prefix = f"received-{reported_date.isoformat()}"
    for set_number, (rating, battles) in enumerate(_shorthand_sets(text), 1):
        for index, (names, result) in enumerate(battles, 1):
            rows.append({
                "battle_id": f"{prefix}-set{set_number}-{index:02d}",
                "date_time_local": "",
                "reported_date": reported_date.isoformat(),
                "league": display,
                "cup": cup_name,
                "cup_rotation": cup_rotation.strip(),
                "elo_before": "",
                "rating_after_set": "" if rating is None else str(rating),
                "opp_lead": names[0],
                "opp_second": names[1],
                "opp_third": names[2],
                "result": result,
                "video_file_ref": "",
                "reviewed": "True",
            })
    return _write_csv(BATTLE_COLUMNS, rows)


def _named_team(value: str) -> tuple[str, str, str] | None:
    text = (value or "").strip()
    if not text:
        return None
    parts = tuple(piece.strip() for piece in text.split("|"))
    if len(parts) != 3 or any(not part for part in parts):
        raise ValueError("Owner team must be three pipe-separated names, or blank when unknown")
    return parts  # type: ignore[return-value]


def _session_lead(value: str, team: tuple[str, str, str] | None, label: str) -> str:
    text = (value or "").strip()
    if text and team is not None and text not in team:
        raise ValueError(f"{label} {text!r} is not one of the named teammates")
    return text


@dataclass(frozen=True)
class OwnerSession:
    """Facts that apply to the whole sitting, not to one battle.

    session_opening_lead and session_later_lead are not per-battle leads.
    lead_switch_battle stays blank when the switch battle was not stated.
    lead_note_verbatim is his wording and is not edited to match a later clarification.
    """

    reported_date: date
    battle_date: date | None
    league: str
    cup: str
    cup_rotation: str
    owner_team_named_order: tuple[str, str, str] | None
    session_opening_lead: str
    session_later_lead: str
    lead_switch_battle: str
    lead_switch_phrase: str
    lead_note_verbatim: str
    lead_clarification: str

    def __post_init__(self):
        if type(self.reported_date) is not date:
            raise ValueError("The date the note was received is required")
        if self.battle_date is not None and type(self.battle_date) is not date:
            raise ValueError("Battle date must be a calendar date or unknown")
        if LEAGUE_NAMES.get((self.league or "").strip().casefold()) is None:
            raise ValueError("League must be Great League, Ultra League, or Master League")
        if not (self.cup or "").strip():
            raise ValueError("Cup name is required")
        for label, value in (
                ("cup_rotation", self.cup_rotation),
                ("session_opening_lead", self.session_opening_lead),
                ("session_later_lead", self.session_later_lead),
                ("lead_switch_battle", self.lead_switch_battle),
                ("lead_switch_phrase", self.lead_switch_phrase),
                ("lead_note_verbatim", self.lead_note_verbatim),
                ("lead_clarification", self.lead_clarification)):
            if type(value) is not str:
                raise ValueError(f"{label} must be text")
        team = self.owner_team_named_order
        if team is not None and (type(team) is not tuple or len(team) != 3
                                 or any(type(name) is not str or not name.strip() for name in team)):
            raise ValueError("Owner team must be three names or unknown")
        object.__setattr__(self, "session_opening_lead",
                           _session_lead(self.session_opening_lead, team, "Opening lead"))
        object.__setattr__(self, "session_later_lead",
                           _session_lead(self.session_later_lead, team, "Later lead"))

    def as_record(self) -> dict[str, str]:
        team = "" if self.owner_team_named_order is None else "|".join(self.owner_team_named_order)
        return {
            "reported_date": self.reported_date.isoformat(),
            "battle_date": "" if self.battle_date is None else self.battle_date.isoformat(),
            "league": LEAGUE_NAMES[self.league.strip().casefold()],
            "cup": self.cup.strip(),
            "cup_rotation": self.cup_rotation.strip(),
            "owner_team_named_order": team,
            "session_opening_lead": self.session_opening_lead.strip(),
            "session_later_lead": self.session_later_lead.strip(),
            "lead_switch_battle": self.lead_switch_battle.strip(),
            "lead_switch_phrase": self.lead_switch_phrase.strip(),
            "lead_note_verbatim": self.lead_note_verbatim,
            "lead_clarification": self.lead_clarification,
        }

    @classmethod
    def from_record(cls, row: dict) -> "OwnerSession":
        if type(row) is not dict or set(row) != set(SESSION_FIELDS):
            raise ValueError("Session record allows only session-level fields")
        return cls(
            date.fromisoformat(row["reported_date"]),
            date.fromisoformat(row["battle_date"]) if row["battle_date"] else None,
            row["league"], row["cup"], row["cup_rotation"],
            _named_team(row["owner_team_named_order"]),
            row["session_opening_lead"], row["session_later_lead"],
            row["lead_switch_battle"], row["lead_switch_phrase"],
            row["lead_note_verbatim"], row["lead_clarification"],
        )


def parse_owner_session(csv_text: str) -> tuple[OwnerSession, ...]:
    reader = csv.DictReader(StringIO(csv_text))
    if reader.fieldnames is None or tuple(name.strip() for name in reader.fieldnames) != SESSION_FIELDS:
        raise ValueError("Session CSV must have the exact session-level columns")
    found = []
    for row in reader:
        found.append(OwnerSession.from_record(row))
    return tuple(found)


def render_owner_session(rows: tuple[OwnerSession, ...]) -> str:
    return _write_csv(SESSION_FIELDS, [row.as_record() for row in rows])


def opponent_meta_rows(observations: tuple[Observation, ...]) -> tuple[MetaOpponentTeam, ...]:
    """Opponent teams only. Drops wins, ratings, the owner's team, and leads."""
    rows = []
    for obs in observations:
        names = (obs.opponent_lead, *obs.opponent_backline)
        if not all(isinstance(name, str) and name.strip() for name in names):
            continue
        if obs.reported_date is None:
            raise ValueError(
                "Opponent meta needs the date the note was received when a row is exported")
        rows.append(MetaOpponentTeam(
            obs.source, obs.battle_id, obs.reported_date, obs.observed_date,
            obs.format_id, obs.league, obs.source_kind, names))  # type: ignore[arg-type]
    return tuple(rows)


def _write_csv(fieldnames: tuple[str, ...], rows: list[dict]) -> str:
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return stream.getvalue()
