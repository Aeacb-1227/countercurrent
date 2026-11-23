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
from research_engine.charge_planner import ChargeReplay, Outcome, Resources, ShieldReplay
from research_engine.charge_reply import PVPOKE_STYLE_REPLY
from research_engine.ordinary_team_battle import (
    DEFAULT_OPPONENT, DEFAULT_PLAYER, PVPOKE_STYLE_OPPONENT, run_battle,
)

REFERENCE = ROOT / "data/reference"
PVP = "a8c817915e2978b433a38317b93dce267b64bde7"
PLAYER = replace(DEFAULT_PLAYER, cmp_tie="a")
FIXED_PLAYER = replace(STAY, charge="typed_pressure")
# PvPoke's recorded lead charges on the planner's own shield, switch and
# fixed continuation policy, for the same-opponent baseline.
BASELINE_PLAYER = replace(PLAYER, charge="typed_pressure")
OPPONENTS = {"default": DEFAULT_OPPONENT, PVPOKE_STYLE_REPLY: PVPOKE_STYLE_OPPONENT}
CONTEXT = REFERENCE / "pvpoke_charge_team_context.json"
LINE_FIELDS = ("turns", "energy_a", "energy_b", "shields_a", "shields_b", "charges")
SHIELDED_LINE_FIELDS = (*LINE_FIELDS, "shield_uses")


def shield_fixture(seed):
    return REFERENCE / f"pvpoke_shield_lines_seed{seed}.json"


def pack(seed, cases_path, pvpoke_path, out, shielded=False):
    """Pack fresh make-cases output and the pinned Node runner's measured lines."""
    cases = json.loads(cases_path.read_text())
    raw = json.loads(pvpoke_path.read_text())
    charged = 2 if shielded or seed == 11 else 1
    if cases["seed"] != seed or cases["charged_per_side"] != charged:
        raise ValueError("Wrong seed or Charged Attack count")
    verified = tuple(_verified_cases(cases, raw))
    expected = 870 if shielded else 435
    if len(verified) != expected or cases["gamemaster_sha256"] != sha256(GM.read_bytes()).hexdigest():
        raise ValueError(f"Expected {expected} cases on the pinned Game Master")
    if shielded and ({tuple(case[2]) for case in verified} != {(1, 1), (2, 2)}
                     or not all("shield_uses" in row for row in raw)):
        raise ValueError("Shield fixtures need 1-1 and 2-2 cases with recorded shield uses")
    fields = SHIELDED_LINE_FIELDS if any("shield_uses" in row for row in raw) else LINE_FIELDS
    result = dict(pvpoke_commit=PVP, line_fields=fields)
    if seed == 7 and not shielded:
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
    result["lines"] = [tuple(row.get(field) if field == "shield_uses" else row[field]
                             for field in fields) for row in raw]
    out.write_text(json.dumps(result, separators=(",", ":")) + "\n", encoding="utf-8")


def load_cases(seed, shielded=False):
    if shielded:
        fixture = trace = json.loads(shield_fixture(seed).read_text())
        if (trace["pvpoke_commit"] != PVP or tuple(trace["line_fields"]) != SHIELDED_LINE_FIELDS
                or sha256(GM.read_bytes()).hexdigest() != fixture["gamemaster_sha256"]
                or len(fixture["cases"]) != 870 or len(trace["lines"]) != 870):
            raise ValueError("Wrong PvPoke revision, Game Master, or shield fixture length")
        for (a, b, shields, hp), line in zip(fixture["cases"], trace["lines"], strict=True):
            if len(line) != len(SHIELDED_LINE_FIELDS):
                raise ValueError("Wrong PvPoke line length")
            yield fixture["pokemon"][a], fixture["pokemon"][b], tuple(shields), tuple(hp), line
        return
    if seed == 7:
        source = REFERENCE / "pvpoke_parity_2026-11-22.json"
        fixture = json.loads(source.read_text())
        trace = json.loads((REFERENCE / "pvpoke_charge_lines_seed7.json").read_text())
        if trace["fixture_sha256"] != sha256(source.read_bytes()).hexdigest():
            raise ValueError("PvPoke line trace does not match the seed-7 fixture")
    else:
        fixture = trace = json.loads((REFERENCE / "pvpoke_charge_parity_seed11.json").read_text())
    fields = tuple(trace["line_fields"])
    if (fixture["pvpoke_commit"] != PVP or trace["pvpoke_commit"] != PVP
            or fields not in (LINE_FIELDS, SHIELDED_LINE_FIELDS)
            or sha256(GM.read_bytes()).hexdigest() != fixture["gamemaster_sha256"]
            or len(fixture["cases"]) != 435 or len(trace["lines"]) != 435):
        raise ValueError("Wrong PvPoke revision, Game Master, or fixture length")
    for (a, b, shields, hp), line in zip(fixture["cases"], trace["lines"], strict=True):
        if len(line) != len(fields):
            raise ValueError("Wrong PvPoke line length")
        yield fixture["pokemon"][a], fixture["pokemon"][b], tuple(shields), tuple(hp), line


