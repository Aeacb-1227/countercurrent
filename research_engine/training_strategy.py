"""PvPoke TrainingAI switch, overfarm, timing, and shield-planning rules.

Ratings here are a local matchup proxy, not PvPoke's full scenario simulator.
The thresholds follow TrainingAI: stay when the lead is only slightly bad,
farm before switching when fast pressure is low, preserve switch advantage
under 25% HP, bring the hard counter when the opponent is switch-locked or
after a faint, and use the softer safe swap while they can still switch.
"""
from __future__ import annotations

from dataclasses import dataclass

if __package__:
    from .battle_state_core import Combatant, Move, ordinary_damage
else:
    from battle_state_core import Combatant, Move, ordinary_damage


BOOST_MOVES = frozenset({"POWER_UP_PUNCH", "ACID_SPRAY"})


@dataclass(frozen=True)
class SwitchChoice:
    target: int | None
    reason: str


def matchup_rating(own: Combatant, opponent: Combatant, own_fast: Move, opponent_fast: Move) -> int:
    """500 is even. Higher means the active Pokémon is ahead."""
    own_dpt = ordinary_damage(own, opponent, own_fast) / max(own_fast.turns, 1)
    opp_dpt = ordinary_damage(opponent, own, opponent_fast) / max(opponent_fast.turns, 1)
    if own_dpt + opp_dpt <= 0:
        return 500
    return int(round(1000 * own_dpt / (own_dpt + opp_dpt)))


def choose_training_switch(
    active_index: int,
    members: tuple[Combatant, ...],
    opponent: Combatant,
    own_fasts: tuple[Move, ...],
    opponent_fast: Move,
    *,
    own_hp_fraction: float,
    opponent_switch_locked: bool,
    opponent_can_switch: bool,
    after_faint: bool,
) -> SwitchChoice:
    rating = matchup_rating(members[active_index], opponent, own_fasts[active_index], opponent_fast)
    threshold = 450 if opponent_can_switch else 500
    # SWITCH_BASIC: only leave a clearly losing lead.
    if rating >= threshold and not after_faint:
        return SwitchChoice(None, "stay_matchup_not_bad_enough")
    # PRESERVE_SWITCH_ADVANTAGE: do not dump a switch under 25% HP.
    if own_hp_fraction <= 0.25 and opponent_can_switch and not after_faint:
        return SwitchChoice(None, "preserve_switch_advantage")
    # SWITCH_FARM: if fast pressure is low and HP is healthy, keep farming.
    opp_dpt = ordinary_damage(opponent, members[active_index], opponent_fast) / max(opponent_fast.turns, 1)
    percent_per_turn = 100 * opp_dpt / max(members[active_index].max_hp, 1)
    if (not after_faint and not opponent_switch_locked and own_hp_fraction >= 0.5
            and percent_per_turn <= 3 and rating >= 400):
        return SwitchChoice(None, "switch_farm")

    options = [i for i, member in enumerate(members) if i != active_index and member.hp > 0]
    if not options:
        return SwitchChoice(None, "no_reserve")
    scored = []
    for index in options:
        reserve_rating = matchup_rating(members[index], opponent, own_fasts[index], opponent_fast)
        scored.append((reserve_rating, index))
    scored.sort(reverse=True)
    if opponent_switch_locked or after_faint or not opponent_can_switch:
        return SwitchChoice(scored[0][1], "hard_counter")
    # Soft safe swap: prefer a winning reserve that is not the most extreme counter.
    winning = [row for row in scored if row[0] >= 500]
    chosen = winning[-1][1] if winning else scored[0][1]
    return SwitchChoice(chosen, "safe_swap")


def should_overfarm(
    own: Combatant,
    opponent: Combatant,
    fast: Move,
    charged: tuple[Move, ...],
    opponent_fast: Move,
    opponent_charged: tuple[Move, ...],
    opponent_energy: int,
) -> bool:
    if own.hp * 5 < own.max_hp:
        return False
    if any(move.move_id in BOOST_MOVES for move in charged):
        return False
    if own.energy >= 100:
        return False
    if not any(move.energy_cost <= own.energy for move in charged):
        return False
    if own.energy + fast.energy_gain > 100:
        return False
    incoming = ordinary_damage(opponent, own, opponent_fast)
    for move in opponent_charged:
        if move.energy_cost <= opponent_energy:
            incoming = max(incoming, ordinary_damage(opponent, own, move))
    if incoming >= own.hp or incoming >= own.max_hp * 0.15:
        return False
    return opponent_energy < 50


def should_delay_charge(
    own: Combatant,
    opponent: Combatant,
    fast: Move,
    charged: tuple[Move, ...],
    opponent_fast: Move,
    opponent_pending_turns: int,
    opponent_charged: tuple[Move, ...],
) -> bool:
    """Throw on the last turn of the opponent's Fast Attack when that is safe."""
    if fast.turns == opponent_fast.turns:
        return False
    if own.hp <= ordinary_damage(opponent, own, opponent_fast):
        return False
    if own.energy >= 100:
        return False
    for move in charged:
        if move.energy_cost <= own.energy and ordinary_damage(own, opponent, move) >= opponent.hp:
            return False
    # Pending turns remaining after this boundary; 1 means the fast completes now.
    return opponent_pending_turns > 1


def should_save_shield(
    defender: Combatant,
    incoming_damage: int,
    *,
    shields: int,
    remaining_pokemon: int,
    matchup_rating_value: int,
    switch_locked: bool,
) -> bool:
    """Let a doomed lead faint rather than spend a shield that cannot save the battle."""
    if shields <= 0 or incoming_damage < defender.hp:
        return False
    if remaining_pokemon <= 1:
        return False
    if defender.hp * 4 >= defender.max_hp:
        return False
    if matchup_rating_value >= 450 and not switch_locked:
        return False
    return True
