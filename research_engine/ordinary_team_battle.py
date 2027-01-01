"""Auditable ordinary three-Pokémon battle trajectories.

The simulator operates at fast-move completion boundaries and keeps team shields and
switch clocks shared. It refuses unsupported dynamic mechanics and stochastic effects.
Each run has an explicit terminal reason; a turn cap never becomes a fabricated win.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
from itertools import product
from random import Random
from typing import Callable, Optional

if __package__:
    from .elapsed_clock import (
        ElapsedClockModel, SWITCH_COOLDOWN_MS, advance_switch_clock,
        projected_switch_turns,
    )
else:
    from elapsed_clock import (
        ElapsedClockModel, SWITCH_COOLDOWN_MS, advance_switch_clock,
        projected_switch_turns,
    )

if __package__:
    from .execution_inputs import ExecutionInputs, ExecutionProfile
else:
    from execution_inputs import ExecutionInputs, ExecutionProfile

if __package__:
    from .battle_state_core import (
        Combatant, Move, SpecialMechanicRequired, ENERGY_CAP, MAX_STAGE, SWITCH_CLOCK_TURNS,
        cmp_order, effect_probability,
        resolve_charged_move, resolve_simultaneous_fast_moves, ordinary_damage,
        MEGA_BONUS, _effect_vectors,
    )
else:
    from battle_state_core import (
        Combatant, Move, SpecialMechanicRequired, ENERGY_CAP, MAX_STAGE, SWITCH_CLOCK_TURNS,
        cmp_order, effect_probability,
        resolve_charged_move, resolve_simultaneous_fast_moves, ordinary_damage,
        MEGA_BONUS, _effect_vectors,
    )
if __package__:
    from .charge_planner import ChargeReplay, ShieldReplay, Decision, MAX_CHARGES_PER_SIDE, Outcome, Resources, SwitchTiming, maximize
    from .charge_reply import PVPOKE_STYLE_REPLY, ReplyMove, ReplyOffense, ReplySide, choose_reply
    from .selective_bait import choose_selective_charge, choose_selective_shield
    from .training_strategy import (
        choose_training_switch, matchup_rating, should_delay_charge, should_overfarm, should_save_shield,
    )
    from .scenario_policy_battery import PUBLIC_ROLLOUT_SWITCHES, Policy
    from .public_energy import PublicMoveOptions
    from .public_endgame import analyze_public_endgame
    from .public_combat import PublicCombatOptions
    from .public_survival import analyze_survival
    from .public_shield_threat import assess_public_shield
    from .public_team_shield import assess_team_reserve_shield
    from .opponent_belief import choose_belief_action
    from .public_counterplay import analyze_public_counterplay, assess_public_counterplay_shield
    from .charge_phases import active_allowlists
    from .observable_policy import OwnMember, PolicyView, choose_charge, choose_banked_charge, choose_disguise_pressure, choose_catch_guard, choose_replacement, choose_matchup_replacement, choose_matchup_switch
    from .public_battle_history import PublicHistory, PublicMember, PublicSnapshot
else:
    from charge_planner import ChargeReplay, ShieldReplay, Decision, MAX_CHARGES_PER_SIDE, Outcome, Resources, SwitchTiming, maximize
    from charge_reply import PVPOKE_STYLE_REPLY, ReplyMove, ReplyOffense, ReplySide, choose_reply
    from selective_bait import choose_selective_charge, choose_selective_shield
    from training_strategy import (
        choose_training_switch, matchup_rating, should_delay_charge, should_overfarm, should_save_shield,
    )
    from scenario_policy_battery import PUBLIC_ROLLOUT_SWITCHES, Policy
    from public_energy import PublicMoveOptions
    from public_endgame import analyze_public_endgame
    from public_combat import PublicCombatOptions
    from public_survival import analyze_survival
    from public_shield_threat import assess_public_shield
    from public_team_shield import assess_team_reserve_shield
    from opponent_belief import choose_belief_action
    from public_counterplay import analyze_public_counterplay, assess_public_counterplay_shield
    from charge_phases import active_allowlists
    from observable_policy import OwnMember, PolicyView, choose_charge, choose_banked_charge, choose_disguise_pressure, choose_catch_guard, choose_replacement, choose_matchup_replacement, choose_matchup_switch
    from public_battle_history import PublicHistory, PublicMember, PublicSnapshot
if __package__:
    from .special_mechanics_state import (
        AegislashFormStats, AegislashState,
        CramorantHandler, CramorantState, MimikyuHandler, MimikyuState,
        MorpekoHandler, MorpekoState, MiniorFormStats, MiniorHandler, MiniorState,
    )
else:
    from special_mechanics_state import (
        AegislashFormStats, AegislashState,
        CramorantHandler, CramorantState, MimikyuHandler, MimikyuState,
        MorpekoHandler, MorpekoState, MiniorFormStats, MiniorHandler, MiniorState,
    )


@dataclass(frozen=True)
class Member:
    combatant: Combatant
    fast: Move
    charged: tuple[Move, ...]
    special_state: AegislashState | CramorantState | MimikyuState | MorpekoState | MiniorState | None = None
    aura_wheel_dark: Move | None = None
    blade_fast: Move | None = None
    aegislash_stats: AegislashFormStats | None = None
    mega_third_enabled: bool = False
    mega_move_multiplier: float | None = None
    # Append new fields so existing positional Mega constructors keep their API.
    minior_stats: MiniorFormStats | None = None

    def __post_init__(self):
        if (not self.fast.is_fast or type(self.charged) is not tuple
                or not self.charged or any(not x.is_charged for x in self.charged)):
            raise ValueError("one fast and at least one charged move required")
        if len(self.charged) > 3:
            raise SpecialMechanicRequired("more than three charged attacks are unsupported")
        # The caller must explicitly certify a Super Max Mega with exactly
        # one third-slot Mega+ attack. A normal Pokémon cannot smuggle it in.
        extra = [i for i, move in enumerate(self.charged) if move.is_mega_move]
        if self.mega_third_enabled:
            if (len(self.charged) < 2 or len(self.charged) > 3 or
                    extra != [len(self.charged) - 1]):
                raise SpecialMechanicRequired("Super Max requires exactly one third-slot Mega+ attack")
            # Nominal 1.1/1.2/1.3 are not the pinned single-precision bonuses.
            if (type(self.mega_move_multiplier) is bool or
                    type(self.mega_move_multiplier) not in (int, float) or
                    self.mega_move_multiplier not in MEGA_BONUS):
                raise SpecialMechanicRequired(
                    "Mega Level multiplier must be the pinned PvPoke float32 bonus")
        elif len(self.charged) > 2 or extra or self.mega_move_multiplier is not None:
            raise SpecialMechanicRequired("third charged move requires a verified Mega route")
        if len({m.move_id for m in self.charged}) != len(self.charged):
            raise ValueError("duplicate charged attack slots")
        if self.fast.damage_method or self.fast.is_mega_move or any(x.damage_method for x in self.charged):
            raise SpecialMechanicRequired("dynamic attacks require dedicated state route")


# SideState always has three slots. The bit for each slot is set while it lives.
_LIVING_SLOTS = ((), (0,), (1,), (0, 1), (2,), (0, 2), (1, 2), (0, 1, 2))


@dataclass(frozen=True)
class SideState:
    members: tuple[Member, Member, Member]
    active: int = 0
    shields: int = 2
    switch_clock: int = 0
    pending_fast: int = 0
    swaps_used: int = 0
    # None means the legacy half-second-turn proxy, not a measured clock.
    # In real-time sensitivity mode this authoritative duration is tracked
    # independently; switch_clock remains a backwards-compatible projection.
    switch_remaining_ms: int | None = None

    def __post_init__(self):
        if (type(self.members) is not tuple or len(self.members) != 3 or
                any(not isinstance(m, Member) for m in self.members) or
                type(self.active) is not int or not 0 <= self.active < 3 or
                type(self.shields) is not int or not 0 <= self.shields <= 2):
            raise ValueError("three members, valid active index, and 0..2 shields required")
        if any(type(n) is not int or n < 0 for n in
               (self.pending_fast, self.switch_clock, self.swaps_used)):
            raise ValueError("pending fast, switch clock and swap count must be nonnegative integers")
        if self.switch_remaining_ms is not None:
            if type(self.switch_remaining_ms) is not int or self.switch_remaining_ms < 0:
                raise ValueError("Real-time switch cooldown requires nonnegative integer milliseconds")
            if self.switch_clock != projected_switch_turns(self.switch_remaining_ms):
                raise ValueError("Real-time switch cooldown conflicts with projected turn clock")

    @property
    def switch_ready(self) -> bool:
        return (self.switch_remaining_ms == 0 if self.switch_remaining_ms is not None
                else self.switch_clock == 0)

    @property
    def current(self) -> Member:
        return self.members[self.active]

    @property
    def remaining(self) -> tuple[int, ...]:
        first, second, third = self.members
        living = ((first.combatant.hp > 0) | ((second.combatant.hp > 0) << 1) |
                  ((third.combatant.hp > 0) << 2))
        return _LIVING_SLOTS[living]

    def replace_current(self, combatant: Combatant) -> "SideState":
        members = list(self.members)
        members[self.active] = replace(members[self.active], combatant=combatant)
        return replace(self, members=tuple(members))

    def replace_member(self, member: Member) -> "SideState":
        members = list(self.members)
        members[self.active] = member
        return replace(self, members=tuple(members))

    def swap(self, target: int, *, forced: bool = False) -> "SideState":
        if target == self.active or target not in self.remaining:
            raise ValueError("swap target unavailable")
        if not forced and not self.switch_ready:
            raise ValueError("switch clock not ready")
        old = self.current.combatant
        special = self.current.special_state
        # Stages reset on exit; energy and HP persist.
        defense_stage = special.native_defense_stage if isinstance(special, MimikyuState) else 0
        state = self.replace_current(replace(old, attack_stage=0, defense_stage=defense_stage))
        if isinstance(special, MorpekoState):
            state = state.replace_member(replace(state.current, special_state=MorpekoHandler().on_switch_out(special)))
        elif isinstance(special, CramorantState):
            state = state.replace_member(replace(state.current, special_state=CramorantHandler().on_switch_out(special)))
        elif isinstance(special, AegislashState):
            stats = state.current.aegislash_stats
            if stats is None:
                raise SpecialMechanicRequired("Aegislash form stats missing")
            state = state.replace_current(replace(state.current.combatant, attack=stats.shield_attack,
                                                  defense=stats.shield_defense))
            state = state.replace_member(replace(state.current, special_state=AegislashState()))
        return replace(state, active=target, pending_fast=0,
                       switch_clock=self.switch_clock if forced else SWITCH_CLOCK_TURNS,
                       switch_remaining_ms=(self.switch_remaining_ms if forced else
                                            SWITCH_COOLDOWN_MS
                                            if self.switch_remaining_ms is not None else None),
                       swaps_used=self.swaps_used + (0 if forced else 1))

    def tick(self, *, elapsed_ms: int | None = None) -> "SideState":
        """Advance one PvP action turn, with optional independent real elapsed time."""
        pending = max(0, self.pending_fast - 1)
        if self.switch_remaining_ms is None:
            if elapsed_ms is not None:
                raise ValueError("Real-time elapsed_ms requires an initialized real-time clock")
            if not self.pending_fast and not self.switch_clock:
                return self
            return replace(self, switch_clock=max(0, self.switch_clock - 1),
                           pending_fast=pending)
        if type(elapsed_ms) is not int or elapsed_ms < 0:
            raise ValueError("Real-time elapsed_ms must be nonnegative integer milliseconds")
        remaining = advance_switch_clock(self.switch_remaining_ms, elapsed_ms)
        return replace(self, switch_clock=projected_switch_turns(remaining),
                       switch_remaining_ms=remaining, pending_fast=pending)


DEFAULT_PLAYER = Policy("protect", "whole_battle", "throw_ready", "stay", False, "simultaneous")
DEFAULT_OPPONENT = replace(DEFAULT_PLAYER, charge="cheap")
PVPOKE_STYLE_OPPONENT = replace(DEFAULT_OPPONENT, charge=PVPOKE_STYLE_REPLY)


@dataclass(frozen=True, slots=True)
class _BattlePosition:
    a: SideState
    b: SideState
    turns: int = 0
    elapsed_ms: int | None = None
    after_charge: bool = False
    charges: tuple[int, int] = (0, 0)
    knockouts: tuple = ((None, None, None), (None, None, None))
    chance_index: int = 0
    histories: tuple = (None, None)
    seen: tuple = ((), ())
    delayed: tuple = (frozenset(), frozenset())
    bank_target: tuple[int, Move] | None = None


@dataclass(frozen=True, slots=True)
class _BankFor:
    move: Move


@dataclass(frozen=True, slots=True)
class _ChargeWindow:
    player: int
    matchup: tuple
    limits: tuple[int, int]


@dataclass(slots=True)
class _ChanceCursor:
    """Read the engine's seeded stream with an independent branch position."""

    source: Random
    draws: list[float]
    index: int

    def random(self):
        # A live trajectory can consume more rolls than its forecast explored.
        while self.index >= len(self.draws):
            self.draws.append(self.source.random())
        sample = self.draws[self.index]
        self.index += 1
        return sample


