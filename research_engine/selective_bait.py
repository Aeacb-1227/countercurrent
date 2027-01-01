"""Selective shield baiting and energy-aware shield calls.

The bait baseline follows PvPoke's selective baiting (default since v1.27.0):
bait only when the other Charged Attack meaningfully threatens the defender,
using the same survival test as ``ActionLogic.wouldShield``. Owner conditions
then require the big move to be representable, enough energy to reach it after
the bait, and enough HP to survive until that throw. Shield calls use the
attacker's affordable moves rather than always blocking the first Charged
Attack (PvPoke issue #241).
"""
from __future__ import annotations

from dataclasses import dataclass

if __package__:
    from .battle_state_core import Combatant, Move, ordinary_damage
else:
    from battle_state_core import Combatant, Move, ordinary_damage


@dataclass(frozen=True)
class BaitDecision:
    move: Move | None
    reason: str


def _damage(attacker: Combatant, defender: Combatant, move: Move) -> int:
    return ordinary_damage(attacker, defender, move)


def _self_debuffing(move: Move) -> bool:
    if move.buff_apply_chance < 1:
        return False
    if move.buff_target == "self" and (move.buffs[0] < 0 or move.buffs[1] < 0):
        return True
    return move.buff_target == "both" and (move.buffs_self[0] < 0 or move.buffs_self[1] < 0)


def cycle_damage(attacker: Combatant, defender: Combatant, move: Move, fast: Move, shields: int) -> int:
    """PvPoke wouldShield cycle: fast moves to rebuild this charge, plus chip."""
    leftover = max(attacker.energy - move.energy_cost, 0)
    gain = max(fast.energy_gain, 1)
    fast_attacks = (move.energy_cost - leftover + gain - 1) // gain + 1
    fast_hit = _damage(attacker, defender, fast)
    return (fast_attacks * fast_hit + 1) * max(shields, 0)


def would_shield(attacker: Combatant, defender: Combatant, move: Move, fast: Move,
                 charged: tuple[Move, ...], shields: int) -> bool:
    """Port of PvPoke ActionLogic.wouldShield for ordinary moves."""
    if shields <= 0:
        return False
    damage = _damage(attacker, defender, move)
    cycle = cycle_damage(attacker, defender, move, fast, shields)
    if defender.hp - damage <= cycle:
        return True
    fast_dpt = _damage(attacker, defender, fast) / max(fast.turns, 1)
    for charged_move in charged:
        # PvPoke checks every equipped Charged Attack here, not only affordable ones.
        charged_damage = _damage(attacker, defender, charged_move)
        if charged_damage >= defender.hp / 1.4 and fast_dpt > 1.5:
            return True
        if charged_damage >= defender.hp - cycle:
            return True
    if _self_debuffing(move) and move.buffs[0] < 0 and damage / max(defender.hp, 1) > 0.55:
        return True
    return False


def likely_shield(attacker: Combatant, defender: Combatant, move: Move, fast: Move,
                  charged: tuple[Move, ...], shields: int) -> bool:
    """Shield prediction that ignores threats the attacker cannot afford yet."""
    if shields <= 0:
        return False
    affordable = tuple(item for item in charged if item.energy_cost <= attacker.energy)
    if move not in affordable and move.energy_cost > attacker.energy:
        affordable = affordable + (move,)
    if not affordable:
        return False
    threat = max(affordable, key=lambda item: _damage(attacker, defender, item))
    # A cheap throw is respected only when a currently affordable move is a real threat.
    if _damage(attacker, defender, threat) < _damage(attacker, defender, move):
        threat = move
    return would_shield(attacker, defender, threat, fast, affordable, shields)


def about_to_faint(own: Combatant, opponent: Combatant, opponent_fast: Move,
                   opponent_charged: tuple[Move, ...]) -> bool:
    if own.hp <= _damage(opponent, own, opponent_fast):
        return True
    for move in opponent_charged:
        if move.energy_cost <= opponent.energy and _damage(opponent, own, move) >= own.hp:
            return True
    return False


