"""Practical storage comparisons from WinCon duels, breakpoints, bulkpoints and CMP.

Stat product is not the decision rule. Species viability uses a generic ideal
STAB kit so a missing moveset cannot hide a bulky or otherwise usable body.
Results are cached by species, stat line, kit, league and meta panel.
"""
from __future__ import annotations

from itertools import product
from pathlib import Path
import json

from research_engine.battle_state_core import Move, ordinary_damage, Combatant

from .catalog import battle_stats, best_legal_level
from .shield_duel import duel, make_fighter

CAP_KEY = {500: "cp500", 1500: "cp1500", 2500: "cp2500", None: "cp10000"}
CORE_PATH = Path(__file__).resolve().parents[1] / "data/reference/storage_meta_core.json"


def _move(catalog, move_id):
    return Move.from_gm(catalog.moves[move_id])


def load_core_meta(path=CORE_PATH):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("schema_version") != 1:
        raise ValueError("Unknown storage core meta schema")
    return payload


def _ordinary_move_ids(catalog):
    counts = {}
    for record in catalog.species.values():
        if "mega" in (record.get("tags") or ()):
            continue
        for move_id in list(record.get("fastMoves") or ()) + list(record.get("chargedMoves") or ()):
            counts[move_id] = counts.get(move_id, 0) + 1
    return {move_id for move_id, count in counts.items() if count >= 4}


def ideal_stab_kit(catalog, species_id):
    """Generic ideal STAB kit from ordinary catalog moves of the species' types.

    Current learnset is ignored so a plausible future buff can still show that
    the body is usable. Exclusive signatures, Hidden Power and Splash are skipped.
    """
    species = catalog.species[species_id]
    types = {kind for kind in species.get("types") or () if kind and kind != "none"}
    ordinary = _ordinary_move_ids(catalog)
    fasts = []
    chargeds = []
    for move_id, move in catalog.moves.items():
        if move_id not in ordinary or move.get("type") not in types:
            continue
        if move_id.startswith("HIDDEN_POWER") or move_id == "SPLASH":
            continue
        if (move.get("archetype") or "") == "Low Quality":
            continue
        if move.get("energyGain"):
            turns = max(1, int(move.get("turns") or 1))
            fasts.append(((move.get("energyGain") or 0) / turns + (move.get("power") or 0) / turns, move_id))
        elif move.get("energy"):
            energy = max(1, int(move.get("energy") or 50))
            chargeds.append(((move.get("power") or 0) / energy, move_id))
    if not fasts:
        fasts = [((catalog.moves[move_id].get("energyGain") or 0), move_id)
                 for move_id in species.get("fastMoves") or () if move_id in catalog.moves]
    if not chargeds:
        chargeds = [((catalog.moves[move_id].get("power") or 0), move_id)
                    for move_id in species.get("chargedMoves") or () if move_id in catalog.moves]
    fasts.sort(reverse=True)
    chargeds.sort(reverse=True)
    fast = fasts[0][1] if fasts else None
    charged = [move_id for _, move_id in chargeds[:2]]
    if fast and len(charged) == 1:
        charged.append(charged[0])
    return fast, charged


def meta_panel(catalog, rankings, league_id, *, mega=False, top_n=8, cups=(), core_ids=()):
    formats = []
    if mega:
        formats.append({"great": "great-mega", "ultra": "ultra-mega", "master": "master-mega"}[league_id])
    else:
        formats.append({"great": "great", "ultra": "ultra", "master": "master", "little": "little"}[league_id])
    # Cups are supporting Great League evidence only. They do not change the
    # practical panel or create a separate keep reason.
    _ = cups
    seen = []
    rows = []
    wanted = [sid for sid in core_ids if sid in catalog.species]
    for sid in wanted:
        row = None
        for fmt in formats:
            row = next((item for item in (rankings.get("formats", {}).get(fmt) or {}).get("rows") or ()
                        if item["species_id"] == sid and item.get("fast_move") and item.get("charged_moves")), None)
            if row:
                break
        if row is None:
            fast, charged = ideal_stab_kit(catalog, sid)
            if not fast or len(charged) < 1:
                continue
            row = {"species_id": sid, "fast_move": fast, "charged_moves": charged, "rank": 0}
        if sid not in seen:
            seen.append(sid)
            rows.append(row)
        if len(rows) >= top_n:
            return rows
    for fmt in formats:
        block = rankings.get("formats", {}).get(fmt) or {}
        for row in block.get("rows") or ():
            sid = row["species_id"]
            if sid in seen or sid not in catalog.species:
                continue
            if not row.get("fast_move") or not row.get("charged_moves"):
                continue
            seen.append(sid)
            rows.append(row)
            if len(rows) >= top_n:
                return rows
    return rows


