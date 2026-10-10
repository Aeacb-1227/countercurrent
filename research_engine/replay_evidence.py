"""Strict source-linked *partial* replay evidence checks against experimental traces.

Real Pokémon GO footage seldom reveals exact HP/energy/stages. Unlike the
full-state synthetic comparator, this runner compares only explicitly
reviewed, individually provenance-linked observations. It never fills
unseen fields and never certifies 2026 engine parity or team rankings.

Fixture provenance is a declaration by its author, NOT independent proof
that recording frames have been reviewed by Countercurrent.
"""
from __future__ import annotations

import argparse
from datetime import date
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re

from phase_trace_parity import PHASES, _validate_trace

KINDS = frozenset({"synthetic", "external_simulator", "reviewed_real_game_recording"})
REAL_BASES = frozenset({"visible", "derived"})
TAGS = frozenset({
    "cmp", "charge_priority", "shield_priority", "fast_1_turn",
    "fast_2_turn", "fast_3_turn", "fast_4_turn", "fast_5_turn",
    "fast_leak_sneak", "charge_vs_fast_ko", "mutual_ko",
    "regular_swap", "post_charge_zero_turn_swap", "forced_swap",
    "stage_effect", "special_form", "three_member_continuity",
})
PATH = re.compile(
    r"^(a|b)\.(active|shields|switch_clock|pending_fast|"
    r"members\[(0|1|2)\]\.(species_id|hp|energy|attack_stage|defense_stage))$"
)
MAX_CHECKPOINTS = 500
MAX_ASSERTIONS = 2000
_TS = re.compile(r"^(?:[0-9]{1,3}):[0-5][0-9]:[0-5][0-9](?:\.[0-9]{1,3})?$")


def _obj(v, required: set[str], allowed: set[str], label: str) -> dict:
    if type(v) is not dict or not required <= set(v) or set(v) - allowed:
        raise ValueError("Malformed " + label + ": missing/unexpected keys")
    return v


def _str(v, label: str) -> str:
    if type(v) is not str or not v.strip() or len(v) > 1024:
        raise ValueError("Invalid " + label)
    return v


def _date(v, label):
    _str(v, label)
    try:
        parsed = date.fromisoformat(v)
    except ValueError as exc:
        raise ValueError("Invalid ISO date for " + label) from exc
    if parsed.isoformat() != v:
        raise ValueError("Noncanonical date for " + label)


def _int(v, minval, maxval, label):
    if type(v) is not int or not minval <= v <= maxval:
        raise ValueError("Invalid " + label)


def _number(v, label):
    if type(v) not in (int, float) or not isfinite(v):
        raise ValueError("Nonfinite/invalid numeric observation " + label)


def _path_value(point: dict, path: str):
    found = PATH.fullmatch(path)
    if not found:
        raise ValueError("Unsupported trace state path: " + path)
    trainer, field, slot, memberfield = found.groups()
    if slot is not None:
        return point[trainer]["members"][int(slot)][memberfield]
    return point[trainer][field]


