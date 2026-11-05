"""Throw/bank/farm decisions from public, conservative active-matchup bounds.

No opposing build, exact HP/stats/energy, queued action or selected input enters
this module. Bounds are conditional on the visible opponent staying in. They
overinclude source equipment/stat combinations and are not human probabilities.
"""
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from math import ceil
import json

if __package__:
    from .battle_state_core import Combatant, Move, SpecialMechanicRequired, ordinary_damage, _effect_vectors
    from .observable_policy import choose_charge, typed_power
    from .public_combat import PublicCombatOptions
    from .public_battle_history import catch_candidates
else:
    from battle_state_core import Combatant, Move, SpecialMechanicRequired, ordinary_damage, _effect_vectors
    from observable_policy import choose_charge, typed_power
    from public_combat import PublicCombatOptions
    from public_battle_history import catch_candidates

MAX_HORIZON = 128
MAX_STATES = 20000


def _context(view):
    public, options = view.public_opponent, view.opponent_combat_options
    own = view.own[view.active]
    if (public is None or public.active_seen_index is None or
            not isinstance(options, PublicCombatOptions) or
            not own.dynamic_form_forecast_supported or
            not isinstance(own.combatant, Combatant) or view.opponent_types is None):
        return None
    member = public.members[public.active_seen_index]
    if (member.fainted or member.species_id != options.species_id or
            member.types != view.opponent_types or len(member.fast_moves_seen) > 1 or
            not set(member.fast_moves_seen) <= {m.move_id for m in options.fast} or
            not set(member.charged_moves_seen) <= {m.move_id for m in options.charged}):
        return None
    return own, member, options


@dataclass(frozen=True)
class SurvivalForecast:
    horizon_turns: int
    hp_loss_upper: int | None
    own_hp: int
    status: str
    explored_states: int = 0
    cmp_at_return: str = 'unknown'
    conditional_on_visible_opponent_staying: bool = True

    @property
    def survives_bound(self):
        return self.hp_loss_upper is not None and self.hp_loss_upper < self.own_hp


