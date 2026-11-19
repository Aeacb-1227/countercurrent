"""Auditable ordinary three-Pokémon battle trajectories.

The simulator operates at fast-move completion boundaries and keeps team shields and
switch clocks shared. It refuses unsupported dynamic mechanics and stochastic effects.
Each run has an explicit terminal reason; a turn cap never becomes a fabricated win.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from random import Random
from copy import copy, deepcopy
from typing import Callable, Optional

if __package__:
    from .elapsed_clock import (
        ElapsedClockModel, SWITCH_COOLDOWN_MS, advance_switch_clock,
        projected_switch_turns,
        AnimationSwitchClock, AnimationTime, AnimationTimingModel, PVP_TURN_MS, animation_timing_report,
    )
else:
    from elapsed_clock import (
        ElapsedClockModel, SWITCH_COOLDOWN_MS, advance_switch_clock,
        projected_switch_turns,
        AnimationSwitchClock, AnimationTime, AnimationTimingModel, PVP_TURN_MS, animation_timing_report,
    )

if __package__:
    from .execution_inputs import ExecutionInputs, ExecutionProfile
else:
    from execution_inputs import ExecutionInputs, ExecutionProfile

if __package__:
    from .battle_state_core import (
        Combatant, Move, SpecialMechanicRequired, cmp_order, effect_probability,
        resolve_charged_move, resolve_simultaneous_fast_moves, ordinary_damage,
        MEGA_BONUS, _effect_vectors,
    )
else:
    from battle_state_core import (
        Combatant, Move, SpecialMechanicRequired, cmp_order, effect_probability,
        resolve_charged_move, resolve_simultaneous_fast_moves, ordinary_damage,
        MEGA_BONUS, _effect_vectors,
    )
if __package__:
    from .scenario_policy_battery import Policy
    from .public_energy import PublicMoveOptions
    from .public_endgame import analyze_public_endgame
    from .public_combat import PublicCombatOptions
    from .public_survival import analyze_survival
    from .public_counterplay import analyze_public_counterplay, assess_public_counterplay_shield
    from .charge_phases import active_allowlists
    from .observable_policy import OwnMember, PolicyView, choose_charge, choose_banked_charge, choose_disguise_pressure, choose_catch_guard, choose_replacement, choose_matchup_replacement, choose_matchup_switch
    from .public_battle_history import PublicHistory
else:
    from scenario_policy_battery import Policy
    from public_energy import PublicMoveOptions
    from public_endgame import analyze_public_endgame
    from public_combat import PublicCombatOptions
    from public_survival import analyze_survival
    from public_counterplay import analyze_public_counterplay, assess_public_counterplay_shield
    from charge_phases import active_allowlists
    from observable_policy import OwnMember, PolicyView, choose_charge, choose_banked_charge, choose_disguise_pressure, choose_catch_guard, choose_replacement, choose_matchup_replacement, choose_matchup_switch
    from public_battle_history import PublicHistory
if __package__:
    from .special_mechanics_state import (
        AegislashFormStats, AegislashHandler, AegislashState,
        CramorantHandler, CramorantState, MimikyuHandler, MimikyuState,
        MorpekoHandler, MorpekoState, MiniorFormStats, MiniorHandler, MiniorState,
    )
else:
    from special_mechanics_state import (
        AegislashFormStats, AegislashHandler, AegislashState,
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


@dataclass(frozen=True)
class SideState:
    members: tuple[Member, Member, Member]
    active: int = 0
    shields: int = 2
    switch_clock: int = 0
    pending_fast: int = 0
    swaps_used: int = 0
    # Optional historical synthetic clock override. The default authoritative
    # animation_switch_clock uses measured durations; switch_clock is its
    # backwards-compatible projection into half-second turns.
    switch_remaining_ms: int | None = None
    animation_switch_clock: AnimationSwitchClock | None = None

    def __post_init__(self):
        if (type(self.members) is not tuple or len(self.members) != 3 or
                any(not isinstance(m, Member) for m in self.members) or
                type(self.active) is not int or not 0 <= self.active < 3 or
                type(self.shields) is not int or not 0 <= self.shields <= 2):
            raise ValueError("three members, valid active index, and 0..2 shields required")
        if any(type(n) is not int or n < 0 for n in
               (self.pending_fast, self.switch_clock, self.swaps_used)):
            raise ValueError("pending fast, switch clock and swap count must be nonnegative integers")
        if self.animation_switch_clock is not None and not isinstance(self.animation_switch_clock, AnimationSwitchClock):
            raise ValueError("Animation switch clock must retain measured duration inputs")
        if self.switch_remaining_ms is not None:
            if type(self.switch_remaining_ms) is not int or self.switch_remaining_ms < 0:
                raise ValueError("Real-time switch cooldown requires nonnegative integer milliseconds")
            if self.switch_clock != projected_switch_turns(self.switch_remaining_ms):
                raise ValueError("Real-time switch cooldown conflicts with projected turn clock")

    @property
    def switch_ready(self) -> bool:
        if self.switch_remaining_ms is not None:
            return self.switch_remaining_ms == 0
        if self.animation_switch_clock is not None:
            return self.animation_switch_clock.ready
        return self.switch_clock == 0

    @property
    def current(self) -> Member:
        return self.members[self.active]

    @property
    def remaining(self) -> tuple[int, ...]:
        return tuple(i for i, m in enumerate(self.members) if m.combatant.hp > 0)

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
                       switch_clock=self.switch_clock if forced else 90,
                       switch_remaining_ms=(self.switch_remaining_ms if forced else
                                            SWITCH_COOLDOWN_MS
                                            if self.switch_remaining_ms is not None else None),
                       animation_switch_clock=(self.animation_switch_clock if forced or
                                               self.animation_switch_clock is None else
                                               AnimationSwitchClock(SWITCH_COOLDOWN_MS,
                                                                    timing_model=self.animation_switch_clock.timing_model)),
                       swaps_used=self.swaps_used + (0 if forced else 1))

    def tick(self, *, elapsed_ms: int | None = None,
             clock_elapsed: AnimationTime | None = None) -> "SideState":
        """Advance one PvP action turn, with optional independent real elapsed time."""
        pending = max(0, self.pending_fast - 1)
        clock = self.animation_switch_clock
        if clock is not None:
            clock = clock.advance(AnimationTime(known_ms=PVP_TURN_MS)
                                  if clock_elapsed is None else clock_elapsed)
        if self.switch_remaining_ms is None:
            if elapsed_ms is not None:
                raise ValueError("Real-time elapsed_ms requires an initialized real-time clock")
            return replace(self, switch_clock=(projected_switch_turns(clock.remaining_ms) if clock is not None
                                               else max(0, self.switch_clock - 1)),
                           pending_fast=pending, animation_switch_clock=clock)
        if type(elapsed_ms) is not int or elapsed_ms < 0:
            raise ValueError("Real-time elapsed_ms must be nonnegative integer milliseconds")
        remaining = advance_switch_clock(self.switch_remaining_ms, elapsed_ms)
        return replace(self, switch_clock=projected_switch_turns(remaining),
                       switch_remaining_ms=remaining, pending_fast=pending,
                       animation_switch_clock=clock)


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
    animation_elapsed: AnimationTime = AnimationTime()
    timing: dict = field(default_factory=animation_timing_report)
    shield_tree: dict = field(default_factory=dict)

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
        equipped = tuple(move for move in member.charged if charge_allowlists is None or
                         move.move_id in charge_allowlists[index])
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
                    decision_observer=None) -> Optional[Move]:
    charged = tuple(m for m in side.current.charged
                    if allowed_moves is None or m.move_id in allowed_moves)
    ready = sorted((m for m in charged
                    if side.current.combatant.energy >= m.energy_cost),
                   key=lambda m: (m.energy_cost, m.move_id))
    if policy.charge == 'survival':
        if view is None:
            raise ValueError('survival policy requires an observable policy view')
        decision = analyze_survival(view, protect=True, already_delayed=catch_delayed)
        if decision_observer is not None:
            decision_observer(decision)
        return decision.move
    if policy.charge == "counterplay":
        if view is None:
            raise ValueError("counterplay charge requires an observable policy view")
        decision = analyze_public_counterplay(view)
        if decision_observer is not None:
            decision_observer(decision)
        return decision.move if decision.action == "charge" else None
    if not ready:
        return None
    if policy.charge == 'nuke_bank':
        target = max(charged, key=lambda m: (m.energy_cost, m.move_id))
        return target if target.energy_cost <= side.current.combatant.energy else None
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
    if policy.charge == 'strong_pressure':
        if view is None:
            raise ValueError('strong-pressure charge requires a public typing view')
        if __package__:
            from .observable_policy import typed_power
        else:
            from observable_policy import typed_power
        if not view.opponent_shields or view.opponent_types is None:
            return choose_banked_charge(view)
        member = view.own[view.active]
        target = max(charged, key=lambda m: (typed_power(member, m, view.opponent_types),
                                              -m.energy_cost, m.move_id))
        return target if target.energy_cost <= member.energy else None
    if policy.charge in {"typed_pressure", "bank_for_coverage", "disguise_pressure", "charge_lookahead"}:
        if view is None:
            raise ValueError("typed-pressure charge requires an observable policy view")
        chooser = (choose_banked_charge if policy.charge in {'bank_for_coverage', 'charge_lookahead'} else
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


def _shield(side: SideState, policy: Policy, incoming: Move, target: Combatant, attacker: Combatant,
            *, defender_view: PolicyView | None = None) -> bool:
    # Native full battles supply a tree commitment through forced_shield. Direct
    # resolver callers have no rollout context: use the same bounded public
    # fallback as the tree at its depth cap, never the hidden incoming attack.
    if policy.shield != 'outcome_tree':
        raise ValueError('invalid shield policy; only outcome_tree is supported')
    if not side.shields:
        return False
    if defender_view is None:
        raise ValueError('Outcome tree fallback needs a public-information view')
    return bool(side.shields) and assess_public_counterplay_shield(defender_view).shield


def _forced(side: SideState, policy: Policy | None = None,
            view: PolicyView | None = None) -> SideState:
    if side.current.combatant.hp > 0:
        return side
    remaining = [i for i in side.remaining if i != side.active]
    if remaining and policy is not None and policy.replacement in {"typed_pressure", "revealed_matchup"}:
        if view is None:
            raise ValueError("typed-pressure replacement requires an observable policy view")
        chooser = choose_matchup_replacement if policy.replacement == "revealed_matchup" else choose_replacement
        return side.swap(chooser(view), forced=True)
    return side.swap(remaining[0], forced=True) if remaining else side


def _voluntary_target(side: SideState, other: SideState, policy: Policy,
                      other_policy: Policy, turns: int, view: PolicyView | None = None,
                      other_charge_allowlists: tuple[tuple[str, ...], ...] | None = None) -> Optional[int]:
    options = [i for i in side.remaining if i != side.active]
    if not options or not side.switch_ready:
        return None
    if policy.switch == "counterplay":
        if view is None:
            raise ValueError("counterplay switch requires an observable policy view")
        decision = analyze_public_counterplay(view)
        return decision.target if decision.action == "switch" else None
    if policy.switch == "revealed_matchup":
        if view is None:
            raise ValueError("revealed-matchup switch requires an observable view")
        return choose_matchup_switch(view)
    if policy.switch == "swap_first" and turns == 0 and side.swaps_used == 0:
        return options[0]
    if policy.switch == "catch" and _charged_choice(
            other, other_policy,
            _policy_view(other, side, charge_allowlists=other_charge_allowlists)
            if other_policy.charge in _CHARGE_VIEW_POLICIES else None,
            other_charge_allowlists[other.active] if other_charge_allowlists is not None else None) is not None:
        return options[0]
    if policy.switch == "sacrifice" and side.shields == 0:
        return min(options, key=lambda i: side.members[i].combatant.hp)
    return None


def _post_charged_switch(side: SideState, policy: Policy, view: PolicyView | None = None) -> tuple[SideState, int | None]:
    """Model a voluntary swap at the *end* of the charged sequence.

    The 2026 official rule says this special swap costs zero PvP turns.
    No switch is attempted when cooldown is active, the active Pokémon has
    fainted, or a Fast Attack remains pending. The latter is conservative
    until fast-leak/post-charge alignment is independently replay-verified.
    """
    if (policy.switch not in {"after_charge_first", "revealed_matchup", "counterplay"} or not side.switch_ready
            or side.pending_fast or side.current.combatant.hp <= 0):
        return side, None
    eligible = [i for i in side.remaining if i != side.active]
    if not eligible:
        return side, None
    target = eligible[0]
    if policy.switch == "counterplay":
        if view is None:
            raise ValueError("counterplay post-charge switch requires an observable view")
        plan = analyze_public_counterplay(view)
        if plan.action != "switch" or plan.target is None:
            return side, None
        target = plan.target
    elif policy.switch == "revealed_matchup":
        if view is None:
            raise ValueError("revealed-matchup post-charge switch requires an observable view")
        target = choose_matchup_switch(view)
        if target is None:
            return side, None
    return side.swap(target), target


def _current_charge_move(side: SideState, move: Move) -> Move:
    member = side.current
    if (isinstance(member.special_state, MorpekoState) and member.special_state.form == 'hangry'
            and move.move_id == 'AURA_WHEEL_ELECTRIC'):
        if member.aura_wheel_dark is None:
            raise SpecialMechanicRequired('Morpeko Dark Aura Wheel move missing')
        return member.aura_wheel_dark
    return move


def _charge(actor: SideState, defender: SideState, move: Move, policy_actor: Policy,
            policy_defender: Policy, rng: Random | None, *,
            execution_defender: ExecutionInputs | None = None, turn: int = 0,
            public_stage_observer=None, defender_view: PolicyView | None = None,
            forced_shield: bool | None = None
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
    shield = (forced_shield if forced_shield is not None else
              _shield(defender, policy_defender, move, defending, attacking,
                      defender_view=defender_view))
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
        charge_multiplier=.5 if policy_actor.undercharge else 1.0,
        mega_move_multiplier=(actor.current.mega_move_multiplier if move.is_mega_move else None),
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
    return actor, defender, f"charge:{move.move_id}:damage={actual_damage}:shield={int(shield)}:effect={int(applied)}{missile_note}{disguise_note}{form_note}"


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


def _form_changes(before: SideState, after: SideState) -> int:
    def identity(member):
        state = member.special_state
        if isinstance(state, MimikyuState):
            return ("mimikyu", state.busted)
        return (type(state).__name__, getattr(state, "form", None))
    return sum(identity(left) != identity(right)
               for left, right in zip(before.members, after.members))


def _tree_thrower(side, allowlists, inputs):
    """Project a frozen move-use commitment into hypothetical throw choices.

    Equipment stays on the real side/checkpoint. With wrong-button sensitivity,
    every affordable physical button remains possible, including ignored moves.
    """
    if allowlists is None or inputs is not None and inputs.profile.wrong_charge_probability > 0:
        return side
    charged = tuple(m for m in side.current.charged if m.move_id in allowlists[side.active])
    return side.replace_member(replace(side.current, charged=charged))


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


_CHARGE_VIEW_POLICIES = {"strong_pressure", "typed_pressure", "bank_for_coverage",
                         "disguise_pressure", "catch_guard", "public_endgame", "survival",
                         "counterplay", "charge_lookahead"}


def _needs_command_view(side, policy, allowed):
    if policy.switch in {"revealed_matchup", "counterplay"}:
        return True
    if policy.charge not in _CHARGE_VIEW_POLICIES:
        return False
    # These policies only read the view after _charged_choice finds an
    # affordable move. Public catch/survival policies can act while banking;
    # retain their eager views, including their delay-identity bookkeeping.
    if policy.charge in {"strong_pressure", "typed_pressure", "bank_for_coverage",
                         "disguise_pressure", "charge_lookahead"}:
        return not side.pending_fast and any(
            side.current.combatant.energy >= move.energy_cost and
            (allowed is None or move.move_id in allowed[side.active])
            for move in side.current.charged)
    return True


def run_battle(a: SideState, b: SideState, policy_a: Policy, policy_b: Policy,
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
               animation_timing_model: AnimationTimingModel | None = None,
               shield_tree_config=None, _shield_tree_hook=None,
               _shield_tree_resume=True, _resume_state=None, _checkpoint=None,
               _charge_tree=None, _first_charge_choices=None) -> BattleRecord:
    """Run one explicit policy pairing, returning incomplete on event/turn cap.

    The switch/charge timing here is a deliberately bounded ordinary trajectory. Dynamic
    routes and chance effects raise, so callers cannot silently count their outcomes.
    """
    if _shield_tree_hook is None and any(p.shield == "outcome_tree" for p in (policy_a, policy_b)):
        if __package__:
            from .shield_tree import ShieldTree, ShieldTreeConfig
        else:
            from shield_tree import ShieldTree, ShieldTreeConfig
        config = shield_tree_config if shield_tree_config is not None else ShieldTreeConfig()
        if type(config) is not ShieldTreeConfig:
            raise ValueError("shield_tree_config must be ShieldTreeConfig")
        replay_args = dict(max_turns=max_turns, max_events=max_events, chance_seed=chance_seed,
                           allow_oracle_policies=allow_oracle_policies,
                           execution_a=execution_a, execution_b=execution_b,
                           execution_seed_a=execution_seed_a, execution_seed_b=execution_seed_b,
                           charge_allowlists_a=charge_allowlists_a, charge_allowlists_b=charge_allowlists_b,
                           charge_phases_a=charge_phases_a, charge_phases_b=charge_phases_b,
                           public_moves=public_moves, public_combat=public_combat, fresh_battle=fresh_battle,
                           elapsed_clock_model=elapsed_clock_model, animation_timing_model=animation_timing_model)
        adaptive = any(p.charge == "charge_lookahead" for p in (policy_a, policy_b))
        if adaptive and not _shield_tree_resume:
            raise ValueError("Charge lookahead requires native checkpoint replay")

        def replay(hook, state=None, choices=None, horizon=None):
            # A shield replay at the same turn reproduces the already chosen
            # intentions. Subsequent turns use the documented rollout policies.
            if adaptive and state is not None and choices is None:
                choices = state[-1]
            args = replay_args if horizon is None else {**replay_args, "max_turns": horizon}
            return run_battle(a, b, policy_a, policy_b, **args, _shield_tree_hook=hook,
                              _resume_state=state, _first_charge_choices=choices,
                              _checkpoint=tree.checkpoint if _shield_tree_resume and horizon is None else None)

        tree = ShieldTree(replay, config, chance_seed or 0)
        # Observers run only on the real battle, never on hypothetical replays.
        record = run_battle(a, b, policy_a, policy_b, **replay_args,
                            state_observer=state_observer, phase_observer=phase_observer,
                            public_observer=public_observer, _shield_tree_hook=tree.decide,
                            _checkpoint=tree.checkpoint if _shield_tree_resume else None,
                            _charge_tree=(tree, replay) if adaptive else None)
        report = tree.report()
        return replace(record, shield_tree=report, events=record.events + (
            "shield_tree:" + repr(report),))
    if (type(max_turns) is not int or max_turns < 0 or
            type(max_events) is not int or max_events < 1):
        raise ValueError("turn/event caps must be integer counts")
    if type(allow_oracle_policies) is not bool:
        raise ValueError("allow_oracle_policies must be an explicit boolean")
    if type(fresh_battle) is not bool:
        raise ValueError('Fresh-battle observation mode must be an explicit boolean')
    if animation_timing_model is not None and type(animation_timing_model) is not AnimationTimingModel:
        raise ValueError("Animation sensitivity requires an AnimationTimingModel")
    if animation_timing_model is not None and elapsed_clock_model is not None:
        raise ValueError("Measured sensitivity and the legacy synthetic override cannot be combined")
    timing_model = animation_timing_model or AnimationTimingModel()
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
    events: list[str] = []
    ea = ExecutionInputs(execution_a, execution_seed_a) if execution_a is not None else None
    eb = ExecutionInputs(execution_b, execution_seed_b) if execution_b is not None else None
    rng = Random(chance_seed) if chance_seed is not None else None
    turns = 0
    elapsed_real_ms = 0 if elapsed_clock_model is not None else None
    animation_elapsed = AnimationTime()
    a = replace(a, animation_switch_clock=a.animation_switch_clock or AnimationSwitchClock(
        a.switch_remaining_ms if a.switch_remaining_ms is not None else a.switch_clock * PVP_TURN_MS,
        timing_model=timing_model))
    b = replace(b, animation_switch_clock=b.animation_switch_clock or AnimationSwitchClock(
        b.switch_remaining_ms if b.switch_remaining_ms is not None else b.switch_clock * PVP_TURN_MS,
        timing_model=timing_model))

    if any(side.animation_switch_clock.timing_model != timing_model for side in (a, b)):
        raise ValueError("Existing switch clock conflicts with the requested animation timing model")
    prior_animation_dependency = any(
        side.animation_switch_clock.elapsed.charged_animations or side.animation_switch_clock.elapsed.form_changes
        for side in (a, b))

    def record(winner, reason):
        timing = animation_timing_report(animation_elapsed, timing_model)
        timing["prior_clock_animation_dependency"] = prior_animation_dependency
        timing["depends_on_measured_durations"] |= prior_animation_dependency
        timing["switch_clock_a"] = a.animation_switch_clock.as_dict()
        timing["switch_clock_b"] = b.animation_switch_clock.as_dict()
        timing["explicit_legacy_sensitivity"] = elapsed_clock_model is not None
        if elapsed_clock_model is not None:
            timing["legacy_synthetic_clock_override"] = {
                "extra_ms_per_charge": elapsed_clock_model.extra_ms_per_charge,
                "evidence_basis": elapsed_clock_model.evidence_basis,
                "source_id": elapsed_clock_model.source_id,
            }
        report_events = tuple(events) + ((
            "timing:MEASURED:not_official:owner_footage:"
            f"CHARGED_ANIMATION_DURATION={timing_model.charged_duration_ms}ms:range=9600..10600ms:"
            f"FORM_CHANGE_ANIMATION_DURATION={timing_model.form_change_duration_ms}ms:range=3100..3900ms:"
            f"charges={animation_elapsed.charged_animations}:forms={animation_elapsed.form_changes}:"
            f"prior_clock_animation_dependency={int(prior_animation_dependency)}:"
            "sources=HwKoCakHPrk,IN9bGLpgph4:independent_replay_parity=unverified"
        ,) if timing["depends_on_measured_durations"] else ())
        return BattleRecord(
            winner, reason, turns, a, b, report_events, oracle_assumptions,
            switch_timing_basis=("explicit_" + elapsed_clock_model.evidence_basis
                                 + "_unverified" if elapsed_clock_model is not None
                                 else "owner_MEASURED_animation_durations_not_official"),
            elapsed_real_ms=(elapsed_real_ms if elapsed_clock_model is not None
                             else animation_elapsed.total_ms(timing_model)),
            animation_elapsed=animation_elapsed, timing=timing)

    def advance_animation(delta):
        nonlocal a, b, animation_elapsed, elapsed_real_ms
        def advance(side):
            clock = side.animation_switch_clock.advance(delta)
            if elapsed_clock_model is None:
                return replace(side, animation_switch_clock=clock,
                               switch_clock=projected_switch_turns(clock.remaining_ms))
            # The old explicitly synthetic charge override still uses measured
            # form increments, which it never had a separate parameter for.
            remaining = advance_switch_clock(side.switch_remaining_ms,
                                              delta.form_changes * timing_model.form_change_duration_ms)
            return replace(side, animation_switch_clock=clock, switch_remaining_ms=remaining,
                           switch_clock=projected_switch_turns(remaining))
        a, b = advance(a), advance(b)
        animation_elapsed = animation_elapsed.plus(delta)
        if elapsed_clock_model is not None:
            elapsed_real_ms += delta.form_changes * timing_model.form_change_duration_ms

    # Separate per-observer memories keyed by the publicly visible species ID.
    # Starting or queued moves are not observations. Even arbitrary initial
    # states begin with no knowledge of the opponent's equipped Fast Attack.
    seen_by_a, seen_by_b = {}, {}
    track_public = public_observer is not None or any(
        p.charge in {'catch_guard', 'public_endgame', 'survival', 'counterplay'} or
        p.shield == 'outcome_tree' for p in (policy_a, policy_b))
    history_a = PublicHistory(initial_energy_known_zero=fresh_battle, initial_stages_known_zero=fresh_battle) if track_public else None
    history_b = PublicHistory(initial_energy_known_zero=fresh_battle, initial_stages_known_zero=fresh_battle) if track_public else None
    delayed_a, delayed_b = set(), set()

    def observe_public_states():
        if not track_public:
            return
        for history, opposing in ((history_a, b), (history_b, a)):
            active = opposing.current.combatant
            percent = active.hp * 100 // active.max_hp
            hp_range = (percent, percent if active.hp in (0, active.max_hp) else min(100, percent + 1))
            history.observe_active(active.species_id, active.types, hp_range, len(opposing.remaining), turns)

    observe_public_states()
    if any(p.switch == "revealed_matchup" or p.replacement == "revealed_matchup" for p in (policy_a, policy_b)):
        if any(len({m.combatant.species_id for m in side.members}) != 3 for side in (a, b)):
            raise SpecialMechanicRequired("revealed-move identity requires distinct visible species")

    def lists_a():
        return _phase_allowlists(charge_phases_a, b) if charge_phases_a is not None else charge_allowlists_a

    def lists_b():
        return _phase_allowlists(charge_phases_b, a) if charge_phases_b is not None else charge_allowlists_b

    def view_a():
        return _policy_view(a, b, seen_by_a.get(b.current.combatant.species_id), lists_a(),
                            history_a.snapshot(turns) if history_a else None, public_moves, public_combat,
                            .5 if policy_a.undercharge else 1.0)

    def view_b():
        return _policy_view(b, a, seen_by_b.get(a.current.combatant.species_id), lists_b(),
                            history_b.snapshot(turns) if history_b else None, public_moves, public_combat,
                            .5 if policy_b.undercharge else 1.0)

    # Preserve validation of every configured member even if the battle ends
    # before a view-dependent decision is reached. Subsequent views are built
    # only at actual choice boundaries, not on every fast-move rollout turn.
    for policy, view in ((policy_a, view_a), (policy_b, view_b)):
        if (policy.charge in _CHARGE_VIEW_POLICIES or
                policy.switch in {"revealed_matchup", "counterplay"} or
                policy.replacement in {"typed_pressure", "revealed_matchup"}):
            view()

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
        if public_observer is not None:
            public_observer(name, history_a.snapshot(turns), history_b.snapshot(turns))
        # Observational only. No replay expectation is allowed to affect a decision.
        if phase_observer is not None:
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

    # Resume only at a complete loop boundary, before forced replacements or
    # commands. Immutable sides retain forms, Fast progress and both clocks;
    # mutable histories/controllers/RNG are isolated between sibling rollouts.
    def clone_history(history):
        if history is None:
            return None
        result = copy(history)
        result._members = history._members.copy()  # immutable PublicMember values
        result._events = history._events.copy()    # immutable observations
        return result

    start_iteration = 0
    if _resume_state is not None:
        (a, b, turns, elapsed_real_ms, animation_elapsed, saved_events,
         seen_by_a, seen_by_b, history_a, history_b, delayed_a, delayed_b,
         rng_state, ea, eb, start_iteration, *_) = _resume_state
        events = list(saved_events)
        seen_by_a, seen_by_b = seen_by_a.copy(), seen_by_b.copy()
        history_a, history_b = clone_history(history_a), clone_history(history_b)
        delayed_a, delayed_b = delayed_a.copy(), delayed_b.copy()
        ea, eb = deepcopy(ea), deepcopy(eb)
        if rng is not None:
            rng.setstate(rng_state)
    for iteration in range(start_iteration, max_events):
        checkpoint = None
        if _checkpoint is not None:
            checkpoint = (a, b, turns, elapsed_real_ms, animation_elapsed, tuple(events),
                         seen_by_a.copy(), seen_by_b.copy(), clone_history(history_a), clone_history(history_b),
                         delayed_a.copy(), delayed_b.copy(), rng.getstate() if rng else None,
                         deepcopy(ea), deepcopy(eb), iteration)
            _checkpoint(checkpoint)
        if not a.remaining or not b.remaining:
            winner = "a" if a.remaining else "b" if b.remaining else None
            return record(winner, "faint")
        # Construct both views before either forced choice; otherwise the second
        # chooser would see an unrevealed simultaneous replacement.
        va = view_a() if a.current.combatant.hp <= 0 and policy_a.replacement in {"typed_pressure", "revealed_matchup"} else None
        vb = view_b() if b.current.combatant.hp <= 0 and policy_b.replacement in {"typed_pressure", "revealed_matchup"} else None
        old_a, old_b = a.active, b.active
        before_a, before_b = a, b
        a, b = _forced(a, policy_a, va), _forced(b, policy_b, vb)
        advance_animation(AnimationTime(form_changes=_form_changes(before_a, a) + _form_changes(before_b, b)))
        if a.active != old_a:
            events.append(f"a:forced_swap:{a.active}:turn={turns}")
        if b.active != old_b:
            events.append(f"b:forced_swap:{b.active}:turn={turns}")
        if turns >= max_turns:
            return record(None, "turn_cap")
        phase("ready")
        if state_observer is not None:
            state_observer(a, b, turns)
        allowed_a, allowed_b = lists_a(), lists_b()
        va = view_a() if _needs_command_view(a, policy_a, allowed_a) else None
        vb = view_b() if _needs_command_view(b, policy_b, allowed_b) else None
        key_a = (a.active, va.public_opponent.active_entry) if policy_a.charge in {'catch_guard', 'public_endgame', 'survival'} else None
        key_b = (b.active, vb.public_opponent.active_entry) if policy_b.charge in {'catch_guard', 'public_endgame', 'survival'} else None
        decisions_a, decisions_b = [], []
        ca = (_charged_choice(a, policy_a, va, allowed_a[a.active]
                              if allowed_a is not None else None,
                              catch_delayed=key_a in delayed_a,
                              decision_observer=decisions_a.append)
              if not a.pending_fast else None)
        cb = (_charged_choice(b, policy_b, vb, allowed_b[b.active]
                              if allowed_b is not None else None,
                              catch_delayed=key_b in delayed_b,
                              decision_observer=decisions_b.append)
              if not b.pending_fast else None)
        if _first_charge_choices is not None and iteration == start_iteration:
            ca, cb = _first_charge_choices
        if _charge_tree is not None:
            tree, replay = _charge_tree
            options = [tuple(m for m in side.current.charged
                             if (allowed is None or m.move_id in allowed[side.active])
                             and m.energy_cost <= side.current.combatant.energy)
                       if policy.charge == "charge_lookahead" and not side.pending_fast else ()
                       for side, policy, allowed in ((a, policy_a, allowed_a), (b, policy_b, allowed_b))]
            if any(options):
                horizon = min(max_turns, turns + tree.config.charge_lookahead_turns)
                ca, cb = tree.choose_charges((ca, cb), options,
                                            lambda hook, state, choices: replay(hook, state, choices, horizon))
                for label, moves, choice in zip(("a", "b"), options, (ca, cb)):
                    if moves:
                        name = choice.move_id if choice else "hold"
                        events.append(f"{label}:charge_lookahead:{name}:turn={turns}")
        if checkpoint is not None and (_charge_tree is not None or _first_charge_choices is not None):
            _checkpoint((*checkpoint, (ca, cb)))
        for decisions, memory, key, label in ((decisions_a, delayed_a, key_a, 'a'),
                                               (decisions_b, delayed_b, key_b, 'b')):
            for decision in decisions:
                if decision.catch_delay:
                    memory.add(key)
                charge_mode = (policy_a if label == 'a' else policy_b).charge
                name = ('counterplay' if charge_mode == 'counterplay' else
                        'survival' if charge_mode == 'survival' else 'public_endgame')
                events.append(f'{label}:{name}:turn={turns}:' + decision.event())
        for side, policy, view, choice, key, memory, label in (
                (a, policy_a, va, ca, key_a, delayed_a, 'a'),
                (b, policy_b, vb, cb, key_b, delayed_b, 'b')):
            if (policy.charge == 'catch_guard' and not side.pending_fast and
                    choice is None and choose_banked_charge(view) is not None):
                memory.add(key)
                known = ','.join(str(m.seen_index) for m in view.public_opponent.members
                                 if m.seen_index != view.public_opponent.active_seen_index
                                 and not m.fainted and m.hp_percent_range[1] <= 10)
                events.append(f'{label}:catch_guard_wait:entry={key[1]}:known_catchers={known}:turn={turns}')
        # Input errors affect commands, never game rules or hidden-information views.
        # Pending fast actions preserve a delayed intent across completion boundaries.
        if ea is not None and not a.pending_fast:
            ca = _execute_charge(a, ca, ea, turns)
        if eb is not None and not b.pending_fast:
            cb = _execute_charge(b, cb, eb, turns)
        caught_a = caught_b = False
        before_catch_a, before_catch_b = a, b
        planned_tree = {}
        # Native catches precede CMP and fast initiation. Plan the first incoming
        # charge here only when a stay-policy defender is fast-idle and can swap.
        # Later CMP shield prompts cannot retroactively catch the earlier throw.
        if ca and cb:
            pre_order = cmp_order(a.current.combatant, b.current.combatant, tie_breaker=policy_a.cmp_tie)
        else:
            pre_order = ("b", "a") if cb else ("a", "b")
        first = pre_order[0]
        actor, defender = (a, b) if first == "a" else (b, a)
        defending_policy = policy_b if first == "a" else policy_a
        incoming = ca if first == "a" else cb
        catches = tuple(i for i in defender.remaining if i != defender.active)
        if (incoming and defending_policy.shield == "outcome_tree" and
                defending_policy.switch == "stay" and not defender.pending_fast and
                defender.switch_ready and catches):
            label = "b" if first == "a" else "a"
            incoming, forced_shield, target = _shield_tree_hook(
                _tree_thrower(actor, lists_a() if first == "a" else lists_b(), ea if first == "a" else eb),
                defender, incoming, label, turns,
                view_b() if first == "a" else view_a(), catches)
            planned_tree[first] = forced_shield
            if first == "a":
                ca = incoming
            else:
                cb = incoming
            controller = eb if first == "a" else ea
            if controller is not None and not controller.switch(target, turns):
                target = None
            if target is not None:
                defender = defender.swap(target)
                if first == "a":
                    b, cb, caught_b = defender, None, True
                    if history_a:
                        history_a.observe_voluntary_switch(turns)
                else:
                    a, ca, caught_a = defender, None, True
                    if history_b:
                        history_b.observe_voluntary_switch(turns)
                events.append(f"{label}:tree_catch_attempt:{target}")
        # A catch is a declared attempt at the opponent's chosen throw boundary.
        # The switch changes the target before the committed throw resolves.
        if cb and not a.pending_fast and policy_a.switch == "catch":
            ta = _voluntary_target(a, b, policy_a, policy_b, turns, va, lists_b())
            if ea is not None and not ea.switch(ta, turns):
                ta = None
            if ta is not None:
                a = a.swap(ta)
                if history_b:
                    history_b.observe_voluntary_switch(turns)
                ca = None
                caught_a = True
                events.append(f"a:catch_attempt:{ta}")
        if ca and not b.pending_fast and policy_b.switch == "catch":
            tb = _voluntary_target(b, a, policy_b, policy_a, turns, vb, lists_a())
            if eb is not None and not eb.switch(tb, turns):
                tb = None
            if tb is not None:
                b = b.swap(tb)
                if history_a:
                    history_a.observe_voluntary_switch(turns)
                cb = None
                caught_b = True
                events.append(f"b:catch_attempt:{tb}")
        if caught_a or caught_b:
            advance_animation(AnimationTime(form_changes=
                              _form_changes(before_catch_a, a) + _form_changes(before_catch_b, b)))
            phase("after_catch")
        # Non-oracle swaps are selected from each side's pre-resolution state,
        # independently of whether the opponent chose to throw. Own ready charge
        # still has priority over own voluntary swap under these policy rules.
        ta = (_voluntary_target(a, b, policy_a, policy_b, turns, va, lists_b())
              if ca is None and not a.pending_fast and policy_a.switch != "catch" else None)
        tb = (_voluntary_target(b, a, policy_b, policy_a, turns, vb, lists_a())
              if cb is None and not b.pending_fast and policy_b.switch != "catch" else None)
        if ea is not None and not ea.switch(ta, turns):
            ta = None
        if eb is not None and not eb.switch(tb, turns):
            tb = None
        execution_events()
        before_swap_a, before_swap_b = a, b
        if ta is not None:
            a = a.swap(ta)
            if history_b:
                history_b.observe_voluntary_switch(turns)
            events.append(f"a:swap:{ta}")
        if tb is not None:
            b = b.swap(tb)
            if history_a:
                history_a.observe_voluntary_switch(turns)
            events.append(f"b:swap:{tb}")
        if ta is not None or tb is not None:
            advance_animation(AnimationTime(form_changes=
                              _form_changes(before_swap_a, a) + _form_changes(before_swap_b, b)))
            phase("after_voluntary_swaps")
        if ca or cb:
            # Both sides select an action at the turn boundary. A non-throwing side
            # can begin a fast attack on the opponent's charged turn.
            if ca and not cb and not b.pending_fast and not caught_b and tb is None:
                b = replace(b, pending_fast=_fast(b).turns)
            if cb and not ca and not a.pending_fast and not caught_a and ta is None:
                a = replace(a, pending_fast=_fast(a).turns)
            deferred_a = a.pending_fast > 0 and ca is None
            deferred_b = b.pending_fast > 0 and cb is None
            order = ("a", "b") if ca and not cb else ("b", "a") if cb and not ca else cmp_order(
                a.current.combatant, b.current.combatant, tie_breaker=policy_a.cmp_tie
            )
            resolved_charges = 0
            for who in order:
                if who == "a" and ca and a.current.combatant.hp and b.current.combatant.hp:
                    before_a, before_b = a, b
                    changes = []
                    forced_shield = planned_tree.get("a")
                    if policy_b.shield == "outcome_tree" and "a" not in planned_tree:
                        if _shield_tree_hook is None:
                            raise ValueError("outcome_tree requires the battle replay driver")
                        ca, forced_shield, _ = _shield_tree_hook(
                            _tree_thrower(a, lists_a(), ea), b, ca, "b", turns, view_b())
                    revealed = _current_charge_move(a, ca)
                    a, b, event = _charge(a, b, ca, policy_a, policy_b, rng,
                                          execution_defender=eb, turn=turns, public_stage_observer=lambda x, y: changes.append((x, y)),
                                          defender_view=view_b() if policy_b.shield == "outcome_tree" else None,
                                          forced_shield=forced_shield)
                    events.append("a:" + event + f":turn={turns + 1}")
                    resolved_charges += 1
                    advance_animation(AnimationTime(charged_animations=1, form_changes=
                                                     _form_changes(before_a, a) + _form_changes(before_b, b)))
                    if history_b:
                        history_b.observe_charge(revealed.move_id, revealed.energy_cost, turns)
                    stage_events(history_b, history_a, changes)
                if who == "b" and cb and a.current.combatant.hp and b.current.combatant.hp:
                    before_a, before_b = a, b
                    changes = []
                    forced_shield = planned_tree.get("b")
                    if policy_a.shield == "outcome_tree" and "b" not in planned_tree:
                        if _shield_tree_hook is None:
                            raise ValueError("outcome_tree requires the battle replay driver")
                        cb, forced_shield, _ = _shield_tree_hook(
                            _tree_thrower(b, lists_b(), eb), a, cb, "a", turns, view_a())
                    revealed = _current_charge_move(b, cb)
                    b, a, event = _charge(b, a, cb, policy_b, policy_a, rng,
                                          execution_defender=ea, turn=turns, public_stage_observer=lambda x, y: changes.append((x, y)),
                                          defender_view=view_a() if policy_a.shield == "outcome_tree" else None,
                                          forced_shield=forced_shield)
                    events.append("b:" + event + f":turn={turns + 1}")
                    resolved_charges += 1
                    advance_animation(AnimationTime(charged_animations=1, form_changes=
                                                     _form_changes(before_a, a) + _form_changes(before_b, b)))
                    if history_a:
                        history_a.observe_charge(revealed.move_id, revealed.energy_cost, turns)
                    stage_events(history_a, history_b, changes)
            execution_events()
            phase("after_charged")
            for label, deferred, side, target in (("a", deferred_a, a, b), ("b", deferred_b, b, a)):
                if deferred:
                    outcome = ("cancelled_by_charge_ko:damage=0:energy=0" if not side.current.combatant.hp else
                               "cancelled_target_fainted:damage=0:energy=0" if not target.current.combatant.hp else
                               "resolved_after_charge")
                    events.append(label + ":deferred_fast:" + outcome)
            a = replace(a, pending_fast=(1 if a.current.combatant.hp > 0 else 0)) if deferred_a else a
            b = replace(b, pending_fast=(1 if b.current.combatant.hp > 0 else 0)) if deferred_b else b
            observe_completed_fast()
            before_a, before_b = a, b
            a, b = _fast_completions(a, b)
            advance_animation(AnimationTime(form_changes=_form_changes(before_a, a) + _form_changes(before_b, b)))
            phase("after_fast_resolution")
            # Source turns are an action index, not the animation's wall time.
            # Every in-progress opposing fast is consumed by this charge packet.
            tick_ms = (elapsed_clock_model.elapsed_ms(resolved_charges)
                       if elapsed_clock_model is not None else None)
            a = a.tick(elapsed_ms=tick_ms, clock_elapsed=AnimationTime())
            b = b.tick(elapsed_ms=tick_ms, clock_elapsed=AnimationTime())
            if tick_ms is not None:
                elapsed_real_ms += tick_ms
            turns += 1
            phase("after_tick")
            # The end-of-charge UI exposes a zero-turn switch opportunity.
            # Apply it *after* charged effects, Fast Attack leak/completion
            # and elapsed-turn cooldown, without consuming another turn.
            # Snapshot both views before either post-charge selection resolves.
            va = view_a() if policy_a.switch in {"revealed_matchup", "counterplay"} else None
            vb = view_b() if policy_b.switch in {"revealed_matchup", "counterplay"} else None
            before_swap_a, before_swap_b = a, b
            proposed_a, next_a = _post_charged_switch(a, policy_a, va)
            proposed_b, next_b = _post_charged_switch(b, policy_b, vb)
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
                    history_b.observe_voluntary_switch(turns)
                events.append(f"a:post_charge_swap:{next_a}:turn={turns}")
            if next_b is not None:
                if history_a:
                    history_a.observe_voluntary_switch(turns)
                events.append(f"b:post_charge_swap:{next_b}:turn={turns}")
            advance_animation(AnimationTime(form_changes=
                              _form_changes(before_swap_a, a) + _form_changes(before_swap_b, b)))
            phase("after_post_charge_swap")
            continue
        if ta is None and tb is None:
            phase("after_voluntary_swaps")
        if not a.pending_fast and ta is None:
            a = replace(a, pending_fast=_fast(a).turns)
        if not b.pending_fast and tb is None:
            b = replace(b, pending_fast=_fast(b).turns)
        observe_completed_fast()
        before_a, before_b = a, b
        a, b = _fast_completions(a, b)
        advance_animation(AnimationTime(form_changes=_form_changes(before_a, a) + _form_changes(before_b, b)))
        phase("after_fast_resolution")
        tick_ms = elapsed_clock_model.elapsed_ms() if elapsed_clock_model is not None else None
        a, b = a.tick(elapsed_ms=tick_ms), b.tick(elapsed_ms=tick_ms)
        animation_elapsed = animation_elapsed.plus(AnimationTime(known_ms=PVP_TURN_MS))
        if tick_ms is not None:
            elapsed_real_ms += tick_ms
        turns += 1
        phase("after_tick")
    return record(None, "event_cap")
