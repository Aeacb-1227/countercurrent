"""Exact ordinary battle-state primitives for Pokemon GO Great League analysis.

This module implements the current ordinary damage/stat-stage/energy/shield/CMP/turn/switch
mechanics documented in the Universal GL groundwork. It is intentionally a state-transition core,
not an AI that chooses moves. Team search supplies explicit actions/branches so decisions remain
auditable and special mechanics can be routed to dedicated handlers.

Dynamic mechanics (Aegislash, Mimikyu, Cramorant, Morpeko, Smeargle acquisition semantics, Mega+
extra moves, or any move with a special damageMethod) must not be silently forced through this
ordinary path.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from math import floor, isfinite
from typing import Any, Mapping, Optional, Sequence, Tuple

if __package__:
    from .pinned_pvpoke_scalars import (
        DEEP_RESISTED, MEGA_BONUS, PVP_BONUS, RESISTED, SHADOW_ATTACK,
        SHADOW_DEFENSE, STAB, SUPER_EFFECTIVE,
    )
else:
    from pinned_pvpoke_scalars import (
        DEEP_RESISTED, MEGA_BONUS, PVP_BONUS, RESISTED, SHADOW_ATTACK,
        SHADOW_DEFENSE, STAB, SUPER_EFFECTIVE,
    )

ENERGY_CAP = 100
MAX_STAGE = 4
SWITCH_CLOCK_TURNS = 90  # 45 seconds at 0.5 sec/turn


class SpecialMechanicRequired(RuntimeError):
    pass


class CmpTieRequired(RuntimeError):
    pass


class ActionKind(str, Enum):
    FAST = "fast"
    CHARGED = "charged"
    SWAP = "swap"
    WAIT = "wait"


_SUPER = {
    "normal": set(), "fire": {"grass","ice","bug","steel"}, "water": {"fire","ground","rock"},
    "electric": {"water","flying"}, "grass": {"water","ground","rock"},
    "ice": {"grass","ground","flying","dragon"},
    "fighting": {"normal","ice","rock","dark","steel"}, "poison": {"grass","fairy"},
    "ground": {"fire","electric","poison","rock","steel"}, "flying": {"grass","fighting","bug"},
    "psychic": {"fighting","poison"}, "bug": {"grass","psychic","dark"},
    "rock": {"fire","ice","flying","bug"}, "ghost": {"psychic","ghost"}, "dragon": {"dragon"},
    "dark": {"psychic","ghost"}, "steel": {"ice","rock","fairy"},
    "fairy": {"fighting","dragon","dark"},
}
_RESIST = {
    "normal": {"rock","steel"}, "fire": {"fire","water","rock","dragon"},
    "water": {"water","grass","dragon"}, "electric": {"electric","grass","dragon"},
    "grass": {"fire","grass","poison","flying","bug","dragon","steel"},
    "ice": {"fire","water","ice","steel"}, "fighting": {"poison","flying","psychic","bug","fairy"},
    "poison": {"poison","ground","rock","ghost"}, "ground": {"grass","bug"},
    "flying": {"electric","rock","steel"}, "psychic": {"psychic","steel"},
    "bug": {"fire","fighting","poison","flying","ghost","steel","fairy"},
    "rock": {"fighting","ground","steel"}, "ghost": {"dark"}, "dragon": {"steel"},
    "dark": {"fighting","dark","fairy"}, "steel": {"fire","water","electric","steel"},
    "fairy": {"fire","poison","steel"},
}
_DEEP = {
    "normal": {"ghost"}, "electric": {"ground"}, "fighting": {"ghost"}, "poison": {"steel"},
    "ground": {"flying"}, "psychic": {"dark"}, "ghost": {"normal"}, "dragon": {"fairy"},
}


def stage_multiplier(stage: int) -> float:
    if type(stage) is not int or stage < -MAX_STAGE or stage > MAX_STAGE:
        raise ValueError("stage must be within -4..+4")
    return (4.0 + stage) / 4.0 if stage >= 0 else 4.0 / (4.0 - stage)


def type_effectiveness(attack_type: str, defender_types: Sequence[str]) -> float:
    # A misspelled or newly introduced unreviewed source type must not be
    # quietly treated as neutral coverage.
    if attack_type not in _SUPER:
        raise ValueError("Unrecognized attack type: " + str(attack_type))
    if not isinstance(defender_types, (tuple, list)):
        raise ValueError("Defender types must be an explicit ordered sequence")
    if (not 1 <= len(defender_types) <= 2 or
            defender_types[0] == "none" or
            (len(defender_types) == 2 and defender_types[0] == defender_types[1])):
        raise ValueError("Defender must have one or two distinct elemental types")
    mult = 1.0
    for dt in defender_types:
        if dt == "none":
            continue
        if dt not in _SUPER:
            raise ValueError("Unrecognized defender type: " + str(dt))
        if dt in _DEEP.get(attack_type, ()):
            mult *= DEEP_RESISTED
        elif dt in _SUPER.get(attack_type, ()):
            mult *= SUPER_EFFECTIVE
        elif dt in _RESIST.get(attack_type, ()):
            mult *= RESISTED
    return mult


@dataclass(frozen=True)
class Move:
    move_id: str
    move_type: str
    power: float
    energy_cost: int = 0
    energy_gain: int = 0
    turns: int = 1
    buff_apply_chance: float = 0.0
    buff_target: Optional[str] = None
    buffs: Tuple[int, int] = (0, 0)
    buffs_self: Tuple[int, int] = (0, 0)
    buffs_opponent: Tuple[int, int] = (0, 0)
    damage_method: Optional[str] = None
    is_mega_move: bool = False

    def __post_init__(self):
        if (type(self.move_id) is not str or not self.move_id or
                self.move_type not in _SUPER or
                type(self.power) not in (float, int) or
                not isfinite(self.power) or self.power < 0 or
                type(self.energy_cost) is not int or self.energy_cost < 0 or
                type(self.energy_gain) is not int or self.energy_gain < 0 or
                type(self.turns) is not int or self.turns < 1 or
                type(self.buff_apply_chance) not in (float, int) or
                not isfinite(self.buff_apply_chance) or
                not 0 <= self.buff_apply_chance <= 1 or
                self.buff_target not in (None, "self", "opponent", "both") or
                type(self.is_mega_move) is not bool):
            raise ValueError("Malformed move mechanics")
        for vector in (self.buffs, self.buffs_self, self.buffs_opponent):
            if (type(vector) is not tuple or len(vector) != 2 or
                    any(type(stage) is not int or not -4 <= stage <= 4
                        for stage in vector)):
                raise ValueError("Malformed source stat-effect vector")

    @classmethod
    def from_gm(cls, m: Mapping[str, Any]) -> "Move":
        # Do not silently round a malformed source's 1.5-turn attack to a
        # 1-turn attack, or coerce a truthy "false" string into a Mega move.
        for key in ("turns", "energy", "energyGain"):
            if key in m and m[key] is not None and type(m[key]) is not int:
                raise ValueError("Malformed Game Master integer field: " + key)
        if "power" in m and (type(m["power"]) not in (int, float) or
                              not isfinite(m["power"])):
            raise ValueError("Malformed Game Master move power")
        if "isMegaMove" in m and type(m["isMegaMove"]) is not bool:
            raise ValueError("Malformed Game Master Mega move flag")
        chance_raw = m.get("buffApplyChance")
        # The pinned Game Master stores chances as decimal strings such as "1"
        # and ".125". Booleans must not become 1.0 through float(True).
        if chance_raw is None or chance_raw == "":
            chance = 0.0
        elif type(chance_raw) is bool or type(chance_raw) not in (int, float, str):
            raise ValueError("Malformed Game Master buff chance")
        else:
            try:
                chance = float(chance_raw)
            except (TypeError, ValueError):
                raise ValueError("Malformed Game Master buff chance") from None
            if not isfinite(chance) or not 0.0 <= chance <= 1.0:
                raise ValueError("Malformed Game Master buff chance")
        def vec(v) -> Tuple[int,int]:
            if v is None:
                return (0, 0)
            if (type(v) not in (tuple, list) or len(v) != 2 or
                    any(type(x) is not int for x in v)):
                raise ValueError("Malformed Game Master stat vector")
            return (v[0], v[1])
        return cls(
            move_id=str(m["moveId"]), move_type=str(m.get("type") or "none"),
            power=float(m.get("power") or 0), energy_cost=int(m.get("energy") or 0),
            energy_gain=int(m.get("energyGain") or 0),
            turns=int(m["turns"]) if "turns" in m else 1,
            buff_apply_chance=chance,
            buff_target=m.get("buffTarget"), buffs=vec(m.get("buffs")),
            buffs_self=vec(m.get("buffsSelf")), buffs_opponent=vec(m.get("buffsOpponent")),
            damage_method=m.get("damageMethod"), is_mega_move=bool(m.get("isMegaMove")),
        )

    @property
    def is_fast(self) -> bool:
        return self.energy_gain > 0 and self.energy_cost <= 0

    @property
    def is_charged(self) -> bool:
        return self.energy_cost > 0


@dataclass(frozen=True)
class Combatant:
    species_id: str
    types: Tuple[str, ...]
    attack: float  # underlying Attack; also CMP stat
    defense: float
    max_hp: int
    hp: int
    energy: int = 0
    shields: int = 0
    attack_stage: int = 0
    defense_stage: int = 0
    shadow: bool = False
    switch_cooldown_turns: int = 0

    def __post_init__(self) -> None:
        if (type(self.species_id) is not str or not self.species_id or
                type(self.types) is not tuple or not 1 <= len(self.types) <= 2 or
                any(t not in _SUPER and t != "none" for t in self.types) or
                self.types[0] == "none" or
                (len(self.types) == 2 and self.types[0] == self.types[1]) or
                type(self.attack) not in (int, float) or
                type(self.defense) not in (int, float) or
                not isfinite(self.attack) or not isfinite(self.defense) or
                self.attack <= 0 or self.defense <= 0 or
                type(self.max_hp) is not int or self.max_hp < 1 or
                type(self.hp) is not int or
                type(self.energy) is not int or
                type(self.shields) is not int or
                type(self.attack_stage) is not int or
                type(self.defense_stage) is not int or
                type(self.shadow) is not bool or
                type(self.switch_cooldown_turns) is not int or
                self.switch_cooldown_turns < 0):
            raise ValueError("Invalid combatant identity, stats or counters")
        if not 0 <= self.energy <= ENERGY_CAP:
            raise ValueError("energy outside 0..100")
        if not 0 <= self.hp <= self.max_hp:
            raise ValueError("hp outside 0..max_hp")
        if self.shields < 0:
            raise ValueError("shields cannot be negative")
        if not -MAX_STAGE <= self.attack_stage <= MAX_STAGE or not -MAX_STAGE <= self.defense_stage <= MAX_STAGE:
            raise ValueError("stat stage outside -4..+4")

    @property
    def fainted(self) -> bool:
        return self.hp <= 0

    @property
    def damage_attack(self) -> float:
        return self.attack * stage_multiplier(self.attack_stage) * (SHADOW_ATTACK if self.shadow else 1.0)

    @property
    def damage_defense(self) -> float:
        return self.defense * stage_multiplier(self.defense_stage) * (SHADOW_DEFENSE if self.shadow else 1.0)

    def with_hp_delta(self, delta: int) -> "Combatant":
        if type(delta) is not int:
            raise ValueError("HP delta must be an integer")
        return replace(self, hp=max(0, min(self.max_hp, self.hp + delta)))

    def with_energy_delta(self, delta: int) -> "Combatant":
        if type(delta) is not int:
            raise ValueError("Energy delta must be an integer")
        return replace(self, energy=max(0, min(ENERGY_CAP, self.energy + delta)))

    def tick_switch_clock(self, turns: int = 1) -> "Combatant":
        if type(turns) is not int or turns < 0:
            raise ValueError("Elapsed turns must be a nonnegative integer")
        return replace(self, switch_cooldown_turns=max(0, self.switch_cooldown_turns - turns))


@dataclass(frozen=True)
class ChargedResolution:
    attacker: Combatant
    defender: Combatant
    damage: int
    shielded: bool
    effect_applied: bool


@dataclass(frozen=True)
class FastResolution:
    a: Combatant
    b: Combatant
    damage_to_a: int
    damage_to_b: int


@dataclass(frozen=True)
class ChargedExchangeResolution:
    a: Combatant
    b: Combatant
    order: Tuple[str, ...]
    first_damage: int
    second_damage: int


def ordinary_damage(
    attacker: Combatant,
    defender: Combatant,
    move: Move,
    *,
    charge_multiplier: float = 1.0,
    mega_move_multiplier: float | None = None,
) -> int:
    if move.damage_method:
        raise SpecialMechanicRequired(f"{move.move_id} uses special damageMethod {move.damage_method}")
    if move.is_mega_move and mega_move_multiplier is None:
        raise SpecialMechanicRequired(f"{move.move_id} is a Mega+ move and requires explicit multiplier")
    if mega_move_multiplier is None:
        mega_move_multiplier = 1.0
    if (type(charge_multiplier) not in (int, float) or
            not isfinite(charge_multiplier) or charge_multiplier < 0 or
            type(mega_move_multiplier) not in (int, float) or
            not isfinite(mega_move_multiplier) or mega_move_multiplier <= 0):
        raise ValueError("Damage multipliers must be finite and nonnegative")
    stab = STAB if move.move_type in attacker.types else 1.0
    eff = type_effectiveness(move.move_type, defender.types)
    raw = (
        move.power * stab * (attacker.damage_attack / defender.damage_defense) * eff
        * float(charge_multiplier) * float(mega_move_multiplier) * 0.5 * PVP_BONUS
    )
    return floor(raw) + 1


def _clamp_stage(stage: int) -> int:
    return max(-MAX_STAGE, min(MAX_STAGE, int(stage)))


def _effect_vectors(move: Move) -> Tuple[Tuple[int,int], Tuple[int,int]]:
    self_vec = move.buffs_self
    opp_vec = move.buffs_opponent
    # OBSTRUCT (source buffTarget="both") contains legacy "buffs" as well
    # as the explicit buffsSelf and buffsOpponent vectors. Adding the
    # legacy vector *again* incorrectly yields a +2 Defense boost.
    if move.buff_target == "both":
        if self_vec == (0, 0) and opp_vec == (0, 0) and move.buffs != (0, 0):
            raise SpecialMechanicRequired(
                "Both-target stage effect requires separate self/opponent vectors")
        return self_vec, opp_vec
    if move.buffs != (0,0):
        if move.buff_target == "opponent":
            opp_vec = (opp_vec[0] + move.buffs[0], opp_vec[1] + move.buffs[1])
        else:
            self_vec = (self_vec[0] + move.buffs[0], self_vec[1] + move.buffs[1])
    return self_vec, opp_vec


def effect_probability(move: Move) -> float:
    return max(0.0, min(1.0, move.buff_apply_chance))


def apply_move_effect(attacker: Combatant, defender: Combatant, move: Move) -> Tuple[Combatant, Combatant]:
    self_vec, opp_vec = _effect_vectors(move)
    attacker = replace(
        attacker,
        attack_stage=_clamp_stage(attacker.attack_stage + self_vec[0]),
        defense_stage=_clamp_stage(attacker.defense_stage + self_vec[1]),
    )
    defender = replace(
        defender,
        attack_stage=_clamp_stage(defender.attack_stage + opp_vec[0]),
        defense_stage=_clamp_stage(defender.defense_stage + opp_vec[1]),
    )
    return attacker, defender


def resolve_charged_move(
    attacker: Combatant,
    defender: Combatant,
    move: Move,
    *,
    shield: bool = False,
    effect_applies: Optional[bool] = None,
    charge_multiplier: float = 1.0,
    mega_move_multiplier: float | None = None,
) -> ChargedResolution:
    if not move.is_charged:
        raise ValueError("move is not charged")
    if attacker.fainted or defender.fainted:
        raise ValueError("Fainted combatant cannot initiate or receive a new Charged Attack")
    if type(shield) is not bool or (
            effect_applies is not None and type(effect_applies) is not bool):
        raise ValueError("Shield and effect branch selections must be booleans")
    if attacker.energy < move.energy_cost:
        raise ValueError("insufficient energy")
    if shield and defender.shields <= 0:
        raise ValueError("defender has no shield")

    attacker = attacker.with_energy_delta(-move.energy_cost)
    damage = 1 if shield else ordinary_damage(
        attacker, defender, move,
        charge_multiplier=charge_multiplier,
        mega_move_multiplier=mega_move_multiplier,
    )
    defender = defender.with_hp_delta(-damage)
    if shield:
        defender = replace(defender, shields=defender.shields - 1)

    chance = effect_probability(move)
    if effect_applies is not None and (
            (chance == 1.0 and not effect_applies) or
            (chance == 0.0 and effect_applies)):
        raise ValueError("Cannot override guaranteed or impossible stat effects")
    if effect_applies is None:
        if chance in (0.0, 1.0):
            effect_applies = chance == 1.0
        else:
            raise ValueError("chance-based effect requires explicit branch selection")
    if effect_applies and chance > 0:
        attacker, defender = apply_move_effect(attacker, defender, move)

    return ChargedResolution(attacker, defender, damage, shield, bool(effect_applies and chance > 0))


def resolve_simultaneous_fast_moves(a: Combatant, move_a: Move, b: Combatant, move_b: Move) -> FastResolution:
    if a.fainted or b.fainted:
        raise ValueError("Fainted combatant cannot resolve a new Fast Attack")
    if not move_a.is_fast or not move_b.is_fast:
        raise ValueError("both moves must be fast moves")
    # Fast damage and energy finishing on the same turn resolve together. Compute both damages from
    # the pre-resolution state, then apply both, so a simultaneous faint still lands both attacks.
    dmg_to_b = ordinary_damage(a, b, move_a)
    dmg_to_a = ordinary_damage(b, a, move_b)
    new_a = a.with_hp_delta(-dmg_to_a).with_energy_delta(move_a.energy_gain)
    new_b = b.with_hp_delta(-dmg_to_b).with_energy_delta(move_b.energy_gain)
    return FastResolution(new_a, new_b, dmg_to_a, dmg_to_b)


def cmp_order(a: Combatant, b: Combatant, *, tie_breaker: Optional[str] = None) -> Tuple[str, str]:
    if a.attack > b.attack:
        return ("a", "b")
    if b.attack > a.attack:
        return ("b", "a")
    if tie_breaker not in {"a", "b"}:
        raise CmpTieRequired("underlying Attack tie requires explicit/random tie branch")
    return (tie_breaker, "b" if tie_breaker == "a" else "a")


def resolve_charged_exchange(
    a: Combatant,
    move_a: Move,
    b: Combatant,
    move_b: Move,
    *,
    shield_a: bool = False,
    shield_b: bool = False,
    effect_a: Optional[bool] = None,
    effect_b: Optional[bool] = None,
    tie_breaker: Optional[str] = None,
) -> ChargedExchangeResolution:
    if a.fainted or b.fainted:
        raise ValueError("Fainted combatants cannot enter a Charged Attack exchange")
    order = cmp_order(a, b, tie_breaker=tie_breaker)
    states = {"a": a, "b": b}
    moves = {"a": move_a, "b": move_b}
    shields = {"a": shield_b, "b": shield_a}  # shield used by target of attack
    effects = {"a": effect_a, "b": effect_b}
    damages = []
    fired = []
    for who in order:
        other = "b" if who == "a" else "a"
        if states[who].fainted:
            continue
        res = resolve_charged_move(
            states[who], states[other], moves[who], shield=shields[who], effect_applies=effects[who]
        )
        states[who], states[other] = res.attacker, res.defender
        damages.append(res.damage)
        fired.append(who)
    while len(damages) < 2:
        damages.append(0)
    return ChargedExchangeResolution(states["a"], states["b"], tuple(fired), damages[0], damages[1])


def voluntary_swap(combatant: Combatant, *, post_charged_queued: bool = False) -> Tuple[Combatant, int]:
    if type(post_charged_queued) is not bool:
        raise ValueError("post_charged_queued must be an explicit boolean")
    if combatant.switch_cooldown_turns > 0:
        raise ValueError("switch clock not ready")
    return replace(combatant, switch_cooldown_turns=SWITCH_CLOCK_TURNS), (0 if post_charged_queued else 1)


def forced_swap(combatant: Combatant) -> Tuple[Combatant, int]:
    return combatant, 0