def incoming_forecast(view, horizon_turns, *, protect, returning_charge=True):
    """Upper-bound HP lost while waiting, including a possible losing CMP.

    Enumerate legal fast/charged action sequences over every source Fast Attack
    consistent with reveals, every possible initial fast phase, upper public
    energy, charge costs, shields and possible revealed stage effects. Damage
    uses a source-wide Attack upper bound, not hidden opponent stats. Ignoring
    damage dealt by our fast moves makes this a conservative upper bound.

    State/horizon exhaustion returns UNKNOWN, never a partial safety proof.
    """
    if type(horizon_turns) is not int or horizon_turns < 0 or type(protect) is not bool:
        raise ValueError('Explicit nonnegative survival horizon and shield assumption required')
    own = view.own[view.active]
    def unknown(reason, states=0):
        return SurvivalForecast(horizon_turns, None, own.hp, reason, states)
    context = _context(view)
    if context is None:
        return unknown('unknown_or_conflicting_public_combat_options')
    if horizon_turns > MAX_HORIZON:
        return unknown('horizon_limit')
    own, member, options = context
    attacker = Combatant(options.species_id, view.opponent_types, options.attack_range[1],
                          options.defense_range[1], options.max_hp_range[1], options.max_hp_range[1],
                          shadow=options.shadow)
    defender = own.combatant
    cmp_possible = returning_charge and options.attack_range[1] >= defender.attack
    cmp_basis = ('opponent_may_act_first' if cmp_possible else
                 'own_attack_strictly_higher' if returning_charge else 'farm_finishes_before_return')
    states = 0
    class Exhausted(Exception):
        pass

    @lru_cache(maxsize=None)
    def damage(move, attack_stage, defense_stage):
        return ordinary_damage(replace(attacker, attack_stage=attack_stage),
                               replace(defender, defense_stage=defense_stage), move,
                               mega_move_multiplier=options.mega_multiplier_range[1] if move.is_mega_move else None)

    @lru_cache(maxsize=None)
    def effects(move, attack_stage, defense_stage):
        result = []
        if move.buff_apply_chance < 1:
            result.append((attack_stage, defense_stage))
        if move.buff_apply_chance > 0:
            self_delta, opposing_delta = _effect_vectors(move)
            result.append((max(-4, min(4, attack_stage + self_delta[0])),
                           max(-4, min(4, defense_stage + opposing_delta[1]))))
        return tuple(set(result))

    best = 0
    fast_options = tuple(m for m in options.fast
                         if not member.fast_moves_seen or m.move_id in member.fast_moves_seen)
    try:
        for fast in fast_options:
            @lru_cache(maxsize=None)
            def future(turns, energy, attack_stage, defense_stage, shields, disguise):
                nonlocal states
                states += 1
                if states > MAX_STATES:
                    raise Exhausted
                result = 0
                # At the return boundary our planned throw is ready. Only a
                # possible losing/tied CMP can prevent that throw. Farm-downs
                # already finish at the preceding fast-completion boundary.
                if turns == 0:
                    if cmp_possible:
                        result = max((1 if protect and shields or disguise else damage(m, attack_stage, defense_stage)
                                      for m in options.charged if m.energy_cost <= energy), default=0)
                    return min(own.hp, result)
                if fast.turns <= turns:
                    result = damage(fast, attack_stage, defense_stage) + future(
                        turns - fast.turns, min(100, energy + fast.energy_gain),
                        attack_stage, defense_stage, shields, disguise)
                    if result >= own.hp:
                        return own.hp
                for move in options.charged:
                    if move.energy_cost > energy:
                        continue
                    shield = protect and shields > 0
                    hit = 1 if shield or disguise else damage(move, attack_stage, defense_stage)
                    for next_attack, next_defense in effects(move, attack_stage, defense_stage):
                        if disguise and not shield:
                            next_defense = max(-4, next_defense - 1)
                        result = max(result, hit + future(turns - 1, energy - move.energy_cost,
                                                         next_attack, next_defense, shields - int(shield),
                                                         disguise and shield))
                        if result >= own.hp:
                            return own.hp
                return min(own.hp, result)

            # A fresh opening has no previously queued fast move. Later phases
            # are unknown, rather than copied from the simulator's action queue.
            phases = (0,) if public_fresh_opening(view) else range(fast.turns)
            for pending in phases:
                if pending == 0:
                    value = future(horizon_turns, member.energy_range[1], member.attack_stage_range[1],
                                   defender.defense_stage, view.own_shields, own.disguise_intact)
                elif pending <= horizon_turns:
                    value = damage(fast, member.attack_stage_range[1], defender.defense_stage) + future(
                        horizon_turns - pending, min(100, member.energy_range[1] + fast.energy_gain),
                        member.attack_stage_range[1], defender.defense_stage, view.own_shields, own.disguise_intact)
                else:
                    value = 0
                best = max(best, value)
                if best >= own.hp:
                    return SurvivalForecast(horizon_turns, own.hp, own.hp, 'cannot_exclude_knockout', states, cmp_basis)
    except (Exhausted, RecursionError):
        return unknown('state_limit', states)
    except SpecialMechanicRequired:
        return unknown('unsupported_source_effect', states)
    return SurvivalForecast(horizon_turns, best, own.hp, 'survives_active_stays_bound', states, cmp_basis)


def public_fresh_opening(view):
    public = view.public_opponent
    return (public.turn == 0 and public.active_entry == 1 and 'known_zero' in public.energy_basis and
            all(not m.fast_moves_seen and not m.charged_moves_seen for m in public.members))


@dataclass(frozen=True)
class AttackBounds:
    move_id: str
    damage_range: tuple[int, int]
    opponent_hp_range: tuple[int, int]
    unshielded_knockout_guaranteed: bool
    shields_can_block: bool


def outgoing_bounds(view, move):
    context = _context(view)
    if context is None:
        return None
    own, member, options = context
    hp = (max(1, ceil(options.max_hp_range[0] * member.hp_percent_range[0] / 100)),
          max(1, ceil(options.max_hp_range[1] * member.hp_percent_range[1] / 100)))
    values = []
    for defense, stage in ((options.defense_range[1], member.defense_stage_range[1]),
                           (options.defense_range[0], member.defense_stage_range[0])):
        target = Combatant(options.species_id, view.opponent_types, options.attack_range[1],
                           defense, options.max_hp_range[1], options.max_hp_range[1],
                           defense_stage=stage, shadow=options.shadow)
        values.append(ordinary_damage(own.combatant, target, move,
            charge_multiplier=own.charge_multiplier if move.is_charged else 1.0,
            mega_move_multiplier=own.mega_move_multiplier if move.is_mega_move else None))
    if move.is_charged and view.opponent_disguise_intact:
        values = [1, 1]
    return AttackBounds(move.move_id, tuple(values), hp, values[0] >= hp[1],
                        bool(move.is_charged and view.opponent_shields))