@dataclass(frozen=True)
class Trace:
    hp: tuple
    outcome: Outcome
    charges: tuple[tuple[int, str, str], ...]
    lead_end_turn: int
    shield_uses: tuple[tuple[int, str], ...] | None = None


def _from_duel(result, starting_shields):
    return Trace((result.hp_a, result.hp_b), result.objective(opponent_starting_shields=starting_shields[1]),
                 result.charges, result.turns, tuple(result.shield_uses))


def _from_team(record, opponent_shields):
    charges, shield_uses = [], []
    for event in record.events:
        fields = event.split(":")
        if len(fields) > 3 and fields[1] == "charge":
            turn, actor = int(fields[-1].removeprefix("turn=")), fields[0]
            charges.append((turn, actor, fields[2]))
            if "shield=1" in fields[3:-1]:
                shield_uses.append((turn, "b" if actor == "a" else "a"))
    lead_end_turn = min((t for t in record.first_ko_turn if t is not None), default=record.turns)
    return Trace(tuple(tuple(m.combatant.hp for m in side.members) for side in (record.a, record.b)),
                 record.objective(opponent_starting_shields=opponent_shields),
                 tuple(charges), lead_end_turn, tuple(shield_uses))


def _replay(line):
    turns, _, _, _, _, charges, *_ = line
    return tuple(ChargeReplay(turns, tuple((t, move) for t, actor, move in charges if actor == who))
                 for who in "ab")


def _shield_replay(line):
    """Recorded shield uses, or no shield tape for an unshielded fixture."""
    turns, *_, shields = line if len(line) == len(SHIELDED_LINE_FIELDS) else (*line, None)
    if shields is None:
        return None, None
    return tuple(ShieldReplay(turns, frozenset(t for t, who in shields if who == side)) for side in "ab")


def _reference(hp, line, opponent_shields):
    turns, ea, eb, sa, sb, charges, *shield_column = line
    winner = _winner(*hp)
    own = Resources(hp[0], ea if hp[0] else 0, sa)
    opp = Resources(hp[1], eb if hp[1] else 0, sb)
    shields = shield_column[0] if shield_column else None
    return Trace(hp, Outcome(winner, "a", True, own, opp, opponent_shields, turns),
                 tuple(tuple(c) for c in charges), turns,
                 None if shields is None else tuple(tuple(s) for s in shields))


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


def _first_opponent_divergence(ours_charges, reference_charges, *, ours_shields=None,
                               reference_shields=None, through_turn=None):
    """Find the first actual opponent difference before any player difference.

    In this stay-policy lead matchup each side has the same equipped fast
    move as the reference. The recorded charges and turn rules determine the
    implicit fast actions up to the first difference. If both lines record
    timed shield uses, compare those as actions of the defending side.
    """
    observed = {(turn, actor): move for turn, actor, move in ours_charges}
    recorded = {(turn, actor): move for turn, actor, move in reference_charges}
    compare_shields = ours_shields is not None and reference_shields is not None
    actual_shields = set(ours_shields) if compare_shields else set()
    expected_shields = set(reference_shields) if compare_shields else set()
    turns = {t for t, _ in observed.keys() | recorded.keys() | actual_shields | expected_shields}
    for turn in sorted(turns):
        if through_turn is not None and turn > through_turn:
            break
        player, opponent = (turn, "a"), (turn, "b")
        if (observed.get(player), player in actual_shields) != (recorded.get(player), player in expected_shields):
            return None
        actual, expected = observed.get(opponent), recorded.get(opponent)
        if (actual, opponent in actual_shields) != (expected, opponent in expected_shields):
            return turn, actual, expected
    return None


def _tally_same_opponent(counts, number, a, b, ours, baseline):
    """Grade every case against PvPoke's player line replayed versus our opponent.

    PvPoke's own trace faces a different opponent in default mode, so it can
    score better for reasons the planner does not control. This baseline uses
    the same opponent and continuation as the planner and excludes no case.
    """
    own, ref = ours.outcome.levels(), baseline.outcome.levels()
    grade = "better" if own > ref else "worse" if own < ref else "equal"
    counts[grade] += 1
    if grade == "worse":
        counts["worse_cases"].append({"case": number, "a": a["species_id"], "b": b["species_id"],
                                      "ours": {"hp": ours.hp, "objective": own},
                                      "baseline": {"hp": baseline.hp, "objective": ref}})


