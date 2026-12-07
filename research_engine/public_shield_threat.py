"""Publicly credible lethal-charge shield policy for full-team GBL research.

This is a conservative binary *decision rule*, NOT a model of human shield
probabilities or a proof of optimal play. It receives only exact own state,
the publicly observed active opponent and source-wide possible attacks/stats.
It NEVER sees the queued Charged Attack, actual enemy energy, actual enemy
moveset, or unrevealed bench.
"""
from __future__ import annotations

from dataclasses import dataclass

if __package__:
    from .battle_state_core import Combatant, SpecialMechanicRequired, ordinary_damage
    from .public_combat import PublicCombatOptions
else:
    from battle_state_core import Combatant, SpecialMechanicRequired, ordinary_damage
    from public_combat import PublicCombatOptions


@dataclass(frozen=True)
class PublicShieldDecision:
    shield: bool
    reason: str
    energy_range: tuple[int, int] | None = None
    credible_lethal_moves: tuple[str, ...] = ()
    knowledge_status: str = "public_source_envelope_not_opponent_equipment"
    human_probability_used: bool = False

    def event(self) -> str:
        moves = ",".join(self.credible_lethal_moves) or "none"
        energy = ("unknown" if self.energy_range is None else
                  f"{self.energy_range[0]}-{self.energy_range[1]}")
        return f"shield={int(self.shield)}:reason={self.reason}:energy={energy}:lethal={moves}"


def assess_public_shield(view) -> PublicShieldDecision:
    """Shield if *some* publicly possible affordable move could KO our active.

    Calling a bait is allowed when none of the source-consistent affordable
    Charged Attacks could KO this particular member. A possible nuke may still
    be a bait: this policy does not magically know which one the player threw.
    A missing source or contradictory history is unknown, not proof of safety;
    the conservative policy protects when able. No opponent shield usage or
    hypothetical throw probability is used. Special form/dynamic hit handling
    remains an explicitly conservative unknown.
    """
    own = view.own[view.active]
    if view.own_shields == 0:
        return PublicShieldDecision(False, "no_shields")
    if own.hp <= 0:
        return PublicShieldDecision(False, "fainted")
    if own.disguise_intact:
        return PublicShieldDecision(False, "intact_disguise_absorbs_first_charge")
    # Blocking an ordinary incoming charge still costs one HP.
    if own.hp == 1:
        return PublicShieldDecision(False, "shield_chip_would_faint_active")
    if not own.dynamic_form_forecast_supported or not isinstance(own.combatant, Combatant):
        return PublicShieldDecision(True, "unknown_own_defense_or_dynamic_form")
    snapshot, options = view.public_opponent, view.opponent_combat_options
    if (snapshot is None or snapshot.active_seen_index is None or
            not isinstance(options, PublicCombatOptions) or
            view.opponent_types is None):
        return PublicShieldDecision(True, "unknown_opponent_source_or_history")
    public = snapshot.members[snapshot.active_seen_index]
    if (public.fainted or public.species_id != options.species_id or
            public.types != view.opponent_types or
            len(public.fast_moves_seen) > 1 or
            not set(public.fast_moves_seen).issubset(m.move_id for m in options.fast) or
            not set(public.charged_moves_seen).issubset(m.move_id for m in options.charged)):
        return PublicShieldDecision(True, "inconsistent_public_source_or_reveals")
    possible = options.possible_charged(public.charged_moves_seen)
    if possible is None:
        return PublicShieldDecision(True, "inconsistent_public_source_or_reveals")
    energy = public.energy_range
    # Source-wide *upper* attack and public upper Attack stage are not hidden
    # exact stats. This deliberately overincludes possible lethality.
    attacker = Combatant(
        public.species_id, public.types,
        options.attack_range[1], options.defense_range[1],
        options.max_hp_range[1], options.max_hp_range[1],
        attack_stage=public.attack_stage_range[1], shadow=options.shadow,
    )
    credible = []
    for move in possible:
        if move.energy_cost > energy[1]:
            continue  # The experienced opponent could not have this energy yet.
        try:
            damage = ordinary_damage(
                attacker, own.combatant, move,
                mega_move_multiplier=(options.mega_multiplier_range[1]
                                      if move.is_mega_move else None),
            )
        except (SpecialMechanicRequired, ValueError):
            return PublicShieldDecision(True, "unsupported_possible_damage", energy)
        if damage >= own.hp:
            credible.append(move.move_id)
    if credible:
        return PublicShieldDecision(
            True, "credible_lethal_charge_possible", energy,
            tuple(sorted(credible)),
        )
    return PublicShieldDecision(False, "no_affordable_source_charge_can_ko", energy)