@dataclass(frozen=True, slots=True)
class _FixedTail:
    winner: str | None
    turns_left: int
    resources: tuple[Resources, Resources]
    knockouts: tuple[tuple[int | None, ...], ...]


def _matchup(a, b):
    return (a.active, b.active, a.swaps_used, b.swaps_used)


def _team_resources(side):
    alive = tuple(member.combatant for member in side.members if member.combatant.hp)
    return Resources(sum(m.hp for m in alive), sum(m.energy for m in alive), side.shields,
                     side.switch_remaining_ms if side.switch_remaining_ms is not None
                     else side.switch_clock * 500)


def _fixed_side_key(side):
    # The supplied teams stay fixed for this cache. Fainted slots cannot
    # re-enter, and their spent moves, stages, and energy have no value.
    return (tuple((m.combatant, m.special_state) if m.combatant.hp else None
                  for m in side.members),
            side.active, side.shields, side.pending_fast,
            side.switch_clock, side.switch_remaining_ms)


def _history_state(history):
    if history is None:
        return None
    return (tuple(history._members), history._active, history._entry, history._remaining,
            history._ready_at, history._ready_at_ms, history._turn, tuple(history._events))


def _restore_history(state, fresh):
    if state is None:
        return None
    history = PublicHistory(initial_energy_known_zero=fresh, initial_stages_known_zero=fresh)
    (members, history._active, history._entry, history._remaining,
     history._ready_at, history._ready_at_ms, history._turn, events) = state
    history._members = list(members)
    history._events = deque(events, maxlen=history._events.maxlen)
    return history


@dataclass(frozen=True)
class BattleRecord:
    winner: Optional[str]
    reason: str
    turns: int
    a: SideState
    b: SideState
    events: tuple[str, ...]
    oracle_assumptions: tuple[str, ...] = ()
    mechanics_parity_status: str = "experimental_not_independently_replay_validated"
    switch_timing_basis: str = "legacy_half_second_turn_proxy_unverified"
    elapsed_real_ms: int | None = None
    switch_timing_model: SwitchTiming = SwitchTiming()
    first_ko_turn: tuple[int | None, int | None] = (None, None)
    opponent_charge_policy: str | None = None

    def objective(self, player="a", *, opponent_starting_shields=0):
        a, b = _team_resources(self.a), _team_resources(self.b)
        own, opponent = (a, b) if player == "a" else (b, a)
        return Outcome(self.winner, player, self.reason == "faint", own, opponent,
                       opponent_starting_shields, self.turns, self.first_ko_turn[1 if player == "a" else 0])

    @property
    def eligible_for_strategic_ranking(self) -> bool:
        # This solver has not passed the documented 2026 independent
        # turn/switch/special-mechanics replay acceptance gate. Never use its
        # current apparent winner as a certified strategic result.
        return False


def _oracle_assumptions(policy_a: Policy, policy_b: Policy) -> tuple[str, ...]:
    """Mark policies that see hidden opponent choices before the player could.

    These are useful adversarial upper-bound scenarios, never calibrated human
    action models. The explicit opt-in is enforced in run_battle.
    """
    assumptions=[]
    for side, policy in (("a", policy_a), ("b", policy_b)):
        if policy.shield == "lethal":
            assumptions.append(side + ":shield_knows_unrevealed_incoming_move")
        if policy.switch == "catch":
            assumptions.append(side + ":catch_knows_opponent_throw_intent")
    return tuple(assumptions)


def _policy_view(side: SideState, other: SideState, revealed_fast_type: str | None = None,
                 charge_allowlists: tuple[tuple[str, ...], ...] | None = None,
                 public_opponent=None, public_moves=None, public_combat=None,
                 own_charge_multiplier=1.0) -> PolicyView:
    # Legacy views contain current visible typing, shields and observed fast
    # type. Optional history adds only public bars/reveals and inferred ranges;
    # no exact opposing HP/IVs/energy, hidden loadout, bench or intent crosses.
    supported = (MimikyuState, CramorantState, MorpekoState, AegislashState, MiniorState)
    if (any(m.special_state is not None and not isinstance(m.special_state, supported) for m in side.members)
            or other.current.special_state is not None and not isinstance(other.current.special_state, supported)):
        raise SpecialMechanicRequired("observable policy requires a supported public form state")
    if any(isinstance(m.special_state, AegislashState) and (m.aegislash_stats is None or m.blade_fast is None)
           or isinstance(m.special_state, MiniorState) and m.minior_stats is None
           for m in (*side.members, other.current)):
        raise SpecialMechanicRequired("observable policy requires complete dynamic form configuration")
    def charges(member, index):
        equipped = (member.charged if charge_allowlists is None else
                    tuple(move for move in member.charged if move.move_id in charge_allowlists[index]))
        if isinstance(member.special_state, MorpekoState) and member.special_state.form == 'hangry':
            if any(move.move_id == 'AURA_WHEEL_ELECTRIC' for move in equipped) and member.aura_wheel_dark is None:
                raise SpecialMechanicRequired('Morpeko Dark Aura Wheel move missing')
            return tuple(member.aura_wheel_dark if move.move_id == 'AURA_WHEEL_ELECTRIC' else move
                         for move in equipped)
        return equipped
    return PolicyView(tuple(OwnMember(m.combatant.types, m.combatant.hp,
                                     m.combatant.max_hp, m.combatant.energy,
                                     _member_fast(m), charges(m, i),
                                     m.mega_move_multiplier or 1.0, m.combatant,
                                     isinstance(m.special_state, MimikyuState) and not m.special_state.busted,
                                     own_charge_multiplier,
                                     not isinstance(m.special_state, (AegislashState, MiniorState)))
                      for i, m in enumerate(side.members)),
                      side.active,
                      other.current.combatant.types if other.current.combatant.hp > 0 else None,
                      other.shields,
                      revealed_fast_type if other.current.combatant.hp > 0 else None,
                      isinstance(other.current.special_state, MimikyuState)
                      and not other.current.special_state.busted and other.current.combatant.hp > 0,
                      public_opponent,
                      public_moves.get(other.current.combatant.species_id)
                      if public_moves is not None and other.current.combatant.hp > 0 else None,
                      public_combat.get(other.current.combatant.species_id)
                      if public_combat is not None and other.current.combatant.hp > 0 else None,
                      side.shields, side.switch_ready, side.switch_remaining_ms,
                      tuple(public_combat.get(m.species_id) for m in public_opponent.members)
                      if public_combat is not None and public_opponent is not None else ())


def _charged_choice(side: SideState, policy: Policy,
                    view: PolicyView | None = None,
                    allowed_moves: tuple[str, ...] | None = None, *, catch_delayed=False,
                    decision_observer=None, switch_vetoed=False) -> Optional[Move]:
    charged = tuple(m for m in side.current.charged
                    if allowed_moves is None or m.move_id in allowed_moves)
    ready = sorted((m for m in charged
                    if side.current.combatant.energy >= m.energy_cost),
                   key=lambda m: (m.energy_cost, m.move_id))
    if policy.charge == 'survival':
        if view is None:
            raise ValueError('survival policy requires an observable policy view')
        decision = analyze_survival(view, protect=policy.shield == 'protect', already_delayed=catch_delayed)
        if decision_observer is not None:
            decision_observer(decision)
        return decision.move
    if policy.charge == "counterplay":
        if view is None:
            raise ValueError("counterplay charge requires an observable policy view")
        if view.own_switch_ready and (switch_vetoed or policy.switch == "stay"):
            view = replace(view, own_switch_ready=False)
        # On a veto the standard rollout keeps farming unless a throw
        # improves the score. The reconciled variant favors a throw on ties.
        decision = analyze_public_counterplay(
            view, forced_replacements=policy.replacement == "counterplay",
            prefer_fast_on_tie=switch_vetoed and policy.switch == "public_rollout")
        if decision_observer is not None:
            decision_observer(decision)
        return decision.move if decision.action == "charge" else None
    if not ready:
        return None
    fast_gain = _fast(side).energy_gain
    if policy.farm == "overfarm_one" and side.current.combatant.energy + fast_gain <= 100:
        # Use the currently active form's Fast Attack, not the original slot.
        # Aegislash Blade and Shield forms can have different energy gains.
        if side.current.combatant.energy < max(m.energy_cost for m in charged) + fast_gain:
            return None
    if policy.charge == 'public_endgame':
        if view is None:
            raise ValueError('public endgame requires an observable policy view')
        decision = analyze_public_endgame(view, already_delayed=catch_delayed)
        if decision_observer is not None:
            decision_observer(decision)
        return decision.move
    if policy.charge == 'catch_guard':
        if view is None:
            raise ValueError('catch guard requires an observable policy view')
        return choose_catch_guard(view, already_delayed=catch_delayed)
    if policy.charge in {"typed_pressure", "bank_for_coverage", "disguise_pressure"}:
        if view is None:
            raise ValueError("typed-pressure charge requires an observable policy view")
        chooser = (choose_banked_charge if policy.charge == 'bank_for_coverage' else
                   choose_disguise_pressure if policy.charge == 'disguise_pressure' else choose_charge)
        return chooser(view)
    return ready[0] if policy.charge == "cheap" else ready[-1]


def _fast(side: SideState) -> Move:
    return _member_fast(side.current)


def _member_fast(member: Member) -> Move:
    if isinstance(member.special_state, AegislashState) and member.special_state.form == "blade":
        if member.blade_fast is None:
            raise SpecialMechanicRequired("Aegislash Blade fast move missing")
        return member.blade_fast
    return member.fast


def _reply_offense(attacker, defender, fast, charged, undercharge):
    neutral_a = replace(attacker, attack_stage=0)
    neutral_b = replace(defender, defense_stage=0)
    attack = tuple(replace(attacker, attack_stage=min(4, max(-4, attacker.attack_stage + delta)))
                   for delta in range(-4, 5))

    def damage(move):
        multiplier = .5 if undercharge and move.is_charged else 1.0
        return (tuple(ordinary_damage(a, defender, move, charge_multiplier=multiplier) for a in attack),
                ordinary_damage(neutral_a, neutral_b, move, charge_multiplier=multiplier))

    moves = []
    for move in charged:
        self_stages, target_stages = _effect_vectors(move)
        moves.append(ReplyMove(move, move.energy_cost, *damage(move), *self_stages, *target_stages,
                               move.buff_apply_chance))
    return ReplyOffense(attacker.attack, attacker.max_hp, fast.turns, fast.energy_gain,
                        *damage(fast), tuple(moves))


def _execute_charge(side: SideState, intended: Move | None,
                    controller: ExecutionInputs, turn: int) -> Move | None:
    # Preserve the existing controller path, including its RNG stream and delay
    # identity, when wrong-button errors are disabled.
    if controller.profile.wrong_charge_probability == 0:
        return intended if controller.charge(intended.move_id if intended else None,
                                             side.active, turn) else None
    member = side.current

    def current_button(move):
        if (isinstance(member.special_state, MorpekoState) and
                member.special_state.form == 'hangry' and move.move_id == 'AURA_WHEEL_ELECTRIC'):
            if member.aura_wheel_dark is None:
                raise SpecialMechanicRequired('Morpeko Dark Aura Wheel move missing')
            return member.aura_wheel_dark
        return move

    # A move-use commitment constrains the policy's INTENT, not the physical
    # buttons on the equipped Pokémon. An input error may press an ignored move.
    # Unaffordable/unequipped moves never enter the controller's own-only options.
    ready = {move.move_id: move for equipped in member.charged
             if (move := current_button(equipped)).energy_cost <= member.combatant.energy}
    intent = current_button(intended).move_id if intended is not None else None
    actual = controller.charged_move(intent, tuple(ready), side.active, turn)
    return ready[actual] if actual is not None else None