def _tally(counts, number, a, b, ours, theirs, divergence):
    own, ref = ours.outcome, theirs.outcome
    own_levels, ref_levels = own.levels(), ref.levels()
    grade = "better" if own_levels > ref_levels else "worse" if own_levels < ref_levels else "equal"
    if divergence is not None:
        turn, actual, expected = divergence
        verdict, level = "opponent_divergence", None
        counts["divergent_would_grade"][grade] += 1
        evidence = dict(divergence_turn=turn, planner_opponent_charge=actual,
                        pvpoke_opponent_charge=expected, comparison_if_graded=grade)
    else:
        level = own.deciding_level(ref)
        same_shields = (ours.shield_uses is None or theirs.shield_uses is None
                        or ours.shield_uses == theirs.shield_uses)
        if grade == "equal" and same_shields and (ours.hp, ours.charges) == (theirs.hp, theirs.charges):
            counts["identical"] += 1
            return
        verdict = grade
        evidence = {}
        if verdict == "better":
            counts["better_by_level"][level] += 1
        if own.winner != ref.winner and grade != "better":
            counts["winner_floor_violations"].append(number)
    counts[verdict] += 1
    entries = counts["opponent_divergences"] if divergence is not None else counts["differing_cases"]
    entries.append({
        "case": number, "a": a["species_id"], "b": b["species_id"], "comparison": verdict,
        "deciding_level": level, "same_winner": own.winner == ref.winner, **evidence,
        "ours": {"hp": ours.hp, "objective": own_levels, "charges": ours.charges,
                 "shield_uses": ours.shield_uses},
        "pvpoke": {"hp": theirs.hp, "objective": ref_levels, "charges": theirs.charges,
                   "shield_uses": theirs.shield_uses},
    })