def validate_fixture(fixture: dict) -> dict:
    """Validate fixture and prevent unattested/hidden state from seeming observed."""
    _obj(fixture, {"schema_version", "fixture_id", "provenance",
                   "mechanic_tags", "checkpoints"},
         {"schema_version", "fixture_id", "provenance",
          "mechanic_tags", "checkpoints"}, "fixture")
    if type(fixture["schema_version"]) is not int or fixture["schema_version"] != 1:
        raise ValueError("Unsupported fixture schema version")
    _str(fixture["fixture_id"], "fixture_id")
    p = _obj(fixture["provenance"],
             {"source_kind", "source_ref", "recorded_date", "reviewed_date",
              "format_id", "reviewer_alias", "rights_basis"},
             {"source_kind", "source_ref", "recorded_date", "reviewed_date",
              "format_id", "reviewer_alias", "rights_basis"}, "provenance")
    if p["source_kind"] not in KINDS:
        raise ValueError("Unrecognized evidence source kind")
    for name in ("source_ref", "format_id", "reviewer_alias", "rights_basis"):
        _str(p[name], name)
    for name in ("recorded_date", "reviewed_date"):
        _date(p[name], name)
    if p["reviewed_date"] < p["recorded_date"]:
        raise ValueError("Review cannot predate recording")
    if p["source_kind"] == "reviewed_real_game_recording":
        if p["rights_basis"] not in {"self_recorded", "permission_granted", "public_license"}:
            raise ValueError("Real recording requires a declared use permission basis")
    elif p["rights_basis"] != "synthetic_or_external_fixture":
        raise ValueError("Simulator fixture must not claim real recording consent")
    tags = fixture["mechanic_tags"]
    if (type(tags) is not list or not tags or len(tags) > len(TAGS) or
            any(type(x) is not str or x not in TAGS for x in tags) or
            len(set(tags)) != len(tags)):
        raise ValueError("Mechanics tags must be unique known categories")
    cases = fixture["checkpoints"]
    if type(cases) is not list or not 1 <= len(cases) <= MAX_CHECKPOINTS:
        raise ValueError("Must supply bounded nonempty reviewed checkpoints")
    last = -1
    assertions = 0
    for case in cases:
        _obj(case, {"trace_index", "turn", "phase", "observations"},
             {"trace_index", "turn", "phase", "observations"}, "checkpoint")
        _int(case["trace_index"], 0, 100000, "trace_index")
        _int(case["turn"], 0, 20000, "turn")
        if case["trace_index"] <= last:
            raise ValueError("Checkpoint trace indices must increase strictly")
        last = case["trace_index"]
        if case["phase"] not in PHASES:
            raise ValueError("Unknown phase identifier")
        obs = case["observations"]
        if type(obs) is not list or not obs or len(obs) > 100:
            raise ValueError("Checkpoint requires 1..100 observations")
        paths = set()
        for item in obs:
            _obj(item, {"path", "basis", "locator"},
                 {"path", "basis", "locator", "expected", "lower", "upper",
                  "method"}, "observation")
            path = _str(item["path"], "observation path")
            m = PATH.fullmatch(path)
            if m is None:
                raise ValueError("Unsupported trace state path: " + path)
            if path in paths:
                raise ValueError("Duplicate observation path in one checkpoint")
            paths.add(path)
            _str(item["locator"], "evidence locator")
            if not _TS.fullmatch(item["locator"]):
                raise ValueError("Evidence locator must use hh:mm:ss[.ms] frame time")
            basis = item["basis"]
            if p["source_kind"] == "reviewed_real_game_recording":
                if basis not in REAL_BASES:
                    raise ValueError("Human recording observation must be visible or derived")
            elif basis != p["source_kind"]:
                raise ValueError("Synthetic/external evidence basis must match its origin")
            if basis == "visible":
                # Exact raw HP, energy, timer ticks and stat stage are not
                # publicly shown numerically in ordinary GBL footage.
                if m.group(2) not in {"active", "shields"} and m.group(4) != "species_id":
                    raise ValueError("Hidden exact numeric state cannot be directly visible")
            if basis == "derived":
                if "method" not in item:
                    raise ValueError("Derived state must specify extraction method")
                _str(item["method"], "derivation method")
            elif "method" in item:
                raise ValueError("Derivation method only allowed for derived states")
            has_exact = "expected" in item
            has_range = "lower" in item or "upper" in item
            if has_exact == has_range:
                raise ValueError("Each observation must have exact or bounded range")
            if has_range:
                if not {"lower", "upper"} <= set(item):
                    raise ValueError("Numeric uncertainty must have lower and upper")
                if basis == "visible":
                    raise ValueError("Visible claims must state exact public value")
                _number(item["lower"], "lower")
                _number(item["upper"], "upper")
                if item["lower"] > item["upper"]:
                    raise ValueError("Inverted numeric evidence range")
                if m.group(2) in {"active", "shields"} or m.group(4) == "species_id":
                    raise ValueError("Numeric range is not suitable for categorical public state")
            else:
                expected = item["expected"]
                member_field = m.group(4)
                if basis == "derived":
                    raise ValueError("Derived state requires uncertainty interval, not invented exact values")
                if member_field == "species_id":
                    _str(expected, "species identity")
                else:
                    _int(expected, 0, 20000, "observed public/numeric integer")
                    if m.group(2) == "active" and expected not in (0, 1, 2):
                        raise ValueError("Active team slot out of range")
                    if m.group(2) == "shields" and expected > 2:
                        raise ValueError("Shield count out of range")
            assertions += 1
            if assertions > MAX_ASSERTIONS:
                raise ValueError("Fixture exceeds bounded observed assertion limit")
    return fixture


