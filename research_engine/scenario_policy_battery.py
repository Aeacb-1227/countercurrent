"""Finite, auditable policy battery over refreshed opponent evidence.

This layer deliberately stops at scenario construction and policy enumeration. A complete
three-Pokemon transition evaluator must consume these records; no proxy result is called a
simulated battle outcome. Truncation and unresolved movesets are explicit audit failures.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from math import isfinite
from typing import Mapping, Optional, Sequence

if __package__:
    pass
else:
    pass
if __package__:
    from .charge_reply import PVPOKE_STYLE_REPLY
    from .meta_response_model import MetaResponseModel
else:
    from charge_reply import PVPOKE_STYLE_REPLY
    from meta_response_model import MetaResponseModel


PUBLIC_ROLLOUT_SWITCHES = frozenset({"public_rollout", "public_rollout_reconciled"})


@dataclass(frozen=True)
class Policy:
    shield: str
    charge: str
    farm: str
    switch: str
    undercharge: bool
    cmp_tie: str
    replacement: str = "first"

    def __post_init__(self):
        allowed = {
            "shield": {"preserve", "lethal", "protect", "selective", "training", "disguise_first", "public_threat", "team_reserve", "counterplay"},
            "charge": {"whole_battle", PVPOKE_STYLE_REPLY, "cheap", "expensive", "typed_pressure", "highest_damage", "selective_bait", "bank_for_coverage", "disguise_pressure", "catch_guard", "public_endgame", "survival", "counterplay", "belief_action"},
            "farm": {"throw_ready", "overfarm_one", "training_overfarm", "optimize_timing"},
            "switch": {"stay", "swap_first", "catch", "sacrifice",
                       "after_charge_first", "revealed_matchup", "training_safe", "counterplay", "belief_action",
                       *PUBLIC_ROLLOUT_SWITCHES},
            "cmp_tie": {"a", "b", "simultaneous"},
            "replacement": {"first", "typed_pressure", "revealed_matchup", "public_rollout", "counterplay"},
        }
        for field, options in allowed.items():
            if getattr(self, field) not in options:
                raise ValueError(f"invalid {field} policy")
        if type(self.undercharge) is not bool:
            # Truthy strings such as "false" previously half-powered every
            # charged attack, producing plausible but fabricated battle outcomes.
            raise ValueError("undercharge must be an explicit boolean")


@dataclass(frozen=True)
class BatteryCase:
    scenario_id: str
    opponent_lead: str
    opponent_backline: tuple[str, str]
    backline_order: tuple[str, str]
    backline_indices: tuple[int, int]
    weight: float
    policy: Policy
    source_games: int


@dataclass(frozen=True)
class BatteryAudit:
    observed_teams: int
    generated_cases: int
    total_observed_weight: float
    generated_weight: float
    unresolved_teams: tuple[str, ...]
    truncated: bool


class IncompleteBattery(RuntimeError):
    """The supplied data cannot support a complete finite battery."""


def policies(*, undercharge: bool = True) -> tuple[Policy, ...]:
    """Enumerate tactical intents, not alleged optimal choices.

    A downstream legal-action scheduler must skip an intent when its preconditions fail and
    must separately branch chance buffs, shields, catches and CMP events at the state level.
    """
    if type(undercharge) is not bool:
        raise ValueError("undercharge branch selection must be a boolean")
    result = []
    for shield, charge, farm, switch, low, tie in product(
        ("preserve", "lethal", "protect"), ("cheap", "expensive"),
        ("throw_ready", "overfarm_one"),
        ("stay", "swap_first", "catch", "sacrifice",
         "after_charge_first"),
        (False, True) if undercharge else (False,), ("a", "b"),
    ):
        # CMP ties are decided randomly in real battles; both branches are retained.
        # Undercharging only makes sense for a charged throw.
        result.append(Policy(shield, charge, farm, switch, low, tie))
    return tuple(result)


def build_team_battery(
    model: MetaResponseModel,
    *,
    gamemaster: Mapping,
    min_team_games: int = 0,
    limit: Optional[int] = None,
    policy_set: Optional[Sequence[Policy]] = None,
    require_complete: bool = True,
) -> tuple[tuple[BatteryCase, ...], BatteryAudit]:
    """Preserve observed lead and branch both *unobserved* backline orders.

    Weights reflect the observed team frequency, divided evenly across policy branches and
    backline orders. This is a sampling weight, not a probability that a player chooses a policy.
    Unobserved teams remain outside the empirical battery and require adversarial supplement.
    """
    if limit is not None and (type(limit) is not int or limit < 0):
        raise ValueError("limit must be a nonnegative integer")
    if type(min_team_games) is not int or min_team_games < 0:
        raise ValueError("min_team_games must be a nonnegative integer")
    selected = model.opponent_team_scenarios(
        min_team_games=min_team_games, limit=limit, gamemaster=gamemaster
    )
    all_rows = model.opponent_team_scenarios(
        min_team_games=min_team_games, gamemaster=gamemaster
    )
    if (not all_rows or
            any(type(row.weight) not in (float, int)
                or not isfinite(row.weight) or row.weight < 0
                for row in all_rows) or
            sum(row.weight for row in all_rows) <= 0):
        raise IncompleteBattery("invalid, negative or absent observed team evidence weights")
    ps = tuple(policy_set) if policy_set is not None else policies()
    if not ps:
        raise ValueError("at least one policy is required")
    if len(set(ps)) != len(ps):
        raise ValueError("duplicate policies would double count weight")
    unresolved = tuple(
        row.scenario_id for row in selected
        if not row.lead_resolution or not row.lead_resolution.resolved
        or any(not x or not x.resolved for x in row.backline_resolutions)
    )
    truncated = len(selected) < len(all_rows)
    if require_complete and (unresolved or truncated):
        raise IncompleteBattery(
            f"unresolved={len(unresolved)}, omitted_observed_teams={len(all_rows)-len(selected)}"
        )
    cases = []
    for row in selected:
        if row.scenario_id in unresolved:
            continue
        back = tuple(p.species_id for p in row.backline)
        # Distinct movesets of the same species are distinct team members.
        same_sets = row.backline[0].moveset_key == row.backline[1].moveset_key
        orders = ((0, 1),) if same_sets else ((0, 1), (1, 0))
        weight = row.weight / (len(orders) * len(ps))
        for order, policy in product(orders, ps):
            cases.append(BatteryCase(row.scenario_id, row.lead.species_id, back,
                                     tuple(back[i] for i in order), order,
                                     weight, policy, row.games))
    audit = BatteryAudit(len(all_rows), len(cases), sum(r.weight for r in all_rows),
                         sum(c.weight for c in cases), unresolved, truncated)
    return tuple(cases), audit
