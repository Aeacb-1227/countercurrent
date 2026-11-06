"""Small information-limited tactical hypotheses, not a human or optimal policy.

The chooser receives copied own facts and public opponent facts. It has no
reference to a battle, opponent member, action queue, RNG or future trajectory.
Scores are typed move-power proxies, never damage or win probabilities.
"""
from __future__ import annotations

from dataclasses import dataclass
if __package__:
    from .public_battle_history import PublicSnapshot, catch_candidates
    from .public_energy import PublicMoveOptions
else:
    from public_battle_history import PublicSnapshot, catch_candidates
    from public_energy import PublicMoveOptions

if __package__:
    from .battle_state_core import ENERGY_CAP, Combatant, Move, STAB, type_effectiveness
else:
    from battle_state_core import ENERGY_CAP, Combatant, Move, STAB, type_effectiveness


@dataclass(frozen=True)
class OwnMember:
    types: tuple[str, ...]
    hp: int
    max_hp: int
    energy: int
    fast: Move
    charged: tuple[Move, ...]
    mega_move_multiplier: float = 1.0
    combatant: Combatant | None = None  # Own exact stats only.
    disguise_intact: bool = False
    charge_multiplier: float = 1.0
    dynamic_form_forecast_supported: bool = True


@dataclass(frozen=True)
class PolicyView:
    own: tuple[OwnMember, ...]
    active: int
    opponent_types: tuple[str, ...] | None
    opponent_shields: int
    opponent_fast_type: str | None = None
    opponent_disguise_intact: bool = False
    public_opponent: PublicSnapshot | None = None
    opponent_move_options: PublicMoveOptions | None = None
    opponent_combat_options: object = None
    own_shields: int = 0
    own_switch_ready: bool = False
    own_switch_remaining_ms: int | None = None
    # Publicly revealed opponent identities ONLY, ordered by first sighting.
    # Missing source entries stay None; the unseen backline is never guessed.
    opponent_revealed_combat_options: tuple[object | None, ...] = ()


def typed_power(member: OwnMember, move: Move, types: tuple[str, ...]) -> float:
    return (move.power * (member.mega_move_multiplier if move.is_mega_move else 1)
            * (STAB if move.move_type in member.types else 1)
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
    if view.opponent_shields or view.opponent_disguise_intact or view.opponent_types is None:
        return ready[0]
    return max(ready, key=lambda m: typed_power(member, m, view.opponent_types) / m.energy_cost)


def _bank_rank(member: OwnMember, move: Move, types: tuple[str, ...]) -> tuple[float, float]:
    """Higher typed power per energy, then the stronger hit on an exact tie.

    A strict ratio still wins when its raw power is lower. Equal ratios are
    not a damage, KO, or shield-intent forecast.
    """
    power = typed_power(member, move, types)
    return (power / move.energy_cost, power)


def choose_banked_charge(view: PolicyView) -> Move | None:
    """Choose a reachable target first; wait rather than spend on a worse ready move.

    This hypothesis uses only own equipment/energy/fast gain and public typing
    and shields. Typed power per energy is a proxy, not expected damage or a
    survival forecast. It cannot predict throws, baits, catches or a farm-down.
    Exact efficiency ties select the stronger typed hit. Reachable moves are
    ordered by energy cost then move id, and max keeps the first equal key, so
    a total tie still prefers the cheaper cost and then the lower move id.
    """
    member = view.own[view.active]
    reachable = sorted((move for move in member.charged
                        if 0 < move.energy_cost <= ENERGY_CAP and
                        (move.energy_cost <= member.energy or member.fast.energy_gain > 0)),
                       key=lambda move: (move.energy_cost, move.move_id))
    if not reachable:
        return None
    target = (reachable[0] if view.opponent_shields or view.opponent_disguise_intact or view.opponent_types is None else
              max(reachable, key=lambda move: _bank_rank(member, move, view.opponent_types)))
    return target if target.energy_cost <= member.energy else None


def choose_disguise_pressure(view: PolicyView) -> Move | None:
    """Try fast pressure against a visible intact disguise; no HP lookahead.

    The 4 typed-power/turn cutoff is a declared heuristic, not measured human
    behavior. Energy capping ends the wait, and weak fast attacks pop cheaply.
    """
    member = view.own[view.active]
    if (view.opponent_disguise_intact and view.opponent_types is not None
            and member.energy + member.fast.energy_gain < ENERGY_CAP
            and typed_power(member, member.fast, view.opponent_types) / member.fast.turns >= 4):
        return None
    return choose_charge(view)


def choose_catch_guard(view: PolicyView, *, already_delayed=False):
    """One-fast delay hypothesis on a known two-member catch opportunity.

    Public cooldown uncertainty, low own HP and energy-cap pressure abstain
    from delaying. This bounded guard can help or lose; it does not predict
    a human probability, survival or an optimal game tree.
    """
    move = choose_banked_charge(view)
    if move is None or already_delayed:
        return move
    member = view.own[view.active]
    public = view.public_opponent
    if (not catch_candidates(public) or public.switch_remaining_range != (0, 0)
            or member.hp * 2 <= member.max_hp
            or member.energy + member.fast.energy_gain >= ENERGY_CAP):
        return move
    return None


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


def matchup_score(view: PolicyView, index: int) -> float:
    """Declared typed-power/pressure proxy, not damage, survival or utility."""
    member = view.own[index]
    if view.opponent_types is None:
        return 0.0
    incoming = (type_effectiveness(view.opponent_fast_type, member.types)
                if view.opponent_fast_type is not None else 1.0)
    return (typed_power(member, member.fast, view.opponent_types) / member.fast.turns
            * member.hp / member.max_hp / incoming)


def choose_matchup_replacement(view: PolicyView) -> int | None:
    options = [i for i, m in enumerate(view.own) if i != view.active and m.hp > 0]
    if not options:
        return None
    if view.opponent_types is None:
        return options[0]
    return max(options, key=lambda i: (matchup_score(view, i), -i))


def choose_matchup_switch(view: PolicyView) -> int | None:
    # Wait for a positively revealed Fast Attack. Do not guess its type from
    # the species, source's first move, pending action or hidden loadout.
    if view.opponent_fast_type is None or view.opponent_types is None:
        return None
    target = choose_matchup_replacement(view)
    if target is not None and matchup_score(view, target) > 1.5 * matchup_score(view, view.active):
        return target
    return None
