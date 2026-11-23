"""Measure Charged Attack policy differences against the pinned PvPoke action log."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

if __package__:
    from .parity import GM, ROOT, STAY, _fighter, _research_side, _verified_cases, _winner
else:
    from parity import GM, ROOT, STAY, _fighter, _research_side, _verified_cases, _winner

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.shield_duel import duel
from research_engine.charge_planner import ChargeReplay, Outcome, Resources
from research_engine.charge_reply import PVPOKE_STYLE_REPLY
from research_engine.ordinary_team_battle import (
    DEFAULT_OPPONENT, DEFAULT_PLAYER, PVPOKE_STYLE_OPPONENT, run_battle,
)

REFERENCE = ROOT / "data/reference"
PVP = "a8c817915e2978b433a38317b93dce267b64bde7"
PLAYER = replace(DEFAULT_PLAYER, cmp_tie="a")
FIXED_PLAYER = replace(STAY, charge="typed_pressure")
OPPONENTS = {"default": DEFAULT_OPPONENT, PVPOKE_STYLE_REPLY: PVPOKE_STYLE_OPPONENT}
CONTEXT = REFERENCE / "pvpoke_charge_team_context.json"
LINE_FIELDS = ("turns", "energy_a", "energy_b", "shields_a", "shields_b", "charges")


def packed_lines(rows):
    return [tuple(row[field] for field in LINE_FIELDS) for row in rows]


def pack(seed, cases_path, pvpoke_path, out):
    """Pack fresh make-cases output and the pinned Node runner's measured lines."""
    cases = json.loads(cases_path.read_text())
    raw = json.loads(pvpoke_path.read_text())
    if cases["seed"] != seed or cases["charged_per_side"] != (1 if seed == 7 else 2):
        raise ValueError("Wrong seed or Charged Attack count")
    verified = tuple(_verified_cases(cases, raw))
    if len(verified) != 435 or cases["gamemaster_sha256"] != sha256(GM.read_bytes()).hexdigest():
        raise ValueError("Expected 435 cases on the pinned Game Master")
    result = dict(pvpoke_commit=PVP, line_fields=LINE_FIELDS)
    if seed == 7:
        original = REFERENCE / "pvpoke_parity_2026-11-22.json"
        fixture = json.loads(original.read_text())
        for (i, j, shields, hp), (a, b, ss, hh) in zip(fixture["cases"], verified, strict=True):
            if (fixture["pokemon"][i], fixture["pokemon"][j], shields, hp) != (a, b, ss, list(hh)):
                raise ValueError("Regeneration did not match the untouched seed-7 fixture")
        result["fixture_sha256"] = sha256(original.read_bytes()).hexdigest()
    else:
        pokemon, index, indexed = [], {}, []
        for a, b, shields, hp in verified:
            for side in (a, b):
                if side["species_id"] not in index:
                    index[side["species_id"]] = len(pokemon)
                    pokemon.append(side)
            indexed.append([index[a["species_id"]], index[b["species_id"]], shields, hp])
        result.update(seed=seed, charged_per_side=2, cp_cap=1500,
                      gamemaster_sha256=cases["gamemaster_sha256"], pokemon=pokemon, cases=indexed)
    result["lines"] = packed_lines(raw)
    out.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")


def load_cases(seed):
    if seed == 7:
        source = REFERENCE / "pvpoke_parity_2026-11-22.json"
        fixture = json.loads(source.read_text())
        trace = json.loads((REFERENCE / "pvpoke_charge_lines_seed7.json").read_text())
        if trace["fixture_sha256"] != sha256(source.read_bytes()).hexdigest():
            raise ValueError("PvPoke line trace does not match the seed-7 fixture")
    else:
        fixture = trace = json.loads((REFERENCE / "pvpoke_charge_parity_seed11.json").read_text())
    if (fixture["pvpoke_commit"] != PVP or trace["pvpoke_commit"] != PVP
            or tuple(trace["line_fields"]) != LINE_FIELDS
            or sha256(GM.read_bytes()).hexdigest() != fixture["gamemaster_sha256"]
            or len(fixture["cases"]) != 435 or len(trace["lines"]) != 435):
        raise ValueError("Wrong PvPoke revision, Game Master, or fixture length")
    for (a, b, shields, hp), line in zip(fixture["cases"], trace["lines"], strict=True):
        yield fixture["pokemon"][a], fixture["pokemon"][b], tuple(shields), tuple(hp), line


@dataclass(frozen=True)
class Trace:
    hp: tuple
    outcome: Outcome
    charges: tuple


def _from_duel(result, opponent_shields):
    return Trace((result.hp_a, result.hp_b), result.objective(opponent_starting_shields=opponent_shields),
                 result.charges)