def _public_shield_assessment(policy, view):
    if policy.shield not in {"public_threat", "team_reserve", "counterplay"}:
        return None
    if view is None:
        raise ValueError("Public threat shield policy needs a public-information view")
    if policy.shield == "counterplay":
        return assess_public_counterplay_shield(view, forced_replacements=policy.replacement == "counterplay")
    if policy.shield == "team_reserve":
        return assess_team_reserve_shield(view)
    return assess_public_shield(view)


def _shield(side: SideState, policy: Policy, incoming: Move, target: Combatant, attacker: Combatant,
            *, defender_view: PolicyView | None = None, charge_multiplier: float = 1.0,
            mega_move_multiplier: float | None = None) -> bool:
    assessment = _public_shield_assessment(policy, defender_view)
    if assessment is not None:
        return bool(side.shields) and assessment.shield
    if side.shields == 0 or policy.shield == "preserve":
        return False
    if policy.shield == "protect":
        return True
    if policy.shield == "selective":
        raise ValueError("selective shield needs the attacking side")
    if policy.shield == 'disguise_first':
        state = side.current.special_state
        return not (isinstance(state, MimikyuState) and not state.busted)
    if policy.shield == "lethal":
        damage = ordinary_damage(attacker, target, incoming,
                                 charge_multiplier=charge_multiplier,
                                 mega_move_multiplier=mega_move_multiplier)
        return damage >= target.hp
    raise ValueError("unknown shield policy")


def _forced(side: SideState, policy: Policy | None = None,
            view: PolicyView | None = None, *, forecast=None, after_charge=False,
            decision_observer=None) -> SideState:
    if side.current.combatant.hp > 0:
        return side
    remaining = [i for i in side.remaining if i != side.active]
    if len(remaining) > 1 and policy is not None and policy.replacement == "counterplay":
        if view is None:
            raise ValueError("counterplay replacement requires an observable policy view")
        plan = analyze_public_counterplay(view, forced_replacements=True)
        if decision_observer is not None:
            decision_observer(plan)
        return side.swap(plan.target, forced=True)
    if remaining and policy is not None and policy.replacement == "public_rollout":
        if view is None or view.public_opponent is None:
            raise ValueError("public-rollout replacement requires a public battle history view")
        return side.swap(public_rollout_replacement(side, view, policy, forecast, after_charge=after_charge), forced=True)
    if remaining and policy is not None and policy.replacement in {"typed_pressure", "revealed_matchup"}:
        if view is None:
            raise ValueError("typed-pressure replacement requires an observable policy view")
        chooser = choose_matchup_replacement if policy.replacement == "revealed_matchup" else choose_replacement
        return side.swap(chooser(view), forced=True)
    return side.swap(remaining[0], forced=True) if remaining else side


def _voluntary_target(side: SideState, other: SideState, policy: Policy,
                      other_policy: Policy, turns: int, view: PolicyView | None = None,
                      other_charge_allowlists: tuple[tuple[str, ...], ...] | None = None,
                      *, forecast=None, counterplay_plan=None, belief_throw_committed=False) -> Optional[int]:
    if not side.switch_ready or policy.switch in {"stay", "after_charge_first"}:
        return None
    options = [i for i in side.remaining if i != side.active]
    if not options:
        return None
    if policy.switch == "counterplay":
        if view is None:
            raise ValueError("counterplay switch requires an observable policy view")
        decision = counterplay_plan if counterplay_plan is not None else analyze_public_counterplay(
            view, forced_replacements=policy.replacement == "counterplay")
        return decision.target if decision.action == "switch" else None
    if policy.switch == "revealed_matchup":
        if view is None:
            raise ValueError("revealed-matchup switch requires an observable view")
        return choose_matchup_switch(view)
    if policy.switch == "training_safe":
        members = tuple(member.combatant for member in side.members)
        fasts = tuple(_member_fast(member) for member in side.members)
        choice = choose_training_switch(
            side.active, members, other.current.combatant, fasts, _fast(other),
            own_hp_fraction=side.current.combatant.hp / max(side.current.combatant.max_hp, 1),
            opponent_switch_locked=not other.switch_ready,
            opponent_can_switch=other.switch_ready and len(other.remaining) > 1,
            after_faint=False,
        )
        return choice.target
    if policy.switch in PUBLIC_ROLLOUT_SWITCHES:
        if view is None or view.public_opponent is None:
            raise ValueError("public-rollout switch requires a public battle history view")
        return public_rollout_switch(side, view, policy, forecast)
    if policy.switch == "swap_first" and turns == 0 and side.swaps_used == 0:
        return options[0]
    if policy.switch == "catch" and (belief_throw_committed or _charged_choice(
            other, other_policy,
            _policy_view(other, side, charge_allowlists=other_charge_allowlists)
            if other_policy.charge in {"typed_pressure", "bank_for_coverage", "disguise_pressure", "catch_guard", "public_endgame", "survival", "counterplay"} else None,
            other_charge_allowlists[other.active] if other_charge_allowlists is not None else None) is not None):
        return options[0]
    if policy.switch == "sacrifice" and side.shields == 0:
        return min(options, key=lambda i: side.members[i].combatant.hp)
    return None


# The public model of the opponent in a switch rollout. A fixed policy keeps
# the evaluator from recursing and needs no hidden intent.
PUBLIC_ROLLOUT_OPPONENT = Policy("protect", "cheap", "throw_ready", "stay", False, "simultaneous")
# A second public model that answers a switch with a revealed-type counter.
# Each option is scored by its worst result across the models (maximin), so
# a switch only wins if it still pays when the opponent switches back.
PUBLIC_ROLLOUT_RESPONDER = replace(PUBLIC_ROLLOUT_OPPONENT, switch="revealed_matchup",
                                  replacement="revealed_matchup")
PUBLIC_ROLLOUT_OPPONENTS = (PUBLIC_ROLLOUT_OPPONENT, PUBLIC_ROLLOUT_RESPONDER)
PUBLIC_ROLLOUT_TURNS = 600
# Rollouts sample chance effects from their own fixed stream, never the
# battle's live RNG, so the policy cannot see future rolls.
PUBLIC_ROLLOUT_SEED = 0
# Switching costs the timer and gives the opponent a free read, while the
# rollouts are approximate. Only the first objective level (win/tie/loss)
# decides, so a switch must change the predicted result, not just the margin.
PUBLIC_ROLLOUT_DECIDING_LEVELS = 1


@dataclass(frozen=True)
class PublicRolloutMemberBuilder:
    """A public member provider that can use the actual own matchup."""
    project: Callable[[PublicMember, Member | None], Member | tuple[Member, ...] | None]

    def __call__(self, seen: PublicMember, own_member: Member | None = None):
        return self.project(seen, own_member)


@dataclass(frozen=True)
class PublicRolloutInputs:
    member: Callable[[PublicMember], Member | tuple[Member, ...] | None] | None = None
    # Retained for compatibility with callers that supply a usage prior.
    reserve_prior: Callable | None = None
    elapsed_clock_model: ElapsedClockModel | None = None
    check_interrupt: Callable[[], None] | None = None
    # Own slot order is preserved in the rollout. The projected opponent
    # only has observed attacks and does not inherit private commitments.
    charge_allowlists: tuple[tuple[str, ...], ...] | None = None
    charge_phases: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] | None = None
    # The forecasting player is always side A in the nested battle.
    cmp_tie: str | None = None


def public_rollout_stat_state(max_hp, hp_percent_range, attack_stage_range, defense_stage_range):
    """Use the same public HP and stage midpoints for sampling and rollouts."""
    low, high = hp_percent_range
    return {
        "hp": max(1, min(max_hp, round(max_hp * (low + high) / 200))),
        "attack_stage": round(sum(attack_stage_range) / 2),
        "defense_stage": round(sum(defense_stage_range) / 2),
    }


def public_opponent_completions(public: PublicSnapshot, shields: int,
                                forecast: PublicRolloutInputs, *,
                                own_member: Member | None = None) -> tuple[SideState, ...]:
    """Project a revealed living roster across specimen and active queue scenarios."""
    if public.active_seen_index is None or forecast.member is None:
        return ()
    active = public.members[public.active_seen_index]
    revealed = sorted((m for m in public.members if not m.fainted),
                      key=lambda m: m.seen_index != public.active_seen_index)
    if active.fainted or len(revealed) != public.remaining_count:
        return ()
    matchup_aware = isinstance(forecast.member, PublicRolloutMemberBuilder)
    if matchup_aware and own_member is not None and own_member.special_state is not None:
        own_member = replace(own_member, fast=_member_fast(own_member),
                             charged=tuple(_member_charge_move(own_member, move) for move in own_member.charged))
    member_options = []
    for seen in revealed:
        bases = forecast.member(seen, own_member) if matchup_aware else forecast.member(seen)
        if not bases:
            return ()
        if isinstance(bases, Member):
            bases = (bases,)
        charges = set(seen.charged_moves_seen)
        projections = []
        for base in bases:
            if seen.fast_moves_seen != (base.fast.move_id,) or charges != {move.move_id for move in base.charged}:
                return ()
            stat_state = public_rollout_stat_state(base.combatant.max_hp, seen.hp_percent_range,
                                                  seen.attack_stage_range, seen.defense_stage_range)
            projections.append(replace(base, combatant=replace(
                base.combatant, energy=seen.energy_range[1], **stat_state)))
        member_options.append(projections)
    # SideState has three slots. The remaining slots are publicly fainted.
    template = member_options[0][0]
    fainted = tuple(replace(template, combatant=replace(
            template.combatant, species_id=f"fainted_rollout_slot_{i}", hp=0,
            energy=0, attack_stage=0, defense_stage=0))
        for i in range(3 - len(member_options)))
    # The earliest permitted switch represents adversarial counterplay when
    # the cooldown has a range. Observed lockouts remain in force.
    clock = public.switch_remaining_range[0]
    remaining_ms = None
    if forecast.elapsed_clock_model is not None:
        remaining_ms = public.switch_remaining_ms_range[0] if public.switch_remaining_ms_range is not None else clock * 500
        clock = projected_switch_turns(remaining_ms)
    # An observed completion or throw fixes readiness on the next decision turn.
    # Otherwise a multi-turn Fast Attack may already be underway.
    acted_last_turn = any(event.seen_index == active.seen_index and event.turn == public.turn - 1
                          and event.kind in {"fast", "charged"} for event in public.recent_observations)
    return tuple(SideState((*members, *fainted), 0, shields, switch_clock=clock,
                           switch_remaining_ms=remaining_ms, pending_fast=pending)
                 for members in product(*member_options)
                 for pending in ((0,) if acted_last_turn else range(members[0].fast.turns)))


def _run_public_rollout(start, opponent, rollout, model, forecast, *, opening_switch=None, after_charge=False):
    if forecast.cmp_tie is not None:
        rollout = replace(rollout, cmp_tie=forecast.cmp_tie)
    return run_battle(start, opponent, rollout, model, max_turns=PUBLIC_ROLLOUT_TURNS,
                      chance_seed=PUBLIC_ROLLOUT_SEED, elapsed_clock_model=forecast.elapsed_clock_model,
                      check_interrupt=forecast.check_interrupt,
                      charge_allowlists_a=forecast.charge_allowlists,
                      charge_phases_a=forecast.charge_phases,
                      _opening_switch=opening_switch, _start_after_charge=after_charge)


def _rollout_policy(policy: Policy) -> Policy:
    """Own continuation inside a public rollout: no voluntary switches and a
    cheap public replacement, so rollouts never nest."""
    return replace(policy, switch="stay",
                   charge="typed_pressure" if policy.charge == "whole_battle" else policy.charge,
                   replacement="typed_pressure" if policy.replacement == "public_rollout" else policy.replacement)


