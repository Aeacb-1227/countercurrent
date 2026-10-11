"""Small information-limited tactical hypotheses, not a human or optimal policy.

The chooser receives copied own facts and two public opponent facts. It has no
reference to a battle, opponent member, action queue, RNG or future trajectory.
Scores are typed move-power proxies, never damage or win probabilities.
"""
from __future__ import annotations

from dataclasses import dataclass

if __package__:
    from .battle_state_core import Move, STAB, type_effectiveness
else:
    from battle_state_core import Move, STAB, type_effectiveness


@dataclass(frozen=True)
class OwnMember:
    types: tuple[str, ...]
    hp: int
    max_hp: int
    energy: int
    fast: Move
    charged: tuple[Move, ...]


@dataclass(frozen=True)
class PolicyView:
    own: tuple[OwnMember, ...]
    active: int
    opponent_types: tuple[str, ...] | None
    opponent_shields: int


def typed_power(member: OwnMember, move: Move, types: tuple[str, ...]) -> float:
    return (move.power * (STAB if move.move_type in member.types else 1)
            * type_effectiveness(move.move_type, types))


def choose_charge(view: PolicyView) -> Move | None:
    member = view.own[view.active]
    ready = sorted((m for m in member.charged if m.energy_cost <= member.energy),
                   key=lambda m: (m.energy_cost, m.move_id))
    if not ready:
        return None
    # Public shield availability is not the opponent's unrevealed shield intent.
    # This hypothesis spends least energy while shields remain, without assuming
    # a successful bait. With no shields, maximize typed power per energy.
    if view.opponent_shields or view.opponent_types is None:
        return ready[0]
    return max(ready, key=lambda m: typed_power(member, m, view.opponent_types) / m.energy_cost)


def choose_replacement(view: PolicyView) -> int | None:
    options = [i for i, m in enumerate(view.own) if i != view.active and m.hp > 0]
    if not options:
        return None
    # A double KO does not reveal either player's new selection. Keep slot order
    # in this blind case instead of inspecting the opposing surviving backline.
    if view.opponent_types is None:
        return options[0]
    def score(i):
        member = view.own[i]
        return (typed_power(member, member.fast, view.opponent_types) / member.fast.turns,
                member.hp / member.max_hp, -i)
    return max(options, key=score)