def choose_selective_charge(
    own: Combatant,
    opponent: Combatant,
    fast: Move,
    charged: tuple[Move, ...],
    opponent_fast: Move,
    opponent_charged: tuple[Move, ...],
    opponent_shields: int,
    own_shields: int,
) -> BaitDecision:
    ready = tuple(sorted(
        (move for move in charged if move.energy_cost <= own.energy),
        key=lambda move: (move.energy_cost, move.move_id),
    ))
    if not ready:
        return BaitDecision(None, "no_ready_charge")

    def damage(move: Move) -> int:
        return _damage(own, opponent, move)

    best = max(ready, key=lambda move: (damage(move), -move.energy_cost, move.move_id))
    cheapest = ready[0]

    if about_to_faint(own, opponent, opponent_fast, opponent_charged):
        return BaitDecision(best, "about_to_faint_best_move")

    # PvPoke stacks self-debuffing moves and throws them late. They are not bait.
    if _self_debuffing(best) and damage(best) < opponent.hp and own.hp * 5 >= own.max_hp:
        if own.energy < 100 and own.energy + fast.energy_gain <= 100:
            return BaitDecision(None, "stack_self_debuff")

    if opponent_shields <= 0:
        return BaitDecision(best, "no_shields_best_move")

    big = max(charged, key=lambda move: (damage(move), move.energy_cost, move.move_id))
    if big.move_id == cheapest.move_id or len(charged) < 2:
        return BaitDecision(best, "single_threat_best_move")

    # Owner rule: do not bait unless the big move is already representable.
    can_represent_big = own.energy >= big.energy_cost
    remaining_after_bait = own.energy - cheapest.energy_cost
    can_throw_big_after = remaining_after_bait >= big.energy_cost
    building_to_big = can_represent_big or (
        own.energy >= cheapest.energy_cost and fast.energy_gain > 0
        and own.energy + fast.energy_gain * 4 >= big.energy_cost
    )
    survives = own.hp > _damage(opponent, own, opponent_fast) * 2
    defender_fears_big = likely_shield(own, opponent, big, fast, charged, opponent_shields)
    bait_costs_less = cheapest.energy_cost < big.energy_cost
    shield_advantage = own_shields > opponent_shields

    if (defender_fears_big and bait_costs_less and survives and not shield_advantage
            and (can_throw_big_after or (can_represent_big and building_to_big))
            and not _self_debuffing(cheapest)):
        # Don't spend the only charge if the bait cannot be followed by the big move
        # and we are not already holding energy for it.
        if can_throw_big_after or remaining_after_bait + fast.energy_gain * 3 >= big.energy_cost:
            return BaitDecision(cheapest, "selective_bait")

    # Heavy move into a likely shield is refused only when the bait line is legal.
    if defender_fears_big and best.move_id == big.move_id and bait_costs_less and can_represent_big:
        if cheapest in ready and survives and not shield_advantage and not _self_debuffing(cheapest):
            return BaitDecision(cheapest, "avoid_heavy_into_likely_shield")

    if damage(big) >= opponent.hp and big in ready:
        return BaitDecision(big, "heavy_move_can_ko")
    return BaitDecision(best, "bait_condition_failed_best_move")


def choose_selective_shield(
    defender: Combatant,
    attacker: Combatant,
    incoming: Move,
    attacker_fast: Move,
    attacker_charged: tuple[Move, ...],
    defender_shields: int,
    attacker_shields: int,
) -> bool:
    """Shield only when the affordable hit threatens survival or the win condition."""
    if defender_shields <= 0:
        return False
    damage = _damage(attacker, defender, incoming)
    if damage >= defender.hp:
        return True
    affordable = tuple(move for move in attacker_charged if move.energy_cost <= attacker.energy)
    biggest_affordable = max(
        (_damage(attacker, defender, move) for move in affordable),
        default=damage,
    )
    # Issue #241: do not shield a first move the defender survives when a later
    # affordable threat is the real danger and a shield can still answer it.
    if (damage * 2 < defender.hp and biggest_affordable <= damage
            and defender_shields >= 1 and attacker.energy < max(
                (move.energy_cost for move in attacker_charged), default=0)):
        return False
    if would_shield(attacker, defender, incoming, attacker_fast, affordable or (incoming,), defender_shields):
        return True
    # A landed hit that removes about a third of current HP threatens the
    # defender's win condition even when PvPoke's cycle test stays quiet.
    if damage * 3 >= defender.hp:
        return True
    # Last shield: keep it if calling the hit still leaves a playable HP total.
    if defender_shields == 1 and damage * 3 < defender.hp and attacker_shields == 0:
        return False
    return False