def compare(seed, engines, mode, opponent_policy="default", shielded=False, only_shields=None):
    if mode not in {"default", "matched"} or opponent_policy not in OPPONENTS:
        raise ValueError("Unknown comparison mode or opponent policy")
    matched = mode == "matched"
    if matched and opponent_policy != "default":
        raise ValueError("A matched comparison uses the recorded opponent")
    start = perf_counter()
    catalog = Catalog.pinned(source_only=True)
    reserves, context = load_reserves(catalog)
    results = {engine: dict(identical=0, better=0, equal=0, worse=0, opponent_divergence=0,
                            divergent_would_grade=dict(better=0, equal=0, worse=0),
                            same_opponent=dict(better=0, equal=0, worse=0, worse_cases=[]),
                            better_by_level=Counter(), differing_cases=[], opponent_divergences=[],
                            winner_floor_violations=[]) for engine in engines}
    replay_issues = []
    # PvPoke resolves both Charged Attacks on an Attack tie. The shield
    # fixtures use that rule in the 3v3 engine as the production default does.
    # The unshielded fixtures keep their published side-a tie rule.
    tie = "simultaneous" if shielded else None
    planner, fixed_player, baseline_player = (
        (replace(policy, cmp_tie=tie) if tie else policy) for policy in (PLAYER, FIXED_PLAYER, BASELINE_PLAYER))
    for i, (a, b, shields, hp, line) in enumerate(load_cases(seed, shielded)):
        if only_shields is not None and shields != only_shields:
            continue
        reference = _reference(hp, line, shields[1])
        tape = _replay(line)
        shield_tape = _shield_replay(line)
        benchmark_shields = shield_tape if matched else (None, None)
        # In the matched comparison both engines give the planner the same
        # fixed opponent lead replies and fallback continuation as the baseline.
        benchmark_policy = tape if matched else (None, None)
        left = _fighter(catalog, a)
        right = _fighter(catalog, b)
        control = _from_duel(duel(left, right, *shields, plan_for=None, trace=True,
                                  _charge_replay=tape, _shield_replay=shield_tape), shields)
        if control.hp != reference.hp or control.outcome.levels() != reference.outcome.levels():
            replay_issues.append({"engine": "shield_duel", "case": i, "a": a["species_id"], "b": b["species_id"],
                                  "reference": reference.outcome.levels(),
                                  "replayed": control.outcome.levels()})
        for name, result in results.items():
            if name == "shield_duel":
                ours = _from_duel(duel(left, right, *shields, trace=True,
                                       opponent_policy=opponent_policy,
                                       _charge_replay=benchmark_policy,
                                       _shield_replay=benchmark_shields), shields)
                theirs = reference
                if not matched:
                    # PvPoke's recorded player charges against our own opponent.
                    baseline = _from_duel(duel(left, right, *shields, plan_for=None, trace=True,
                                               opponent_policy=opponent_policy,
                                               _charge_replay=(tape[0], None),
                                               _shield_replay=(shield_tape[0], None)), shields)
            else:
                ra, rb = (_research_side(catalog, row, count) for row, count in zip((a, b), shields))
                ra, rb = (replace(side, members=(side.current, *reserves)) for side in (ra, rb))
                opponent = STAY if matched else OPPONENTS[opponent_policy]
                ours = _from_team(run_battle(ra, rb, planner, opponent, _plan_lead_only=True,
                                             _lead_charge_replay=benchmark_policy,
                                             _lead_shield_replay=benchmark_shields), shields[1])
                lead_at_reference_end = []

                def observe(phase, left, right, turn):
                    if phase == "after_tick" and turn == line[0]:
                        lead_at_reference_end.append(tuple(
                            (side.members[0].combatant.hp,
                             side.members[0].combatant.energy, side.shields) for side in (left, right)))

                theirs = _from_team(run_battle(ra, rb, fixed_player, STAY,
                                               _lead_charge_replay=tape, _lead_shield_replay=shield_tape,
                                               phase_observer=observe), shields[1])
                if not matched:
                    # Same fixed continuation as the planner, against our own opponent.
                    baseline = _from_team(run_battle(ra, rb, baseline_player, opponent, _plan_lead_only=True,
                                                     _lead_charge_replay=(tape[0], None),
                                                     _lead_shield_replay=(shield_tape[0], None)), shields[1])
                source = ((hp[0], line[1], line[3]), (hp[1], line[2], line[4]))
                if lead_at_reference_end != [source]:
                    replay_issues.append({"engine": name, "case": i, "a": a["species_id"],
                                          "b": b["species_id"], "reference": source,
                                          "replayed": lead_at_reference_end})
            divergence = None if matched else _first_opponent_divergence(
                ours.charges, reference.charges, ours_shields=ours.shield_uses,
                reference_shields=reference.shield_uses,
                through_turn=min(ours.lead_end_turn, reference.lead_end_turn))
            _tally(result, i, a, b, ours, theirs, divergence)
            if not matched:
                _tally_same_opponent(result["same_opponent"], i, a, b, ours, baseline)
    return {"seed": seed, "shielded": shielded, "only_shields": only_shields, "pvpoke_commit": PVP, "mode": mode, "switch_timing_model": "off",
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
    make.add_argument("--shielded", action="store_true", help="pack a 1-1 and 2-2 shield fixture")
    check = commands.add_parser("compare")
    check.add_argument("--seed", choices=(7, 11), type=int, required=True)
    check.add_argument("--mode", choices=("default", "matched"), default="default")
    check.add_argument("--opponent-policy", choices=tuple(OPPONENTS), default="default")
    check.add_argument("--engine", choices=("both", "shield_duel", "research_engine"), default="both")
    check.add_argument("--shielded", action="store_true", help="use the 1-1 and 2-2 shield fixture")
    check.add_argument("--only-shields", choices=("1-1", "2-2"),
                       help="split a shield run into two shorter commands; case numbers are kept")
    check.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.command == "pack":
        pack(args.seed, args.cases, args.pvpoke_out, args.out, args.shielded)
        return 0
    engines = ("shield_duel", "research_engine") if args.engine == "both" else (args.engine,)
    if args.mode == "matched" and args.opponent_policy != "default":
        check.error("--opponent-policy selects an opponent for default mode only")
    only = tuple(map(int, args.only_shields.split("-"))) if args.only_shields else None
    if only and not args.shielded:
        check.error("--only-shields needs --shielded")
    report = compare(args.seed, engines, args.mode, args.opponent_policy, args.shielded, only)
    if args.out:
        args.out.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps({**report, "engines": {
            name: {k: v for k, v in result.items() if k not in {"differing_cases", "opponent_divergences"}}
            for name, result in report["engines"].items()}}, indent=2))
    else:
        print(json.dumps(report, indent=2))
    # Matched mode gates on PvPoke's trace. Default mode gates on the
    # same-opponent baseline, whose first level is the winner; PvPoke's trace
    # there faces another opponent. The unshielded default rows also keep
    # their winner floor against PvPoke's trace.
    matched = args.mode == "matched"
    return int(bool(report["reference_replay_differences"]) or any(
        (row["worse"] or row["winner_floor_violations"]) if matched else
        (row["same_opponent"]["worse"] or (not args.shielded and row["winner_floor_violations"]))
        for row in report["engines"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
