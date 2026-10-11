"""Replay video *observation* parity against experimental 2026 3v3 phase traces.

A video can show active Pokémon, public shields and approximate HP bars.
It usually cannot reveal a hidden backline, exact HP/IVs, opponent energy,
unseen moves or internal stat stages. This tool compares only explicitly
annotated visible/inferred facts. It NEVER promotes a matching synthetic
or user-labeled 'human' fixture to independently certified game parity.

No footage is uploaded, scanned or automatically parsed. Read-only local
inputs stay outside the source repository; consent/licensing is a *recorded
claim*, not verified by software.
"""
from __future__ import annotations

import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re

if __package__:
    from .phase_trace_parity import PHASES, _validate_trace
else:
    from phase_trace_parity import PHASES, _validate_trace


MECHANIC_CASES = (
    "fast_1_turn", "fast_2_turn", "fast_3_turn",
    "fast_4_turn", "fast_5_turn", "cmp", "shield_and_stage",
    "post_charge_zero_turn_swap", "forced_swap", "charge_vs_fast_ko",
    "fast_leak", "fast_sneak", "normal_quick_swap",
    "complete_three_vs_three", "special_form",
)
KINDS = frozenset({
    "active_species", "public_shields", "active_hp_range",
    "energy_range", "revealed_fast_move", "revealed_charged_move",
})
DIRECT = frozenset({"active_species", "public_shields",
                    "revealed_fast_move", "revealed_charged_move"})
RANGED = frozenset({"active_hp_range", "energy_range"})
SOURCES = frozenset({
    "synthetic", "external_simulator", "human_gbl_recording",
})
SCOPES = frozenset({"source_only_external", "private_owner_consent",
                   "licensed_public", "synthetic_test"})
BASIS = frozenset({"direct_frame", "video_bar_estimate",
                   "reviewed_fast_action_count", "synthetic_fixture"})
CASE_MAX_OBSERVATIONS = 2500
SHA = re.compile(r"^[a-f0-9]{64}$")


def _object(value, *, required: set[str], optional: set[str] = frozenset()) -> dict:
    if type(value) is not dict or not required <= value.keys() or (
            set(value) - required - set(optional)):
        raise ValueError("Invalid evidence object keys: unexpected or missing field")
    return value


def _name(value, field: str) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError(field + " must be nonempty text")
    if value.strip().lower() in {"?", "unknown", "none", "unseen"}:
        raise ValueError(field + " must not invent unknown information")
    return value


