"""Empirical opponent-response model for the Universal Great League project.

This module consumes PvPoke Training Analysis style JSON (or an equivalent live proxy) and
turns it into *scenario weights*, never candidate eligibility.  It preserves what the source
actually knows:

* performer rows identify an exact species + moveset string and sample count;
* team rows preserve the lead as the first slot;
* the two backline slots are unordered for analysis purposes because PvPoke alphabetizes them
  before storage;
* team/per-Pokemon ratings are performance evidence, not usage weights;
* usage is a proxy from Training battles (players + bots), not direct GBL telemetry.

No method in this file filters the universal candidate universe.  It only provides weighted
opponent scenarios/core co-occurrence for later stateful stress tests.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from itertools import combinations
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

if __package__:
    from .contextual_battle_features import OpponentScenario, ScenarioKind
else:
    from contextual_battle_features import OpponentScenario, ScenarioKind


@dataclass(frozen=True)
class TrainingAnalysisSource:
    last_updated: str
    total_performers: int
    total_teams: int
    source_name: str = "PvPoke Training Analysis"
    direct_gbl_telemetry: bool = False
    backline_order_observed: bool = False

    def age_days(self, reference_date: date) -> Optional[int]:
        """Return snapshot age when the source date can be parsed, otherwise None."""
        raw = " ".join(str(self.last_updated).replace(",", " ").split())
        for fmt in ("%B %d %Y", "%b %d %Y", "%Y-%m-%d"):
            try:
                return (reference_date - datetime.strptime(raw, fmt).date()).days
            except ValueError:
                pass
        return None


@dataclass(frozen=True)
class PokemonToken:
    species_id: str
    fast_code: Optional[str] = None
    charged_codes: Tuple[str, ...] = ()
    raw: str = ""

    @property
    def moveset_key(self) -> str:
        if not self.fast_code:
            return self.species_id
        charged = "/".join(self.charged_codes)
        return f"{self.species_id} {self.fast_code}+{charged}" if charged else f"{self.species_id} {self.fast_code}"




@dataclass(frozen=True)
class MoveResolution:
    species_id: str
    fast_move_id: Optional[str]
    charged_move_ids: Tuple[str, ...]
    status: str
    unresolved_codes: Tuple[str, ...] = ()
    ambiguous_codes: Mapping[str, Tuple[str, ...]] = None

    @property
    def resolved(self) -> bool:
        return self.status == "unique"


def runtime_move_abbreviation(move: Mapping) -> str:
    """Mirror PvPoke GameMaster.js: explicit abbreviation else first letters of moveId words."""
    if move.get("abbreviation"):
        return str(move["abbreviation"])
    return "".join(part[:1] for part in str(move.get("moveId", "")).split("_") if part)


def resolve_token_move_ids(token: PokemonToken, gamemaster: Mapping) -> MoveResolution:
    pokemon = {p.get("speciesId"): p for p in gamemaster.get("pokemon", ())}.get(token.species_id)
    if pokemon is None:
        return MoveResolution(token.species_id, None, (), "missing_species", (token.species_id,), {})
    move_map = {m.get("moveId"): m for m in gamemaster.get("moves", ())}

    def matches(pool, code):
        return tuple(mid for mid in pool if mid in move_map and runtime_move_abbreviation(move_map[mid]) == code)

    fast_matches = matches(pokemon.get("fastMoves", ()), token.fast_code) if token.fast_code else ()
    charged_matches = [(code, matches(pokemon.get("chargedMoves", ()), code)) for code in token.charged_codes]
    unresolved = []
    ambiguous = {}
    if token.fast_code:
        if not fast_matches:
            unresolved.append(token.fast_code)
        elif len(fast_matches) > 1:
            ambiguous[token.fast_code] = fast_matches
    for code, rows in charged_matches:
        if not rows:
            unresolved.append(code)
        elif len(rows) > 1:
            ambiguous[code] = rows
    if unresolved:
        status = "unresolved"
    elif ambiguous:
        status = "ambiguous"
    else:
        status = "unique"
    return MoveResolution(
        species_id=token.species_id,
        fast_move_id=fast_matches[0] if len(fast_matches) == 1 else None,
        charged_move_ids=tuple(rows[0] for _, rows in charged_matches if len(rows) == 1),
        status=status,
        unresolved_codes=tuple(unresolved),
        ambiguous_codes=ambiguous,
    )


@dataclass(frozen=True)
class PerformerRow:
    pokemon: PokemonToken
    individual_score: float
    team_score: float
    games: int


@dataclass(frozen=True)
class TeamRow:
    lead: PokemonToken
    backline: Tuple[PokemonToken, PokemonToken]
    team_score: float
    games: int
    raw_team: str

    @property
    def species(self) -> Tuple[str, str, str]:
        return (self.lead.species_id, self.backline[0].species_id, self.backline[1].species_id)


@dataclass(frozen=True)
class WeightedEvidence:
    key: str
    games: int
    raw_usage: float
    listed_share: float


@dataclass(frozen=True)
class OpponentTeamScenario:
    scenario_id: str
    lead: PokemonToken
    backline: Tuple[PokemonToken, PokemonToken]
    weight: float
    games: int
    team_score: float
    source: str
    backline_order_observed: bool = False
    lead_resolution: Optional[MoveResolution] = None
    backline_resolutions: Tuple[Optional[MoveResolution], Optional[MoveResolution]] = (None, None)


@dataclass(frozen=True)
class MetaCoverage:
    listed_team_games: int
    total_teams: int
    listed_team_fraction: float
    listed_performer_games: int
    total_performers: int


def parse_pokemon_token(text: str) -> PokemonToken:
    raw = str(text).strip()
    if not raw:
        raise ValueError("empty Pokemon token")
    if " " not in raw:
        return PokemonToken(raw, raw=raw)
    species, move_blob = raw.split(" ", 1)
    move_blob = move_blob.strip()
    if not move_blob:
        return PokemonToken(species, raw=raw)

    # Performer strings use FAST+CHARGE/CHARGE. Stored team strings use FAST/CHARGE/CHARGE.
    if "+" in move_blob:
        fast, rest = move_blob.split("+", 1)
        charged = tuple(x for x in rest.split("/") if x)
    else:
        parts = [x for x in move_blob.split("/") if x]
        fast = parts[0] if parts else None
        charged = tuple(parts[1:]) if len(parts) > 1 else ()
    return PokemonToken(species, fast or None, charged, raw)


def parse_team_string(text: str, *, team_score: float, games: int) -> TeamRow:
    parts = [x.strip() for x in str(text).split("|") if x.strip()]
    if len(parts) != 3:
        raise ValueError(f"expected 3 Pokemon in team string, got {len(parts)}")
    lead = parse_pokemon_token(parts[0])
    # Do not assign switch/closer semantics. PvPoke storage alphabetizes these two strings.
    backline = tuple(sorted((parse_pokemon_token(parts[1]), parse_pokemon_token(parts[2])), key=lambda x: x.raw))
    return TeamRow(lead, backline, float(team_score), int(games), str(text))


class MetaResponseModel:
    """Parsed live meta proxy with usage/co-occurrence queries.

    `raw_usage` is always relative to the source's full denominator.  `listed_share` is relative
    only to rows that survived the source's reporting threshold and is useful for choosing a
    finite stress-test sample, but must never be described as full-ladder prevalence.
    """

    def __init__(self, source: TrainingAnalysisSource, performers: Sequence[PerformerRow], teams: Sequence[TeamRow]):
        self.source = source
        self.performers = tuple(performers)
        self.teams = tuple(teams)

    @classmethod
    def from_training_analysis(cls, data: Mapping) -> "MetaResponseModel":
        props = data.get("properties") or {}
        source = TrainingAnalysisSource(
            last_updated=str(props.get("lastUpdated", "")),
            total_performers=int(props.get("totalPerformers", 0) or 0),
            total_teams=int(props.get("totalTeams", 0) or 0),
        )
        performers = []
        for row in data.get("performers", ()):
            performers.append(PerformerRow(
                parse_pokemon_token(row["pokemon"]),
                float(row.get("individualScore", 0.0) or 0.0),
                float(row.get("teamScore", 0.0) or 0.0),
                int(row.get("games", 0) or 0),
            ))
        teams = []
        for row in data.get("teams", ()):
            teams.append(parse_team_string(
                row["team"], team_score=float(row.get("teamScore", 0.0) or 0.0), games=int(row.get("games", 0) or 0)
            ))
        return cls(source, performers, teams)

    @property
    def coverage(self) -> MetaCoverage:
        listed_team_games = sum(t.games for t in self.teams)
        listed_performer_games = sum(p.games for p in self.performers)
        return MetaCoverage(
            listed_team_games=listed_team_games,
            total_teams=self.source.total_teams,
            listed_team_fraction=(listed_team_games / self.source.total_teams) if self.source.total_teams else 0.0,
            listed_performer_games=listed_performer_games,
            total_performers=self.source.total_performers,
        )

    @staticmethod
    def _weighted_rows(counts: Mapping[str, int], denominator: int) -> List[WeightedEvidence]:
        total_listed = sum(counts.values())
        out = []
        for key, games in counts.items():
            out.append(WeightedEvidence(
                key=key,
                games=games,
                raw_usage=(games / denominator) if denominator else 0.0,
                listed_share=(games / total_listed) if total_listed else 0.0,
            ))
        return sorted(out, key=lambda x: (-x.games, x.key))

    def performer_moveset_usage(self, *, min_games: int = 0) -> List[WeightedEvidence]:
        counts: Dict[str, int] = {}
        for p in self.performers:
            if p.games < min_games:
                continue
            counts[p.pokemon.moveset_key] = counts.get(p.pokemon.moveset_key, 0) + p.games
        # totalPerformers is Pokemon appearances; divide by 3 to recover team denominator used by PvPoke UI.
        denom = (self.source.total_performers / 3.0) if self.source.total_performers else 0.0
        return self._weighted_rows(counts, denom)

    def species_usage(self, *, min_games: int = 0) -> List[WeightedEvidence]:
        counts: Dict[str, int] = {}
        for p in self.performers:
            if p.games < min_games:
                continue
            counts[p.pokemon.species_id] = counts.get(p.pokemon.species_id, 0) + p.games
        denom = (self.source.total_performers / 3.0) if self.source.total_performers else 0.0
        return self._weighted_rows(counts, denom)

    def lead_usage(self, *, min_team_games: int = 0, exact_moveset: bool = False) -> List[WeightedEvidence]:
        counts: Dict[str, int] = {}
        for t in self.teams:
            if t.games < min_team_games:
                continue
            key = t.lead.moveset_key if exact_moveset else t.lead.species_id
            counts[key] = counts.get(key, 0) + t.games
        return self._weighted_rows(counts, self.source.total_teams)

    def core_pair_usage(self, *, min_team_games: int = 0) -> List[WeightedEvidence]:
        """Observed unordered pair co-occurrence among listed team rows."""
        counts: Dict[str, int] = {}
        for t in self.teams:
            if t.games < min_team_games:
                continue
            for a, b in combinations(sorted(t.species), 2):
                key = f"{a}|{b}"
                counts[key] = counts.get(key, 0) + t.games
        return self._weighted_rows(counts, self.source.total_teams)

    def lead_backline_distribution(self, lead_species: str, *, min_team_games: int = 0) -> List[WeightedEvidence]:
        """Conditional co-occurrence of each unordered backline member behind a known lead.

        This is *not* a switch-response distribution; stored data cannot identify which backline
        Pokemon was the pivot or closer.
        """
        counts: Dict[str, int] = {}
        total = 0
        for t in self.teams:
            if t.games < min_team_games or t.lead.species_id != lead_species:
                continue
            total += t.games
            for b in t.backline:
                counts[b.species_id] = counts.get(b.species_id, 0) + t.games
        # Each lead team contributes to two backline-member counts, so dividing by the sum of
        # counts would incorrectly force the two-member probabilities to sum to 1.  Report the
        # actual conditional occurrence probability: games containing member / games with lead.
        out = [
            WeightedEvidence(
                key=key, games=games,
                raw_usage=(games / total) if total else 0.0,
                listed_share=(games / total) if total else 0.0,
            )
            for key, games in counts.items()
        ]
        return sorted(out, key=lambda x: (-x.games, x.key))

    def opponent_team_scenarios(
        self, *, min_team_games: int = 0, limit: Optional[int] = None,
        gamemaster: Optional[Mapping] = None,
    ) -> Tuple[OpponentTeamScenario, ...]:
        """Return observed full-team scenarios with lead preserved and backline unordered."""
        rows = [t for t in self.teams if t.games >= min_team_games]
        rows.sort(key=lambda t: (-t.games, t.raw_team))
        if limit is not None:
            rows = rows[:limit]
        out = []
        for i, t in enumerate(rows):
            lead_r = resolve_token_move_ids(t.lead, gamemaster) if gamemaster is not None else None
            back_r = tuple(resolve_token_move_ids(x, gamemaster) for x in t.backline) if gamemaster is not None else (None, None)
            out.append(OpponentTeamScenario(
                scenario_id=f"meta-team:{i}:{t.raw_team}",
                lead=t.lead, backline=t.backline,
                weight=(t.games / self.source.total_teams) if self.source.total_teams else 0.0,
                games=t.games, team_score=t.team_score, source=self.source.source_name,
                backline_order_observed=False, lead_resolution=lead_r,
                backline_resolutions=back_r,
            ))
        return tuple(out)

    def general_opponent_scenarios(self, *, min_games: int = 0, limit: Optional[int] = None, gamemaster: Optional[Mapping] = None) -> Dict[str, OpponentScenario]:
        """Build species+moveset scenarios weighted by source usage.

        These scenarios are stress-test inputs only. They do not alter candidate eligibility.
        """
        rows = [p for p in self.performers if p.games >= min_games]
        rows.sort(key=lambda p: (-p.games, p.pokemon.moveset_key))
        if limit is not None:
            rows = rows[:limit]
        denom = (self.source.total_performers / 3.0) if self.source.total_performers else 0.0
        result: Dict[str, OpponentScenario] = {}
        for i, p in enumerate(rows):
            scenario_id = f"meta-general:{i}:{p.pokemon.moveset_key}"
            resolution = resolve_token_move_ids(p.pokemon, gamemaster) if gamemaster is not None else None
            result[scenario_id] = OpponentScenario(
                scenario_id=scenario_id,
                opponent_id=p.pokemon.species_id,
                weight=(p.games / denom) if denom else 0.0,
                kind=ScenarioKind.GENERAL,
                opponent_set_key=p.pokemon.moveset_key,
                opponent_fast_move_id=resolution.fast_move_id if resolution and resolution.resolved else None,
                opponent_charged_move_ids=resolution.charged_move_ids if resolution and resolution.resolved else (),
                source=self.source.source_name,
                sample_size=p.games,
            )
        return result

    def lead_scenarios(self, *, min_team_games: int = 0, limit: Optional[int] = None, gamemaster: Optional[Mapping] = None) -> Dict[str, OpponentScenario]:
        rows = [t for t in self.teams if t.games >= min_team_games]
        rows.sort(key=lambda t: (-t.games, t.lead.moveset_key))
        if limit is not None:
            rows = rows[:limit]
        result: Dict[str, OpponentScenario] = {}
        for i, t in enumerate(rows):
            scenario_id = f"meta-lead:{i}:{t.lead.moveset_key}"
            resolution = resolve_token_move_ids(t.lead, gamemaster) if gamemaster is not None else None
            result[scenario_id] = OpponentScenario(
                scenario_id=scenario_id,
                opponent_id=t.lead.species_id,
                weight=(t.games / self.source.total_teams) if self.source.total_teams else 0.0,
                kind=ScenarioKind.GENERAL,
                opponent_set_key=t.lead.moveset_key,
                opponent_fast_move_id=resolution.fast_move_id if resolution and resolution.resolved else None,
                opponent_charged_move_ids=resolution.charged_move_ids if resolution and resolution.resolved else (),
                source=self.source.source_name,
                sample_size=t.games,
            )
        return result