def _from_team(record, opponent_shields):
    charges = []
    for event in record.events:
        fields = event.split(":")
        if len(fields) > 3 and fields[1] == "charge":
            charges.append((int(fields[-1].removeprefix("turn=")), fields[0], fields[2]))
    return Trace(tuple(tuple(m.combatant.hp for m in side.members) for side in (record.a, record.b)),
                 record.objective(opponent_starting_shields=opponent_shields), tuple(charges))


def _replay(line):
    turns, _, _, _, _, charges = line
    return tuple(ChargeReplay(turns, tuple((t, move) for t, actor, move in charges if actor == who))
                 for who in "ab")


def _reference(hp, line, opponent_shields):
    turns, ea, eb, sa, sb, charges = line
    winner = _winner(*hp)
    own = Resources(hp[0], ea if hp[0] else 0, sa)
    opp = Resources(hp[1], eb if hp[1] else 0, sb)
    return Trace(hp, Outcome(winner, "a", True, own, opp, opponent_shields, turns),
                 tuple(tuple(c) for c in charges))


def load_reserves(catalog):
    context = json.loads(CONTEXT.read_text())
    cpms = load_reference_cpm()
    members = []
    for build in context["backline"]:
        species = catalog.species[build["species_id"]]
        if not {build["fast_move"]} <= set(species["fastMoves"]) or not (
                set(build["charged_moves"]) <= set(species["chargedMoves"])):
            raise ValueError("The fixed team context has illegal equipment")
        stats = battle_stats(species, tuple(build["ivs"]), build["level"], cpms)
        if stats.cp > context["cp_cap"]:
            raise ValueError("The fixed team context exceeds the fixture CP cap")
        row = dict(build, types=species["types"], shadow=False, hp=stats.hp,
                   attack=stats.attack, defense=stats.defense)
        members.append(_research_side(catalog, row, 0).current)
    return tuple(members), context["context_id"]


def _first_opponent_divergence(probe_charges, reference_charges):
    """Find the first opponent difference on a still-matching player tape.

    In this stay-policy lead matchup each side has the same equipped fast
    move as the reference. Until either side's first different charge, the
    engines infer all other fast starts and cooldowns from the same actions.
    An absent charge on a turn is represented by None.
    """
    observed = {(turn, actor): move for turn, actor, move in probe_charges}
    recorded = {(turn, actor): move for turn, actor, move in reference_charges}
    for turn in sorted({t for t, _ in observed.keys() | recorded.keys()}):
        actual, expected = observed.get((turn, "b")), recorded.get((turn, "b"))
        if actual != expected:
            # The probe fixes the player's input. A different opposing charge
            # can cancel the recorded player charge on this very turn.
            return turn, actual, expected
        if observed.get((turn, "a")) != recorded.get((turn, "a")):
            break
    return None


def _tally(counts, number, a, b, ours, theirs, divergence):
    own, ref = ours.outcome, theirs.outcome
    if divergence is not None:
        turn, actual, expected = divergence
        verdict, level = "opponent_divergence", None
        evidence = dict(divergence_turn=turn, probe_opponent_charge=actual,
                        pvpoke_opponent_charge=expected)
    else:
        level = own.deciding_level(ref)
        if level is None and (ours.hp, ours.charges) == (theirs.hp, theirs.charges):
            counts["identical"] += 1
            return
        verdict = "equal" if level is None else "better" if own.levels() > ref.levels() else "worse"
        evidence = {}
        if verdict == "better":
            counts["better_by_level"][level] += 1
        if own.winner != ref.winner and own.levels() <= ref.levels():
            counts["winner_floor_violations"].append(number)
    counts[verdict] += 1
    entries = counts["opponent_divergences"] if divergence is not None else counts["differing_cases"]
    entries.append({
        "case": number, "a": a["species_id"], "b": b["species_id"], "comparison": verdict,
        "deciding_level": level, "same_winner": own.winner == ref.winner, **evidence,
        "ours": {"hp": ours.hp, "objective": own.levels(), "charges": ours.charges},
        "pvpoke": {"hp": theirs.hp, "objective": ref.levels(), "charges": theirs.charges},
    })