def _rollout_value(record) -> tuple[float, float]:
    """(win utility, own minus opponent remaining HP) of one rollout."""
    utility = (1.0 if record.winner == "a" else 0.0 if record.winner == "b"
               else 0.5 if record.reason == "faint" else 0.0)
    own = sum(m.combatant.hp for m in record.a.members)
    opp = sum(m.combatant.hp for m in record.b.members)
    return utility, float(own - opp)


def _rollout_minimum(values, incumbent):
    """Stop once a later candidate's worst result cannot beat the incumbent."""
    worst = None
    for value in values:
        if worst is None or value < worst:
            worst = value
        if incumbent is not None and worst <= incumbent:
            break
    return worst


def public_rollout_replacement(side, view, policy, forecast, *, after_charge=False):
    """Choose a forced entry by its worst outcome across public forecasts."""
    options = tuple(i for i in side.remaining if i != side.active)
    if len(options) == 1:
        return options[0]
    rollout = _rollout_policy(policy)
    best_option, best_score = None, None
    for option in options:
        start = side.swap(option, forced=True)
        models = public_opponent_completions(view.public_opponent, view.opponent_shields, forecast,
                                             own_member=start.current)
        if not models:
            return choose_matchup_replacement(view)
        values = (_rollout_value(_run_public_rollout(start, opponent, rollout, PUBLIC_ROLLOUT_OPPONENT,
                                                     forecast, after_charge=after_charge))
                  for opponent in models)
        score = _rollout_minimum(values, best_score)
        if best_score is None or score > best_score:
            best_option, best_score = option, score
    return best_option


def public_rollout_switch(side, view, policy, forecast, *, after_charge=False) -> Optional[int]:
    """Compare staying or switching against public stay and counter-switch policies."""
    options = tuple(i for i in side.remaining if i != side.active)
    if not options or not side.switch_ready or side.pending_fast:
        return None
    rollout = _rollout_policy(policy)
    best_option, best_score = None, None
    for option in (None, *options):
        own_member = side.current if option is None else side.members[option]
        opponents = public_opponent_completions(view.public_opponent, view.opponent_shields, forecast,
                                                own_member=own_member)
        if not opponents:
            return None
        # With one survivor, the responder has no switch or replacement.
        # Keep its revealed-state validation and reuse its rollout for stay.
        models = ((PUBLIC_ROLLOUT_RESPONDER,) if view.public_opponent.remaining_count == 1
                  else PUBLIC_ROLLOUT_OPPONENTS)
        # A zero-turn post-charge swap starts in the incoming state. A quick
        # swap enters the normal action resolver so it spends that turn.
        start = side.swap(option) if after_charge and option is not None else side
        opening = None if after_charge else option
        records = (_run_public_rollout(start, opponent, rollout, model, forecast,
                                       opening_switch=opening, after_charge=after_charge)
                   for opponent in opponents for model in models)
        values = (record.objective("a", opponent_starting_shields=view.opponent_shields)
                  .levels()[:PUBLIC_ROLLOUT_DECIDING_LEVELS] for record in records)
        score = _rollout_minimum(values, best_score)
        if best_score is None or score > best_score:
            best_option, best_score = option, score
    return best_option


def _post_charged_switch(side: SideState, policy: Policy, view: PolicyView | None = None,
                         *, forecast=None, opponent: SideState | None = None) -> tuple[SideState, int | None]:
    """Model a voluntary swap at the *end* of the charged sequence.

    The 2026 official rule says this special swap costs zero PvP turns.
    No switch is attempted when cooldown is active, the active Pokémon has
    fainted, or a Fast Attack remains pending. The latter is conservative
    until fast-leak/post-charge alignment is independently replay-verified.
    """
    if (policy.switch not in {"after_charge_first", "revealed_matchup", "training_safe", "counterplay", *PUBLIC_ROLLOUT_SWITCHES} or not side.switch_ready
            or side.pending_fast or side.current.combatant.hp <= 0):
        return side, None
    eligible = [i for i in side.remaining if i != side.active]
    if not eligible:
        return side, None
    target = eligible[0]
    if policy.switch == "counterplay":
        if view is None:
            raise ValueError("counterplay post-charge switch requires an observable view")
        plan = analyze_public_counterplay(view, forced_replacements=policy.replacement == "counterplay")
        if plan.action != "switch" or plan.target is None:
            return side, None
        target = plan.target
    elif policy.switch in PUBLIC_ROLLOUT_SWITCHES:
        if view is None or view.public_opponent is None:
            raise ValueError("public-rollout post-charge switch requires a public battle history view")
        target = public_rollout_switch(side, view, policy, forecast, after_charge=True)
        if target is None:
            return side, None
    elif policy.switch == "revealed_matchup":
        if view is None:
            raise ValueError("revealed-matchup post-charge switch requires an observable view")
        target = choose_matchup_switch(view)
        if target is None:
            return side, None
    elif policy.switch == "training_safe":
        if opponent is None:
            raise ValueError("training-safe post-charge switch requires the opposing side")
        choice = choose_training_switch(
            side.active, tuple(member.combatant for member in side.members),
            opponent.current.combatant, tuple(_member_fast(member) for member in side.members),
            _fast(opponent),
            own_hp_fraction=side.current.combatant.hp / max(side.current.combatant.max_hp, 1),
            opponent_switch_locked=not opponent.switch_ready,
            opponent_can_switch=opponent.switch_ready and len(opponent.remaining) > 1,
            after_faint=False,
        )
        if choice.target is None:
            return side, None
        target = choice.target
    return side.swap(target), target


def _member_charge_move(member: Member, move: Move) -> Move:
    if (isinstance(member.special_state, MorpekoState) and member.special_state.form == 'hangry'
            and move.move_id == 'AURA_WHEEL_ELECTRIC'):
        if member.aura_wheel_dark is None:
            raise SpecialMechanicRequired('Morpeko Dark Aura Wheel move missing')
        return member.aura_wheel_dark
    return move


def _current_charge_move(side: SideState, move: Move) -> Move:
    return _member_charge_move(side.current, move)


def _charge(actor: SideState, defender: SideState, move: Move, policy_actor: Policy,
            policy_defender: Policy, rng: Random | _ChanceCursor | None, *,
            execution_defender: ExecutionInputs | None = None, turn: int = 0,
            public_stage_observer=None, defender_view: PolicyView | None = None,
            shield_override: bool | None = None,
            charge_multiplier: float | None = None,
            ) -> tuple[SideState, SideState, str]:
    attacking = actor.current.combatant
    defending = replace(defender.current.combatant, shields=defender.shields)
    state_actor = actor.current.special_state
    state_defender = defender.current.special_state
    if isinstance(state_actor, AegislashState) and state_actor.form == "shield":
        stats = actor.current.aegislash_stats
        if stats is None:
            raise SpecialMechanicRequired("Aegislash form stats missing")
        attacking = replace(attacking, attack=stats.blade_attack, defense=stats.blade_defense)
        actor = actor.replace_member(replace(actor.current, special_state=AegislashState("blade")))
    move = _current_charge_move(actor, move)
    if charge_multiplier is None:
        charge_multiplier = .5 if policy_actor.undercharge else 1.0
    mega_move_multiplier = actor.current.mega_move_multiplier if move.is_mega_move else None
    assessment = _public_shield_assessment(policy_defender, defender_view)
    if assessment is None:
        if policy_defender.shield in {"selective", "training"}:
            from_selective = choose_selective_shield(
                defending, attacking, move, _member_fast(actor.current),
                tuple(_current_charge_move(actor, item) for item in actor.current.charged),
                defender.shields, actor.shields,
            )
            if policy_defender.shield == "training" and from_selective:
                damage = ordinary_damage(attacking, defending, move)
                rating = matchup_rating(
                    defending, attacking, _member_fast(defender.current), _member_fast(actor.current))
                if should_save_shield(
                        defending, damage, shields=defender.shields,
                        remaining_pokemon=len(defender.remaining),
                        matchup_rating_value=rating,
                        switch_locked=not defender.switch_ready):
                    from_selective = False
            shield = bool(defender.shields) and from_selective
        else:
            shield = _shield(defender, policy_defender, move, defending, attacking,
                             charge_multiplier=charge_multiplier,
                             mega_move_multiplier=mega_move_multiplier)
        shield_provenance = None
    else:
        shield = bool(defender.shields) and assessment.shield
        shield_provenance = assessment.event()
    if shield_override is not None:
        # A planned or replayed per-hit shield choice replaces the fixed policy.
        shield = bool(defender.shields) and shield_override
    if execution_defender is not None:
        shield = execution_defender.shield(shield, turn)
    chance = effect_probability(move)
    if 0 < chance < 1 and rng is None:
        raise SpecialMechanicRequired("chance effect requires explicit seeded sampling")
    applied = rng.random() < chance if rng is not None and 0 < chance < 1 else chance == 1
    stage_actor, stage_defender = _effect_vectors(move) if applied else ((0, 0), (0, 0))
    public_stage_changes = [(stage_actor, stage_defender)]
    outcome = resolve_charged_move(
        attacking, defending, move, shield=shield,
        charge_multiplier=charge_multiplier,
        mega_move_multiplier=mega_move_multiplier,
        effect_applies=applied,
    )
    actor = actor.replace_current(outcome.attacker)
    resulting_defender = outcome.defender
    actual_damage = outcome.damage
    if isinstance(state_defender, MimikyuState):
        protection = MimikyuHandler().on_incoming_charged(
            state_defender, actual_shield_used=shield, instant=False
        )
        if protection.protected:
            public_stage_changes.append(((0, 0), (0, -1)))
            actual_damage = 1
            resulting_defender = replace(resulting_defender,
                                         hp=max(0, defending.hp - 1),
                                         defense_stage=max(-4, resulting_defender.defense_stage - 1))
            defender = defender.replace_member(replace(defender.current, special_state=protection.new_state))
    defender = defender.replace_current(resulting_defender)
    if isinstance(state_defender, AegislashState) and shield and state_defender.form == "blade":
        stats = defender.current.aegislash_stats
        if stats is None:
            raise SpecialMechanicRequired("Aegislash form stats missing")
        defender = defender.replace_current(replace(defender.current.combatant,
                                                     attack=stats.shield_attack,
                                                     defense=stats.shield_defense))
        defender = defender.replace_member(replace(defender.current, special_state=AegislashState()))
    if isinstance(state_defender, CramorantState):
        next_state, missile = CramorantHandler().on_incoming_charged(
            state_defender, actual_shield_used=shield, incoming_instant=False,
            attacker_max_hp=attacking.max_hp,
        )
        defender = defender.replace_member(replace(defender.current, special_state=next_state))
        if missile:
            public_stage_changes.append(((missile.opponent_attack_delta, missile.opponent_defense_delta), (0, 0)))
            attacker = actor.current.combatant.with_hp_delta(-missile.damage)
            from dataclasses import replace as dc_replace
            attacker = dc_replace(attacker,
                attack_stage=max(-4, attacker.attack_stage + missile.opponent_attack_delta),
                defense_stage=max(-4, attacker.defense_stage + missile.opponent_defense_delta))
            actor = actor.replace_current(attacker)
            actual_damage = outcome.damage  # incoming damage; missile recorded separately below
    if isinstance(state_actor, MorpekoState):
        actor = actor.replace_member(replace(actor.current, special_state=MorpekoHandler().after_own_charged(state_actor)))
    if isinstance(state_actor, CramorantState):
        new_state = CramorantHandler().after_own_charged(
            state_actor, move.move_id, actor.current.combatant.hp / actor.current.combatant.max_hp
        )
        actor = actor.replace_member(replace(actor.current, special_state=new_state))
    if shield:
        defender = replace(defender, shields=defender.shields - 1)
    missile_note = f":missile={missile.damage}:missile_move={missile.move_id}" if isinstance(state_defender, CramorantState) and missile else ""
    disguise_note = ':disguise_busted=1' if isinstance(state_defender, MimikyuState) and not state_defender.busted and defender.current.special_state.busted else ''
    actor, defender = _after_hp_change(actor), _after_hp_change(defender)
    form_note = f':actor_form={actor.current.special_state.form}' if isinstance(state_actor, (MorpekoState, CramorantState, AegislashState, MiniorState)) else ''
    if isinstance(state_defender, (AegislashState, MiniorState)):
        form_note += f':defender_form={defender.current.special_state.form}'
    if public_stage_observer is not None:
        for stage_actor, stage_defender in public_stage_changes:
            public_stage_observer(stage_actor, stage_defender)
    public_note = f":public_shield:{shield_provenance}" if shield_provenance else ""
    return actor, defender, f"charge:{move.move_id}:damage={actual_damage}:shield={int(shield)}:effect={int(applied)}{missile_note}{disguise_note}{form_note}{public_note}"


