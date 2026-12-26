"""Truth-preserving opponent battle observations and dated meta samples.

This layer describes *what was observed*, not the population distribution.
It never infers unrevealed backline, moves, or skill from a team archetype.
A missing battle date stays missing. The day a note was received is not a
battle date, and a rating written after a set is not the rating at the
start of each battle.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from math import exp, isfinite, log, sqrt
import json
from typing import Iterable

from .evidence_schema import require_json_array
from .meta_opponent_log import known_name
from .battle_log_details import BattleDetails

KINDS = frozenset({"firsthand", "self_report", "crowdsourced", "published_footage", "tournament"})
RESULTS = frozenset({"win", "loss", "tie", None})


@dataclass(frozen=True)
class Observation:
    source: str
    battle_id: str
    observed_date: date | None
    format_id: str
    league: str
    source_kind: str
    opponent_lead: str | None
    opponent_backline: tuple[str | None, str | None] = (None, None)
    opponent_moves_seen: tuple[tuple[str, str], ...] = ()
    rating: int | None = None
    result: str | None = None
    reported_date: date | None = None
    rating_after_set: int | None = None
    cup_rotation: str = ""
    battle_details: BattleDetails | None = None

    def __post_init__(self):
        if any(not isinstance(value, str) or not value.strip() for value in
               (self.source, self.battle_id, self.format_id, self.league)):
            raise ValueError("Missing observation identity or format")
        if self.source_kind not in KINDS or self.result not in RESULTS:
            raise ValueError("Unsupported source kind or result")
        if self.observed_date is None and self.reported_date is None:
            raise ValueError("A battle needs a battle date or the date the note was received")
        if self.observed_date is not None and type(self.observed_date) is not date:
            raise ValueError("observed_date must be a calendar date or unknown")
        if self.reported_date is not None and type(self.reported_date) is not date:
            raise ValueError("reported_date must be a calendar date or unknown")
        if type(self.cup_rotation) is not str:
            raise ValueError("Cup rotation must be text")
        if self.battle_details is not None and type(self.battle_details) is not BattleDetails:
            raise ValueError("Expected validated battle_details or unknown")
        for label, rating in (("rating", self.rating), ("rating_after_set", self.rating_after_set)):
            if rating is not None and (type(rating) is not int or not 0 <= rating <= 5000):
                raise ValueError(f"Invalid or ungrounded {label}")
        if type(self.opponent_backline) is not tuple or len(self.opponent_backline) != 2:
            raise ValueError("Backline must contain a tuple with two entries (use None for unseen)")
        for token in (self.opponent_lead, *self.opponent_backline):
            if token is not None and (not isinstance(token, str) or not token.strip()):
                raise ValueError("Invalid observed Pokémon identifier")
        if type(self.opponent_moves_seen) is not tuple or any(
                type(p) is not tuple or len(p) != 2 or
                not all(isinstance(s, str) and s.strip() for s in p)
                for p in self.opponent_moves_seen):
            raise ValueError("Invalid moves-seen pairs")

    @classmethod
    def from_json(cls, row: dict) -> "Observation":
        known = {"source", "battle_id", "observed_date", "format_id", "league",
                 "source_kind", "opponent_lead", "opponent_backline",
                 "opponent_moves_seen", "rating", "result", "reported_date",
                 "rating_after_set", "cup_rotation", "battle_details"}
        if type(row) is not dict or set(row) - known:
            raise ValueError("Unknown observation fields; schema mismatch")
        copy = dict(row)
        if copy.get("battle_details") is not None:
            copy["battle_details"] = BattleDetails.from_json(copy["battle_details"])
        raw_day = copy["observed_date"]
        copy["observed_date"] = date.fromisoformat(raw_day) if raw_day else None
        if "reported_date" in copy:
            raw_reported = copy["reported_date"]
            copy["reported_date"] = date.fromisoformat(raw_reported) if raw_reported else None
        if copy.get("cup_rotation") is None:
            copy["cup_rotation"] = ""
        if "rating_after_set" in copy and copy["rating_after_set"] is not None:
            if type(copy["rating_after_set"]) is not int:
                raise ValueError("rating_after_set must be an integer or unknown")
        if "opponent_backline" in copy:
            copy["opponent_backline"] = require_json_array(
                copy["opponent_backline"], "opponent_backline")
        if "opponent_moves_seen" in copy:
            values = require_json_array(copy["opponent_moves_seen"], "opponent_moves_seen")
            copy["opponent_moves_seen"] = tuple(
                require_json_array(v, "opponent_moves_seen member") for v in values)
        return cls(**copy)


def read_jsonl(lines: Iterable[str]) -> tuple[Observation, ...]:
    found = {}
    for line_number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = Observation.from_json(json.loads(line))
        except (TypeError, ValueError, KeyError, json.JSONDecodeError) as e:
            raise ValueError(f"Invalid observation at line {line_number}: {e}") from e
        key = row.source, row.battle_id
        if key in found and found[key] != row:
            raise ValueError(f"Conflicting duplicate battle at line {line_number}: {key}")
        found[key] = row
    return tuple(found.values())


def _wilson(p: float, n_eff: float, z: float = 1.96) -> tuple[float, float]:
    if n_eff <= 0 or p is None:
        return 0.0, 1.0
    denom = 1 + z*z / n_eff
    center = (p + z*z / (2*n_eff)) / denom
    radius = z * sqrt((p*(1-p) + z*z/(4*n_eff)) / n_eff) / denom
    return max(0.0, center-radius), min(1.0, center+radius)


def lead_distribution(observations: Iterable[Observation], *, format_id: str,
                      league: str, source_kind: str, as_of: date,
                      rating_min: int | None = None,
                      rating_max: int | None = None,
                      max_age_days: int = 30,
                      half_life_days: float = 7.0) -> dict:
    """Meta lead shares from COMPLETE three-Pokémon opposing teams only.

    Partial sightings can remain in private observations but never count as
    meta evidence. Intervals describe the eligible volunteer sample only.
    They do not correct reporting or source-selection bias.
    """
    if source_kind not in KINDS:
        raise ValueError("Choose one source kind; mixing sources requires explicit modeling")
    if (type(as_of) is not date or
            not isinstance(format_id, str) or not format_id.strip() or
            not isinstance(league, str) or not league.strip() or
            type(max_age_days) is not int or max_age_days < 0 or
            type(half_life_days) not in (int, float) or
            not isfinite(half_life_days) or half_life_days <= 0):
        raise ValueError("Invalid meta analysis scope")
    if any(v is not None and (type(v) is not int or not 0 <= v <= 5000)
           for v in (rating_min, rating_max)):
        raise ValueError("Invalid rating interval")
    if rating_min is not None and rating_max is not None and rating_min > rating_max:
        raise ValueError("Invalid rating interval")
    deduped = {}
    for obs in observations:
        key = obs.source, obs.battle_id
        if key in deduped and deduped[key] != obs:
            raise ValueError("Conflicting duplicate observations")
        deduped[key] = obs
    accepted = []
    eligible = 0
    unseen_leads = 0
    incomplete_teams = 0
    unknown_battle_date = 0
    for row in deduped.values():
        if row.format_id != format_id or row.league != league or row.source_kind != source_kind:
            continue
        # A receipt date must not stand in for the day the battle was played.
        if row.observed_date is None:
            unknown_battle_date += 1
            continue
        age = (as_of - row.observed_date).days
        if age < 0 or age > max_age_days:
            continue
        if (rating_min is not None or rating_max is not None) and row.rating is None:
            continue
        if rating_min is not None and row.rating < rating_min:
            continue
        if rating_max is not None and row.rating > rating_max:
            continue
        eligible += 1
        if not all(known_name(x) for x in (row.opponent_lead, *row.opponent_backline)):
            incomplete_teams += 1
            if not known_name(row.opponent_lead):
                unseen_leads += 1
            continue
        accepted.append((row.opponent_lead, age))
    # Relative time-decay leaves shares and effective sample size unchanged,
    # but prevents all old observations underflowing simultaneously to zero.
    most_recent_age = min((age for _, age in accepted), default=0)
    weighted = [(name, exp(-log(2) * ((age - most_recent_age) / half_life_days)))
                for name, age in accepted]
    total = sum(w for _, w in weighted)
    ess = total*total / sum(w*w for _, w in weighted) if weighted else 0.0
    names = sorted({name for name,_ in weighted})
    rates = []
    for name in names:
        weight = sum(w for n,w in weighted if n == name)
        count = sum(1 for n,_ in accepted if n == name)
        p = weight / total
        lo,hi = _wilson(p,ess)
        rates.append({"species_id":name,"observed_count":count,"weighted_share":p,
                      "sample_interval_95": [lo,hi]})
    rates.sort(key=lambda a:(-a["weighted_share"],a["species_id"]))
    return {
        "format_id":format_id, "league":league, "source_kind":source_kind,
        "as_of":as_of.isoformat(), "rating_min":rating_min, "rating_max":rating_max,
        "max_age_days":max_age_days, "half_life_days":half_life_days,
        "eligible_battles":eligible, "known_leads":len(accepted),
        "complete_opponent_teams":len(accepted), "excluded_incomplete_teams":incomplete_teams,
        "excluded_unknown_battle_date":unknown_battle_date,
        "unseen_leads":unseen_leads, "effective_n":ess,
        "lead_rates":rates,
        "warning":"Observational sample only; intervals do not correct selection, uploader, or reporting bias.",
    }
