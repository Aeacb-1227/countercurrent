"""Pinned source-to-simulation inventory.

This module classifies the checked-in Game Master and names boundaries that
this pass could not verify. It does not fetch a newer source, certify cup
legality, or mark any battle eligible for strategic ranking.
"""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path


_ROOT = Path(__file__).resolve().parent.parent
GAMMASTER_PATH = _ROOT / "data" / "pvpoke" / "gamemaster.json"
REVIEW_PATH = _ROOT / "data" / "pvpoke" / "review-2026-10-31.json"
PREDECESSOR_REVIEW_PATH = _ROOT / "data" / "pvpoke" / "review-2026-10-12.json"
CPM_PATH = _ROOT / "data" / "reference" / "cpms_pvpoke.json"

# Files that carry a derived value from the pinned source into a battle.
# Catalog inventory is not evaluated coverage; this is the dependency chain.
DEPENDENCY_CHAIN = (
    {"from": "data/pvpoke/gamemaster.json",
     "to": "countercurrent.catalog.Catalog",
     "carries": "species, moves, cups, settings, release flags"},
    {"from": "data/pvpoke/review-2026-10-31.json",
     "to": "data/pvpoke/gamemaster.json",
     "carries": "reviewed promotion checksum and upstream commit"},
    {"from": "data/pvpoke/review-2026-10-12.json",
     "to": "data/pvpoke/review-2026-10-31.json",
     "carries": "predecessor Zoroark promotion checksum"},
    {"from": "data/reference/cpms_pvpoke.json",
     "to": "countercurrent.catalog.battle_stats",
     "carries": "half-level CP multipliers"},
    {"from": "countercurrent.catalog.battle_stats",
     "to": "research_engine.battle_state_core.Combatant",
     "carries": "unshadowed attack, defense, and HP"},
    {"from": "research_engine.pinned_pvpoke_scalars",
     "to": "research_engine.battle_state_core.ordinary_damage",
     "carries": "STAB, type multipliers, PvP bonus, shadow, Mega bonus"},
    {"from": "research_engine.pinned_pvpoke_scalars",
     "to": "research_engine.live_battle_data_adapter",
     "carries": "the same STAB and shadow scalars used for static features"},
    {"from": "research_engine.battle_state_core.ordinary_damage",
     "to": "research_engine.ordinary_team_battle.run_battle",
     "carries": "integer fast and charged damage"},
    {"from": "research_engine.ordinary_team_battle.run_battle",
     "to": "research_engine.phase_trace_parity.capture_phase",
     "carries": "HP, energy, stages, shields, clocks, pending fast"},
)

# Kept explicit so a later change cannot relabel these as settled.
UNVERIFIED_BOUNDARIES = (
    {"id": "live_2026_replay_traces",
     "blocks": ("29", "67"),
     "reason": (
         "No permissioned, dated, real-game turn and action recording is in "
         "this repository. Passing synthetic tests, or agreeing with PvPoke, "
         "does not close independent replay parity.")},
    {"id": "post_charge_swap_while_own_fast_pending",
     "blocks": ("29",),
     "reason": (
         "The July 2026 rules require a zero-turn swap at the end of a "
         "Charged Attack sequence and allow a Fast Attack to start on the "
         "Charged Attack turn. They do not say whether a still-pending Fast "
         "Attack blocks that swap. The engine abstains.")},
    {"id": "charge_ko_suppresses_finishing_fast",
     "blocks": ("29",),
     "reason": (
         "If a Charged Attack faints the Pokémon whose Fast Attack would "
         "finish in that sequence, the engine does not apply the Fast Attack. "
         "The published leak sentence does not explicitly cover a fainted "
         "attacker.")},
    {"id": "switch_cooldown_length",
     "blocks": ("29",),
     "reason": (
         "The 2026 announcement states that a quick swap costs one turn and "
         "that forced and end-of-charge swaps cost zero. It does not restate "
         "the cooldown length. The engine keeps its existing 90-turn clock.")},
    {"id": "stage_reset_on_switch",
     "blocks": ("29",),
     "reason": (
         "Switching out clears attack and defense stages in this engine. The "
         "2026 announcement does not restate that rule, and no reviewed "
         "recording in this repository confirms it.")},
    {"id": "cmp_not_in_2026_announcement",
     "blocks": ("29",),
     "reason": (
         "Simultaneous Charged Attacks use the pinned PvPoke underlying-Attack "
         "order, with an explicit tie branch. The 2026 announcement does not "
         "state CMP, and no independent recording is checked in.")},
    {"id": "exceptional_forms_and_third_slot",
     "blocks": ("29", "67"),
     "reason": (
         "Ordinary third charged slots, Transform, Struggle-as-fast, and "
         "percent-HP moves are rejected or routed aside. Aegislash, Mimikyu, "
         "Morpeko, Cramorant, and Smeargle are not live-replay certified. "
         "Mega extra attacks use only the pinned PvPoke bonus table.")},
    {"id": "pvpoke_calculate_cp_omits_minimum_10",
     "blocks": ("67",),
     "reason": (
         "Catalog and the adapter clamp CP to at least 10. Pinned Pokemon.js "
         "calculateCP does not. Checked-in reference spreads sit above 10, so "
         "the clamp is not confirmed against a live sub-10 CP display.")},
    {"id": "bool_isMegaMove_not_a_demonstrated_defect",
     "blocks": ("67",),
     "reason": (
         "Move.from_gm rejects a present nonboolean isMegaMove before the "
         "final bool() call. That historical claim remains unproven.")},
    {"id": "no_new_gamemaster_promotion",
     "blocks": ("67",),
     "reason": (
         "The fact-chain pass audited the then-checked-in 2026-10-12 snapshot "
         "and did not itself promote newer source. Issue #41 remains that "
         "Zoroark record. A later reviewed promotion, "
         "data/pvpoke/review-2026-10-31.json, is now the checked-in Game "
         "Master. That promotion is not live-game certification.")},
)