def _cmp_stage_delta(outgoing, incoming):
    return tuple(sum(own[stat] for own, _ in outgoing) + sum(foe[stat] for _, foe in incoming)
                 for stat in range(2))


def _merge_cmp(side, outgoing, incoming, stage_delta):
    """Merge simultaneous damage and effects from the same pre-CMP state."""
    original = side.current.combatant
    cast = outgoing.current.combatant
    hit = incoming.current.combatant
    atk = original.attack_stage + stage_delta[0]
    defense = original.defense_stage + stage_delta[1]
    # A defensive form reaction takes precedence when both effects affect
    # the same form. Ordinary damage/energy and stage vectors still combine.
    form = (incoming.current if incoming.current.special_state != side.current.special_state
            else outgoing.current)
    merged = replace(form.combatant, hp=max(0, cast.hp + hit.hp - original.hp),
                     energy=cast.energy, shields=hit.shields,
                     attack_stage=max(-MAX_STAGE, min(MAX_STAGE, atk)),
                     defense_stage=max(-MAX_STAGE, min(MAX_STAGE, defense)))
    return _after_hp_change(replace(side, shields=incoming.shields).replace_member(
        replace(form, combatant=merged)))


def _after_hp_change(side: SideState) -> SideState:
    member = side.current
    if isinstance(member.special_state, MiniorState):
        state = MiniorHandler().after_damage(member.special_state, member.combatant.hp,
                                             member.combatant.max_hp)
        if state != member.special_state:
            if member.minior_stats is None:
                raise SpecialMechanicRequired('Minior form stats missing')
            c = replace(member.combatant, attack=member.minior_stats.core_attack,
                        defense=member.minior_stats.core_defense)
            return side.replace_member(replace(member, combatant=c, special_state=state))
    return side


def _fast_completions(a: SideState, b: SideState) -> tuple[SideState, SideState]:
    fa, fb = a.pending_fast == 1 and a.current.combatant.hp > 0, b.pending_fast == 1 and b.current.combatant.hp > 0
    # A queued fast attack cannot hit a fainted target after a charged KO.
    if not a.current.combatant.hp or not b.current.combatant.hp:
        return a, b
    if fa and fb:
        r = resolve_simultaneous_fast_moves(
            a.current.combatant, _fast(a), b.current.combatant, _fast(b)
        )
        return _after_hp_change(a.replace_current(r.a)), _after_hp_change(b.replace_current(r.b))
    if fa:
        damage = ordinary_damage(a.current.combatant, b.current.combatant, _fast(a))
        a = a.replace_current(a.current.combatant.with_energy_delta(_fast(a).energy_gain))
        b = b.replace_current(b.current.combatant.with_hp_delta(-damage))
    elif fb:
        damage = ordinary_damage(b.current.combatant, a.current.combatant, _fast(b))
        b = b.replace_current(b.current.combatant.with_energy_delta(_fast(b).energy_gain))
        a = a.replace_current(a.current.combatant.with_hp_delta(-damage))
    return _after_hp_change(a), _after_hp_change(b)


