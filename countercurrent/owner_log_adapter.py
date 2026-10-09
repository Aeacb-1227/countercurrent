"""Import the owner's reviewed GBL CSV without inventing unrevealed teams.

Even a row with a video reference is self-reported until a separate video review explicitly verifies the evidence.
"""
from __future__ import annotations
import csv
from datetime import datetime
from io import StringIO
from pathlib import Path
import json
from .observations import Observation

EXPECTED = frozenset({
    "battle_id", "date_time_local", "league", "cup", "elo_before",
    "opp_lead", "opp_second", "opp_third", "result",
    "video_file_ref", "reviewed",
})

def _bool(value: str) -> bool:
    normalized=(value or "").strip().casefold()
    if normalized in {"true","yes","1"}:
        return True
    if normalized in {"false","no","0",""}:
        return False
    raise ValueError(f"Invalid reviewed flag: {value!r}")

def _species(value: str) -> str | None:
    text=(value or "").strip()
    if not text or text.lower() in {"?", "unknown", "unseen"}:
        return None
    # Display names are retained verbatim; a later entity-resolution pass must
    # match exact forms against the verified mechanics catalog.
    return text

def parse_owner_log(csv_text: str, *, format_id: str, expected_cup: str,
                    source: str = "owner-gbl-log") -> tuple[Observation, ...]:
    if not format_id.strip() or not source.strip() or not expected_cup.strip():
        raise ValueError("Source, cup name, and exact format_id required")
    reader=csv.DictReader(StringIO(csv_text))
    if reader.fieldnames is None or not EXPECTED.issubset(reader.fieldnames):
        raise ValueError("Missing expected owner battle-log columns")
    records={}
    for n,row in enumerate(reader,2):
        if not _bool(row["reviewed"]):
            continue
        if (row["cup"] or "").strip().casefold() != expected_cup.strip().casefold():
            continue
        identifier=(row["battle_id"] or "").strip()
        if not identifier:
            raise ValueError(f"Reviewed row {n} has no battle id")
        time=(row["date_time_local"] or "").strip()
        try:
            battle_date=datetime.fromisoformat(time).date()
        except ValueError as exc:
            raise ValueError(f"Invalid recorded date at row {n}") from exc
        league=(row["league"] or "").strip().casefold()
        league_ids={"great league":"great","ultra league":"ultra","master league":"master"}
        if league not in league_ids:
            raise ValueError(f"Unrecognized league in row {n}: {league!r}")
        text=(row["elo_before"] or "").strip()
        try:
            rating=int(text) if text else None
        except ValueError as exc:
            raise ValueError(f"Unverified or invalid rating in row {n}") from exc
        result=(row["result"] or "").strip().upper()
        mapped={"W":"win", "L":"loss", "T":"tie", "":"unknown"}
        if result not in mapped:
            raise ValueError(f"Unknown result at row {n}")
        obs=Observation(
            source=source,battle_id=identifier,observed_date=battle_date,
            format_id=format_id,league=league_ids[league],
            source_kind="self_report",
            opponent_lead=_species(row["opp_lead"]),
            opponent_backline=(_species(row["opp_second"]),_species(row["opp_third"])),
            rating=rating,result=mapped[result] if result in {"W","L","T"} else None,
        )
        if obs.battle_id in records and records[obs.battle_id] != obs:
            raise ValueError(f"Conflicting duplicate battle id {obs.battle_id}")
        records[obs.battle_id]=obs
    return tuple(records.values())

def export_observations(rows: tuple[Observation,...]) -> str:
    out=[]
    for obs in rows:
        value={
            "source":obs.source,"battle_id":obs.battle_id,
            "observed_date":obs.observed_date.isoformat(),
            "format_id":obs.format_id,"league":obs.league,
            "source_kind":obs.source_kind,
            "opponent_lead":obs.opponent_lead,
            "opponent_backline":list(obs.opponent_backline),
            "opponent_moves_seen":list(obs.opponent_moves_seen),
            "rating":obs.rating,"result":obs.result,
        }
        out.append(json.dumps(value,sort_keys=True))
    return "\n".join(out)+"\n" if out else ""
