"""Contextual opponent-response features for the Universal Great League project.

Static species/moveset mechanics are not enough to infer team-context features such as useful
loss, counter-lure fit, bad-lead recovery, or closer-counter removal. This module derives those
features only from explicit battle-outcome evidence plus an explicit team/opponent scenario model.

The module deliberately returns each feature separately with its evidence/components. It does not
produce an overall candidate score and does not decide the final team.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


def _clip01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


class ScenarioKind(str, Enum):
    GENERAL = "general"
    SHARED_FAST_THREAT = "shared_fast_threat"
    BAD_LEAD = "bad_lead"
    PIVOT_RESPONSE = "pivot_response"
    CLOSER_COUNTER = "closer_counter"
    CORE_MEMBER = "core_member"


@dataclass(frozen=True)
class OpponentScenario:
    scenario_id: str
    opponent_id: str
    weight: float = 1.0
    kind: ScenarioKind = ScenarioKind.GENERAL
    alignment_class: str = "neutral"  # good / neutral / bad
    core_id: Optional[str] = None
    response_class: Optional[str] = None
    opponent_set_key: Optional[str] = None
    opponent_fast_move_id: Optional[str] = None
    opponent_charged_move_ids: Tuple[str, ...] = ()
    source: Optional[str] = None
    sample_size: Optional[int] = None

    def __post_init__(self) -> None:
        if self.weight < 0:
            raise ValueError("scenario weight cannot be negative")
        if self.alignment_class not in {"good", "neutral", "bad"}:
            raise ValueError("alignment_class must be good/neutral/bad")


@dataclass(frozen=True)
class BattleOutcome:
    """Normalized end/branch state for one candidate against one scenario.

    All fractions are 0..1. Energy is 0..100. `won` can be False for a deliberately useful loss.
    Timing fields are evidence annotations from the state simulator, not guesses from static moves.
    """
    candidate_key: str
    scenario_id: str
    won: bool
    candidate_hp_fraction: float
    opponent_hp_fraction: float
    candidate_energy: int = 0
    opponent_energy: int = 0
    candidate_start_shields: int = 1
    opponent_start_shields: int = 1
    candidate_shields_used: int = 0
    opponent_shields_used: int = 0
    switch_compensation: float = 0.0  # normalized 0..1 positioning benefit left to team
    counter_revealed: bool = False
    banked_energy_preserved: bool = False
    cmp_dependency: bool = False
    timing_margin_turns: int = 0
    timing_evidence_available: bool = True
    # Only known mechanical chance may use this weight. Strategic alternatives must carry
    # distinct line IDs and are rejected by the default contextual reducer.
    stochastic_weight: float = 1.0
    strategic_line_id: Optional[str] = None

    def __post_init__(self) -> None:
        for name in ("candidate_hp_fraction", "opponent_hp_fraction", "switch_compensation"):
            value = getattr(self, name)
            if not 0 <= value <= 1:
                raise ValueError(f"{name} must be within 0..1")
        if not 0 <= self.candidate_energy <= 100 or not 0 <= self.opponent_energy <= 100:
            raise ValueError("energy must be within 0..100")
        for name in ("candidate_start_shields", "opponent_start_shields", "candidate_shields_used", "opponent_shields_used"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative")
        if self.stochastic_weight < 0:
            raise ValueError("stochastic_weight cannot be negative")


@dataclass(frozen=True)
class TeamContext:
    desired_lure_targets: frozenset[str] = frozenset()
    closer_counter_ids: frozenset[str] = frozenset()
    needed_role_vector: Mapping[str, float] = field(default_factory=dict)
    existing_role_vector: Mapping[str, float] = field(default_factory=dict)
    candidate_role_support: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class FeatureEvidence:
    value: float
    evidence_weight: float
    samples: int
    components: Mapping[str, float] = field(default_factory=dict)
    note: str = ""


class ContextualFeatureBuilder:
    """Derive engine-standard context features from explicit scenario outcomes.

    A feature is omitted when its required evidence does not exist. Missing evidence is never
    imputed as average/neutral because that would silently reward incomplete candidates.
    """

    @staticmethod
    def _weighted_mean(values: Iterable[Tuple[float, float]]) -> Optional[Tuple[float, float, int]]:
        total = 0.0
        weighted = 0.0
        n = 0
        for value, weight in values:
            if weight <= 0:
                continue
            weighted += float(value) * float(weight)
            total += float(weight)
            n += 1
        if total <= 0:
            return None
        return weighted / total, total, n

    @staticmethod
    def shield_gain(o: BattleOutcome) -> float:
        denom = max(1, o.opponent_start_shields)
        return _clip01(o.opponent_shields_used / denom)

    @classmethod
    def pressure_value(cls, o: BattleOutcome) -> float:
        hp_pressure = 1.0 - o.opponent_hp_fraction
        return _clip01(0.60 * hp_pressure + 0.40 * cls.shield_gain(o))

    @classmethod
    def useful_loss(cls, o: BattleOutcome) -> float:
        if o.won:
            return 1.0
        energy_bank = (o.candidate_energy / 100.0) if o.banked_energy_preserved else 0.0
        opponent_energy_penalty = o.opponent_energy / 100.0
        value = (
            0.35 * (1.0 - o.opponent_hp_fraction)
            + 0.25 * cls.shield_gain(o)
            + 0.10 * (1.0 if o.counter_revealed else 0.0)
            + 0.15 * energy_bank
            + 0.15 * o.switch_compensation
            - 0.15 * opponent_energy_penalty
        )
        return _clip01(value)

    @classmethod
    def branch_value(cls, o: BattleOutcome) -> float:
        # Used only inside individual contextual features, never as a cross-candidate verdict.
        win_component = 1.0 if o.won else 0.0
        resource = _clip01(
            0.35 * o.candidate_hp_fraction
            + 0.25 * (o.candidate_energy / 100.0)
            + 0.20 * o.switch_compensation
            + 0.20 * (1.0 if o.counter_revealed else 0.0)
        )
        return _clip01(
            0.35 * win_component
            + 0.30 * cls.pressure_value(o)
            + 0.20 * cls.useful_loss(o)
            + 0.15 * resource
        )

    def derive(
        self,
        outcomes: Sequence[BattleOutcome],
        scenarios: Mapping[str, OpponentScenario],
        team: TeamContext = TeamContext(),
    ) -> Dict[str, FeatureEvidence]:
        paired: List[Tuple[BattleOutcome, OpponentScenario]] = []
        lines_by_scenario: Dict[str, set[str]] = {}
        for o in outcomes:
            s = scenarios.get(o.scenario_id)
            if s is not None:
                paired.append((o, s))
                if o.strategic_line_id is not None:
                    lines_by_scenario.setdefault(o.scenario_id, set()).add(o.strategic_line_id)

        # Strategic choices are not random variables. The default reducer may combine known
        # stochastic branches within one declared line, but it must never average competing
        # player/opponent strategies as if they had probabilities.
        ambiguous = {sid: lines for sid, lines in lines_by_scenario.items() if len(lines) > 1}
        if ambiguous:
            raise ValueError(
                "multiple strategic lines require an explicit strategic reducer: "
                + ", ".join(f"{sid}={sorted(lines)}" for sid, lines in sorted(ambiguous.items()))
            )

        result: Dict[str, FeatureEvidence] = {}

        def evidence(name: str, pairs: Sequence[Tuple[BattleOutcome, OpponentScenario]], fn, note: str = ""):
            wm = self._weighted_mean((fn(o, s), s.weight * o.stochastic_weight) for o, s in pairs)
            if wm:
                value, weight, n = wm
                result[name] = FeatureEvidence(_clip01(value), weight, n, note=note)

        # Shared fast-move vulnerability relief is measured only against scenarios explicitly
        # representing the repeated fast threat.
        fast_pairs = [(o, s) for o, s in paired if s.kind is ScenarioKind.SHARED_FAST_THREAT]
        evidence(
            "shared_fast_weakness_relief", fast_pairs,
            lambda o, s: self.branch_value(o),
            "Weighted battle-state value against the repeated shared fast-move threat set.",
        )

        # Zero-shield value and shield demand come from actual shield-state branches.
        zero_pairs = [(o, s) for o, s in paired if o.candidate_start_shields == 0]
        evidence("zero_shield_value", zero_pairs, lambda o, s: self.branch_value(o))
        shield_pairs = [(o, s) for o, s in paired if o.candidate_start_shields > 0]
        evidence(
            "shield_demand", shield_pairs,
            lambda o, s: _clip01(o.candidate_shields_used / max(1, o.candidate_start_shields)),
        )

        # Useful-loss evidence is intentionally restricted to losing branches; a candidate that
        # wins everything should not receive an invented useful-loss number.
        loss_pairs = [(o, s) for o, s in paired if not o.won]
        evidence("useful_loss_value", loss_pairs, lambda o, s: self.useful_loss(o))

        # Alignment dependence = spread between alignment-class values. It is omitted unless at
        # least two alignment classes are actually observed.
        alignment_values: Dict[str, Tuple[float, float, int]] = {}
        for cls_name in ("good", "neutral", "bad"):
            wm = self._weighted_mean(
                (self.branch_value(o), s.weight * o.stochastic_weight)
                for o, s in paired if s.alignment_class == cls_name
            )
            if wm:
                alignment_values[cls_name] = wm
        if len(alignment_values) >= 2:
            vals = [x[0] for x in alignment_values.values()]
            result["alignment_dependence"] = FeatureEvidence(
                _clip01(max(vals) - min(vals)),
                sum(x[1] for x in alignment_values.values()),
                sum(x[2] for x in alignment_values.values()),
                components={k: v[0] for k, v in alignment_values.items()},
                note="Higher means value collapses more sharply when alignment changes.",
            )

        bad_pairs = [(o, s) for o, s in paired if s.kind is ScenarioKind.BAD_LEAD]
        evidence(
            "bad_lead_recovery_value", bad_pairs,
            lambda o, s: 0.60 * self.branch_value(o) + 0.40 * self.useful_loss(o),
        )

        pivot_pairs = [(o, s) for o, s in paired if s.kind is ScenarioKind.PIVOT_RESPONSE]
        if pivot_pairs and team.desired_lure_targets:
            evidence(
                "counter_lure_fit", pivot_pairs,
                lambda o, s: (1.0 if s.opponent_id in team.desired_lure_targets else 0.0)
                * (0.65 + 0.35 * (1.0 if o.counter_revealed else 0.0)),
            )

        closer_pairs = [
            (o, s) for o, s in paired
            if s.kind is ScenarioKind.CLOSER_COUNTER or s.opponent_id in team.closer_counter_ids
        ]
        evidence(
            "closer_counter_removal", closer_pairs,
            lambda o, s: _clip01(
                0.55 * (1.0 - o.opponent_hp_fraction)
                + 0.25 * self.shield_gain(o)
                + 0.20 * (1.0 if o.won else 0.0)
            ),
        )

        # Timing reliability is emitted only when the simulator explicitly supplied timing/CMP
        # evidence. Absence of annotation is unknown, not a neutral 0.55 score.
        timing_pairs = [(o, s) for o, s in paired if o.timing_evidence_available]
        evidence(
            "timing_reliability", timing_pairs,
            lambda o, s: _clip01(
                (0.0 if o.cmp_dependency else 0.55)
                + 0.45 * min(1.0, max(0, o.timing_margin_turns) / 3.0)
            ),
        )

        # Role compression/redundancy are vector overlaps, not ranking-site role labels.
        support = {k: _clip01(v) for k, v in team.candidate_role_support.items()}
        need = {k: _clip01(v) for k, v in team.needed_role_vector.items()}
        existing = {k: _clip01(v) for k, v in team.existing_role_vector.items()}
        if support and need and sum(need.values()) > 0:
            compression = sum(min(need.get(k, 0.0), v) for k, v in support.items()) / sum(need.values())
            result["role_compression_value"] = FeatureEvidence(
                _clip01(compression), 1.0, len(support), components=support,
            )
        if support and sum(support.values()) > 0:
            redundancy = sum(min(existing.get(k, 0.0), v) for k, v in support.items()) / sum(support.values())
            result["role_redundancy"] = FeatureEvidence(
                _clip01(redundancy), 1.0, len(support), components=existing,
            )

        # Core-break compression is conservative: for each named core, score the weakest member
        # response. A candidate does not "break a core" by crushing one side while folding to the other.
        core_groups: Dict[str, Dict[str, List[Tuple[BattleOutcome, OpponentScenario]]]] = {}
        for o, s in paired:
            if not s.core_id:
                continue
            core_groups.setdefault(s.core_id, {}).setdefault(s.opponent_id, []).append((o, s))
        core_scores: List[Tuple[float, float]] = []
        core_components: Dict[str, float] = {}
        for core_id, members in core_groups.items():
            member_scores = []
            member_weight = 0.0
            for member_pairs in members.values():
                wm = self._weighted_mean(
                    (self.branch_value(o), s.weight * o.stochastic_weight) for o, s in member_pairs
                )
                if wm:
                    member_scores.append(wm[0])
                    member_weight += wm[1]
            if len(member_scores) >= 2:
                score = min(member_scores)
                core_components[core_id] = score
                core_scores.append((score, member_weight))
        wm = self._weighted_mean(core_scores)
        if wm:
            value, weight, n = wm
            result["core_break_compression"] = FeatureEvidence(
                _clip01(value), weight, n, components=core_components,
                note="Per-core score is the weakest modeled member, not the average.",
            )

        return result

    def scalar_features(
        self,
        outcomes: Sequence[BattleOutcome],
        scenarios: Mapping[str, OpponentScenario],
        team: TeamContext = TeamContext(),
    ) -> Dict[str, float]:
        return {k: v.value for k, v in self.derive(outcomes, scenarios, team).items()}