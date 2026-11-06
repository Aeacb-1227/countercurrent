"""Public-only, opt-in teamwide shield opportunity-cost hypothesis.

This is a bounded reserve-handoff criterion, not a solved 3v3 tree or a human
shield probability. It never reads the actual queued Charged Attack, hidden
opponent moveset, hidden backline, exact opponent energy or IVs.
"""
from __future__ import annotations

from dataclasses import replace

if __package__:
    from .battle_state_core import Combatant, SpecialMechanicRequired, ordinary_damage, type_effectiveness
    from .observable_policy import typed_power
    from .public_combat import PublicCombatOptions
    from .public_shield_threat import assess_public_shield
else:
    from battle_state_core import Combatant, SpecialMechanicRequired, ordinary_damage, type_effectiveness
    from observable_policy import typed_power
    from public_combat import PublicCombatOptions
    from public_shield_threat import assess_public_shield


def assess_team_reserve_shield(view):
    """Call a possible KO only if a strictly stronger public reserve is available.

    Unlike a "last-shield-only" rule, this can preserve BOTH shields at the
    first threatening Charged Attack. It requires: no ready active charge;
    a healthier living bench with reachable charge; no worse fast-type defense;
    at least as much observable active-matchup fast pressure; and enough bench
    HP to survive ANY currently affordable source-possible opposing charge
    followed by the observed fast hit, both at conservative upper damage.

    This only checks the currently visible opponent. The unseen backline,
    counter-switch, future throws, team shields and weather of human reactions
    remain unresolved; therefore this rule must be tested as an alternative
    finite policy, never asserted as an optimal sacrifice.
    """
    base = assess_public_shield(view)
    if not base.shield or base.reason != "credible_lethal_charge_possible":
        return base
    active = view.own[view.active]
    # Even a blocked Charged Attack inflicts one HP of chip.
    if active.hp == 1:
        return replace(base, shield=False, reason="shield_chip_would_faint_active")
    if (view.opponent_fast_type is None or view.opponent_types is None or
            any(move.energy_cost <= active.energy for move in active.charged) or
            not active.dynamic_form_forecast_supported):
        return base
    history, options = view.public_opponent, view.opponent_combat_options
    if (history is None or history.active_seen_index is None or
            not isinstance(options, PublicCombatOptions)):
        return base
    public = history.members[history.active_seen_index]
    observed_fast = tuple(move for move in options.fast
                          if move.move_id in public.fast_moves_seen)
    if (len(public.fast_moves_seen) != 1 or len(observed_fast) != 1 or
            observed_fast[0].move_type != view.opponent_fast_type):
        return base

    possible = tuple(move for move in options.charged
                     if move.energy_cost <= public.energy_range[1])
    # This first increment cannot value stat-changing charge moves correctly.
    # Reject, rather than silently assume that an unshielded debuff has no cost.
    if any(move.buff_apply_chance > 0 and (
            move.buffs != (0, 0) or move.buffs_self != (0, 0) or
            move.buffs_opponent != (0, 0)) for move in possible):
        return base
    attacker = Combatant(
        public.species_id, public.types,
        options.attack_range[1], options.defense_range[1],
        options.max_hp_range[1], options.max_hp_range[1],
        attack_stage=public.attack_stage_range[1], shadow=options.shadow,
    )
    active_pressure = typed_power(active, active.fast, view.opponent_types) / active.fast.turns
    active_fast_risk = type_effectiveness(view.opponent_fast_type, active.types)
    for index, reserve in enumerate(view.own):
        if index == view.active or reserve.hp <= 1 or reserve.hp <= 0:
            continue
        if (not reserve.dynamic_form_forecast_supported or
                not isinstance(reserve.combatant, Combatant) or
                reserve.hp * active.max_hp <= active.hp * reserve.max_hp or
                not any(move.energy_cost <= reserve.energy or
                        (move.energy_cost <= 100 and reserve.fast.energy_gain > 0)
                        for move in reserve.charged) or
                type_effectiveness(view.opponent_fast_type, reserve.types) > active_fast_risk or
                typed_power(reserve, reserve.fast, view.opponent_types) / reserve.fast.turns < active_pressure):
            continue
        try:
            followup_fast = ordinary_damage(attacker, reserve.combatant, observed_fast[0])
            biggest_charge = max((ordinary_damage(
                attacker, reserve.combatant, move,
                mega_move_multiplier=(options.mega_multiplier_range[1]
                                      if move.is_mega_move else None))
                for move in possible), default=0)
        except (SpecialMechanicRequired, ValueError):
            return base
        if biggest_charge + followup_fast < reserve.hp:
            return replace(base, shield=False,
                           reason="dominant_reserve_survives_public_threat")
    return base
