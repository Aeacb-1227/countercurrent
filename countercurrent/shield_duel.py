"""One-vs-one shield duel used by the exhaustive search.

Side A plans against the existing damage/energy-based opponent policy.
The fixed opponent protects the earliest attacks. The planner forecasts with
expected stages. A seeded rollout applies whole-stage effects. The 360-turn
cap is a simulation limit. An exact CMP tie resolves both charges simultaneously.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import floor
from random import Random
from typing import TYPE_CHECKING

from research_engine.battle_state_core import (
    ENERGY_CAP, MAX_STAGE, Move, SpecialMechanicRequired, _effect_vectors, effect_probability,
    stage_multiplier, type_effectiveness,
)

if TYPE_CHECKING:
    from research_engine.ordinary_team_battle import Member
from research_engine.charge_planner import (
    ChargeReplay, Decision, ShieldReplay, Outcome, Resources, maximize,
)
from research_engine.charge_reply import PVPOKE_STYLE_REPLY, ReplyMove, ReplyOffense, ReplySide, choose_reply
from research_engine.gamemaster_settings import BUFF_DIVISOR
from research_engine.pinned_pvpoke_scalars import (
    DAMAGE_WINDOW, PVP_BONUS, SHADOW_ATTACK, SHADOW_DEFENSE, STAB,
)

TURN_CAP = 360
_STAGE = tuple(stage_multiplier(stage) for stage in range(-MAX_STAGE, MAX_STAGE + 1))
_EFF: dict[tuple, float] = {}


def effectiveness(attack_type: str, defender_types: tuple[str, ...]) -> float:
    key = (attack_type, defender_types)
    value = _EFF.get(key)
    if value is None:
        value = type_effectiveness(attack_type, defender_types)
        _EFF[key] = value
    return value


def _fractional_multiplier(stage: float) -> float:
    return (BUFF_DIVISOR + stage) / BUFF_DIVISOR if stage >= 0 else BUFF_DIVISOR / (BUFF_DIVISOR - stage)


def hit_damage(power: float, stab: float, attack: float, defense: float,
               eff: float, attack_stage: int | float, defense_stage: int | float,
               shadow_attack: float, shadow_defense: float) -> int:
    attack_multiplier = (_STAGE[attack_stage + MAX_STAGE] if type(attack_stage) is int
                         else _fractional_multiplier(attack_stage))
    defense_multiplier = (_STAGE[defense_stage + MAX_STAGE] if type(defense_stage) is int
                          else _fractional_multiplier(defense_stage))
    raw = (
        power * stab
        * ((attack * shadow_attack * attack_multiplier)
           / (defense * shadow_defense * defense_multiplier))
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
    source_moves: tuple[Move, ...] = ()
    form_member: Member | None = None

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
        self_vec[0], self_vec[1], opp_vec[0], opp_vec[1], effect_probability(move),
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
        int(turns), (fast, *charged),
    )


@dataclass(frozen=True)
class DuelResult:
    winner: str | None
    rating: float
    turns: int
    hp_a: int
    hp_b: int
    reason: str
    chance_effects_ignored: bool  # Retained for callers of the previous model.
    energy_a: int = 0
    energy_b: int = 0
    shields_a: int = 0
    shields_b: int = 0
    switch_timing_model: str = "off"
    charges: tuple[tuple[int, str, str], ...] = ()
    opponent_policy: str = "default"
    shield_uses: tuple[tuple[int, str], ...] = ()

    def objective(self, player="a", *, opponent_starting_shields=0):
        a = Resources(self.hp_a, self.energy_a if self.hp_a else 0, self.shields_a)
        b = Resources(self.hp_b, self.energy_b if self.hp_b else 0, self.shields_b)
        own, other = (a, b) if player == "a" else (b, a)
        return Outcome(self.winner, player, self.reason == "faint", own, other,
                       opponent_starting_shields, self.turns,
                       self.turns if not other.hp else None)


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


def _clamp(stage: int | float) -> int | float:
    if stage < -MAX_STAGE:
        return -MAX_STAGE
    if stage > MAX_STAGE:
        return MAX_STAGE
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


@dataclass(frozen=True, slots=True)
class _DuelState:
    hp: tuple[int, int]
    energy: tuple[int, int]
    stages: tuple[tuple[int | float, int | float], tuple[int | float, int | float]]
    pending: tuple[int, int]
    shields: tuple[int, int]
    spent: tuple[int, int] = (0, 0)
    turns: int = 0
    after_charge: bool = False


def _finished(state, turn_cap):
    return not all(state.hp) or state.turns >= turn_cap


def _result(a, b, state, charges=(), *, opponent_policy="default", shield_uses=()):
    hp_a, hp_b = state.hp
    reason = "faint" if not all(state.hp) else "turn_cap"
    winner = "a" if hp_a and not hp_b else "b" if hp_b and not hp_a else None
    return DuelResult(winner, battle_rating(hp_a, a.hp, hp_b, b.hp, winner),
                      state.turns, hp_a, hp_b, reason, False,
                      *state.energy, *state.shields, charges=charges, opponent_policy=opponent_policy,
                      shield_uses=shield_uses)


def _damage(attacker, defender, stages, move=None):
    power, stab, move_type = ((attacker.fast_power, attacker.fast_stab, attacker.fast_type)
                              if move is None else (move.power, move.stab, move.move_type))
    return hit_damage(power, stab, attacker.attack, defender.defense,
                      effectiveness(move_type, defender.types), stages[0][0], stages[1][1],
                      attacker.shadow_attack, defender.shadow_defense)


def _fixed_charge(fighters, state, actor):
    if state.after_charge or state.pending[actor]:
        return None
    other = 1 - actor
    return _choose(fighters[actor], state.energy[actor], state.stages[actor][0],
                   fighters[other], state.hp[other], state.stages[other][1], state.shields[other])


def _reply_offense(attacker, defender, stages):
    attack_stage, defense_stage = stages[0]

    def damages(move=None):
        return tuple(_damage(attacker, defender, ((_clamp(attack_stage + delta), defense_stage),
                                                  stages[1]), move) for delta in range(-4, 5))

    neutral = ((0, 0), (0, 0))
    moves = tuple(ReplyMove(move, move.energy, damages(move), _damage(attacker, defender, neutral, move),
                            move.self_attack, move.self_defense, move.opp_attack, move.opp_defense,
                            move.chance) for move in attacker.charges)
    return ReplyOffense(attacker.attack, attacker.hp, attacker.fast_turns, attacker.fast_gain,
                        damages(), _damage(attacker, defender, neutral), moves)


def _turn(fighters, state, choices, trace=None, cmp_tie=None, shield=(True, True), shield_trace=None,
          effect_roll=None):
    hp, energy, pending = map(list, (state.hp, state.energy, state.pending))
    stages, shields, spent = state.stages, state.shields, state.spent
    has_charge = any(choices)
    if state.after_charge:
        # PvPoke a8c8179 Battle.js:341,409,548. Only queued fasts land.
        pending[0], pending[1] = min(pending[0], 1), min(pending[1], 1)
    else:
        for side, (fighter, move) in enumerate(zip(fighters, choices)):
            if move is None and not pending[side]:
                pending[side] = fighter.fast_turns
    if not state.after_charge and has_charge:
        # Only charges can change these resources or require CMP.
        stages, shields, spent = map(list, (stages, shields, spent))
        simultaneous = (all(choices) and cmp_tie is None
                        and fighters[0].attack == fighters[1].attack)
        a_first = (fighters[0].attack > fighters[1].attack or
                   (fighters[0].attack == fighters[1].attack and cmp_tie != "b"))
        for side in ((0, 1) if a_first else (1, 0)):
            other = 1 - side
            move = choices[side]
            if move is None or (not simultaneous and not all(hp)):
                continue
            attack_stages = state.stages if simultaneous else stages
            if shields[other] and shield[other]:
                damage = 1
                shields[other] -= 1
                if shield_trace is not None:
                    shield_trace.append((state.turns + 1, "ab"[other]))
            else:
                damage = _damage(fighters[side], fighters[other],
                                 (attack_stages[side], attack_stages[other]), move)
            hp[other] = max(0, hp[other] - damage)
            energy[side] -= move.energy
            spent[side] += 1
            if trace is not None:
                trace.append((state.turns + 1, "ab"[side], move.move_id))
            if move.chance and (move.self_attack or move.self_defense or move.opp_attack or move.opp_defense):
                weight = 1 if move.chance == 1 else move.chance
                if effect_roll is not None and weight < 1:
                    weight = int(effect_roll() < weight)
                attack, defense = stages[side]
                opp_attack, opp_defense = stages[other]
                attack += weight * move.self_attack
                defense += weight * move.self_defense
                opp_attack += weight * move.opp_attack
                opp_defense += weight * move.opp_defense
                if not simultaneous:
                    attack, defense = _clamp(attack), _clamp(defense)
                    opp_attack, opp_defense = _clamp(opp_attack), _clamp(opp_defense)
                stages[side] = attack, defense
                stages[other] = opp_attack, opp_defense
        if simultaneous:
            # Damage used the shared pre-charge stages. Clamp only after both effects.
            stages = [(_clamp(attack), _clamp(defense)) for attack, defense in stages]

    if all(hp):
        for side in (0, 1):
            if pending[side] == 1:
                other = 1 - side
                hp[other] = max(0, hp[other] - _damage(fighters[side], fighters[other],
                                                      (stages[side], stages[other])))
                energy[side] = min(ENERGY_CAP, energy[side] + fighters[side].fast_gain)
    return _DuelState(tuple(hp), tuple(energy), tuple(stages),
                      (max(0, pending[0] - 1), max(0, pending[1] - 1)), tuple(shields),
                      tuple(spent), state.turns + 1, has_charge)


# A 1v1 duel's state space is small, so the planner searches every charge to
# the end of the duel. The 3v3 engine keeps the shared three-charge window.
DUEL_HORIZON = TURN_CAP


def duel(a: Fighter, b: Fighter, shields_a: int = 0, shields_b: int = 0,
         turn_cap: int = TURN_CAP, *, plan_for: str | None = "a",
         energy_a: int = 0, energy_b: int = 0, trace: bool = False,
         cmp_tie: str | None = None, opponent_policy: str = "default", chance_seed: int | None = None,
         _charge_replay: tuple[ChargeReplay | None, ChargeReplay | None] = (None, None),
         _shield_replay: tuple[ShieldReplay | None, ShieldReplay | None] = (None, None),
         ) -> DuelResult:
    """Run the shared planner for one side against the selected duel opponent.

    The planner chooses the player's Charged Attacks and, on each turn the
    opponent throws one, whether to shield it. The opponent shields every
    Charged Attack while it has shields, which uses only public information.
    A seed rolls discrete effects on executed actions. Planner branches use
    expected stages and never consume or inspect the execution RNG.
    """
    if a.form_member is not None or b.form_member is not None:
        raise SpecialMechanicRequired("Dynamic entries require the form-aware duel")
    if plan_for not in (None, "a", "b") or cmp_tie not in (None, "a", "b"):
        raise ValueError("Expected side a, side b, or None")
    if any(type(energy) is not int or not 0 <= energy <= ENERGY_CAP for energy in (energy_a, energy_b)):
        raise ValueError("Starting energy must be an integer in 0..100")
    if opponent_policy not in ("default", PVPOKE_STYLE_REPLY):
        raise ValueError("Expected default or pvpoke_style_reply opponent policy")
    if chance_seed is not None and type(chance_seed) is not int:
        raise ValueError("Chance seed must be an integer or None")
    effect_roll = None if chance_seed is None else Random(chance_seed).random
    fighters = a, b
    initial_shields = shields_a, shields_b
    position = _DuelState((a.hp, b.hp), (energy_a, energy_b), ((0, 0), (0, 0)), (0, 0), initial_shields)
    player = 1 if plan_for == "b" else 0
    reply = 1 - player
    cache = {}
    use_pvpoke_reply = opponent_policy == PVPOKE_STYLE_REPLY and a.fast_gain > 0 and b.fast_gain > 0
    reply_profiles, reply_choices = {}, {}
    limits = None
    charges = [] if trace else None
    shield_uses = [] if trace else None

    def fixed_shield(state, side):
        replay = _shield_replay[side]
        if replay is None or state.turns >= replay.through_turn:
            return True
        return (state.turns + 1) in replay.turns

    def shieldable(state):
        # The model predicts the choice of its scripted opponent.
        return state.shields[player] > 0 and fixed(state, reply) is not None

    def actions(state):
        if state.after_charge or state.pending[player]:
            return ()
        return tuple(move for move in fighters[player].charges if move.energy <= state.energy[player])

    def fixed(state, actor):
        replay = _charge_replay[actor]
        if replay is None or state.turns >= replay.through_turn:
            if not use_pvpoke_reply or actor != reply or replay is not None:
                return _fixed_charge(fighters, state, actor)
            if state.after_charge or state.pending[actor] or not any(
                    move.energy <= state.energy[actor] for move in fighters[actor].charges):
                return None
            key = actor, state.stages, state.hp, state.energy, state.pending, state.shields
            if key not in reply_choices:
                if state.stages not in reply_profiles:
                    reply_profiles[state.stages] = (
                        _reply_offense(a, b, state.stages), _reply_offense(b, a, state.stages[::-1]))
                sides = tuple(ReplySide(*values) for values in zip(
                    reply_profiles[state.stages], state.hp, state.energy, state.pending, state.shields))
                reply_choices[key] = choose_reply(sides[actor], sides[1 - actor])
            return reply_choices[key]
        if state.after_charge or state.pending[actor]:
            return None
        mid = replay.move_at(state.turns + 1)
        return next((move for move in fighters[actor].charges
                     if move.move_id == mid and move.energy <= state.energy[actor]), None)

    def decision(state, limits, ready):
        preferred = fixed(state, player)
        moves = (preferred, *(move for move in (*ready, None) if move != preferred))
        default = fixed_shield(state, player)
        flags = (default, not default) if shieldable(state) else (default,)
        return Decision((state, limits), tuple((move, flag) for move in moves for flag in flags))

    def shield_flags(state, flag):
        return (flag, fixed_shield(state, reply)) if player == 0 else (fixed_shield(state, reply), flag)

    def step(state, action):
        move, flag = action
        other = fixed(state, reply)
        return _turn(fighters, state, (move, other) if player == 0 else (other, move),
                     cmp_tie=cmp_tie, shield=shield_flags(state, flag))

    def advance(key, move):
        state, limits = key
        state = step(state, move)
        while not _finished(state, turn_cap):
            searched = all(count < limit for count, limit in zip(state.spent, limits))
            ready = actions(state) if searched else ()
            if searched and (ready or shieldable(state)):
                return decision(state, limits, ready)
            state = step(state, (None if searched else fixed(state, player), fixed_shield(state, player)))
        return _result(a, b, state).objective(plan_for, opponent_starting_shields=initial_shields[reply])

    while not _finished(position, turn_cap):
        choices = [fixed(position, side) for side in (0, 1)]
        shield = [fixed_shield(position, side) for side in (0, 1)]
        ready = actions(position) if plan_for is not None else ()
        if plan_for is not None and (ready or shieldable(position)):
            if limits is None or any(count >= limit for count, limit in zip(position.spent, limits)):
                limits = tuple(count + DUEL_HORIZON for count in position.spent)
                cache.clear()
            choices[player], shield[player] = maximize(decision(position, limits, ready), advance, cache).action
        position = _turn(fighters, position, choices, charges, cmp_tie, tuple(shield), shield_uses, effect_roll)
    return _result(a, b, position, tuple(charges or ()), opponent_policy=opponent_policy,
                   shield_uses=tuple(shield_uses or ()))