def _ordinary_fast(move: dict) -> bool:
    return (move.get("energy", 0) == 0 and move.get("energyGain", 0) > 0
            and type(move.get("turns")) is int and 1 <= move["turns"] <= 5
            and not move.get("damageMethod")
            and not move.get("buffApplyChance")
            and not move.get("buffs") and not move.get("buffsSelf")
            and not move.get("buffsOpponent"))


def _ordinary_charged(move: dict) -> bool:
    return (move.get("energy", 0) > 0 and move.get("energyGain", 0) == 0
            and not move.get("damageMethod"))


def load_pinned_gamemaster(path: Path = GAMMASTER_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def slot_census(raw: dict | None = None) -> dict:
    """Classify every source move slot without treating source presence as legality."""
    raw = load_pinned_gamemaster() if raw is None else raw
    moves = {move["moveId"]: move for move in raw["moves"]}
    exceptional_fast = []
    ordinary_fast_ids = []
    fast_with_buffs = []
    examples: dict[int, str] = {}
    bad_charged = []
    extra_mega = []
    extra_other = []
    for move in raw["moves"]:
        if _ordinary_fast(move):
            ordinary_fast_ids.append(move["moveId"])
            examples.setdefault(move["turns"], move["moveId"])
        elif move.get("energyGain", 0) > 0 and move.get("energy", 0) == 0:
            fast_with_buffs.append(move["moveId"])
    for species in raw["pokemon"]:
        sid = species["speciesId"]
        for move_id in species.get("fastMoves", []):
            move = moves[move_id]
            if not _ordinary_fast(move):
                exceptional_fast.append({
                    "species_id": sid, "move_id": move_id,
                    "energy": move.get("energy", 0),
                    "energy_gain": move.get("energyGain", 0),
                    "turns": move.get("turns"),
                    "damage_method": move.get("damageMethod"),
                })
        for move_id in species.get("chargedMoves", []):
            if not _ordinary_charged(moves[move_id]):
                bad_charged.append({"species_id": sid, "move_id": move_id})
        for move_id in species.get("extraChargedMoves", []):
            move = moves[move_id]
            row = {"species_id": sid, "move_id": move_id,
                   "is_mega_move": move.get("isMegaMove") is True,
                   "damage_method": move.get("damageMethod")}
            if row["is_mega_move"] and _ordinary_charged(move):
                extra_mega.append(row)
            else:
                extra_other.append(row)
    return {
        "species_count": len(raw["pokemon"]),
        "move_count": len(raw["moves"]),
        "settings": dict(raw["settings"]),
        "timestamp": raw.get("timestamp"),
        "sha256": sha256(GAMMASTER_PATH.read_bytes()).hexdigest(),
        "ordinary_fast_count": len(ordinary_fast_ids),
        "fast_turns_present": tuple(sorted(examples)),
        "fast_example_by_turns": dict(sorted(examples.items())),
        "ordinary_fast_with_buffs": tuple(fast_with_buffs),
        "exceptional_fast_slots": tuple(exceptional_fast),
        "nonordinary_charged_slots": tuple(bad_charged),
        "extra_mega_slots": tuple(extra_mega),
        "extra_non_mega_slots": tuple(extra_other),
    }


def dependency_files_exist() -> tuple[str, ...]:
    missing = []
    for edge in DEPENDENCY_CHAIN:
        for key in ("from", "to"):
            relative = edge[key]
            if relative.endswith(".json") and not (_ROOT / relative).is_file():
                missing.append(relative)
    for relative in (
            "countercurrent/catalog.py",
            "research_engine/battle_state_core.py",
            "research_engine/pinned_pvpoke_scalars.py",
            "research_engine/live_battle_data_adapter.py",
            "research_engine/ordinary_team_battle.py",
            "research_engine/phase_trace_parity.py",
            "data/reference/cpms_pvpoke.json",
    ):
        if not (_ROOT / relative).is_file():
            missing.append(relative)
    return tuple(missing)
