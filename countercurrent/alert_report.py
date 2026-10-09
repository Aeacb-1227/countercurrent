"""Create an auditable upstream-change report suitable for manual review.

A new Game Master entry is *detected*, not automatically classified as playable.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from re import fullmatch

from .cpm_source_monitor import SOURCE_REFERENCE
from pathlib import Path

CATEGORIES = ("pokemon", "moves", "sections")
KINDS = ("added", "removed", "modified")


def _validated_cpm_review(diff: dict, manifest: dict) -> dict | None:
    """Keep the source review and manifest in lockstep, or fail closed."""
    section = diff.get("reference_sources")
    if section is None:
        if "cpm_source" in manifest:
            raise ValueError("CPM source report missing from diff")
        return None
    if type(section) is not dict or set(section) != {"cpm_source"}:
        raise ValueError("Malformed CPM source report")
    review = section["cpm_source"]
    if type(review) is not dict or set(review) != {
            "source_url", "pinned_blob_sha", "observed_blob_sha", "changed"}:
        raise ValueError("Malformed CPM source review fields")
    if review["source_url"] != SOURCE_REFERENCE:
        raise ValueError("Untrusted CPM source URL")
    for name in ("pinned_blob_sha", "observed_blob_sha"):
        if (type(review[name]) is not str or
                fullmatch(r"[0-9a-f]{40}", review[name]) is None):
            raise ValueError("Invalid CPM source digest")
    if (type(review["changed"]) is not bool or
            review["changed"] != (
                review["pinned_blob_sha"] != review["observed_blob_sha"])):
        raise ValueError("Incoherent CPM source change classification")
    if manifest.get("cpm_source") != review:
        raise ValueError("CPM review does not match source manifest")
    return review


def report_issue_key(manifest: dict) -> str:
    """Deduplicate independent Game Master *and* CPM-source changes."""
    gm = manifest["sha256"]
    source = manifest.get("cpm_source")
    cpm = "" if source is None else source["observed_blob_sha"]
    return "countercurrent-" + sha256((gm + ":" + cpm).encode("ascii")).hexdigest()[:16]


def build_report(diff: dict, manifest: dict, *, limit: int = 30) -> tuple[bool, str]:
    for category in CATEGORIES:
        for kind in KINDS:
            val = diff.get(category, {}).get(kind)
            if not isinstance(val, list) or any(not isinstance(x, str) for x in val):
                raise ValueError("Malformed Game Master diff")
    if not isinstance(manifest.get("sha256"), str) or len(manifest["sha256"]) != 64:
        raise ValueError("Missing source fingerprint")
    cpm = _validated_cpm_review(diff, manifest)
    totals = {cat: {k: len(diff[cat][k]) for k in KINDS} for cat in CATEGORIES}
    gm_changed = any(v for cat in CATEGORIES for v in totals[cat].values())
    any_change = gm_changed or (cpm is not None and cpm["changed"])
    md = [
        "# Countercurrent upstream mechanics change",
        "",
        f"**PvPoke source snapshot SHA-256:** `{manifest['sha256']}`",
        f"**Source timestamp:** {manifest.get('upstream_timestamp') or 'unknown'}",
        f"**Entries:** {manifest.get('species_count')} Pokémon/forms; {manifest.get('move_count')} moves",
        "",
        "**Not independently verified against Niantic live data.** A new source entry",
        "does not prove release, cup eligibility, or obtainability. Do not silently",
        "replace the trusted baseline or issue a team recommendation from this report.",
        "",
    ]
    if not any_change:
        md.append("No changes in monitored game mechanics, move records, rules sections or CPM implementation provenance from the pinned baseline.")
    else:
        if cpm is not None and cpm["changed"]:
            md += ["## Pinned CP multiplier provenance requires review",
                   "",
                   f"**Pinned PvPoke Pokemon.js blob:** `{cpm['pinned_blob_sha']}`",
                   f"**Observed Pokemon.js blob:** `{cpm['observed_blob_sha']}`",
                   "",
                   "The source implementation changed. This does **not** prove the CP multipliers changed.",
                   "Review the actual multiplier table, level bounds, special forms and independently",
                   "verified game behavior before updating any pinned values.",
                   ""]
        if gm_changed:
            for cat in CATEGORIES:
                md.append(f"## {cat.capitalize()}")
                for kind in KINDS:
                    values = diff[cat][kind]
                    md.append(f"### {kind.capitalize()} ({len(values)})")
                    if not values:
                        md.append("None.")
                    else:
                        md.extend(f"- `{name}`" for name in values[:limit])
                        if len(values) > limit:
                            md.append(f"- ... and {len(values)-limit} additional entries in the attached full diff")
                md.append("")
        md += ["## Next steps", "1. Check the full diff and independent release/patch information.",
               "2. Review effects on damage, energy, eligibility, and current team hypotheses.",
               "3. Update the pinned baseline through a reviewed PR; preserve prior hashes.",
               "4. Re-run mechanics parity and relevant full-team regressions."]
    return any_change, "\n".join(md).rstrip() + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--diff", default="build/source-monitor/diff.json")
    ap.add_argument("--manifest", default="build/source-monitor/current-manifest.json")
    ap.add_argument("--report", default="build/source-monitor/change-report.md")
    ap.add_argument("--status", default="build/source-monitor/alert-status.json")
    args = ap.parse_args()
    diff = json.loads(Path(args.diff).read_text(encoding="utf-8"))
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    changed, report = build_report(diff, manifest)
    Path(args.report).write_text(report, encoding="utf-8")
    Path(args.status).write_text(json.dumps({
        "changed": changed, "sha256": manifest["sha256"],
        "issue_key": report_issue_key(manifest)
    }, indent=2) + "\n", encoding="utf-8")
    print(report)
    print(f"Changed: {changed}")


if __name__ == "__main__":
    main()
