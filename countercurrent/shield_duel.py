"""One-vs-one shield duel used by the exhaustive search.

Damage, energy, typing, stat stages, and Charged Attack duration come from the
same functions as the ordinary battle engine, which read the pinned Game
Master. The choices below are a model, not a recording of human play:

* Both sides spend shields on the earliest Charged Attacks, up to the shield
  count being tested. They do not save a shield for a later nuke.
* While the opponent still has a shield, the attacker throws its cheapest
  ready Charged Attack. With no shields left, it throws the ready attack that
  deals the most damage.
* A stat change listed at 100% always happens. A stat change listed below 100%
  is not applied, because this duel does not roll dice.
* If Attack is tied, the species id that sorts later wins CMP. That is a
  stable tie-break, not the in-game coin flip.
* The duel stops at 360 turns if nobody has fainted. That cap is only here so
  a search can finish. It is not the match clock.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import floor

from research_engine.battle_state_core import (
    ENERGY_CAP, Move, _effect_vectors, stage_multiplier, type_effectiveness,
)
from research_engine.pinned_pvpoke_scalars import (
    DAMAGE_WINDOW, PVP_BONUS, SHADOW_ATTACK, SHADOW_DEFENSE, STAB,
)

TURN_CAP = 360
_STAGE = tuple(stage_multiplier(stage) for stage in range(-4, 5))
_EFF: dict[tuple, float] = {}


def effectiveness(attack_type: str, defender_types: tuple[str, ...]) -> float:
    key = (attack_type, defender_types)
    value = _EFF.get(key)
    if value is None:
        value = type_effectiveness(attack_type, defender_types)
        _EFF[key] = value
    return value


def hit_damage(power: float, stab: float, attack: float, defense: float,
               eff: float, attack_stage: int, defense_stage: int,
               shadow_attack: float, shadow_defense: float) -> int:
    raw = (
        power * stab
        * ((attack * shadow_attack * _STAGE[attack_stage + 4])
           / (defense * shadow_defense * _STAGE[defense_stage + 4]))
        * eff * DAMAGE_WINDOW * PVP_BONUS
    )
    return floor(raw) + 1


@dataclass(frozen=True)
class ChargeSpec:
    move_id: str
    power: float
    energy: int
    turns: int
    stab: float
    move_type: str
    self_attack: int
    self_defense: int
    opp_attack: int
    opp_defense: int
    chance: float


@dataclass(frozen=True)
class Fighter:
    species_id: str
    types: tuple[str, ...]
    attack: float
    defense: float
    hp: int
    shadow: bool
    fast_power: float
    fast_gain: int
    fast_turns: int
    fast_stab: float
    fast_type: str
    charges: tuple[ChargeSpec, ...]
    turns_to_first_charge: int

    @property
    def shadow_attack(self) -> float:
        return SHADOW_ATTACK if self.shadow else 1.0

    @property
    def shadow_defense(self) -> float:
        return SHADOW_DEFENSE if self.shadow else 1.0


def charge_spec(move: Move, species_types) -> ChargeSpec:
    self_vec, opp_vec = _effect_vectors(move)
    return ChargeSpec(
        move.move_id, float(move.power), move.energy_cost, move.turns,
        STAB if move.move_type in species_types else 1.0, move.move_type,
        self_vec[0], self_vec[1], opp_vec[0], opp_vec[1], move.buff_apply_chance,
    )


def make_fighter(species_id: str, types, attack: float, defense: float, hp: int,
                 shadow: bool, fast: Move, charged: tuple[Move, ...]) -> Fighter:
    cheapest = min(move.energy_cost for move in charged)
    turns = -(-cheapest // fast.energy_gain) * fast.turns if fast.energy_gain else TURN_CAP
    return Fighter(
        species_id, tuple(types), float(attack), float(defense), int(hp), bool(shadow),
        float(fast.power), fast.energy_gain, fast.turns,
        STAB if fast.move_type in types else 1.0, fast.move_type,
        tuple(charge_spec(move, types) for move in charged),
        int(turns),
    )


@dataclass(frozen=True)
class DuelResult:
    winner: str | None
    rating: float
    turns: int
    hp_a: int
    hp_b: int
    reason: str
    chance_effects_ignored: bool


def battle_rating(hp_a: int, max_a: int, hp_b: int, max_b: int, winner: str | None) -> float:
    """0 to 1000 from side A's point of view. 500 is an even finish.

    This is a summary of one duel, not a chance of winning on the ladder.
    """
    if winner == "a":
        return 500.0 + 500.0 * (hp_a / max_a)
    if winner == "b":
        return 500.0 - 500.0 * (hp_b / max_b)
    left = hp_a / max_a
    right = hp_b / max_b
    return 500.0 + 250.0 * (left - right)


def _clamp(stage: int) -> int:
    if stage < -4:
        return -4
    if stage > 4:
        return 4
    return stage


def _choose(actor, energy, attack_stage, opponent, opp_hp, opp_def_stage, shields_left):
    ready = [move for move in actor.charges if move.energy <= energy]
    if not ready:
        return None
    if shields_left > 0:
        return min(ready, key=lambda move: (move.energy, move.power, move.move_id))
    best = None
    best_key = None
    for move in ready:
        damage = hit_damage(
            move.power, move.stab, actor.attack, opponent.defense,
            effectiveness(move.move_type, opponent.types),
            attack_stage, opp_def_stage, actor.shadow_attack, opponent.shadow_defense,
        )
        key = (1 if damage >= opp_hp else 0, damage, -move.energy, move.move_id)
        if best_key is None or key > best_key:
            best_key = key
            best = move
    return best


def _apply_stages(move, atk_stage, def_stage, opp_atk, opp_def, ignored: bool):
    if move.chance == 1:
        return (
            _clamp(atk_stage + move.self_attack),
            _clamp(def_stage + move.self_defense),
            _clamp(opp_atk + move.opp_attack),
            _clamp(opp_def + move.opp_defense),
            ignored,
        )
    if 0 < move.chance < 1:
        ignored = True
    return atk_stage, def_stage, opp_atk, opp_def, ignored


def duel(a: Fighter, b: Fighter, shields_a: int = 0, shields_b: int = 0,
         turn_cap: int = TURN_CAP) -> DuelResult:
    """Fight until one side faints. State is local; the fighters are not changed."""
    hp_a, hp_b = a.hp, b.hp
    en_a = en_b = 0
    st_a = st_b = (0, 0)  # attack stage, defense stage
    pending_a = pending_b = 0
    busy_a = busy_b = 0
    shields = [shields_a, shields_b]
    ignored = False
    turns = 0

    def fast_damage(attacker, defender, def_stage_index):
        return hit_damage(
            attacker.fast_power, attacker.fast_stab, attacker.attack, defender.defense,
            effectiveness(attacker.fast_type, defender.types),
            (st_a if attacker is a else st_b)[0],
            (st_b if attacker is a else st_a)[1],
            attacker.shadow_attack, defender.shadow_defense,
        )

    def throw(attacker, defender, energy, stages, opp_stages, shield_index, hp_defender):
        nonlocal ignored
        move = _choose(
            attacker, energy, stages[0], defender, hp_defender, opp_stages[1], shields[shield_index],
        )
        if move is None:
            return energy, stages, opp_stages, hp_defender, 0
        energy = max(0, energy - move.energy)
        if shields[shield_index] > 0:
            damage = 1
            shields[shield_index] -= 1
        else:
            damage = hit_damage(
                move.power, move.stab, attacker.attack, defender.defense,
                effectiveness(move.move_type, defender.types),
                stages[0], opp_stages[1], attacker.shadow_attack, defender.shadow_defense,
            )
        hp_defender = max(0, hp_defender - damage)
        stages = (stages[0], stages[1])
        new_atk, new_def, new_opp_atk, new_opp_def, ignored = _apply_stages(
            move, stages[0], stages[1], opp_stages[0], opp_stages[1], ignored)
        return energy, (new_atk, new_def), (new_opp_atk, new_opp_def), hp_defender, move.turns

    while turns < turn_cap and hp_a > 0 and hp_b > 0:
        throw_a = busy_a == 0 and pending_a == 0 and _choose(
            a, en_a, st_a[0], b, hp_b, st_b[1], shields[1]) is not None
        throw_b = busy_b == 0 and pending_b == 0 and _choose(
            b, en_b, st_b[0], a, hp_a, st_a[1], shields[0]) is not None
        if throw_a or throw_b:
            if throw_a and not throw_b and pending_b == 0 and busy_b == 0:
                pending_b = b.fast_turns
            if throw_b and not throw_a and pending_a == 0 and busy_a == 0:
                pending_a = a.fast_turns
            a_first = a.attack > b.attack or (a.attack == b.attack and a.species_id > b.species_id)
            order = ("a", "b") if a_first else ("b", "a")
            spent_a = spent_b = 0
            for who in order:
                if hp_a <= 0 or hp_b <= 0:
                    break
                if who == "a" and throw_a:
                    en_a, st_a, st_b, hp_b, spent_a = throw(a, b, en_a, st_a, st_b, 1, hp_b)
                elif who == "b" and throw_b:
                    en_b, st_b, st_a, hp_a, spent_b = throw(b, a, en_b, st_b, st_a, 0, hp_a)
            if hp_a > 0 and hp_b > 0 and (pending_a == 1 or pending_b == 1):
                dmg_b = fast_damage(a, b, 1) if pending_a == 1 else 0
                dmg_a = fast_damage(b, a, 0) if pending_b == 1 else 0
                if pending_a == 1:
                    en_a = min(ENERGY_CAP, en_a + a.fast_gain)
                    hp_b = max(0, hp_b - dmg_b)
                if pending_b == 1:
                    en_b = min(ENERGY_CAP, en_b + b.fast_gain)
                    hp_a = max(0, hp_a - dmg_a)
            if pending_a:
                pending_a -= 1
            if pending_b:
                pending_b -= 1
            if spent_a > 1:
                busy_a = spent_a - 1
            elif busy_a:
                busy_a -= 1
            if spent_b > 1:
                busy_b = spent_b - 1
            elif busy_b:
                busy_b -= 1
            turns += 1
            continue
        if pending_a == 0 and busy_a == 0:
            pending_a = a.fast_turns
        if pending_b == 0 and busy_b == 0:
            pending_b = b.fast_turns
        if hp_a > 0 and hp_b > 0 and (pending_a == 1 or pending_b == 1):
            dmg_b = fast_damage(a, b, 1) if pending_a == 1 else 0
            dmg_a = fast_damage(b, a, 0) if pending_b == 1 else 0
            if pending_a == 1:
                en_a = min(ENERGY_CAP, en_a + a.fast_gain)
                hp_b = max(0, hp_b - dmg_b)
            if pending_b == 1:
                en_b = min(ENERGY_CAP, en_b + b.fast_gain)
                hp_a = max(0, hp_a - dmg_a)
        if pending_a:
            pending_a -= 1
        if pending_b:
            pending_b -= 1
        if busy_a:
            busy_a -= 1
        if busy_b:
            busy_b -= 1
        turns += 1

    if hp_a > 0 and hp_b <= 0:
        winner, reason = "a", "faint"
    elif hp_b > 0 and hp_a <= 0:
        winner, reason = "b", "faint"
    elif hp_a <= 0 and hp_b <= 0:
        winner, reason = None, "faint"
    else:
        winner, reason = None, "turn_cap"
    return DuelResult(
        winner, battle_rating(hp_a, a.hp, hp_b, b.hp, winner), turns,
        hp_a, hp_b, reason, ignored,
    )
