"""Private local same-day Pokémon GO battle log and cautious personal report.

Not a ranked team optimizer, meta population estimator, or evidence of an
unplayed team. Does not access the network or silently import roster details.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
import json
import os
from pathlib import Path
from secrets import token_hex

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS = {"W", "L", "T"}
MIN_PERSONAL_TREND_BATTLES = 20


def _name(value: str) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError("A known Pokémon name is required")
    normal = " ".join(value.split())
    if normal.casefold() in {"?", "unknown", "unseen", "none", "n/a", "na"}:
        raise ValueError("Omit unseen opponents rather than invent placeholders")
    return normal


def _group_name(value: str) -> str:
    """Aggregate cosmetic input differences, not different Pokémon forms."""
    return _name(value).casefold()


def _names(value: str, *, minimum: int, maximum: int) -> tuple[str, ...]:
    if type(value) is not str:
        raise ValueError("Pokémon names must be comma-separated text")
    values = tuple(piece.strip() for piece in value.split(","))
    if not minimum <= len(values) <= maximum:
        raise ValueError("Incorrect Pokémon count")
    if any(not v for v in values):
        raise ValueError("Use only observed Pokémon; omit unknown/unseen slots")
    return tuple(_name(x) for x in values)


@dataclass(frozen=True)
class LoggedBattle:
    battle_id: str
    observed_date: date
    format_id: str
    your_team: tuple[str, str, str]
    opponents_seen: tuple[str, ...]
    result: str
    rating_before: int | None = None
    notes: str = ""

    def __post_init__(self):
        if not all(type(x) is str and x.strip()
                   for x in (self.battle_id, self.format_id)):
            raise ValueError("Battle id and exact format required")
        if (type(self.observed_date) is not date or self.result not in RESULTS or
                type(self.your_team) is not tuple or len(self.your_team) != 3 or
                type(self.opponents_seen) is not tuple or
                not 1 <= len(self.opponents_seen) <= 3):
            raise ValueError("Invalid date, result or battle teams")
        for name in (*self.your_team, *self.opponents_seen):
            _name(name)
        if (self.rating_before is not None and
                (type(self.rating_before) is not int or
                 not 0 <= self.rating_before <= 5000)):
            raise ValueError("Rating must be an integer in 0..5000 or unknown")
        if type(self.notes) is not str:
            raise ValueError("Notes must be text")

    def as_record(self) -> dict:
        row = asdict(self)
        row["observed_date"] = self.observed_date.isoformat()
        return row

    @classmethod
    def from_record(cls, row: dict) -> "LoggedBattle":
        if type(row) is not dict or set(row) != set(cls.__dataclass_fields__):
            raise ValueError("Unexpected logged-battle fields")
        row = dict(row)
        row["observed_date"] = date.fromisoformat(row["observed_date"])
        for key in ("your_team", "opponents_seen"):
            if type(row[key]) is not list:
                raise ValueError("Battle teams must be arrays")
            row[key] = tuple(row[key])
        return cls(**row)


def _private_path(filename: str | Path) -> Path:
    path = Path(filename).expanduser()
    if path.is_symlink():
        raise ValueError("Battle log may not be a symlink")
    resolved = path.resolve()
    if resolved == REPO_ROOT or REPO_ROOT in resolved.parents:
        raise ValueError("Private battle records must stay outside the Git repository")
    if any(parent.is_symlink() for parent in (path, *path.parents)):
        raise ValueError("Symlink parent is not allowed for a private battle log")
    return resolved


def read_log(filename: str | Path) -> tuple[LoggedBattle, ...]:
    path = _private_path(filename)
    if not path.exists():
        return ()
    found = {}
    with path.open("r", encoding="utf-8") as file:
        for n, line in enumerate(file, 1):
            if not line.strip():
                continue
            try:
                row = LoggedBattle.from_record(json.loads(line))
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f"Bad private battle log row {n}: {exc}") from exc
            if row.battle_id in found and found[row.battle_id] != row:
                raise ValueError("Conflicting duplicate battle in private log")
            found[row.battle_id] = row
    return tuple(found.values())


def append_battle(filename: str | Path, row: LoggedBattle) -> None:
    path = _private_path(filename)
    if row.battle_id in {r.battle_id for r in read_log(path)}:
        raise ValueError("Duplicate battle identifier")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    payload = (json.dumps(row.as_record(), sort_keys=True) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    try:
        os.fchmod(fd, 0o600)
        if os.write(fd, payload) != len(payload):
            raise OSError("Short append; inspect the log before continuing")
    finally:
        os.close(fd)


def personal_report(rows, *, format_id: str,
                    your_team: tuple[str, str, str] | None = None,
                    min_trend_battles: int = MIN_PERSONAL_TREND_BATTLES) -> dict:
    """A small sample is shown as raw observations but NEVER a meta prior.

    Unseen backlines are not treated as negative sightings. No opponent
    population probabilities or inferred wins for hypothetical edits.
    """
    if type(format_id) is not str or not format_id.strip():
        raise ValueError("Exact format required")
    if type(min_trend_battles) is not int or min_trend_battles < 10:
        raise ValueError("Personal trends need a minimum of 10 battles")
    if your_team is not None and (type(your_team) is not tuple or
                                  len(your_team) != 3 or
                                  any(type(n) is not str or not n.strip()
                                      for n in your_team)):
        raise ValueError("Exact lead-first team must be a triple")
    unique = {}
    for row in rows:
        if not isinstance(row, LoggedBattle):
            raise ValueError("Only validated battle records may be reported")
        if row.battle_id in unique and unique[row.battle_id] != row:
            raise ValueError("Conflicting duplicate battle")
        unique[row.battle_id] = row
    data = [x for x in unique.values() if x.format_id == format_id and
            (your_team is None or x.your_team == your_team)]
    data.sort(key=lambda x: (x.observed_date, x.battle_id))
    wins = sum(x.result == "W" for x in data)
    losses = sum(x.result == "L" for x in data)
    ties = sum(x.result == "T" for x in data)
    leads = Counter(_group_name(x.opponents_seen[0]) for x in data)
    known_any = Counter(name for x in data
                        for name in {_group_name(n) for n in x.opponents_seen})
    ready = len(data) >= min_trend_battles
    return {
        "status": ("descriptive_personal_trends_only" if ready
                   else "small_sample_observations_only"),
        "format_id": format_id,
        "team_filter": list(your_team) if your_team else None,
        "distinct_battles": len(data),
        "minimum_for_descriptive_trend": min_trend_battles,
        "results": {"W": wins, "L": losses, "T": ties},
        "observed_team_win_share": (
            wins / (wins + losses) if ready and wins + losses else None),
        "lead_sightings": [
            {"pokemon": name, "count": count,
             "observed_fraction": (count / len(data) if ready else None)}
            for name, count in sorted(leads.items(), key=lambda x:(-x[1], x[0]))],
        "any_position_sightings": [
            {"pokemon": name, "count": count,
             "observed_fraction": (count / len(data) if ready else None)}
            for name, count in sorted(known_any.items(),
                                      key=lambda x:(-x[1], x[0]))],
        "unseen_opponents_are_censored": True,
        "meta_population_estimate_available": False,
        "eligible_as_opponent_probability_weights": False,
        "team_advice_auto_updated": False,
        "warning": ("These are personal logs, not an independently sampled "
                    "GBL meta distribution. Small samples are only raw sightings; "
                    "even larger samples can be biased by player, Elo, date, "
                    "and whether opponents revealed their third Pokémon."),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Local battle log and non-overfitted personal report")
    parser.add_argument("--file", required=True,
                        help="Private JSONL path OUTSIDE the Git repository")
    sub = parser.add_subparsers(dest="command", required=True)
    record = sub.add_parser("add")
    record.add_argument("--format", required=True)
    record.add_argument("--team", required=True,
                        help="Your lead-first triple, comma separated")
    record.add_argument("--opponents", required=True,
                        help="Only observed opponents, lead first; 1..3")
    record.add_argument("--result", choices=sorted(RESULTS), required=True)
    record.add_argument("--rating", type=int)
    record.add_argument("--date", default=date.today().isoformat())
    record.add_argument("--notes", default="")
    summary = sub.add_parser("report")
    summary.add_argument("--format", required=True)
    summary.add_argument("--team",
                         help="Optional exact lead-first team, comma separated")
    args = parser.parse_args(argv)
    if args.command == "add":
        battle = LoggedBattle(
            token_hex(12), date.fromisoformat(args.date), args.format,
            _names(args.team, minimum=3, maximum=3),
            _names(args.opponents, minimum=1, maximum=3),
            args.result, args.rating, args.notes)
        append_battle(args.file, battle)
        print(json.dumps({"status":"saved_locally", "battle":battle.as_record()},
                         indent=2))
    else:
        team = _names(args.team, minimum=3, maximum=3) if args.team else None
        report = personal_report(read_log(args.file), format_id=args.format,
                                 your_team=team)
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