def _int(value, what, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(what + " outside integer bounds")
    return value


def _interval(v, *, kind: str) -> tuple[int, int]:
    _object(v, required={"min", "max"})
    top = 100 if kind == "energy_range" else 10000
    lo, hi = _int(v["min"], "interval min", 0, top), _int(v["max"], "interval max", 0, top)
    if lo > hi:
        raise ValueError("Evidence interval min exceeds max")
    return lo, hi


def validate_evidence(raw: dict) -> dict:
    """Validate an independently annotated fixture, never authenticate its claims."""
    _object(raw, required={
        "schema_version", "case_id", "mechanic_case", "observed_date",
        "format_id", "source", "observations",
    })
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        raise ValueError("Unsupported evidence schema version")
    _name(raw["case_id"], "case_id")
    _name(raw["format_id"], "format_id")
    if raw["mechanic_case"] not in MECHANIC_CASES:
        raise ValueError("Unknown mechanical acceptance case")
    if type(raw["observed_date"]) is not str:
        raise ValueError("Exact observed_date required")
    try:
        date.fromisoformat(raw["observed_date"])
    except ValueError as exc:
        raise ValueError("Exact ISO recording date required") from exc
    source = _object(raw["source"], required={
        "kind", "reference", "media_sha256", "permission_scope",
        "reviewer_ids", "review_status",
    })
    if source["kind"] not in SOURCES:
        raise ValueError("Unknown evidence source kind")
    _name(source["reference"], "source reference")
    if type(source["media_sha256"]) is not str or not SHA.fullmatch(source["media_sha256"]):
        raise ValueError("Media SHA256 must be lower-case 64-digit hex")
    if source["permission_scope"] not in SCOPES:
        raise ValueError("Unreviewed evidence use permission")
    if type(source["reviewer_ids"]) is not list or any(
            type(x) is not str or not x.strip() for x in source["reviewer_ids"]):
        raise ValueError("Reviewer IDs must be a text array")
    if len(source["reviewer_ids"]) != len({x.strip().casefold() for x in source["reviewer_ids"]}):
        raise ValueError("Reviewer IDs must be distinct")
    if source["kind"] == "human_gbl_recording":
        if (source["permission_scope"] not in ("private_owner_consent", "licensed_public")
                or len(source["reviewer_ids"]) < 2
                or source["review_status"] != "annotated_claim_unverified"):
            raise ValueError("Human video needs explicit consent and two declared reviewers; still unverified")
    elif source["kind"] == "synthetic":
        if (source["permission_scope"] != "synthetic_test" or
                source["review_status"] != "synthetic_test_only" or
                source["reviewer_ids"]):
            raise ValueError("Synthetic fixtures may not impersonate reviewed footage")
    elif (source["permission_scope"] != "source_only_external" or
          source["review_status"] != "external_unverified"):
        raise ValueError("External simulator source must remain unverified")
    entries = raw["observations"]
    if type(entries) is not list or not 1 <= len(entries) <= CASE_MAX_OBSERVATIONS:
        raise ValueError("Evidence must provide 1..2500 observable constraints")
    dedup = set()
    old_index, old_frame = -1, -1
    for i, row in enumerate(entries):
        _object(row, required={
            "checkpoint_index", "turn", "phase", "frame_time_ms",
            "side", "kind", "value", "basis",
        })
        k = _int(row["checkpoint_index"], "checkpoint_index", 0, 100000)
        _int(row["turn"], "turn", 0, 20000)
        frame = _int(row["frame_time_ms"], "frame time", 0, 86400000)
        if k < old_index or frame < old_frame:
            raise ValueError("Video checkpoints and frames must be chronological")
        old_index, old_frame = k, frame
        if row["phase"] not in PHASES or row["side"] not in ("a", "b"):
            raise ValueError("Unknown phase or side in observation")
        kind, basis = row["kind"], row["basis"]
        if kind not in KINDS or basis not in BASIS:
            raise ValueError("Unsupported observed dimension or provenance basis")
        if source["kind"] == "synthetic":
            if basis != "synthetic_fixture":
                raise ValueError("Synthetic fixtures must carry synthetic provenance")
        elif basis == "synthetic_fixture":
            raise ValueError("A real video/source cannot use synthetic observation basis")
        if source["kind"] == "human_gbl_recording":
            if kind in DIRECT and basis != "direct_frame":
                raise ValueError("Revealed species/shields/moves require a direct reviewed frame")
            if kind == "active_hp_range" and basis != "video_bar_estimate":
                raise ValueError("HP precision must be labeled a bar estimate")
            if kind == "energy_range":
                if row["side"] == "b" and basis != "reviewed_fast_action_count":
                    raise ValueError("Opponent energy is hidden; only a labeled derived range is allowed")
                if row["side"] == "a" and basis not in (
                        "video_bar_estimate", "reviewed_fast_action_count"):
                    raise ValueError("Player energy range needs a stated basis")
        if kind == "public_shields":
            _int(row["value"], "public_shields", 0, 2)
        elif kind in RANGED:
            _interval(row["value"], kind=kind)
        else:
            _name(row["value"], "observed source species/move")
        # One observation kind per side and checkpoint; multiple checked
        # moves can use different checkpoints with source frame evidence.
        key = (k, row["side"], kind)
        if key in dedup:
            raise ValueError("Duplicate observation for a checkpoint/side/dimension")
        dedup.add(key)
    if (source["kind"] == "human_gbl_recording" and
            not any(x["basis"] == "direct_frame" for x in entries)):
        raise ValueError("Human video case needs at least one directly visible reviewed fact")
    return raw


def _outcome(row: dict, state: dict) -> tuple[bool, object]:
    side = state[row["side"]]
    member = side["members"][side["active"]]
    kind, value = row["kind"], row["value"]
    if kind == "active_species":
        actual = member["species_id"]
        return actual == value, actual
    if kind == "public_shields":
        actual = side["shields"]
        return actual == value, actual
    if kind == "active_hp_range":
        actual = member["hp"]
        return value["min"] <= actual <= value["max"], actual
    if kind == "energy_range":
        actual = member["energy"]
        return value["min"] <= actual <= value["max"], actual
    if kind == "revealed_fast_move":
        actual = member["fast_move_id"]
        return actual == value, actual
    if kind == "revealed_charged_move":
        actual = member["charged_move_ids"]
        return value in actual, list(actual)
    raise ValueError("Unknown observation")


def compare_video_observations(evidence: dict, trace: list[dict], *,
                               action_uses: dict[tuple[int, str, str], str] | None = None,
                               max_discrepancies: int = 100,
                               media_digest_locally_checked: bool = False) -> dict:
    """Compare only explicit observed facts, never full internal/hidden state.

    Checkpoint alignment is MANUALLY asserted, then separately checked.
    The result cannot establish independent Niantic parity regardless of
    whether the caller labels a synthetic trace human footage.
    """
    validate_evidence(evidence)
    if type(trace) is not list or not trace:
        raise ValueError("A nonempty simulator phase trace is required")
    _validate_trace(trace)
    # Equipped moves are only possible actions, not proof that an attack was
    # USED on screen. A cast/fast-start must be tied to a particular replay
    # checkpoint before a visible move-use annotation can pass.
    if action_uses is None:
        action_uses = {}
    if type(action_uses) is not dict:
        raise ValueError("Executed move events must be an explicit mapping")
    move_phases = {
        "revealed_fast_move": "after_fast_resolution",
        "revealed_charged_move": "after_charged",
    }
    for key, move_id in action_uses.items():
        if (type(key) is not tuple or len(key) != 3 or
                type(key[0]) is not int or not 0 <= key[0] < len(trace) or
                key[1] not in ("a", "b") or key[2] not in move_phases or
                type(move_id) is not str or not move_id or
                trace[key[0]]["phase"] != move_phases[key[2]]):
            raise ValueError("Invalid checkpoint-bound actual move event")
    _int(max_discrepancies, "max_discrepancies", 1, 2500)
    if type(media_digest_locally_checked) is not bool:
        raise ValueError("Media digest check must be an explicit boolean")
    findings = []
    passed = 0
    by_kind = {kind: {"checked": 0, "matched": 0, "failed": 0} for kind in sorted(KINDS)}
    for n, row in enumerate(evidence["observations"]):
        index = row["checkpoint_index"]
        issue = None
        actual = None
        if index >= len(trace):
            issue = "checkpoint_not_emitted_by_engine"
        else:
            checkpoint = trace[index]
            if row["turn"] != checkpoint["turn"] or row["phase"] != checkpoint["phase"]:
                issue = "unmatched_turn_or_phase"
                actual = {"turn": checkpoint["turn"], "phase": checkpoint["phase"]}
            else:
                ok, actual = _outcome(row, checkpoint)
                if row["kind"] in ("revealed_fast_move", "revealed_charged_move"):
                    event = action_uses.get((index, row["side"], row["kind"]))
                    if event is None:
                        issue = "executed_move_not_proven_at_checkpoint"
                        actual = "no_checkpoint_bound_executed_move_event"
                    else:
                        # The recorded attack must match the video AND be a
                        # source-equipped move on that active team member.
                        actual = event
                        if not ok or event != row["value"]:
                            issue = "observed_dimension_mismatch"
                elif not ok:
                    issue = "observed_dimension_mismatch"
        counter = by_kind[row["kind"]]
        counter["checked"] += 1
        if issue is None:
            passed += 1
            counter["matched"] += 1
        else:
            counter["failed"] += 1
            if len(findings) < max_discrepancies:
                findings.append({
                    "observation_index": n,
                    "checkpoint_index": index,
                    "side": row["side"],
                    "kind": row["kind"],
                    "reason": issue,
                    "expected_observation": row["value"],
                    "actual_engine_value_or_alignment": actual,
                    "frame_time_ms": row["frame_time_ms"],
                    "basis": row["basis"],
                })
    source = evidence["source"]
    return {
        "status": "annotated_visible_dimensions_only_not_full_replay_parity",
        "case_id": evidence["case_id"],
        "mechanic_case": evidence["mechanic_case"],
        "format_id": evidence["format_id"],
        "observed_date": evidence["observed_date"],
        "source_kind_unverified": source["kind"],
        "source_reference_unverified": source["reference"],
        "media_sha256_claim_unverified": source["media_sha256"],
        "local_media_bytes_digest_checked_not_authenticated": media_digest_locally_checked,
        "reviewer_count_declared_not_authenticated": len(source["reviewer_ids"]),
        "video_rights_declared_not_authenticated": source["permission_scope"],
        "observations_checked": len(evidence["observations"]),
        "observations_matched": passed,
        "observations_failed": len(evidence["observations"]) - passed,
        "observed_dimensions": {k: v for k, v in by_kind.items() if v["checked"]},
        "all_provided_observations_match": passed == len(evidence["observations"]),
        "executed_move_evidence_caller_supplied_not_authenticated": True,
        "discrepancies": findings,
        "truncated_discrepancies": (
            len(evidence["observations"]) - passed > len(findings)),
        "manual_phase_alignment_confirmed_by_external_authority": False,
        "whole_three_vs_three_state_compared": False,
        "hidden_bench_HP_energy_IVs_inferred": False,
        "independently_certified_real_game_parity": False,
        "eligible_for_strategic_ranking": False,
        "warning": ("Match means only these manually aligned visible/derived "
                    "observations agree with an experimental simulator trace. "
                    "Equipped moves without checkpoint-bound executions do not prove "
                    "an attack was used. No unobserved energy, bench Pokémon, "
                    "IVs, battle policy or game replay authenticity was certified."),
    }


def mechanics_coverage_ledger(reports: list[dict]) -> dict:
    """Prevent one synthetic match from being mistaken for full parity coverage."""
    if type(reports) is not list:
        raise ValueError("Reports must be an array")
    seen = set()
    cases = {}
    for r in reports:
        required = {"case_id", "mechanic_case", "source_kind_unverified",
                    "observations_failed", "observations_checked",
                    "all_provided_observations_match",
                    "independently_certified_real_game_parity"}
        _object(r, required=required, optional=set(r) - required)
        key = _name(r["case_id"], "case_id")
        if key in seen:
            raise ValueError("Duplicate parity case id in ledger")
        seen.add(key)
        if r["mechanic_case"] not in MECHANIC_CASES or r["source_kind_unverified"] not in SOURCES:
            raise ValueError("Invalid evidence in parity ledger")
        if type(r["independently_certified_real_game_parity"]) is not bool or r["independently_certified_real_game_parity"]:
            raise ValueError("Do not import a self-certified parity report")
        _int(r["observations_checked"], "observations_checked", 1, CASE_MAX_OBSERVATIONS)
        _int(r["observations_failed"], "observations_failed", 0, CASE_MAX_OBSERVATIONS)
        if r["observations_failed"] > r["observations_checked"] or (
                type(r["all_provided_observations_match"]) is not bool or
                r["all_provided_observations_match"] != (r["observations_failed"] == 0)):
            raise ValueError("Inconsistent parity report")
        label = r["mechanic_case"]
        cases.setdefault(label, []).append({
            "case_id": key,
            "source": r["source_kind_unverified"],
            "visible_observation_status": (
                "match_not_certified" if r["all_provided_observations_match"]
                else "mismatch_or_alignment_failure"),
        })
    return {
        "status": "review_coverage_ledger_no_parity_certification",
        "total_case_families_required": len(MECHANIC_CASES),
        "mechanic_cases": [{
            "case": label,
            "examples": cases.get(label, []),
            "coverage": (
                "not_submitted" if label not in cases
                else "has_human_annotation_unverified" if any(
                    x["source"] == "human_gbl_recording"
                    for x in cases[label])
                else "synthetic_or_simulator_only"),
        } for label in MECHANIC_CASES],
        "complete_independently_reviewed_2026_parity": False,
        "optimizer_ranking_allowed": False,
        "note": ("Presence of human-labeled cases is not review authentication. "
                 "The tool cannot certify evidence provenance, reconstruct "
                 "hidden team states, or declare acceptance thresholds met."),
    }


def parse_action_use_manifest(raw: dict) -> dict[tuple[int, str, str], str]:
    """Strict local companion manifest; not a second video evidence schema.

    Only an explicitly recorded action at a particular phase checkpoint can
    establish actual use. Source identity and video consent remain unverified.
    """
    _object(raw, required={"schema_version", "events"})
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        raise ValueError("Unsupported actual move-use manifest schema")
    events = raw["events"]
    if type(events) is not list or len(events) > CASE_MAX_OBSERVATIONS:
        raise ValueError("Actual move-use manifest events must be a bounded array")
    parsed = {}
    for event in events:
        _object(event, required={
            "checkpoint_index", "side", "kind", "move_id",
        })
        index = _int(event["checkpoint_index"], "checkpoint_index", 0, 100000)
        side, kind = event["side"], event["kind"]
        if type(side) is not str or side not in ("a", "b") or (
                type(kind) is not str or
                kind not in ("revealed_fast_move", "revealed_charged_move")):
            raise ValueError("Unrecognized trainer or actual move-use kind")
        move_id = _name(event["move_id"], "executed move_id")
        key = (index, side, kind)
        if key in parsed:
            raise ValueError("Duplicate actual move-use event for same checkpoint/side/kind")
        parsed[key] = move_id
    return parsed


def _private_file(path: str) -> Path:
    root = Path(__file__).resolve().parent.parent
    specified = Path(path).expanduser()
    if specified.is_symlink() or not specified.is_file():
        raise ValueError("Input must be a regular local file, not a symlink")
    resolved = specified.resolve()
    if root == resolved or root in resolved.parents:
        raise ValueError("Private footage annotations may not be read from the Git checkout")
    return resolved


def _private_read(path: str) -> object:
    with _private_file(path).open(encoding="utf-8") as f:
        return json.load(f)


def check_local_media_sha256(path: str, expected_sha256: str) -> bool:
    """Verify exactly the local video bytes; do not assert reviewer authenticity."""
    if type(expected_sha256) is not str or not SHA.fullmatch(expected_sha256):
        raise ValueError("Media digest must be lower-case 64-digit hex")
    digest = sha256()
    with _private_file(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected_sha256:
        raise ValueError("Local media file SHA256 disagrees with evidence manifest")
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Local evidence-to-simulator observable parity audit")
    parser.add_argument("--evidence", required=True, help="Local JSON review annotations outside repo")
    parser.add_argument("--trace", required=True, help="Local JSON engine trace outside repo")
    parser.add_argument("--action-events",
                        help="Optional local checkpoint-bound executed move events, outside repo")
    parser.add_argument("--media-file", help="Optional local video bytes for SHA256 verification; never uploaded")
    args = parser.parse_args(argv)
    evidence = _private_read(args.evidence)
    validate_evidence(evidence)
    checked = (check_local_media_sha256(
        args.media_file, evidence["source"]["media_sha256"])
        if args.media_file else False)
    action_uses = (parse_action_use_manifest(_private_read(args.action_events))
                   if args.action_events else None)
    report = compare_video_observations(
        evidence, _private_read(args.trace), action_uses=action_uses,
        media_digest_locally_checked=checked)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