def check_fixture(fixture: dict, model_trace: list[dict]) -> dict:
    """Compare author-reported observations; never certify source authenticity.

    A fixture with 1 assertion can validate 1 assertion, not the other 1000
    unobserved state variables or its own claimant's source credibility.
    """
    validate_fixture(fixture)
    if type(model_trace) is not list or not model_trace:
        raise ValueError("A nonempty complete model trace is required")
    _validate_trace(model_trace)
    seen = []
    checks = 0
    passed = 0
    discrepancies = []
    for cp in fixture["checkpoints"]:
        i = cp["trace_index"]
        if i >= len(model_trace):
            discrepancies.append({
                "trace_index": i, "path": "checkpoint",
                "reason": "missing_model_checkpoint", "source_locator": None})
            continue
        state = model_trace[i]
        if state["turn"] != cp["turn"] or state["phase"] != cp["phase"]:
            discrepancies.append({
                "trace_index": i, "path": "checkpoint",
                "reason": "turn_or_phase_mismatch",
                "expected": {"turn": cp["turn"], "phase": cp["phase"]},
                "actual": {"turn": state["turn"], "phase": state["phase"]},
                "source_locator": None})
        for obs in cp["observations"]:
            checks += 1
            actual = _path_value(state, obs["path"])
            # Only the *active* Pokémon is directly on screen. Requiring
            # an active visible species blocks hindsight/later-backline
            # fields from masquerading as a frame observation.
            m = PATH.fullmatch(obs["path"])
            if (obs["basis"] == "visible" and m.group(4) == "species_id"
                    and int(m.group(3)) != state[m.group(1)]["active"]):
                discrepancies.append({
                    "trace_index": i, "path": obs["path"],
                    "reason": "species_not_visible_in_selected_active_slot",
                    "source_locator": obs["locator"]})
                continue
            if "expected" in obs:
                matched = type(actual) is type(obs["expected"]) and actual == obs["expected"]
                wanted = obs["expected"]
            else:
                matched = (type(actual) in (int, float) and
                           obs["lower"] <= actual <= obs["upper"])
                wanted = {"lower": obs["lower"], "upper": obs["upper"]}
            if matched:
                passed += 1
            else:
                discrepancies.append({
                    "trace_index": i, "path": obs["path"],
                    "reason": "observed_field_mismatch",
                    "expected": wanted, "actual": actual,
                    "source_locator": obs["locator"]})
        seen.append(i)
    payload = json.dumps(fixture, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False).encode("utf-8")
    trace_bytes = json.dumps(model_trace, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False).encode("utf-8")
    origin = fixture["provenance"]["source_kind"]
    return {
        "status": "partial_observation_comparison_not_independent_parity_certification",
        "fixture_id": fixture["fixture_id"],
        "fixture_sha256": sha256(payload).hexdigest(),
        "model_trace_sha256": sha256(trace_bytes).hexdigest(),
        "source_kind_user_declared_not_authenticated": origin,
        "reference_user_declared": fixture["provenance"]["source_ref"],
        "mechanic_tags_user_declared": fixture["mechanic_tags"],
        "model_trace_checkpoints": len(model_trace),
        "fixture_checkpoints": len(fixture["checkpoints"]),
        "observation_assertions_compared": checks,
        "observation_assertions_matched": passed,
        "discrepancies": discrepancies,
        "matched_all_provided_observations": not discrepancies,
        "unobserved_state_not_assumed_matching": True,
        "phase_alignment_is_reviewer_hypothesis_not_in_game_fact": True,
        "recording_rights_independently_audited": False,
        "recording_authenticity_independently_audited": False,
        "independently_certified_2026_game_parity": False,
        "eligible_for_strategic_ranking": False,
        "note": ("A passing sparse fixture is not complete 3v3 parity. "
                 "Review dates, source rights, exact replay synchronization, "
                 "unknown HP/energy and external corroboration separately."),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare a locally reviewed sparse replay fixture to full experimental trace")
    parser.add_argument("--fixture", required=True, help="Private reviewed fixture JSON")
    parser.add_argument("--trace", required=True, help="Private experimental trace JSON")
    args = parser.parse_args(argv)
    # The private-path guard also rejects symlinks into the Git checkout.
    from pathlib import Path
    try:
        from countercurrent.today_log import _private_path
    except ModuleNotFoundError:
        # Also runnable from the research_engine working directory in CI.
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from countercurrent.today_log import _private_path
    fixture_path = _private_path(Path(args.fixture))
    trace_path = _private_path(Path(args.trace))
    with fixture_path.open(encoding="utf-8") as f:
        fixture = json.load(f)
    with trace_path.open(encoding="utf-8") as f:
        trace = json.load(f)
    print(json.dumps(check_fixture(fixture, trace), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