def opponent_stats(catalog, cpms, species_id, cap):
    species = catalog.species[species_id]
    key = CAP_KEY[cap]
    ref = (species.get("defaultIVs") or {}).get(key)
    ivs = tuple(ref[1:]) if isinstance(ref, list) and len(ref) == 4 else (0, 15, 15)
    if cap is None:
        return battle_stats(species, ivs if max(ivs) == 15 else (15, 15, 15), 50, cpms)
    return best_legal_level(species, ivs, cpms, cp_cap=cap, max_level=50)


def fighter_from(catalog, stats, fast, charged, shadow):
    moves = [_move(catalog, fast), *(_move(catalog, move) for move in charged if move and move != "none")]
    if len(moves) < 2:
        return None
    species = catalog.species[stats.species_id]
    try:
        return make_fighter(stats.species_id, species["types"], stats.attack, stats.defense, stats.hp,
                            shadow, moves[0], tuple(moves[1:]))
    except Exception:
        return None


def _combatant(stats, species, shadow):
    return Combatant(stats.species_id, tuple(t for t in species["types"] if t != "none"),
                     stats.attack, stats.defense, stats.hp, stats.hp, shadow=shadow)


class PracticalMeta:
    def __init__(self, catalog, cpms, rankings, rules, cups=()):
        self.catalog = catalog
        self.cpms = cpms
        self.rankings = rankings
        self.rules = rules
        self.cups = tuple(cups)
        self.core = load_core_meta()
        self.core_n = int(rules.get("core_meta_n", self.core.get("core_n", 18)))
        self.wide_n = int(rules.get("wide_meta_n", self.core.get("wide_n", 36)))
        self.top_n = int(rules.get("meta_top_n", self.core_n))
        self.shields = tuple(rules.get("shield_scenarios") or (0, 1, 2))
        self._panels = {}
        self._opponents = {}
        self._kits = {}
        self._viability = {}
        self.cache = {}

    def kit(self, species_id):
        if species_id not in self._kits:
            self._kits[species_id] = ideal_stab_kit(self.catalog, species_id)
        return self._kits[species_id]

    def panel(self, league_id, mega=False, *, wide=False):
        key = (league_id, mega, wide)
        if key not in self._panels:
            core_ids = (self.core.get("formats") or {}).get(league_id) or ()
            top_n = self.wide_n if wide else self.core_n
            self._panels[key] = meta_panel(
                self.catalog, self.rankings, league_id, mega=mega, top_n=top_n,
                cups=self.cups, core_ids=core_ids)
        return self._panels[key]

    def opponents(self, league_id, cap, mega=False, *, wide=False):
        key = (league_id, cap, mega, wide)
        if key in self._opponents:
            return self._opponents[key]
        built = []
        for row in self.panel(league_id, mega, wide=wide):
            stats = opponent_stats(self.catalog, self.cpms, row["species_id"], cap)
            if stats is None:
                continue
            fighter = fighter_from(self.catalog, stats, row["fast_move"], row["charged_moves"],
                                   row["species_id"].endswith("_shadow"))
            if fighter is None:
                continue
            built.append((row, stats, fighter))
        self._opponents[key] = built
        return built

    def evaluate(self, stats, fast, charged, *, shadow, league_id, cap, mega=False, wide=False):
        key = (stats.species_id, round(stats.attack, 5), round(stats.defense, 5), stats.hp,
               fast, tuple(charged), shadow, league_id, cap, mega, wide, self.shields,
               self.core_n, self.wide_n)
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        own = fighter_from(self.catalog, stats, fast, charged, shadow)
        species = self.catalog.species[stats.species_id]
        result = {
            "matchup_wins": 0, "matchup_losses": 0, "matchup_ties": 0,
            "cmp_wins": 0, "breakpoints": 0, "bulkpoints": 0,
            "cells": [], "notes": [], "score": 0, "net_wins": 0,
        }
        if own is None:
            self.cache[key] = result
            return result
        own_combat = _combatant(stats, species, shadow)
        fast_move = _move(self.catalog, fast)
        core_ids = {row["species_id"] for row in self.panel(league_id, mega, wide=False)}
        for row, foe_stats, foe in self.opponents(league_id, cap, mega, wide=wide):
            foe_species = self.catalog.species[row["species_id"]]
            foe_combat = _combatant(foe_stats, foe_species, row["species_id"].endswith("_shadow"))
            name = foe_species["speciesName"]
            if stats.attack > foe_stats.attack:
                result["cmp_wins"] += 1
                result["notes"].append(f"wins the {name} charge-move tie")
            try:
                own_fast = ordinary_damage(own_combat, foe_combat, fast_move)
                foe_fast = ordinary_damage(foe_combat, own_combat, _move(self.catalog, row["fast_move"]))
            except Exception:
                own_fast = foe_fast = None
            hits_to_ko = None if not own_fast else (foe_stats.hp + own_fast - 1) // own_fast
            hits_to_faint = None if not foe_fast else (stats.hp + foe_fast - 1) // foe_fast
            result.setdefault("points", []).append({
                "opponent": name,
                "cmp": stats.attack > foe_stats.attack,
                "fast_damage": own_fast,
                "hits_to_ko": hits_to_ko,
                "hits_to_faint": hits_to_faint,
            })
            if hits_to_ko:
                result["breakpoints"] += max(0, 8 - hits_to_ko)
            if hits_to_faint:
                result["bulkpoints"] += hits_to_faint
            # Full shield duels stay on the stable core. The wider panel still
            # contributes breakpoints, bulkpoints and charge-move ties.
            if wide and row["species_id"] not in core_ids:
                continue
            for shields in self.shields:
                try:
                    duel_result = duel(own, foe, shields, shields, plan_for=None)
                except Exception:
                    continue
                win = duel_result.winner == "a"
                loss = duel_result.winner == "b"
                result["matchup_wins"] += int(win)
                result["matchup_losses"] += int(loss)
                result["matchup_ties"] += int(not win and not loss)
                result["cells"].append({
                    "opponent": name, "shields": shields,
                    "result": "win" if win else "loss" if loss else "tie",
                })
        result["net_wins"] = result["matchup_wins"] - result["matchup_losses"]
        result["score"] = (result["net_wins"] * 100 + result["cmp_wins"] * 3
                           + result["breakpoints"] + result["bulkpoints"])
        self.cache[key] = result
        return result

    def _cheap_score(self, stats, opponents, fast, shadow):
        species = self.catalog.species[stats.species_id]
        own = _combatant(stats, species, shadow)
        fast_move = _move(self.catalog, fast)
        score = 0
        for row, foe_stats, _foe in opponents:
            foe_species = self.catalog.species[row["species_id"]]
            foe = _combatant(foe_stats, foe_species, row["species_id"].endswith("_shadow"))
            if stats.attack > foe_stats.attack:
                score += 1
            try:
                damage = ordinary_damage(own, foe, fast_move)
                incoming = ordinary_damage(foe, own, _move(self.catalog, row["fast_move"]))
            except Exception:
                continue
            if damage:
                score += max(0, 8 - (foe_stats.hp + damage - 1) // damage)
            if incoming:
                score += (stats.hp + incoming - 1) // incoming
        return score

    def benchmark(self, species_id, iv_floor, fast, charged, *, shadow, league_id, cap, mega=False):
        key = ("benchmark", species_id, tuple(iv_floor), fast, tuple(charged), shadow,
               league_id, cap, mega)
        if key in self.cache:
            return self.cache[key]
        species = self.catalog.species[species_id]
        opponents = self.opponents(league_id, cap, mega, wide=True)
        cheap = []
        for ivs in product(*(range(floor, 16) for floor in iv_floor)):
            stats = best_legal_level(species, ivs, self.cpms, cp_cap=cap or 100_000, max_level=50)
            if stats is None:
                continue
            cheap.append((self._cheap_score(stats, opponents, fast, shadow), ivs, stats))
        cheap.sort(key=lambda row: -row[0])
        shortlist = max(1, min(8, int(len(cheap) * float(self.rules.get("benchmark_fraction", 0.01))) or 1))
        scored = []
        seen = {}
        for _, ivs, stats in cheap[:shortlist]:
            line = (round(stats.attack, 4), round(stats.defense, 4), stats.hp)
            if line not in seen:
                seen[line] = self.evaluate(stats, fast, charged, shadow=shadow,
                                           league_id=league_id, cap=cap, mega=mega, wide=True)
            scored.append((seen[line]["score"], ivs, seen[line]))
        scored.sort(key=lambda row: -row[0])
        top = scored[:1]
        payload = {
            "best": top[0][2] if top else None,
            "best_ivs": list(top[0][1]) if top else None,
            "count": len(top),
        }
        self.cache[key] = payload
        return payload

    def species_viability(self, species_id, league_id, cap, *, mega=False, shadow=False):
        key = (species_id, league_id, cap, mega, shadow)
        if key in self._viability:
            return self._viability[key]
        species = self.catalog.species[species_id]
        fast, charged = self.kit(species_id)
        bulk = best_legal_level(species, (0, 15, 15), self.cpms, cp_cap=cap or 100_000, max_level=50)
        attacky = best_legal_level(species, (15, 15, 15), self.cpms, cp_cap=cap or 100_000, max_level=50)
        samples = [row for row in (bulk, attacky) if row is not None]
        if not samples or not fast or len(charged) < 1:
            payload = {"viable": False, "stat_doomed": True, "score": -999, "bulk": 0, "reason": "no legal stat line"}
            self._viability[key] = payload
            return payload
        best = None
        for stats in samples:
            practical = self.evaluate(stats, fast, charged, shadow=shadow, league_id=league_id,
                                      cap=cap, mega=mega, wide=True)
            bulk_product = stats.defense * stats.hp
            row = {"practical": practical, "stats": stats, "bulk": bulk_product,
                   "score": practical["score"]}
            if best is None or row["score"] > best["score"]:
                best = row
        bulk_floor = float(self.rules.get("viable_bulk_product", 16000))
        little_floor = float(self.rules.get("little_bulk_product", 9000))
        net_floor = int(self.rules.get("viable_net_wins", -20))
        little = league_id == "little"
        doomed = best["bulk"] < (little_floor * 0.7 if little else bulk_floor * 0.7) and best["practical"]["net_wins"] < net_floor
        glass = best["bulk"] < 11000 and best["practical"]["net_wins"] < -8
        viable = (not doomed) and (not glass) and (
            best["bulk"] >= (little_floor if little else bulk_floor)
            or best["practical"]["net_wins"] >= net_floor
        )
        if little and best["practical"]["net_wins"] < 0:
            viable = False
        payload = {
            "viable": viable,
            "stat_doomed": doomed or glass or not viable,
            "score": best["score"],
            "bulk": best["bulk"],
            "net_wins": best["practical"]["net_wins"],
            "kit": [fast, *charged],
            "reason": ("stat-doomed even with an ideal STAB kit" if doomed or glass or not viable
                       else "usable body with an ideal STAB kit"),
        }
        self._viability[key] = payload
        return payload


def practical_delta(copy_result, benchmark_result):
    if not copy_result or not benchmark_result:
        return {"identical": False, "matchups_lost": 99, "points_lost": 99, "notes": []}
    lost = []
    bench_cells = {(cell["opponent"], cell["shields"]): cell["result"] for cell in benchmark_result.get("cells") or ()}
    for cell in copy_result.get("cells") or ():
        other = bench_cells.get((cell["opponent"], cell["shields"]))
        if other == "win" and cell["result"] != "win":
            lost.append(f"loses the {cell['opponent']} {cell['shields']}-shield matchup that the benchmark wins")
    matchups_lost = len(lost)
    bench_points = {row["opponent"]: row for row in benchmark_result.get("points") or ()}
    points_lost = 0
    for row in copy_result.get("points") or ():
        other = bench_points.get(row["opponent"])
        if not other:
            continue
        if other.get("cmp") and not row.get("cmp"):
            points_lost += 1
            lost.append(f"loses the {row['opponent']} charge-move tie")
        if other.get("hits_to_ko") and row.get("hits_to_ko") and row["hits_to_ko"] > other["hits_to_ko"]:
            points_lost += 1
            lost.append(f"misses the {row['opponent']} breakpoint")
        if other.get("hits_to_faint") and row.get("hits_to_faint") and row["hits_to_faint"] < other["hits_to_faint"]:
            points_lost += 1
            lost.append(f"misses the {row['opponent']} bulkpoint")
    identical = (matchups_lost == 0 and points_lost == 0
                 and copy_result.get("matchup_wins") == benchmark_result.get("matchup_wins")
                 and copy_result.get("cmp_wins") == benchmark_result.get("cmp_wins"))
    return {
        "identical": identical,
        "matchups_lost": matchups_lost,
        "points_lost": points_lost,
        "notes": lost[:4],
    }


def practical_reason(row, delta, benchmark):
    notes = []
    practical = row.get("practical") or {}
    for note in practical.get("notes") or ():
        if note not in notes:
            notes.append(note)
        if len(notes) >= 2:
            break
    wins = [cell for cell in practical.get("cells") or () if cell["result"] == "win"]
    if wins:
        notes.append(f"wins the {wins[0]['opponent']} {wins[0]['shields']}-shield matchup")
    if practical.get("net_wins") is not None:
        notes.append(f"net {practical['net_wins']} core matchups")
    if row.get("rank_percent") is not None:
        notes.append(f"{row['rank_percent']:.2f} percent rank is context only")
    if delta and delta.get("identical"):
        notes.append("practically identical to the benchmark spread")
    elif delta and delta.get("notes"):
        notes.extend(delta["notes"][:2])
    if benchmark and benchmark.get("best_ivs"):
        notes.append("benchmark IVs " + "/".join(map(str, benchmark["best_ivs"])))
    return "; ".join(notes)


def role_signature(practical):
    practical = practical or {}
    return (
        int(practical.get("cmp_wins") or 0) >= 4,
        int(practical.get("bulkpoints") or 0) >= int(practical.get("breakpoints") or 0),
    )