def _quiet_fast_span(a, b, turns_left):
    """Compress forced fast-only turns of an ordinary, unchanged matchup.

    Called after both sides have committed to a Fast Attack. An affordable
    charge or faint at either boundary returns control to the turn solver.
    """
    if turns_left <= 1:
        return None
    sides = a, b
    members = a.current, b.current
    pending = tuple(side.pending_fast or m.fast.turns for side, m in zip(sides, members))
    if any(m.special_state is not None for m in members):
        return None
    damage = tuple(ordinary_damage(m.combatant, target.combatant, m.fast)
                   for m, target in zip(members, reversed(members)))
    span = turns_left
    for m, target, first, hit in zip(members, reversed(members), pending, damage):
        cost = min(move.energy_cost for move in m.charged)
        attacks = max(1, -(-(cost - m.combatant.energy) // m.fast.energy_gain))
        knockout = -(-target.combatant.hp // hit)
        span = min(span, first + (min(knockout, attacks) - 1) * m.fast.turns)
    if span <= 1:
        return None
    hits = tuple(0 if span < first else 1 + (span - first) // m.fast.turns
                 for m, first in zip(members, pending))
    advanced = []
    for i, (side, m) in enumerate(zip(sides, members)):
        c = m.combatant
        completed = hits[i]
        if completed or hits[1 - i]:
            side = side.replace_current(replace(
                c, hp=max(0, c.hp - hits[1 - i] * damage[1 - i]),
                energy=min(ENERGY_CAP, c.energy + completed * m.fast.energy_gain),
            ))
        remaining = pending[i] + completed * m.fast.turns - span
        # Zero means the next action remains uncommitted at the boundary.
        if completed and remaining == m.fast.turns:
            remaining = 0
        advanced.append(replace(side, pending_fast=remaining,
                                switch_clock=max(0, side.switch_clock - span)))
    return span, *advanced, hits


def _phase_allowlists(commitment, opponent: SideState):
    state = opponent.current.special_state
    disguise = (isinstance(state, MimikyuState) and not state.busted
                and opponent.current.combatant.hp > 0)
    return active_allowlists(commitment, shields=opponent.shields, disguise_intact=disguise,
                             opponent_alive=opponent.current.combatant.hp > 0)


def _validate_phase_commitments(side: SideState, value):
    if value is None:
        return
    if (type(value) is not tuple or len(value) != 3 or
            any(type(row) is not tuple or len(row) != 2 for row in value)):
        raise ValueError("charge phases must be three shielded/open move pairs")
    _validate_charge_allowlists(side, tuple(row[0] for row in value))
    _validate_charge_allowlists(side, tuple(row[1] for row in value))


def _validate_charge_allowlists(side: SideState, value):
    if value is None:
        return
    if (type(value) is not tuple or len(value) != 3 or
            any(type(row) is not tuple or not row or
                any(type(mid) is not str for mid in row) or len(set(row)) != len(row)
                for row in value)):
        raise ValueError("charge allowlists must be three nonempty tuples of distinct move IDs")
    if any(m.special_state is not None and not isinstance(m.special_state, (MimikyuState, CramorantState, MorpekoState, AegislashState, MiniorState)) for m in side.members):
        raise SpecialMechanicRequired("charge allowlists require a supported form state")
    for member, allowed in zip(side.members, value):
        if not set(allowed) <= {move.move_id for move in member.charged}:
            raise ValueError("charge allowlist contains a move not equipped in its member slot")


def run_battle(a: SideState, b: SideState, policy_a: Policy = DEFAULT_PLAYER,
               policy_b: Policy = DEFAULT_OPPONENT,
               *, max_turns: int = 900, max_events: int = 10000,
               chance_seed: int | None = None,
               state_observer: Callable[[SideState, SideState, int], None] | None = None,
               phase_observer: Callable[[str, SideState, SideState, int], None] | None = None,
               allow_oracle_policies: bool = False,
               execution_a: ExecutionProfile | None = None,
               execution_b: ExecutionProfile | None = None,
               execution_seed_a: int = 0, execution_seed_b: int = 0,
               charge_allowlists_a: tuple[tuple[str, ...], ...] | None = None,
               charge_allowlists_b: tuple[tuple[str, ...], ...] | None = None,
               charge_phases_a=None, charge_phases_b=None,
               public_observer=None, public_moves=None, public_combat=None, fresh_battle=False,
               elapsed_clock_model: ElapsedClockModel | None = None,
               public_rollout_member=None, reserve_prior=None,
               switch_timing_model: SwitchTiming = SwitchTiming(),
               check_interrupt: Callable[[], None] | None = None,
               _lead_charge_replay: tuple[ChargeReplay | None, ChargeReplay | None] = (None, None),
               _plan_lead_only: bool = False,
               _lead_shield_replay: tuple[ShieldReplay | None, ShieldReplay | None] = (None, None),
               _opening_switch: int | None = None, _start_after_charge: bool = False,
               _exhaustive_duel: bool = False,
               ) -> BattleRecord:
    """Run one explicit policy pairing, returning incomplete on event/turn cap.

    The switch/charge timing here is a deliberately bounded ordinary trajectory. Dynamic
    routes and chance effects raise, so callers cannot silently count their outcomes.
    """
    if policy_a.charge == PVPOKE_STYLE_REPLY:
        raise ValueError("pvpoke_style_reply is an opponent policy")
    if _exhaustive_duel and (policy_a != DEFAULT_PLAYER or policy_b != DEFAULT_OPPONENT
                             or any(side.remaining != (side.active,) for side in (a, b))):
        raise ValueError("Exhaustive duels require one active member per side and fixed duel policies")
    if (type(max_turns) is not int or max_turns < 0 or
            type(max_events) is not int or max_events < 1):
        raise ValueError("turn/event caps must be integer counts")
    if type(allow_oracle_policies) is not bool:
        raise ValueError("allow_oracle_policies must be an explicit boolean")
    if type(fresh_battle) is not bool:
        raise ValueError('Fresh-battle observation mode must be an explicit boolean')
    if elapsed_clock_model is not None and type(elapsed_clock_model) is not ElapsedClockModel:
        raise ValueError("Real-time switch modeling requires an explicit ElapsedClockModel")
    if elapsed_clock_model is None and any(
            side.switch_remaining_ms is not None for side in (a, b)):
        raise ValueError("Real-time switch state requires an explicit elapsed clock model")
    if elapsed_clock_model is not None:
        # A modeled clock is authoritative; ordinary turns remain independent.
        # Existing initial cooldowns are half-second proxies unless an explicit
        # millisecond countdown is already present in the input state.
        a = a if a.switch_remaining_ms is not None else replace(
            a, switch_remaining_ms=a.switch_clock * 500)
        b = b if b.switch_remaining_ms is not None else replace(
            b, switch_remaining_ms=b.switch_clock * 500)
    if fresh_battle and any(side.pending_fast or side.switch_clock or side.swaps_used or
                            any(m.combatant.energy or m.combatant.attack_stage or m.combatant.defense_stage
                                for m in side.members) for side in (a, b)):
        raise ValueError('Fresh-battle energy knowledge requires zero initial energy and no prior actions')
    if public_moves is not None:
        public_moves = dict(public_moves)
        if any(type(sid) is not str or not isinstance(options, PublicMoveOptions) or
               sid != options.species_id for sid, options in public_moves.items()):
            raise ValueError('Public source options require matching immutable species entries')
    if public_combat is not None:
        public_combat = dict(public_combat)
        if any(type(sid) is not str or not isinstance(options, PublicCombatOptions) or
               sid != options.species_id for sid, options in public_combat.items()):
            raise ValueError('Public combat source options require matching immutable species entries')
    if ((charge_phases_a is not None and charge_allowlists_a is not None) or
            (charge_phases_b is not None and charge_allowlists_b is not None)):
        raise ValueError("charge phases and charge allowlists cannot be combined")
    _validate_charge_allowlists(a, charge_allowlists_a)
    _validate_charge_allowlists(b, charge_allowlists_b)
    _validate_phase_commitments(a, charge_phases_a)
    _validate_phase_commitments(b, charge_phases_b)
    oracle_assumptions = _oracle_assumptions(policy_a, policy_b)
    if oracle_assumptions and not allow_oracle_policies:
        raise ValueError(
            "Oracle policy sees private incoming Charged Attack or throw intent. "
            "Use allow_oracle_policies=True for labeled adversarial stress tests only."
        )
    if type(switch_timing_model) is not SwitchTiming:
        raise ValueError("Switch timing requires an explicit SwitchTiming")
    policies = policy_a, policy_b
    forecast_a = PublicRolloutInputs(public_rollout_member, reserve_prior, elapsed_clock_model,
                                     check_interrupt, charge_allowlists_a, charge_phases_a,
                                     cmp_tie=policy_a.cmp_tie)
    # Live CMP uses policy A's battle-wide setting. From player B's
    # perspective both labels swap, while simultaneous remains simultaneous.
    forecast_b = replace(forecast_a, charge_allowlists=charge_allowlists_b,
                         charge_phases=charge_phases_b,
                         cmp_tie={"a": "b", "b": "a"}.get(policy_a.cmp_tie, policy_a.cmp_tie))
    fixed_policies = tuple(replace(p, charge="typed_pressure") if p.charge == "whole_battle" else p
                           for p in policies)
    initial_shields = a.shields, b.shields
    initial_matchup = _matchup(a, b)
    planning_cache = ({}, {})
    live_windows = [None, None]
    reply_profiles, reply_choices = {}, {}
    track_public = public_observer is not None or any(
        p.charge in {'catch_guard', 'public_endgame', 'survival', 'counterplay', 'belief_action'} or
        p.shield in {'public_threat', 'team_reserve', 'counterplay'} or
        p.switch in {'counterplay', *PUBLIC_ROLLOUT_SWITCHES} or p.replacement in {'public_rollout', 'counterplay'}
        for p in policies)
    empty_history = _history_state(PublicHistory(initial_switch_known_ready=fresh_battle)) if track_public else None
    chance_source = Random(chance_seed) if chance_seed is not None else None
    chance_draws = []
    # Counterfactual outcomes share a reproducible forecast sample. The live
    # draw sequence is private and is used only when actually resolving a hit.
    forecast_chance = Random("whole-battle forecast v1") if chance_source is not None else None
    forecast_draws = []
    # These fixed continuations depend on the state and the number of
    # turns left. Reuse resolved tails that fit within both battle caps.
    fixed_tails = {} if (
        not track_public
        and switch_timing_model.mode == "off"
        and all(p.switch == "stay" and p.replacement == "first" for p in fixed_policies)
    ) else None
    fast_spans_allowed = fixed_tails is not None and elapsed_clock_model is None
    start = _BattlePosition(
        a, b, after_charge=_start_after_charge, elapsed_ms=0 if elapsed_clock_model is not None else None,
        histories=(empty_history, empty_history),
    )

    def advance(key, action):
        position, window = key
        move, shield = action
        return simulate(position, window=window, first_move=move, first_shield=shield)

    def simulate(position, *, window=None, first_move=None, first_shield=None):
        a, b, turns = position.a, position.b, position.turns
        elapsed_real_ms = position.elapsed_ms
        charged_last_turn = position.after_charge
        counts = list(position.charges)
        knockouts = tuple(list(row) for row in position.knockouts)
        bank_target = position.bank_target
        main = window is None
        events = []
        tail_path = []
        # Forecasts assume both players execute their intended inputs. Keep
        # pending commands and random draws private to the live trajectory.
        ea = ExecutionInputs(execution_a, execution_seed_a) if main and execution_a is not None else None
        eb = ExecutionInputs(execution_b, execution_seed_b) if main and execution_b is not None else None
        source, draws = (chance_source, chance_draws) if main else (forecast_chance, forecast_draws)
        rng = _ChanceCursor(source, draws, position.chance_index) if source is not None else None
        history_a, history_b = (_restore_history(h, fresh_battle) for h in position.histories)
        seen_by_a, seen_by_b = (dict(seen) for seen in position.seen)
        delayed_a, delayed_b = (set(delayed) for delayed in position.delayed)
        policy_a, policy_b = fixed_policies

        def checkpoint():
            return _BattlePosition(
                a, b, turns, elapsed_real_ms, charged_last_turn, tuple(counts),
                tuple(tuple(row) for row in knockouts),
                rng.index if rng is not None else 0,
                (_history_state(history_a), _history_state(history_b)),
                (tuple(sorted(seen_by_a.items())), tuple(sorted(seen_by_b.items()))),
                (frozenset(delayed_a), frozenset(delayed_b)),
                bank_target,
            )

        def shield_replay_flag(player):
            replay = _lead_shield_replay[player]
            if replay is None or _matchup(a, b) != initial_matchup or turns >= replay.through_turn:
                return None
            return (turns + 1) in replay.turns

        def shield_option(player):
            # The planner chooses whether to shield on any turn the opponent
            # can throw a Charged Attack at a side with a shield left.
            own, other = (a, b) if player == 0 else (b, a)
            if not own.shields:
                return False
            ready = ready_moves(other, lists_b() if player == 0 else lists_a())
            if ready and replay_active(1 - player):
                # A replayed opponent throws only on its recorded turns.
                return replay_choice(1 - player, ready) is not None
            return bool(ready)

        def decision(p, search, ready):
            # Prefer the reference move only on an exact tie in a paired test.
            if ready:
                if _exhaustive_duel:
                    preferred = duel_reply(search.player, ready)
                else:
                    preferred = replay_choice(search.player, ready) if replay_active(search.player) else ready[0]
                moves = (preferred, *(m for m in (*ready, None) if m != preferred))
            else:
                moves = (None,)
            if search.player == 0 and switch_timing_model.mode == "skilled":
                allowed = lists_a()
                moves += tuple(_BankFor(move) for move in a.current.charged
                               if allowed is None or move.move_id in allowed[a.active])
            default = shield_replay_flag(search.player)
            if default is None:
                default = policies[search.player].shield != "preserve"
            flags = (default, not default) if shield_option(search.player) else (default,)
            return Decision((p, search), tuple((move, flag) for move in moves for flag in flags))

        def ready_moves(side, allowed):
            if charged_last_turn or side.pending_fast:
                return ()
            return tuple(move for move in side.current.charged
                         if (allowed is None or move.move_id in allowed[side.active])
                         and _current_charge_move(side, move).energy_cost <= side.current.combatant.energy)

        def duel_reply(player, eligible):
            if not eligible:
                return None
            actor, defender = (a, b) if player == 0 else (b, a)
            moves = [(slot, _current_charge_move(actor, slot)) for slot in eligible]
            if defender.shields:
                return min(moves, key=lambda row: (row[1].energy_cost, row[1].power, row[1].move_id))[0]
            attacker = actor.current.combatant
            if isinstance(actor.current.special_state, AegislashState):
                attacker = replace(attacker, attack=actor.current.aegislash_stats.blade_attack)
            return max(moves, key=lambda row: (ordinary_damage(attacker, defender.current.combatant, row[1]),
                                               -row[1].energy_cost, row[1].move_id))[0]

        def pvpoke_style_reply(player, allowed, other_allowed):
            sides = (a, b) if player == 0 else (b, a)
            policies_in_order = fixed_policies if player == 0 else fixed_policies[::-1]
            move_lists = tuple(tuple(move for move in side.current.charged
                                     if allow is None or move.move_id in allow[side.active])
                               for side, allow in zip(sides, (allowed, other_allowed)))
            combatants = tuple(side.current.combatant for side in sides)
            profile_key = tuple((c.types, c.attack, c.defense, c.max_hp, c.shadow, c.attack_stage,
                                 c.defense_stage, side.current.fast, moves, policy.undercharge)
                                for c, side, moves, policy in zip(combatants, sides, move_lists, policies_in_order))
            position_key = tuple((c.hp, c.energy, side.pending_fast, side.shields)
                                 for c, side in zip(combatants, sides))
            key = profile_key, position_key
            if key not in reply_choices:
                if profile_key not in reply_profiles:
                    reply_profiles[profile_key] = tuple(
                        _reply_offense(combatants[i], combatants[1 - i], side.current.fast,
                                       move_lists[i], policies_in_order[i].undercharge)
                        for i, side in enumerate(sides))
                player_view, other_view = (ReplySide(profile, *state)
                                           for profile, state in zip(reply_profiles[profile_key], position_key))
                reply_choices[key] = choose_reply(player_view, other_view)
            return reply_choices[key]

        def replay_active(player):
            replay = _lead_charge_replay[player]
            return replay is not None and _matchup(a, b) == initial_matchup and turns < replay.through_turn

        def replay_choice(player, eligible):
            move_id = _lead_charge_replay[player].move_at(turns + 1)
            return next((move for move in eligible if move.move_id == move_id), None)

        def choose(side, allowed, player, fixed):
            eligible = ready_moves(side, allowed)
            matchup = _matchup(a, b)
            if not main:
                if player == window.player and searching:
                    if turns == position.turns:
                        planned_shield[player] = first_shield
                        return first_move
                    return None
                return replay_choice(player, eligible) if replay_active(player) else fixed()
            if policies[player].charge == "whole_battle" and (
                    not _plan_lead_only or matchup == initial_matchup):
                if not eligible and not shield_option(player):
                    return None
                search = live_windows[player]
                if (search is None or search.matchup != matchup
                        or any(count >= limit for count, limit in zip(counts, search.limits))):
                    horizon = max_turns if _exhaustive_duel else MAX_CHARGES_PER_SIDE
                    search = _ChargeWindow(player, matchup, tuple(count + horizon for count in counts))
                    live_windows[player] = search
                    planning_cache[player].clear()
                move, planned_shield[player] = maximize(decision(checkpoint(), search, eligible), advance,
                                                        planning_cache[player]).action
                return move
            return replay_choice(player, eligible) if replay_active(player) else fixed()

        def outcome(winner, reason, end, resources):
            target_side = 1 - window.player
            if reason == "faint":
                for key, entering in tail_path:
                    offsets = tuple(tuple(t - entering if t is not None and t > entering else None
                                          for t in team) for team in knockouts)
                    fixed_tails[key] = _FixedTail(winner, end - entering, resources, offsets)
            return Outcome(winner, "ab"[window.player], reason == "faint",
                           resources[window.player], resources[target_side],
                           initial_shields[target_side], end,
                           knockouts[target_side][window.matchup[target_side]])

        def record(winner, reason):
            if not main:
                return outcome(winner, reason, turns, (_team_resources(a), _team_resources(b)))
            return BattleRecord(
                winner, reason, turns, a, b, tuple(events), oracle_assumptions,
                switch_timing_basis=("explicit_" + elapsed_clock_model.evidence_basis
                                     + "_unverified" if elapsed_clock_model is not None
                                     else "legacy_half_second_turn_proxy_unverified"),
                elapsed_real_ms=elapsed_real_ms, switch_timing_model=switch_timing_model,
                first_ko_turn=tuple(min((turn for turn in row if turn is not None), default=None)
                                    for row in knockouts),
                opponent_charge_policy=policies[1].charge,
            )

        # Existing engine continues from the same pre-action state in both
        # the live run and all hypothetical branches.
        last_public_state = [None, None]

        def observe_public_states():
            if not track_public:
                return
            for index, (history, opposing) in enumerate(((history_a, b), (history_b, a))):
                active = opposing.current.combatant
                remaining = len(opposing.remaining)
                state = turns, active.species_id, active.types, active.hp, active.max_hp, remaining
                if state == last_public_state[index]:
                    continue
                last_public_state[index] = state
                percent = active.hp * 100 // active.max_hp
                hp_range = (percent, percent if active.hp in (0, active.max_hp) else min(100, percent + 1))
                history.observe_active(active.species_id, active.types, hp_range, remaining, turns)

        observe_public_states()
        if any(p.switch == "revealed_matchup" or p.replacement in {"revealed_matchup", "counterplay"}
               for p in (policy_a, policy_b)):
            if any(len({m.combatant.species_id for m in side.members}) != 3 for side in (a, b)):
                raise SpecialMechanicRequired("revealed-move identity requires distinct visible species")

        def lists_a():
            return _phase_allowlists(charge_phases_a, b) if charge_phases_a is not None else charge_allowlists_a

        def lists_b():
            return _phase_allowlists(charge_phases_b, a) if charge_phases_b is not None else charge_allowlists_b

        def view_a():
            return _policy_view(a, b, seen_by_a.get(b.current.combatant.species_id), lists_a(),
                                history_a.snapshot(turns, elapsed_ms=elapsed_real_ms) if history_a else None, public_moves, public_combat,
                                .5 if policy_a.undercharge else 1.0)

        def view_b():
            return _policy_view(b, a, seen_by_b.get(a.current.combatant.species_id), lists_b(),
                                history_b.snapshot(turns, elapsed_ms=elapsed_real_ms) if history_b else None, public_moves, public_combat,
                                .5 if policy_b.undercharge else 1.0)

        def observe_completed_fast():
            if a.current.combatant.hp > 0 and b.current.combatant.hp > 0:
                if a.pending_fast == 1:
                    if seen_by_b.get(a.current.combatant.species_id) != _fast(a).move_type:
                        events.append(f"b:observed_fast_type:{_fast(a).move_type}:turn={turns + 1}")
                    seen_by_b[a.current.combatant.species_id] = _fast(a).move_type
                    if history_b:
                        history_b.observe_fast(_fast(a).move_id, _fast(a).energy_gain, turns)
                if b.pending_fast == 1:
                    if seen_by_a.get(b.current.combatant.species_id) != _fast(b).move_type:
                        events.append(f"a:observed_fast_type:{_fast(b).move_type}:turn={turns + 1}")
                    seen_by_a[b.current.combatant.species_id] = _fast(b).move_type
                    if history_a:
                        history_a.observe_fast(_fast(b).move_id, _fast(b).energy_gain, turns)

        def phase(name: str) -> None:
            observe_public_states()
            if main and public_observer is not None:
                public_observer(name, history_a.snapshot(turns, elapsed_ms=elapsed_real_ms), history_b.snapshot(turns, elapsed_ms=elapsed_real_ms))
            # Observational only. No replay expectation is allowed to affect a decision.
            if main and phase_observer is not None:
                phase_observer(name, a, b, turns)

        def execution_events():
            for side, controller in (("a", ea), ("b", eb)):
                if controller is not None:
                    events.extend(side + ":" + event for event in controller.drain())

        def stage_events(actor_history, defender_history, changes):
            if actor_history is None:
                return
            for own_delta, other_delta in changes:
                if own_delta != (0, 0):
                    actor_history.observe_stage_effect(*own_delta, turns)
                if other_delta != (0, 0):
                    defender_history.observe_stage_effect(*other_delta, turns)

        def note_faints(step=1):
            for index, side in enumerate((a, b)):
                if knockouts[index][side.active] is None and not side.current.combatant.hp:
                    knockouts[index][side.active] = turns + step

        searching = window is not None
        while True:
            at_event_cap = turns >= max_events
            if check_interrupt is not None and not at_event_cap:
                check_interrupt()
            if not a.remaining or not b.remaining:
                winner = "a" if a.remaining else "b" if b.remaining else None
                return record(winner, "faint")
            if at_event_cap:
                return record(None, "event_cap")
            # Construct both views before either forced choice; otherwise the second
            # chooser would see an unrevealed simultaneous replacement.
            va = view_a() if a.current.combatant.hp == 0 and policy_a.replacement != "first" else None
            vb = view_b() if b.current.combatant.hp == 0 and policy_b.replacement != "first" else None
            old_a, old_b = a.active, b.active
            a = _forced(a, policy_a, va, forecast=forecast_a, after_charge=charged_last_turn,
                        decision_observer=lambda plan: events.append(
                            f"a:forced_counterplay:turn={turns}:" + plan.event()))
            b = _forced(b, policy_b, vb, forecast=forecast_b, after_charge=charged_last_turn,
                        decision_observer=lambda plan: events.append(
                            f"b:forced_counterplay:turn={turns}:" + plan.event()))
            if bank_target is not None and bank_target[0] != a.active:
                bank_target = None
            if a.active != old_a:
                events.append(f"a:forced_swap:{a.active}:turn={turns}")
            if b.active != old_b:
                events.append(f"b:forced_swap:{b.active}:turn={turns}")
            if turns >= max_turns:
                return record(None, "turn_cap")
            phase("ready")
            if main and state_observer is not None:
                state_observer(a, b, turns)
            history_charges = {"catch_guard", "public_endgame", "survival", "belief_action"}
            va = view_a() if policy_a.charge in history_charges or policy_a.switch in {"revealed_matchup", "counterplay", *PUBLIC_ROLLOUT_SWITCHES} else None
            vb = view_b() if policy_b.charge in history_charges or policy_b.switch in {"revealed_matchup", "counterplay", *PUBLIC_ROLLOUT_SWITCHES} else None
            key_a = (a.active, va.public_opponent.active_entry) if policy_a.charge in history_charges else None
            key_b = (b.active, vb.public_opponent.active_entry) if policy_b.charge in history_charges else None
            decisions_a, decisions_b = [], []
            allowed_a, allowed_b = lists_a(), lists_b()
            if searching and (_matchup(a, b) != window.matchup or
                              any(count >= limit for count, limit in zip(counts, window.limits))):
                searching = False
            # Lead replays end for good once the lead matchup changes or the
            # recorded turn passes: stay policies never bring a lead back.
            if (not main and not searching and fixed_tails is not None
                    and not any(replay_active(p) or shield_replay_flag(p) is not None for p in (0, 1))):
                key = (_fixed_side_key(a), _fixed_side_key(b), charged_last_turn,
                       rng.index if rng is not None else 0)
                tail = fixed_tails.get(key)
                if tail is not None and turns + tail.turns_left <= max_turns and turns + tail.turns_left < max_events:
                    for existing, offsets in zip(knockouts, tail.knockouts):
                        for slot, offset in enumerate(offsets):
                            if offset is not None:
                                existing[slot] = turns + offset
                    return outcome(tail.winner, "faint", turns + tail.turns_left, tail.resources)
                tail_path.append((key, turns))
            planned_shield = [None, None]
            belief_plans = [None, None]
            rollout_targets = {}
            if searching and turns != position.turns:
                side, allow = (a, allowed_a) if window.player == 0 else (b, allowed_b)
                if (ready := ready_moves(side, allow)) or shield_option(window.player):
                    return decision(checkpoint(), window, ready)

            def fixed(side, policy, view, view_factory, allowed, key, delayed, decisions, player):
                if charged_last_turn or side.pending_fast:
                    return None
                if _exhaustive_duel:
                    return duel_reply(player, ready_moves(side, allowed))
                if policy.charge == "belief_action":
                    if policy.switch != "belief_action":
                        view = replace(view, own_switch_ready=False)
                    plan = choose_belief_action(view, already_delayed=key in delayed)
                    belief_plans[player] = plan
                    if plan.chosen.kind == "wait":
                        delayed.add(key)
                    if plan.chosen.kind == "throw":
                        return next(move for move in ready_moves(side, allowed)
                                    if _current_charge_move(side, move).move_id == plan.chosen.move_id)
                    return None
                if not main and policy.charge == "counterplay" and not ready_moves(side, allowed):
                    # A charge cannot be selected here. The switch resolver
                    # still evaluates counterplay when a swap is available.
                    return None
                if policy.charge == PVPOKE_STYLE_REPLY:
                    if not ready_moves(side, allowed):
                        return None
                    if ((not _plan_lead_only or _matchup(a, b) == initial_matchup)
                            and not any(s.current.special_state or s.current.mega_third_enabled for s in (a, b))):
                        return pvpoke_style_reply(player, allowed, allowed_b if player == 0 else allowed_a)
                    # Dedicated form policies and paired post-lead rollouts
                    # keep their existing fixed charge choices.
                    policy = replace(policy, charge="cheap")
                if policy.charge == "selective_bait":
                    ready = ready_moves(side, allowed)
                    if not ready:
                        return None
                    foe_side = b if player == 0 else a
                    decision = choose_selective_charge(
                        side.current.combatant, foe_side.current.combatant,
                        _member_fast(side.current),
                        tuple(_current_charge_move(side, item) for item in side.current.charged
                              if allowed is None or item.move_id in allowed[side.active]),
                        _member_fast(foe_side.current),
                        tuple(_current_charge_move(foe_side, item) for item in foe_side.current.charged),
                        foe_side.shields, side.shields,
                    )
                    if decision.move is not None and policy.farm in {"training_overfarm", "optimize_timing"}:
                        if policy.farm == "training_overfarm" and should_overfarm(
                                side.current.combatant, foe_side.current.combatant,
                                _member_fast(side.current), side.current.charged,
                                _member_fast(foe_side.current), foe_side.current.charged,
                                foe_side.current.combatant.energy):
                            return None
                        if policy.farm == "optimize_timing" and should_delay_charge(
                                side.current.combatant, foe_side.current.combatant,
                                _member_fast(side.current), side.current.charged,
                                _member_fast(foe_side.current), foe_side.pending_fast,
                                foe_side.current.charged):
                            return None
                    return decision.move
                if policy.charge == "highest_damage":
                    ready = ready_moves(side, allowed)
                    if not ready:
                        return None
                    foe = b.current if player == 0 else a.current
                    attacker = side.current.combatant
                    target = foe.combatant
                    return max(
                        ready,
                        key=lambda move: (
                            ordinary_damage(attacker, target, _current_charge_move(side, move)),
                            -move.energy_cost,
                            move.move_id,
                        ),
                    )
                if view is None:
                    if policy.charge == "counterplay":
                        view = view_factory()
                    elif policy.charge in {"typed_pressure", "bank_for_coverage", "disguise_pressure"}:
                        if not ready_moves(side, allowed):
                            return None
                        view = view_factory()
                slot_allowlist = allowed[side.active] if allowed is not None else None
                move = _charged_choice(side, policy, view, slot_allowlist,
                                       catch_delayed=key in delayed, decision_observer=decisions.append)
                if (policy.switch in PUBLIC_ROLLOUT_SWITCHES and policy.charge == "counterplay"
                        and decisions[-1].action == "switch" and ready_moves(side, allowed)):
                    forecast = forecast_a if player == 0 else forecast_b
                    target = public_rollout_switch(side, view, policy, forecast)
                    rollout_targets[player] = target
                    if target is None:
                        # The switch policy vetoed the proposed switch. Rank the
                        # remaining actions before execution commits this turn.
                        decisions.pop()
                        move = _charged_choice(side, policy, view, slot_allowlist,
                                               decision_observer=decisions.append, switch_vetoed=True)
                return move

            opening_switch = _opening_switch if turns == 0 else None
            ca = (None if opening_switch is not None else choose(a, allowed_a, 0, lambda: fixed(
                a, policy_a, va, view_a, allowed_a, key_a, delayed_a, decisions_a, 0)))
            cb = choose(b, allowed_b, 1, lambda: fixed(
                b, policy_b, vb, view_b, allowed_b, key_b, delayed_b, decisions_b, 1))
            if isinstance(ca, _BankFor):
                bank_target = (a.active, ca.move)
                ca = None
            planned_ready = ca is not None
            if bank_target and bank_target[0] == a.active:
                planned_ready |= a.current.combatant.energy >= _current_charge_move(a, bank_target[1]).energy_cost
            if ca is not None:
                bank_target = None
            for decisions, memory, key, label in ((decisions_a, delayed_a, key_a, 'a'),
                                                   (decisions_b, delayed_b, key_b, 'b')):
                # Not named `decision`: that would rebind the planner's
                # decision builder for the rest of this simulation.
                for plan in decisions:
                    if plan.catch_delay:
                        memory.add(key)
                    if not main:
                        continue
                    charge_mode = (policy_a if label == 'a' else policy_b).charge
                    name = ('counterplay' if charge_mode == 'counterplay' else
                            'survival' if charge_mode == 'survival' else 'public_endgame')
                    events.append(f'{label}:{name}:turn={turns}:' + plan.event())
            for side, policy, view, choice, key, memory, label in (
                    (a, policy_a, va, ca, key_a, delayed_a, 'a'),
                    (b, policy_b, vb, cb, key_b, delayed_b, 'b')):
                if (not charged_last_turn and policy.charge == 'catch_guard' and not side.pending_fast and
                        choice is None and choose_banked_charge(view) is not None):
                    memory.add(key)
                    known = ','.join(str(m.seen_index) for m in view.public_opponent.members
                                     if m.seen_index != view.public_opponent.active_seen_index
                                     and not m.fainted and m.hp_percent_range[1] <= 10)
                    events.append(f'{label}:catch_guard_wait:entry={key[1]}:known_catchers={known}:turn={turns}')
            if main:
                for label, plan in zip("ab", belief_plans):
                    if plan is None:
                        continue
                    action = plan.chosen
                    events.append(f"{label}:belief_action:{action.kind}:reason={action.reason}"
                                  f":version={plan.schema_version}:catch={plan.belief.opponent_catch}"
                                  f":proven={len(plan.belief.proven_charged_move_ids)}:turn={turns}"
                                  f":move={action.move_id}:switch_to={action.switch_to}")
            # Input errors affect commands, never game rules or hidden-information views.
            # Pending fast actions preserve a delayed intent across completion boundaries.
            if ea is not None and not charged_last_turn and not a.pending_fast:
                ca = _execute_charge(a, ca, ea, turns)
            if eb is not None and not charged_last_turn and not b.pending_fast:
                cb = _execute_charge(b, cb, eb, turns)
            caught_a = caught_b = False
            if switch_timing_model.mode != "off" and not b.pending_fast and b.switch_ready:
                modeled = switch_timing_model.target(turns + 1,
                    tuple(i for i in b.remaining if i != b.active), planned_ready)
                if modeled is not None and (eb is None or eb.switch(modeled, turns)):
                    b = b.swap(modeled)
                    cb = None
                    caught_b = True
                    if history_a:
                        history_a.observe_voluntary_switch(turns, elapsed_ms=elapsed_real_ms)
                    events.append(f"b:modeled_switch:{modeled}:turn={turns + 1}")

            # A catch is a declared attempt at the opponent's chosen throw boundary.
            # The switch changes the target before the committed throw resolves.
            if cb and not a.pending_fast and policy_a.switch == "catch":
                ta = _voluntary_target(a, b, policy_a, policy_b, turns, va, lists_b(),
                                       belief_throw_committed=policy_b.charge == "belief_action")
                if ea is not None and not ea.switch(ta, turns):
                    ta = None
                if ta is not None:
                    a = a.swap(ta)
                    if history_b:
                        history_b.observe_voluntary_switch(turns, elapsed_ms=elapsed_real_ms)
                    ca = None
                    caught_a = True
                    events.append(f"a:catch_attempt:{ta}")
            if ca and not caught_b and not b.pending_fast and policy_b.switch == "catch":
                tb = _voluntary_target(b, a, policy_b, policy_a, turns, vb, lists_a(),
                                       belief_throw_committed=policy_a.charge == "belief_action")
                if eb is not None and not eb.switch(tb, turns):
                    tb = None
                if tb is not None:
                    b = b.swap(tb)
                    if history_a:
                        history_a.observe_voluntary_switch(turns, elapsed_ms=elapsed_real_ms)
                    cb = None
                    caught_b = True
                    events.append(f"b:catch_attempt:{tb}")
            if caught_a or caught_b:
                phase("after_catch")
            # Non-oracle swaps are selected from each side's pre-resolution state,
            # independently of whether the opponent chose to throw. Own ready charge
            # still has priority over own voluntary swap under these policy rules.
            # Counterplay charge and voluntary switch use the same pre-action
            # view. The post-charge switch separately analyzes its updated view.
            ta = opening_switch
            if ta is None and ca is None and not a.pending_fast and policy_a.switch != "catch":
                if 0 in rollout_targets:
                    ta = rollout_targets[0]
                elif policy_a.switch == "belief_action":
                    ta = belief_plans[0].chosen.switch_to if belief_plans[0] else None
                else:
                    ta = _voluntary_target(
                        a, b, policy_a, policy_b, turns, va, lists_b(), forecast=forecast_a,
                        counterplay_plan=(decisions_a[-1] if decisions_a and policy_a.charge == "counterplay" else None))
            tb = None
            if cb is None and not caught_b and not b.pending_fast and policy_b.switch != "catch":
                if 1 in rollout_targets:
                    tb = rollout_targets[1]
                elif policy_b.switch == "belief_action":
                    tb = belief_plans[1].chosen.switch_to if belief_plans[1] else None
                else:
                    tb = _voluntary_target(
                        b, a, policy_b, policy_a, turns, vb, lists_a(), forecast=forecast_b,
                        counterplay_plan=(decisions_b[-1] if decisions_b and policy_b.charge == "counterplay" else None))
            if ea is not None and not ea.switch(ta, turns):
                ta = None
            if eb is not None and not eb.switch(tb, turns):
                tb = None
            execution_events()
            if ta is not None:
                a = a.swap(ta)
                if history_b:
                    history_b.observe_voluntary_switch(turns, elapsed_ms=elapsed_real_ms)
                events.append(f"a:swap:{ta}")
            if tb is not None:
                b = b.swap(tb)
                if history_a:
                    history_a.observe_voluntary_switch(turns, elapsed_ms=elapsed_real_ms)
                events.append(f"b:swap:{tb}")
            if ta is not None or tb is not None:
                phase("after_voluntary_swaps")
            if ca or cb:
                # Both sides select an action at the turn boundary. A non-throwing side
                # can begin a fast attack on the opponent's charged turn.
                if ca and not cb and not b.pending_fast and not caught_b and tb is None:
                    b = replace(b, pending_fast=_fast(b).turns)
                if cb and not ca and not a.pending_fast and not caught_a and ta is None:
                    a = replace(a, pending_fast=_fast(a).turns)
                simultaneous = (ca is not None and cb is not None
                                and policy_a.cmp_tie == "simultaneous"
                                and a.current.combatant.attack == b.current.combatant.attack)
                if simultaneous or cb is None:
                    order = ("a", "b")
                elif ca is None:
                    order = ("b", "a")
                else:
                    order = cmp_order(a.current.combatant, b.current.combatant,
                                      tie_breaker=policy_a.cmp_tie)
                resolved_charges = 0
                simultaneous_results = {}
                simultaneous_views = (
                    view_a() if policy_a.shield in {"public_threat", "team_reserve", "counterplay"} else None,
                    view_b() if policy_b.shield in {"public_threat", "team_reserve", "counterplay"} else None,
                ) if simultaneous else None
                for who in order:
                    if not (a.current.combatant.hp and b.current.combatant.hp):
                        break
                    if who == "a":
                        actor, defender, move = a, b, ca
                        actor_policy, defender_policy = policy_a, policy_b
                        defender_controller, observer, own_history = eb, history_b, history_a
                        defending_view = view_b
                        index = 0
                    else:
                        actor, defender, move = b, a, cb
                        actor_policy, defender_policy = policy_b, policy_a
                        defender_controller, observer, own_history = ea, history_a, history_b
                        defending_view = view_a
                        index = 1
                    if move is None:
                        continue
                    changes = []
                    revealed = _current_charge_move(actor, move)
                    dv = (simultaneous_views[1 - index] if simultaneous else defending_view()
                          if defender_policy.shield in {"public_threat", "team_reserve", "counterplay"} else None)
                    replayed = shield_replay_flag(1 - index)
                    actor, defender, event = _charge(
                        actor, defender, move, actor_policy, defender_policy, rng,
                        execution_defender=defender_controller, turn=turns,
                        public_stage_observer=lambda x, y: changes.append((x, y)),
                        defender_view=dv,
                        shield_override=replayed if replayed is not None else planned_shield[1 - index],
                    )
                    if simultaneous:
                        simultaneous_results[who] = actor, defender, changes
                    else:
                        a, b = (actor, defender) if who == "a" else (defender, actor)
                    events.append(f"{who}:{event}:turn={turns + 1}")
                    resolved_charges += 1
                    counts[index] += 1
                    if observer:
                        observer.observe_charge(revealed.move_id, revealed.energy_cost, turns)
                    if not simultaneous:
                        stage_events(observer, own_history, changes)
                if simultaneous:
                    a_cast, b_hit, changes_a = simultaneous_results["a"]
                    b_cast, a_hit, changes_b = simultaneous_results["b"]
                    delta_a = _cmp_stage_delta(changes_a, changes_b)
                    delta_b = _cmp_stage_delta(changes_b, changes_a)
                    a = _merge_cmp(a, a_cast, a_hit, delta_a)
                    b = _merge_cmp(b, b_cast, b_hit, delta_b)
                    # Both public bounds and battle stages must clamp once.
                    # Deltas beyond the full stage span already saturate it.
                    for history, delta in ((history_b, delta_a), (history_a, delta_b)):
                        if history is not None and delta != (0, 0):
                            span = 2 * MAX_STAGE
                            attack, defense = (max(-span, min(span, value)) for value in delta)
                            history.observe_stage_effect(attack, defense, turns)
                execution_events()
                phase("after_charged")
                observe_completed_fast()
                a, b = _fast_completions(a, b)
                note_faints()
                phase("after_fast_resolution")
                # Charged actions occupy a PvP turn. Earlier fast actions can float
                # into the following turn after a charge; preserve that pending state.
                charged_last_turn = resolved_charges > 0
                tick_ms = (elapsed_clock_model.elapsed_ms(resolved_charges)
                           if elapsed_clock_model is not None else None)
                a = a.tick(elapsed_ms=tick_ms)
                b = b.tick(elapsed_ms=tick_ms)
                if tick_ms is not None:
                    elapsed_real_ms += tick_ms
                turns += 1
                phase("after_tick")
                if not a.remaining or not b.remaining:
                    phase("after_post_charge_swap")
                    continue
                # The end-of-charge UI exposes a zero-turn switch opportunity.
                # Apply it *after* charged effects, Fast Attack leak/completion
                # and elapsed-turn cooldown, without consuming another turn.
                # Snapshot both views before either post-charge selection resolves.
                va = view_a() if policy_a.switch in {"revealed_matchup", "counterplay", *PUBLIC_ROLLOUT_SWITCHES} else None
                vb = view_b() if policy_b.switch in {"revealed_matchup", "counterplay", *PUBLIC_ROLLOUT_SWITCHES} else None
                proposed_a, next_a = _post_charged_switch(a, policy_a, va, forecast=forecast_a, opponent=b)
                proposed_b, next_b = _post_charged_switch(b, policy_b, vb, forecast=forecast_b, opponent=a)
                if ea is not None and not ea.switch(next_a, turns):
                    next_a = None
                else:
                    a = proposed_a
                if eb is not None and not eb.switch(next_b, turns):
                    next_b = None
                else:
                    b = proposed_b
                execution_events()
                if next_a is not None:
                    if history_b:
                        history_b.observe_voluntary_switch(turns, elapsed_ms=elapsed_real_ms)
                    events.append(f"a:post_charge_swap:{next_a}:turn={turns}")
                if next_b is not None:
                    if history_a:
                        history_a.observe_voluntary_switch(turns, elapsed_ms=elapsed_real_ms)
                    events.append(f"b:post_charge_swap:{next_b}:turn={turns}")
                phase("after_post_charge_swap")
                continue
            if ta is None and tb is None:
                phase("after_voluntary_swaps")
            if (not main and fast_spans_allowed and not charged_last_turn
                    and not any(replay_active(p) or shield_replay_flag(p) is not None for p in (0, 1))):
                span = _quiet_fast_span(a, b, min(max_turns, max_events) - turns)
                if span is not None:
                    steps, a, b, hits = span
                    if hits[0]:
                        seen_by_b[a.current.combatant.species_id] = a.current.fast.move_type
                    if hits[1]:
                        seen_by_a[b.current.combatant.species_id] = b.current.fast.move_type
                    note_faints(steps)
                    turns += steps
                    continue
            if charged_last_turn:
                # PvPoke a8c8179 Battle.js:341,409,548. Both cooldowns reset,
                # and queued Fast Attacks resolve even if more turns remained.
                if a.pending_fast > 1:
                    a = replace(a, pending_fast=1)
                if b.pending_fast > 1:
                    b = replace(b, pending_fast=1)
                charged_last_turn = False
            else:
                if not a.pending_fast and ta is None:
                    a = replace(a, pending_fast=_fast(a).turns)
                if not b.pending_fast and tb is None and not caught_b:
                    b = replace(b, pending_fast=_fast(b).turns)
            observe_completed_fast()
            a, b = _fast_completions(a, b)
            note_faints()
            phase("after_fast_resolution")
            tick_ms = elapsed_clock_model.elapsed_ms() if elapsed_clock_model is not None else None
            a, b = a.tick(elapsed_ms=tick_ms), b.tick(elapsed_ms=tick_ms)
            if tick_ms is not None:
                elapsed_real_ms += tick_ms
            turns += 1
            phase("after_tick")

    return simulate(start)