def compare(seed, engines, mode, opponent_policy="default"):
    if mode not in {"default", "matched"} or opponent_policy not in OPPONENTS:
        raise ValueError("Unknown comparison mode or opponent policy")
    matched = mode == "matched"
    if matched and opponent_policy != "default":
        raise ValueError("A matched comparison uses the recorded opponent")
    start = perf_counter()
    catalog = Catalog.pinned(source_only=True)
    reserves, context = load_reserves(catalog)
    results = {engine: dict(identical=0, better=0, equal=0, worse=0, opponent_divergence=0,
                            better_by_level=Counter(), differing_cases=[], opponent_divergences=[],
                            winner_floor_violations=[]) for engine in engines}
    replay_issues = []
    for i, (a, b, shields, hp, line) in enumerate(load_cases(seed)):
        reference = _reference(hp, line, shields[1])
        tape = _replay(line)
        # In the matched comparison both engines give the planner the same
        # fixed opponent lead replies and fallback continuation as the baseline.
        benchmark_policy = tape if matched else (None, None)
        # A free candidate's earlier choices can alter the opponent's reply.
        # Probe with the recorded player actions to isolate the policy change.
        player_tape = (tape[0], None)
        left = _fighter(catalog, a)
        right = _fighter(catalog, b)
        control = _from_duel(duel(left, right, *shields, plan_for=None, trace=True,
                                  _charge_replay=tape), shields[1])
        if control.hp != reference.hp or control.outcome.levels() != reference.outcome.levels():
            replay_issues.append({"engine": "shield_duel", "case": i, "a": a["species_id"], "b": b["species_id"],
                                  "reference": reference.outcome.levels(),
                                  "replayed": control.outcome.levels()})
        for name, result in results.items():
            divergence = None
            if name == "shield_duel":
                ours = _from_duel(duel(left, right, *shields, trace=True,
                                       opponent_policy=opponent_policy,
                                       _charge_replay=benchmark_policy), shields[1])
                theirs = reference
                if not matched:
                    probe = duel(left, right, *shields, turn_cap=line[0], plan_for=None,
                                 trace=True, opponent_policy=opponent_policy,
                                 _charge_replay=player_tape)
                    divergence = _first_opponent_divergence(probe.charges, reference.charges)
            else:
                ra, rb = (_research_side(catalog, row, count) for row, count in zip((a, b), shields))
                ra, rb = (replace(side, members=(side.current, *reserves)) for side in (ra, rb))
                opponent = STAY if matched else OPPONENTS[opponent_policy]
                ours = _from_team(run_battle(ra, rb, PLAYER, opponent, _plan_lead_only=True,
                                             _lead_charge_replay=benchmark_policy), shields[1])
                lead_at_reference_end = []

                def observe(phase, left, right, turn):
                    if phase == "after_tick" and turn == line[0]:
                        lead_at_reference_end.append(tuple(
                            (side.members[0].combatant.hp,
                             side.members[0].combatant.energy, side.shields) for side in (left, right)))

                theirs = _from_team(run_battle(ra, rb, FIXED_PLAYER, STAY,
                                               _lead_charge_replay=tape, phase_observer=observe), shields[1])
                source = ((hp[0], line[1], line[3]), (hp[1], line[2], line[4]))
                if lead_at_reference_end != [source]:
                    replay_issues.append({"engine": name, "case": i, "a": a["species_id"],
                                          "b": b["species_id"], "reference": source,
                                          "replayed": lead_at_reference_end})
                if not matched:
                    probe = run_battle(ra, rb, FIXED_PLAYER, opponent, max_turns=line[0],
                                       _plan_lead_only=True, _lead_charge_replay=player_tape)
                    divergence = _first_opponent_divergence(
                        _from_team(probe, shields[1]).charges, reference.charges)
            _tally(result, i, a, b, ours, theirs, divergence)
    return {"seed": seed, "pvpoke_commit": PVP, "mode": mode, "switch_timing_model": "off",
            "opponent_policy": "recorded_pvpoke" if matched else opponent_policy,
            "team_context": context, "wall_seconds": round(perf_counter() - start, 3),
            "reference_replay_differences": replay_issues, "engines": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("pack")
    make.add_argument("--seed", choices=(7, 11), type=int, required=True)
    make.add_argument("cases", type=Path)
    make.add_argument("pvpoke_out", type=Path)
    make.add_argument("out", type=Path)
    check = commands.add_parser("compare")
    check.add_argument("--seed", choices=(7, 11), type=int, required=True)
    check.add_argument("--mode", choices=("default", "matched"), default="default")
    check.add_argument("--opponent-policy", choices=tuple(OPPONENTS), default="default")
    check.add_argument("--engine", choices=("both", "shield_duel", "research_engine"), default="both")
    check.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.command == "pack":
        pack(args.seed, args.cases, args.pvpoke_out, args.out)
        return 0
    engines = ("shield_duel", "research_engine") if args.engine == "both" else (args.engine,)
    if args.mode == "matched" and args.opponent_policy != "default":
        check.error("--opponent-policy selects an opponent for default mode only")
    report = compare(args.seed, engines, args.mode, args.opponent_policy)
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({**report, "engines": {
            name: {k: v for k, v in result.items() if k not in {"differing_cases", "opponent_divergences"}}
            for name, result in report["engines"].items()}}, indent=2))
    else:
        print(json.dumps(report, indent=2))
    return int(bool(report["reference_replay_differences"]) or any(
        row["worse"] or row["winner_floor_violations"] for row in report["engines"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
