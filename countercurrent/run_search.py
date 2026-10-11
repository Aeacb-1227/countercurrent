"""Headless, saved team-search runs for humans and repository-capable agents."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile

from .adaptive_search import optimize_request
from .catalog import Catalog
from .experiment_cache import ExperimentCache
from .experiments import count, experiment_request, obj
from .guided_search import guided_request
from .today_log import _private_path
from .validation import evaluate_frozen


def run_request(catalog, request, *, cache=None, progress=None, cancelled=None):
    """Use existing engine requests unchanged, without starting a web server.

    Plain experiments run once. An experiment envelope uses multi-round search;
    omitting its scenarios selects the explicitly synthetic guided workflow.
    """
    if type(request) is not dict:
        raise ValueError("Team-search request must be an object")
    options = dict(cache=cache, progress=progress, cancelled=cancelled)
    if "experiment" not in request:
        return experiment_request(catalog, request, **options)
    obj(request, {"experiment", "rounds", "beam_width", "scenario_count", "scenario_seed"}, {"experiment"})
    experiment = request["experiment"]
    if type(experiment) is not dict:
        raise ValueError("experiment must be an object")
    if "scenarios" not in experiment:
        return guided_request(catalog, request, **options)
    if "scenario_count" in request or "scenario_seed" in request:
        raise ValueError("Automatic opponent settings cannot accompany explicit scenarios")
    return optimize_request(catalog, request, **options)


def summarize(catalog, report, *, top=5, holdout=None):
    """Compact evidence-linked output; preserve discovery ordering on holdout."""
    count(top, 1, 200, "top")
    held = {r["team_id"]: r for r in holdout["results_in_frozen_discovery_order_not_test_ranked"]} if holdout else {}
    lines = ["# Countercurrent saved search", "", f"Format label: {report['format_id']}",
             f"Run: {report['run_id']}",
             "Experimental shortlist within this tested battery; not verified live GBL rankings or win probabilities.",
             "Reference IVs are assumptions unless an exact IV spread is recorded. Ownership is not established.", ""]
    if report.get("opponent_generation"):
        lines += ["Opponents: automatic synthetic source sample, not observed live meta.", ""]
    selected = list(report["results"][:top])
    original = next((r for r in report["results"] if r["team_id"] == report.get("original_team_id")), None)
    if original is not None and original not in selected:
        selected.append(original)
    for row in selected:
        rank = next(i for i, r in enumerate(report["results"], 1) if r["team_id"] == row["team_id"])
        label = " (submitted original)" if row is original else ""
        lines += [f"## Candidate {rank}{label}", f"Team ID: {row['team_id']}"]
        for slot, member in enumerate(row["team"], 1):
            species = catalog.species[member["species_id"]]["speciesName"]
            moves = [catalog.moves[m].get("name", m) for m in [member["fast_move"], *member["charged_moves"]]]
            ivs = member.get("ivs", "source reference")
            lines.append(f"{slot}. {species} ({member['species_id']}): {' / '.join(moves)}; IVs: {ivs}")
        lines += [f"Best tested policy: {row['best_tested_policy']}",
                  f"Battery utility bounds: {row['battery_utility_bounds']}; worst tested opponent-policy lower bound: {row['robust_tested_policy_lower_bound']}",
                  f"Resolved cells: {row['resolved_cells']}/{row['total_cells']}"]
        weak = sorted(row["scenario_bounds"].items(), key=lambda item: (item[1][0], item[0]))[:3]
        lines.append("Weakest tested scenarios: " + "; ".join(f"{sid}: {bounds}" for sid, bounds in weak))
        if row.get("unresolved_reasons"):
            lines.append("Unresolved: " + json.dumps(row["unresolved_reasons"], sort_keys=True))
        if "paired_delta_bounds_vs_original_same_policy" in row:
            lines.append(f"Paired change vs original under the same policies: {row['paired_delta_bounds_vs_original_same_policy']}")
        if row["team_id"] in held:
            lines.append(f"Frozen-policy holdout utility bounds: {held[row['team_id']]['battery_utility_bounds']} (no policy reselection or test reranking)")
        lines.append("")
    lines += ["## Scope and limitations", *[f"- {limit}" for limit in report["limits"]]]
    if holdout:
        lines.append("- " + holdout["note"])
    lines += ["", "Full teams, coverage, policies, scenarios, traces and dependency hashes are in report.json."]
    return "\n".join(lines) + "\n"


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON value")))


def _save(directory, name, content):
    fd, temporary = tempfile.mkstemp(dir=directory, prefix="run-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, directory / name)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--request", help="Existing experiment, optimizer or guided JSON request")
    source.add_argument("--anchor", action="append", help="Exact source form to retain; repeat for a core (moves/order free)")
    parser.add_argument("--format-id", help="Anchor-mode label (default great-hypothesis), not a legality check")
    parser.add_argument("--output-dir", required=True, help="NEW private directory outside Git; never overwrite a saved run")
    parser.add_argument("--db", default=str(Path.home() / ".cache/countercurrent/experiments.sqlite3"))
    parser.add_argument("--holdout", help="Optional explicit frozen-evaluation request on separate opponents")
    parser.add_argument("--top", type=int, default=5)
    args = parser.parse_args(argv)
    if args.request and args.format_id is not None:
        parser.error("--format-id applies only to --anchor; edit a saved request's format_id explicitly")
    try:
        count(args.top, 1, 200, "top")
        request = _read(args.request) if args.request else {
            "experiment": {"mode": "search", "format_id": args.format_id or "great-hypothesis",
                           "anchors": [{"species_id": species} for species in args.anchor],
                           "max_candidates": 12, "search_seed": 0},
            "rounds": 3, "beam_width": 3, "scenario_count": 4, "scenario_seed": 1701}
        holdout_request = _read(args.holdout) if args.holdout else None
        output = _private_path(Path(args.output_dir) / "request.json").parent
        output.mkdir(mode=0o700, parents=True, exist_ok=False)
        render = lambda value: json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
        _save(output, "request.json", render(request))
        manifest = {"schema_version": 1, "state": "prepared", "request_file": "request.json",
                    "eligible_for_strategic_ranking": False}
        _save(output, "manifest.json", render(manifest))
        if holdout_request is not None:
            _save(output, "holdout-request.json", render(holdout_request))
        catalog = Catalog.pinned()
        print("Running declared experimental battery; results will be saved to " + str(output), file=sys.stderr)
        with ExperimentCache(args.db) as cache:
            report = run_request(catalog, request, cache=cache)
            _save(output, "report.json", render(report))
            # Persist discovery before holdout; a rejected holdout must not lose it.
            _save(output, "summary.md", summarize(catalog, report, top=args.top))
            manifest.update(state="discovery_complete", run_id=report["run_id"],
                            dependencies=report["dependencies"], report_file="report.json", summary_file="summary.md")
            _save(output, "manifest.json", render(manifest))
            if holdout_request is not None:
                held = evaluate_frozen(catalog, report, holdout_request, cache=cache)
                _save(output, "holdout.json", render(held))
                _save(output, "summary.md", summarize(catalog, report, top=args.top, holdout=held))
        manifest.update(state="complete", completed_at=datetime.now(timezone.utc).isoformat(),
                        holdout_file="holdout.json" if holdout_request is not None else None)
        _save(output, "manifest.json", render(manifest))
        print((output / "summary.md").read_text(encoding="utf-8"))
        print("Saved run: " + str(output))
        return 0
    except (ValueError, TypeError, KeyError, OSError) as exc:
        print("Search failed: " + str(exc) + ". Any completed discovery files remain in the output directory.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Search interrupted; completed files and cached cells remain available.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