@dataclass(frozen=True)
class SurvivalDecision:
    move: Move | None
    reason: str
    target_move_id: str | None
    forecasts: tuple[tuple[str, SurvivalForecast], ...]
    attacks: tuple[AttackBounds, ...]
    catch_delay: bool = False

    def event(self):
        return json.dumps(dict(schema_version=1, action='charged' if self.move else 'fast', reason=self.reason,
            move_id=self.move.move_id if self.move else None, target_move_id=self.target_move_id,
            forecasts={role: asdict(value) for role, value in self.forecasts}, attacks=[asdict(a) for a in self.attacks],
            catch_delay=self.catch_delay, active_stays_assumption=True), sort_keys=True, separators=(',', ':'))


def analyze_survival(view, *, protect, already_delayed=False):
    """Compare ready throws, a complete coverage wait and a fast-only finish.

    This is a receding, bounded active-matchup policy, not optimal team play.
    Unknown forecasts prefer an available throw over an unproved wait. Every
    tested alternative remains in the decision event, including negative reads.
    """
    own = view.own[view.active]
    ready = tuple(m for m in own.charged if m.energy_cost <= own.energy)
    reachable = tuple(m for m in own.charged if m.energy_cost <= 100 and
                      (m.energy_cost <= own.energy or own.fast.energy_gain > 0))
    context = _context(view)
    if context is None:
        return SurvivalDecision(choose_charge(view), 'unknown_public_damage_use_ready_baseline', None, (), ())
    attacks = tuple(outgoing_bounds(view, move) for move in (*own.charged, own.fast))
    by_id = {row.move_id: row for row in attacks}
    target = (min(reachable, key=lambda m: (m.energy_cost, m.move_id))
              if view.opponent_shields or view.opponent_disguise_intact else
              max(reachable, key=lambda m: (typed_power(own, m, view.opponent_types) / m.energy_cost,
                                           typed_power(own, m, view.opponent_types), -m.energy_cost, m.move_id))) if reachable else None
    forecasts = []
    def decision(move, reason, delay=False):
        return SurvivalDecision(move, reason, target.move_id if target else None,
                                tuple(forecasts), attacks, delay)
    def forecast(role, turns, *, returning_charge=True):
        value = incoming_forecast(view, turns, protect=protect, returning_charge=returning_charge)
        forecasts.append((role, value))
        return value

    # Saving energy with a fast-only finish is justified only if even the
    # conservative outgoing lower damage finishes the public HP upper bound
    # and the incoming bound survives that whole wait.
    fast = by_id[own.fast.move_id]
    farm_moves = ceil(fast.opponent_hp_range[1] / fast.damage_range[0])
    farm_turns = farm_moves * own.fast.turns
    # Never replace a ready KO with a long farm: compare a one-fast finish or
    # a finish before the desired charged target could become affordable.
    bank_turns = (ceil(max(0, target.energy_cost - own.energy) / own.fast.energy_gain) * own.fast.turns
                  if target and own.fast.energy_gain else 0)
    if farm_turns <= max(own.fast.turns, bank_turns):
        if forecast('farm', farm_turns, returning_charge=False).survives_bound:
            return decision(None, 'survivable_guaranteed_fast_finish')
    ko = [move for move in ready if by_id[move.move_id].unshielded_knockout_guaranteed
          and not view.opponent_shields]
    if ko:
        return decision(min(ko, key=lambda m: (m.energy_cost, m.move_id)), 'ready_knockout')
    if target is None:
        return decision(None, 'no_reachable_charged_target')
    if target.energy_cost > own.energy:
        survival = forecast('bank', bank_turns)
        if survival.survives_bound:
            return decision(None, 'survivable_coverage_bank')
        if not ready:
            return decision(None, 'no_ready_throw_under_threat')
        if view.opponent_shields or view.opponent_disguise_intact:
            move = min(ready, key=lambda m: (m.energy_cost, m.move_id))
        else:
            move = max(ready, key=lambda m: (by_id[m.move_id].damage_range[0], -m.energy_cost, m.move_id))
        return decision(move, 'throw_before_unsafe_or_unknown_bank')
    if (not already_delayed and catch_candidates(view.public_opponent) and
            view.public_opponent.switch_remaining_range == (0, 0) and
            own.energy + own.fast.energy_gain < 100):
        if forecast('catch_delay', own.fast.turns).survives_bound:
            return decision(None, 'survivable_one_fast_catch_delay', True)
    return decision(target, 'ready_coverage_throw')
