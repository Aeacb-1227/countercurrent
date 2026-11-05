"""State-aware handlers for current Great League special-mechanic species.

These handlers mirror the current PvPoke 2026 behavior that cannot be represented by an ordinary
static species/form/moveset record. They expose deterministic state transitions; battle policy and
opponent decisions remain outside this module.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import floor
from typing import Dict, Iterable, Mapping, Optional, Sequence, Set, Tuple


# ---------- Aegislash ----------

@dataclass(frozen=True)
class AegislashFormStats:
    shield_attack: float
    shield_defense: float
    blade_attack: float
    blade_defense: float


@dataclass(frozen=True)
class AegislashState:
    form: str = "shield"  # shield / blade


class AegislashHandler:
    SHIELD_FAST_IDS = {"AEGISLASH_CHARGE_PSYCHO_CUT", "AEGISLASH_CHARGE_AIR_SLASH"}

    def __init__(self, stats: AegislashFormStats):
        self.stats = stats

    def cmp_attack(self, state: AegislashState) -> float:
        # CMP is determined before useMove's activate_charged form transition.
        return self.stats.shield_attack if state.form == "shield" else self.stats.blade_attack

    def charged_damage_attack(self, state: AegislashState) -> float:
        # PvPoke explicitly uses Blade-form Attack for a charged attack initiated from Shield.
        return self.stats.blade_attack

    def active_defense(self, state: AegislashState) -> float:
        return self.stats.shield_defense if state.form == "shield" else self.stats.blade_defense

    def shield_fast_result(self, state: AegislashState, fast_move_id: str) -> Optional[Tuple[int, int]]:
        if state.form == "shield" and fast_move_id in self.SHIELD_FAST_IDS:
            return (1, 6)  # damage, energy gain
        return None

    def before_own_charged(self, state: AegislashState) -> AegislashState:
        return AegislashState("blade") if state.form == "shield" else state

    def on_actual_shield(self, state: AegislashState) -> AegislashState:
        return AegislashState("shield") if state.form == "blade" else state

    def on_switch_out(self, state: AegislashState) -> AegislashState:
        return AegislashState("shield")


# ---------- Mimikyu ----------

@dataclass(frozen=True)
class MimikyuState:
    busted: bool = False
    native_defense_stage: int = 0


@dataclass(frozen=True)
class MimikyuProtection:
    new_state: MimikyuState
    protected: bool
    forced_damage: Optional[int]


class MimikyuHandler:
    def on_incoming_charged(self, state: MimikyuState, *, actual_shield_used: bool, instant: bool) -> MimikyuProtection:
        if state.busted or actual_shield_used or instant:
            return MimikyuProtection(state, False, None)
        # Disguise copies shield-like damage protection, then changes to Busted. Busted's
        # nativeStatBuffs [0,-1] adds one Defense debuff and persists through switching.
        return MimikyuProtection(MimikyuState(True, max(-4, state.native_defense_stage - 1)), True, 1)

    def on_switch_out(self, state: MimikyuState) -> MimikyuState:
        return state  # resetOnSwitch=false


# ---------- Cramorant ----------

@dataclass(frozen=True)
class CramorantState:
    form: str = "base"  # base / gulping / gorging


@dataclass(frozen=True)
class GulpMissileEvent:
    move_id: str
    damage: int
    opponent_attack_delta: int = 0
    opponent_defense_delta: int = 0
    ignores_faint: bool = True
    instant: bool = True


class CramorantHandler:
    ARM_MOVES = {"SURF", "DIVE"}
    GULPING_MOVE = "GULP_MISSILE_ARROKUDA"
    GORGING_MOVE = "GULP_MISSILE_PIKACHU"

    def after_own_charged(self, state: CramorantState, move_id: str, hp_fraction: float) -> CramorantState:
        if state.form == "base" and move_id in self.ARM_MOVES:
            return CramorantState("gulping" if hp_fraction > 0.5 else "gorging")
        if state.form == "gulping" and move_id == self.GULPING_MOVE:
            return CramorantState("base")
        if state.form == "gorging" and move_id == self.GORGING_MOVE:
            return CramorantState("base")
        return state

    def on_incoming_charged(
        self,
        state: CramorantState,
        *,
        actual_shield_used: bool,
        incoming_instant: bool,
        attacker_max_hp: int,
    ) -> Tuple[CramorantState, Optional[GulpMissileEvent]]:
        if state.form not in {"gulping", "gorging"} or actual_shield_used or incoming_instant:
            return state, None
        damage = floor(0.15 * attacker_max_hp) + 1
        if state.form == "gulping":
            event = GulpMissileEvent(self.GULPING_MOVE, damage, opponent_defense_delta=-1)
        else:
            event = GulpMissileEvent(self.GORGING_MOVE, damage, opponent_attack_delta=-2)
        # The instant Gulp Missile itself changes Cramorant back to base.
        return CramorantState("base"), event

    def on_switch_out(self, state: CramorantState) -> CramorantState:
        return CramorantState("base")


# ---------- Morpeko ----------

@dataclass(frozen=True)
class MorpekoState:
    form: str = "full_belly"  # full_belly / hangry


class MorpekoHandler:
    def aura_wheel_move_id(self, state: MorpekoState) -> str:
        return "AURA_WHEEL_ELECTRIC" if state.form == "full_belly" else "AURA_WHEEL_DARK"

    def after_own_charged(self, state: MorpekoState) -> MorpekoState:
        return MorpekoState("hangry" if state.form == "full_belly" else "full_belly")

    def on_switch_out(self, state: MorpekoState) -> MorpekoState:
        return MorpekoState("full_belly")


# ---------- Minior ----------

@dataclass(frozen=True)
class MiniorFormStats:
    core_attack: float
    core_defense: float
    meteor_attack: float
    meteor_defense: float


@dataclass(frozen=True)
class MiniorState:
    form: str = "meteor"

    def __post_init__(self):
        if self.form not in {"meteor", "core"}:
            raise ValueError("Minior form must be meteor or core")


class MiniorHandler:
    def after_damage(self, state: MiniorState, hp: int, max_hp: int) -> MiniorState:
        # The pinned source uses a strict < 50% threshold and requires survival.
        # Once the shell breaks it stays broken, including across switches.
        if state.form == "meteor" and 0 < hp * 2 < max_hp:
            return MiniorState("core")
        return state


# ---------- Smeargle ----------

@dataclass(frozen=True)
class SmeargleCopyPair:
    fast_move: str
    charged_move: str
    source_species_ids: Tuple[str, ...]


def derive_smeargle_copy_pairs(
    pokemon: Sequence[Mapping],
    smeargle_entry: Mapping,
    *,
    released_only: bool = True,
) -> Tuple[SmeargleCopyPair, ...]:
    """Derive source-supported Snapshot pairs instead of Cartesian-producting Smeargle's union pool.

    Smeargle copies the fast+charged moves actually present on one source Pokemon. Its Game Master
    pools are broad unions, so treating every Smeargle fast move as freely combinable with every
    charged move creates impossible/specimen-unverified combinations.
    """
    allowed_fast = set(smeargle_entry.get("fastMoves", []))
    allowed_charged = set(smeargle_entry.get("chargedMoves", []))
    pair_sources: Dict[Tuple[str,str], Set[str]] = {}
    for p in pokemon:
        sid = p.get("speciesId")
        if not sid or sid == smeargle_entry.get("speciesId"):
            continue
        if released_only and not p.get("released"):
            continue
        fasts = allowed_fast.intersection(p.get("fastMoves", []))
        charged = allowed_charged.intersection(p.get("chargedMoves", []))
        for f in fasts:
            for c in charged:
                pair_sources.setdefault((f,c), set()).add(sid)
    return tuple(
        SmeargleCopyPair(f,c,tuple(sorted(srcs)))
        for (f,c),srcs in sorted(pair_sources.items())
    )
