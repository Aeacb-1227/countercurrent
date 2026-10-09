"""Create an auditable upstream-change report suitable for manual review.

A new Game Master entry is *detected*, not automatically classified as playable.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

CATEGORIES = ("pokemon", "moves", "sections")
KINDS = ("added", "removed", "modified")


def build_report(diff: dict, manifest: dict, *, limit: int = 30) -> tuple[bool, str]:
    for category in CATEGORIES:
        for kind in KINDS:
            val = diff.get(category, {}).get(kind)
            if not isinstance(val, list) or any(not isinstance(x, str) for x in val):
                raise ValueError("Malformed Game Master diff")
    if not isinstance(manifest.get("sha256"), str) or len(manifest["sha256"]) != 64:
        raise ValueError("Missing source fingerprint")
    totals = {cat: {k: len(diff[cat][k]) for k in KINDS} for cat in CATEGORIES}
    any_change = any(v for cat in CATEGORIES for v in totals[cat].values())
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
        md.append("No changes in monitored game mechanics, move records, or rules sections from the pinned baseline.")
    else:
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
        "issue_key": "countercurrent-" + manifest["sha256"][:16]
    }, indent=2) + "\n", encoding="utf-8")
    print(report)
    print(f"Changed: {changed}")


if __name__ == "__main__":
    main()
