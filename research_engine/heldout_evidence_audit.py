"""Local, conservative video holdout partition leakage checks.

No claimed lineage, uploader or creator identity is authenticated. Different
transcodes with undeclared ancestry cannot be detected through hashes alone.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
import re
if __package__:
    from .observational_parity import _private_read
else:
    from observational_parity import _private_read

SHA = re.compile(r"^[a-f0-9]{64}$")
ROLES = ("training", "validation", "holdout")
SOURCE_RIGHTS = {
    "human_gbl_recording": {"private_owner_consent", "licensed_public"},
    "synthetic": {"synthetic_test"},
    "external_simulator": {"source_only_external"},
}
FIELDS = {
    "case_id", "observed_date", "split", "source_kind", "rights_claim",
    "original_recording_id", "original_media_sha256", "media_sha256",
    "creator_id", "uploader_id", "source_reference",
    "parent_media_sha256s", "used_for_mechanics_tuning",
}


def _id(v, name):
    if type(v) is not str or not v.strip() or len(v) > 256 or (
            v.strip().casefold() in {"unknown", "none", "?", "unseen", "n/a"}):
        raise ValueError(name + " needs explicit source identity")
    return v.strip().casefold()


def _hash(v):
    if type(v) is not str or not SHA.fullmatch(v):
        raise ValueError("Exact lowercase SHA256 required")
    return v


def audit_holdout_partition(data: dict) -> dict:
    if (type(data) is not dict or set(data) != {"schema_version", "cases"}
            or type(data["schema_version"]) is not int
            or data["schema_version"] != 1
            or type(data["cases"]) is not list
            or not 2 <= len(data["cases"]) <= 10000):
        raise ValueError("Invalid bounded holdout partition manifest")
    rows = data["cases"]
    parent = list(range(len(rows)))
    def root(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    def join(i, j):
        i, j = root(i), root(j)
        if i != j:
            parent[j] = i

    first = {}
    seen_cases = defaultdict(list)
    dates = defaultdict(list)
    originals = defaultdict(set)
    sources = Counter()
    for i, row in enumerate(rows):
        if type(row) is not dict or set(row) != FIELDS:
            raise ValueError("Malformed holdout source identity")
        case = _id(row["case_id"], "case_id")
        original = _id(row["original_recording_id"], "original_recording_id")
        creator = _id(row["creator_id"], "creator_id")
        uploader = _id(row["uploader_id"], "uploader_id")
        reference = _id(row["source_reference"], "source_reference")
        media, raw = _hash(row["media_sha256"]), _hash(row["original_media_sha256"])
        lineage = row["parent_media_sha256s"]
        if (type(lineage) is not list or len(lineage) > 32
                or any(type(x) is not str or not SHA.fullmatch(x)
                       for x in lineage) or len(set(lineage)) != len(lineage)):
            raise ValueError("Invalid or duplicated parent recording hashes")
        if type(row["observed_date"]) is not str:
            raise ValueError("Exact observation date required")
        try:
            day = date.fromisoformat(row["observed_date"])
        except ValueError as exc:
            raise ValueError("Invalid exact observation date") from exc
        role, kind = row["split"], row["source_kind"]
        if type(role) is not str or role not in ROLES:
            raise ValueError("Unknown partition role")
        if (type(kind) is not str or kind not in SOURCE_RIGHTS
                or type(row["rights_claim"]) is not str
                or row["rights_claim"] not in SOURCE_RIGHTS[kind]):
            raise ValueError("Inconsistent source permission declaration")
        if type(row["used_for_mechanics_tuning"]) is not bool:
            raise ValueError("Tuning use must be explicitly true or false")
        seen_cases[case].append(i)
        dates[role].append(day)
        originals[original].add(raw)
        sources[kind] += 1
        # Transitive connected components: source copies, original sources,
        # common creators, uploaders and declared parent media all contaminate
        # a holdout partition if any part appears in a different split.
        tokens = {("origin", original), ("creator", creator),
                  ("uploader", uploader), ("reference", reference),
                  ("bytes", media), ("bytes", raw)}
        tokens.update(("bytes", h) for h in lineage)
        for token in tokens:
            if token in first:
                join(i, first[token])
            else:
                first[token] = i

    clusters = defaultdict(list)
    for i in range(len(rows)):
        clusters[root(i)].append(i)
    problems = []
    for group in sorted(clusters.values(), key=min):
        roles = sorted({rows[i]["split"] for i in group})
        if len(roles) > 1:
            problems.append({
                "kind": "shared_recording_or_creator_cross_split",
                "case_ids": sorted(rows[i]["case_id"] for i in group),
                "splits": roles,
            })
    for key, hashes in sorted(originals.items()):
        if len(hashes) > 1:
            problems.append({
                "kind": "same_original_identity_conflicting_raw_hash",
                "original_id_claim": key,
            })
    for key, indexes in sorted(seen_cases.items()):
        if len(indexes) > 1:
            problems.append({"kind": "duplicate_case_id", "case_id": key})
    if not dates["training"] or not dates["holdout"]:
        problems.append({"kind": "training_and_holdout_both_required"})
    else:
        used = [s for s in ROLES if dates[s]]
        for earlier, later in zip(used, used[1:]):
            if max(dates[earlier]) >= min(dates[later]):
                problems.append({
                    "kind": "strict_calendar_holdout_order_violated",
                    "earlier": earlier, "later": later,
                    "latest_earlier_date": max(dates[earlier]).isoformat(),
                    "earliest_later_date": min(dates[later]).isoformat(),
                })
    for row in rows:
        if row["split"] == "holdout" and row["used_for_mechanics_tuning"]:
            problems.append({
                "kind": "holdout_already_exposed_to_mechanics_tuning",
                "case_id": row["case_id"],
            })
    clean = not problems
    return {
        "status": ("declared_partition_check_passed_not_authenticated" if clean
                   else "partition_rejected_leakage_or_chronology"),
        "case_count": len(rows),
        "linked_recording_creator_family_count": len(clusters),
        "split_counts": {s: len(dates[s]) for s in ROLES},
        "source_kind_counts": dict(sorted(sources.items())),
        "declared_partition_passed": clean,
        "findings": problems,
        "unlinked_reencodes_and_undeclared_cross_upload_duplicates_remain_possible": True,
        "evidence_identity_or_permission_independently_authenticated": False,
        "holdout_tuning_nonexposure_independently_authenticated": False,
        "independently_certified_real_game_parity": False,
        "eligible_for_strategic_ranking": False,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Local split/source leakage gate")
    parser.add_argument("--manifest", required=True)
    args = parser.parse_args(argv)
    result = audit_holdout_partition(_private_read(args.manifest))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["declared_partition_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

