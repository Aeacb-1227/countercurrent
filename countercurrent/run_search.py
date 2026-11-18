"""Headless, saved team-search runs for humans and repository-capable agents."""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import sqlite3
import tempfile

from .adaptive_search import optimize_request
from .best_combo import enabled as best_combo_enabled
from .catalog import Catalog
from .experiment_cache import ExperimentCache
from .engine_contract import capabilities, normalize_request
from .coverage_history import continuation_request, combine_discovery, refinement_request
from .experiments import count, experiment_request
from .guided_search import guided_request
from .today_log import _private_path
from .team_roster_overlay import overlay_request, roster_diagnostics, validate_roster
from .validation import evaluate_frozen
from .scenario_ensemble import attach_ensemble


def run_request(catalog, request, *, kind=None, cache=None, progress=None, cancelled=None,
                opponent_evidence=None, loadout_atlas=None):
    """Use existing engine requests unchanged, without starting a web server.

    Plain experiments run once. An experiment envelope uses multi-round search;
    omitting its scenarios selects the explicitly synthetic guided workflow.
    """
    ensemble = None
    if opponent_evidence is not None:
        if kind is not None:
            raise ValueError("Evidence preparation infers the effective engine kind; omit an explicit kind")
        request, ensemble, _ = attach_ensemble(catalog, request, opponent_evidence)
    kind, request, version = normalize_request(request, kind=kind)
    options = dict(cache=cache, progress=progress, cancelled=cancelled)
    atlas_provenance = None
    if loadout_atlas is not None:
        from .loadout_atlas import LoadoutAtlas
        experiment = request.get('experiment', request)
        if kind == 'guided' or experiment.get('mode') != 'search' or 'candidate_builds' in experiment:
            raise ValueError('Loadout atlas requires an explicit source-pool search battery')
        if isinstance(loadout_atlas, LoadoutAtlas):
            options['prepared_pool'], atlas_provenance = loadout_atlas.source_pool(catalog, experiment)
        else:
            with LoadoutAtlas(loadout_atlas) as atlas:
                options['prepared_pool'], atlas_provenance = atlas.source_pool(catalog, experiment)
    engines = {"experiment": experiment_request, "optimize": optimize_request, "guided": guided_request}
    report = engines[kind](catalog, request, **options)
    if version is not None:
        report["interface"] = {"request_schema_version": version, "kind": kind}
    if ensemble is not None:
        report["opponent_evidence"] = ensemble
    if atlas_provenance is not None:
        report['loadout_atlas'] = atlas_provenance
    return report


def owned_forms_request(catalog, request, roster_data):
    """Make an explicit restricted query; never change an independent result."""
    roster = validate_roster(catalog, roster_data)
    if type(request) is not dict:
        raise ValueError("Team-search request must be an object")
    effective = deepcopy(request)
    _, native, _ = normalize_request(effective)
    experiment = native.get("experiment", native)
    if type(experiment) is not dict or experiment.get("mode") != "search":
        raise ValueError("--owned-forms-only requires search mode, not submitted-team review")
    confirmed = sorted(sid for sid in catalog.species if roster.ownership(sid) == "owned_confirmed")
    if not confirmed:
        raise ValueError("No exact source forms have confirmed ownership; unknown is not unowned")
    for anchor in experiment.get("anchors", []):
        if type(anchor) is not dict or anchor.get("species_id") not in confirmed:
            raise ValueError("An anchor's exact form ownership is not confirmed")
    declared = experiment.get("candidate_species")
    if declared is not None:
        if type(declared) is not list or not declared or any(type(sid) is not str or sid not in catalog.species for sid in declared) or len(set(declared)) != len(declared):
            raise ValueError("candidate_species must contain distinct exact source forms")
        confirmed = sorted(set(confirmed) & set(declared))
    if not confirmed:
        raise ValueError("The declared candidate pool has no confirmed-owned exact source forms")
    experiment["candidate_species"] = confirmed
    return effective, {"mode": "explicit_confirmed_owned_forms", "candidate_species": confirmed,
                       "global_search": False, "moves_and_build_readiness_constrained": False,
                       "note": "Separate bounded query over confirmed-owned forms, not a global ranking or proof every selected loadout is currently buildable. Unknown ownership remains unknown."}


def budget_request(request, profile):
    """Explicit search budgets; preserve the complete opponent/policy battery."""
    presets = {"quick": (12, 5000), "standard": (64, 50000), "broad": (200, 100000)}
    if type(profile) is not str or profile not in presets:
        raise ValueError("Unknown search budget profile")
    effective = deepcopy(request)
    _, native, _ = normalize_request(effective)
    experiment = native.get("experiment", native)
    if type(experiment) is not dict or experiment.get("mode") != "search":
        raise ValueError("Search budget profiles apply to open/core discovery, not submitted-team review")
    if experiment.get('opponent_source') == 'weighted_evidence':
        # One candidate uses the entire 8k+ scenario-variant battery.
        presets = {"quick": (1, 500_000), "standard": (3, 1_500_000), "broad": (5, 2_000_000)}
    experiment.update(max_candidates=presets[profile][0], max_battles=presets[profile][1], sampling="balanced")
    if best_combo_enabled(experiment):
        experiment.pop("max_battles")
    return effective


def summarize(catalog, report, *, top=5, holdout=None, roster_overlay=None):
    """Compact evidence-linked output; preserve discovery ordering on holdout."""
    count(top, 1, 200, "top")
    held = {r["team_id"]: r for r in holdout["results_in_frozen_discovery_order_not_test_ranked"]} if holdout else {}
    owned = {r["team_id"]: r for r in roster_overlay["teams_in_input_order"]} if roster_overlay else {}
    lines = ["# Countercurrent saved search", "", f"Format label: {report['format_id']}",
             f"Run: {report['run_id']}",
             "Experimental shortlist within this tested battery; not verified live GBL rankings or win probabilities.",
             "Reference IVs are assumptions unless an exact IV spread is recorded. Ownership is not established.", ""]
    if report.get("ruleset"):
        rules = report["ruleset"]
        lines += [f"Applied ruleset: {rules['ruleset_id']} ({rules['cp_cap']} CP); eligibility: {rules['eligibility_mode']}."]
        manifest = rules.get("release_manifest") or {}
        citation = manifest.get("citation") or {}
        if citation.get("upstream_timestamp") and citation.get("catalog_sha256"):
            lines.append(
                "Release filter cites PvPoke Game Master snapshot "
                f"{citation['upstream_timestamp']} ({citation.get('local_path', 'data/pvpoke/gamemaster.json')}), "
                f"catalog sha256 {citation['catalog_sha256']}. "
                "The released boolean and declared move lists are that snapshot's fields. "
                "Live Niantic legality, current TM access, and cup certification remain unverified.")
        else:
            lines.append("Source-release flags and move pools do not certify live availability or current cup legality.")
        lines.append("")
    if report.get('shield_tree'):
        lines.append(f"Shield tree search: depth={report['shield_tree']['max_depth']}, thrower={report['shield_tree']['thrower_model']}, epsilon={report['shield_tree']['epsilon']}; charge horizon={report['shield_tree']['charge_lookahead_turns']} turns; workers={report['workers']}.")
    if report.get('opponent_moveset_pool'):
        pool = report['opponent_moveset_pool']
        lines.append(f"Opponent moveset pool: enabled={pool['enabled']}; PvPoke recommended weight={pool['meta_weight']}, niche cutoff={pool['niche_cutoff']}, max/member={pool['max_per_member']}; scenarios={pool['original_scenarios']} → {pool['expanded_scenarios']}.")
    if report.get('opponent_moveset_pool', {}).get('source'):
        source = report['opponent_moveset_pool']['source']
        lines.append(f"Moveset source: {source['path']}; sha256={source['sha256']}; downloaded {source['download_date']}.")
    evidence = report.get('verified_meta')
    weighted = evidence and evidence.get('mode') == 'weighted_evidence'
    if weighted:
        lines.append(f"Weighted evidence: {evidence['complete_team_count']} complete ordered team hypotheses.")
        for scope, n in evidence['owner_observations'].items():
            lines.append(f"- Owner {scope}: {n} complete observations.")
        lines.append(f"Owner cup weights: {evidence['owner_cup_weights']}. "
                     f"Mega estimate: {evidence['mega_weight_source']['faced_mega']}/{evidence['mega_weight_source']['sample_size']} faced teams.")
        for source in evidence['sources']:
            lines.append(f"- {source['id']} {source['path']}: n={source['sample_size']}, "
                         f"window={source['window']}, weight={source['weight']:.3g}, "
                         f"rows={source.get('admitted_rows', source['sample_size'])}, sha256={source['sha256']}.")
        lines.append("Owner Mega and Halloween opponents use their own rules as transfer scenarios. "
                     "Public season/term counts overlap. PvPoke contributes zero usage weight. "
                     "Complete row citations, non-team signals, assumptions and exclusions are in report.json.")
    elif evidence:
        lines.append(f"Verified opponent observations: {evidence['observation_count']}; complete compositions: {evidence['complete_team_count']}; exact format {evidence['format_id']}.")
        lines.append('Moves and IVs are source assumptions, not observations. Counts describe the sample only.')
    if not weighted:
        for sid, source in report.get('opponent_sources', {}).items():
            lines.append(f"Opponent {sid}: {source.get('source_ref', source['basis'])}")
    if report.get("opponent_generation"):
        lines += ["Opponents: pinned verified observations; sample counts do not establish a representative current meta.", ""]
    if report.get("opponent_evidence"):
        evidence = report["opponent_evidence"]
        lines += [f"Opponent structures ({evidence['evidence_kind']}): {evidence['discovery_observations']} dated, deduplicated complete teams; {len(evidence['discovery_scenarios'])} explicit loadout/order hypotheses.",
                  f"Battery sections: structure hypotheses={len(evidence['battery_sections']['observed_structure_hypotheses'])}, broad probes={len(evidence['battery_sections']['broad_discovery_probes'])}, adversarial stress={len(evidence['battery_sections']['adversarial_stress'])}.",
                  "Unknown moves and IVs remain assumptions; sample weights are not population probabilities.",
                  f"Excluded observations: {len(evidence['excluded_observations'])}; independent later holdout available={evidence['split']['independent_holdout_available']}.", ""]
    if report.get("collection_scope"):
        scope = report["collection_scope"]
        lines += [scope["note"], f"Restricted candidate forms: {', '.join(scope['candidate_species'])}", ""]
    if report.get("refinement"):
        lines += [report["refinement"]["note"],
                  f"Saved parent finalists retained: {len(report['refinement']['seed_team_ids'])}.", ""]
    coverage = report["coverage"].get("form_coverage")
    if coverage:
        lines += [f"Evaluated form coverage: {coverage['represented_forms']}/{coverage['eligible_modelable_forms']} modelable forms under the declared pool/core constraints.",
                  f"Unrepresented forms: {len(coverage['unrepresented_form_ids'])}. Full list is saved in report.json.",
                  "Form coverage does not establish exhaustive partners, moves, order, IVs or policy coverage.", ""]
        if report.get("discovery_history"):
            lines += [f"Cumulative discovery coverage: {coverage['cumulative_represented_forms']}/{coverage['eligible_modelable_forms']} forms; {len(coverage['cumulative_unrepresented_form_ids'])} remain.",
                      "Shortlist retains and reevaluates strong finalists from previous matched-battery discovery runs. Per-batch results are saved separately.", ""]
    if report.get('opponent_policy_weights'):
        lines += [f"Opponent policy weights: {report['opponent_policy_weights']}",
                  f"Shield error rates (hypothetical): {report['shield_error_rates']}"]
    comparison = report.get('finalist_moveset_comparison')
    joint = report.get('best_combo_comparison')
    if joint:
        lines += [
            f"Best viable equipment and order per trio. Sampled {joint['candidate_trios']} trios and planned "
            f"{joint['planned_combinations']} configurations across {joint['planned_cells']} cells.",
            f"Screened out {len(joint['pruned_trios'])} trios from the top-{joint['leaderboard_size']} search "
            f"and omitted remaining cells for {len(joint['pruned_combinations'])} configurations in surviving trios.",
            "",
        ]
    if comparison:
        lines.append(f"Finalist equipment comparison: {len(comparison['comparisons'])} discovery teams, "
                     f"up to {comparison['alternatives_per_member']} legal alternatives per member.")
        for batch in comparison.get('pruning', []):
            for line in batch['dropped']:
                kits = ' → '.join(' / '.join([b['species_id'], b['fast_move'], *b['charged_moves']])
                                  for b in line['team'])
                lines.append(f"- Screened {kits}. Optimistic utility {line['optimistic_bound']:.4f}; "
                             f"incumbent {line['cutoff_lower_bound']:.4f}; margin {batch['safe_margin']}; "
                             f"{line['full_accuracy_cells']} scored cells and {line['remaining_cells']} omitted.")
    selected = list(report["results"][:top])
    if comparison:
        off_meta_ids = {t['team_id'] for t in report['off_meta_viable_teams']['teams'][:top]}
        selected_ids = {r['team_id'] for r in selected}
        selected.extend(r for r in report['results'] if r['team_id'] in off_meta_ids - selected_ids)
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
            level = f"; effective level: {member['level']}" if 'level' in member else ''
            mega = (f"; Mega Level: {member.get('mega_level', 3)}"
                    if 'mega' in catalog.species[member['species_id']].get('tags', ()) else '')
            lines.append(f"{slot}. {species} ({member['species_id']}): {' / '.join(moves)}; IVs: {ivs}{level}{mega}")
        for member in row.get('member_moveset_evidence', []):
            lines.append(f"Evaluated moveset alternatives for {member['species_id']} (complete-team contexts; untested kits unknown):")
            for alternative in member['evaluated_alternatives']:
                build = alternative['build']
                moves = ' / '.join([build['fast_move'], *build['charged_moves']])
                lines.append(f"- {moves}: best team bounds {alternative['best_tested_team_utility_bounds']}; worst {alternative['worst_tested_team_utility_bounds']}; {len(alternative['contexts'])} tested contexts (team IDs/slots/policies in report.json).")
                if comparison:
                    for context in alternative['contexts']:
                        lines.append(f"  - Team `{context['team_id']}`, slot {context['slot'] + 1}, "
                                     f"{context['policy']}, bounds {context['battery_utility_bounds']}.")
        lines += [f"Best tested policy: {row['best_tested_policy']}",
                  f"Battery utility bounds: {row['battery_utility_bounds']}; worst tested opponent-policy lower bound: {row['robust_tested_policy_lower_bound']}",
                  f"Resolved cells: {row['resolved_cells']}/{row['total_cells']}"]
        if 'weighted_win_rate_bounds' in row:
            lines += [f"Weighted win rate bounds (tested battery): {row['weighted_win_rate_bounds']}",
                      f"Per-style win rate bounds: {row['per_style_win_rate_bounds']}"]
        if row.get('moveset_pool_win_rate_bounds', {}).get('niche') is not None:
            lines.append(f"Niche moveset robustness (win rate bounds): {row['moveset_pool_win_rate_bounds']['niche']}; meta: {row['moveset_pool_win_rate_bounds']['meta']}")
        if row.get("best_tested_charge_phases"):
            lines.append("Frozen shield-phase move use: " + "; ".join(
                "shields " + " / ".join(catalog.moves[m].get('name', m) for m in slot["shielded"]) +
                ", open " + " / ".join(catalog.moves[m].get('name', m) for m in slot["open"])
                for slot in row["best_tested_charge_phases"]) + ". Equipment remains as listed above. This is one battery-wide commitment, not a per-opponent plan.")
        elif row.get("best_tested_charge_allowlists"):
            lines.append("Frozen move-use commitment: " + "; ".join(" / ".join(catalog.moves[m].get('name', m) for m in moves)
                for moves in row["best_tested_charge_allowlists"]) + ". Equipment remains as listed above.")
        weak = sorted(row["scenario_bounds"].items(), key=lambda item: (item[1][0], item[0]))[:3]
        lines.append("Weakest tested scenarios: " + "; ".join(f"{sid}: {bounds}" for sid, bounds in weak))
        if row.get("unresolved_reasons"):
            lines.append("Unresolved: " + json.dumps(row["unresolved_reasons"], sort_keys=True))
        if "paired_delta_bounds_vs_original_same_policy" in row:
            lines.append(f"Paired change vs original under the same policies: {row['paired_delta_bounds_vs_original_same_policy']}")
        if row["team_id"] in held:
            lines.append(f"Frozen-policy holdout utility bounds: {held[row['team_id']]['battery_utility_bounds']} (no policy reselection or test reranking)")
        if row["team_id"] in owned:
            feasibility = owned[row["team_id"]]
            lines.append(f"Collection check: all forms owned={feasibility['all_forms_owned']}; moves/requested IVs confirmed={feasibility['all_moves_and_requested_ivs_confirmed']}")
            for member in feasibility["members"]:
                lines.append(f"Slot {member['slot'] + 1}: {member['ownership_state']}; {member['readiness_state']}; matching specimens: {member['matching_specimen_ids']}")
        lines.append("")
    lines += ["## Scope and limitations", *[f"- {limit}" for limit in report["limits"]]]
    if holdout:
        lines.append("- " + holdout["note"])
    if roster_overlay:
        lines.extend("- " + limit for limit in roster_overlay["limits"])
        for conflict in roster_overlay["roster_diagnostics"]["conflicts"]:
            lines.append("- Roster conflict: " + json.dumps(conflict, sort_keys=True))
    section = report.get('off_meta_viable_teams')
    if section is not None:
        lines += ['', '## Off-meta viable teams', '']
        definition = section['definition']
        lines.append(f"Definition: absent from pinned rankings top {definition['rankings_top_n']} and from format-matched usage evidence; tested-battery utility lower bound at least {definition['minimum_battery_utility_lower_bound']}. Usage scope: {definition['usage_scope']}")
        if not section['available']:
            lines.append(section['reason'])
        elif not section['teams']:
            lines.append('No tested team meets the documented off-meta and battery-viability thresholds.')
        for team in section['teams'][:top]:
            lines.append(f"Team {team['team_id']}: " + ' → '.join(m['species_id'] for m in team['team']) + f"; bounds {team['battery_utility_bounds']}; policy {team['policy']}.")
            for member in team['off_meta_members']:
                lines.append(f"- {member['species_id']}: rank {member['rank']}, verified usage signals {member['verified_usage_count']}; moves " + ' / '.join([member['build']['fast_move'], *member['build']['charged_moves']]) + '; complete-team wins against ' + ', '.join(member['team_winning_scenarios']) + f"; typing coverage {member['type_coverage']}. " + member['interpretation'])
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
    source.add_argument("--capabilities", action="store_true", help="Print supported request kinds, CP scope, policies and evidence gates without running battles")
    parser.add_argument("--format-id", help="Anchor-mode label (default great-hypothesis), not a legality check")
    from .rulesets import RULESETS
    parser.add_argument('--ruleset-id', choices=list(RULESETS), help='Anchor-mode explicit league or Mega/cup rules; edit saved requests directly')
    parser.add_argument("--output-dir", help="NEW private directory outside Git; never overwrite a saved run")
    parser.add_argument("--db", default=str(Path.home() / ".cache/countercurrent/experiments.sqlite3"))
    parser.add_argument("--holdout", help="Optional explicit frozen-evaluation request on separate opponents")
    parser.add_argument("--opponent-evidence", help="Versioned complete-opponent observations; prepare uncertain moves/IV/order and optional family-separated later holdout")
    parser.add_argument("--roster", help="Optional explicit roster JSON; check finalists separately without restricting global search")
    parser.add_argument("--owned-forms-only", action="store_true", help="Separate search restricted to confirmed-owned forms; requires --roster; moves/readiness remain separate")
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--budget", choices=["quick", "standard", "broad"], help="Explicit discovery budget; broad diversifies up to 200 candidate teams without shrinking the battle battery")
    parser.add_argument("--continue-report", help="Previous discovery report under identical source/battery/core/pool assumptions; prioritize missing forms and retain previous finalists")
    parser.add_argument("--refine-report", help="Previous matched discovery report; preserve leading finalists and explore their moves/order/member combinations")
    parser.add_argument('--loadout-atlas', help='Version-matched persistent exact-loadout index; requires a complete explicit search battery')
    args = parser.parse_args(argv)
    if args.capabilities:
        print(json.dumps(capabilities(Catalog.pinned()), indent=2, sort_keys=True, allow_nan=False))
        return 0
    if not args.output_dir:
        parser.error("--output-dir is required for a saved search")
    if args.request and args.format_id is not None:
        parser.error("--format-id applies only to --anchor; edit a saved request's format_id explicitly")
    if args.request and args.ruleset_id:
        parser.error('--ruleset-id applies only to --anchor; edit a saved request directly')
    if args.owned_forms_only and not args.roster:
        parser.error("--owned-forms-only requires an explicitly supplied --roster")
    if args.opponent_evidence and args.holdout:
        parser.error("--opponent-evidence prepares its own optional frozen split; do not also supply --holdout")
    try:
        count(args.top, 1, 200, "top")
        request = _read(args.request) if args.request else {
            "schema_version": 1, "kind": "guided", "request": {
            "experiment": {"mode": "search", "format_id": args.format_id or "great-hypothesis",
                           "anchors": [{"species_id": species} for species in args.anchor],
                           "max_candidates": 12, "search_seed": 0},
            "rounds": 3, "beam_width": 3, "scenario_count": 4, "scenario_seed": 1701}}
        holdout_request = _read(args.holdout) if args.holdout else None
        if args.ruleset_id:
            request['request']['experiment']['ruleset_id'] = args.ruleset_id
            if args.format_id is None:
                request['request']['experiment']['format_id'] = (
                    'mega-halloween-cup-hypothesis' if args.ruleset_id == 'mega_halloween_1500_v1'
                    else args.ruleset_id.split('_')[1] + '-mega-hypothesis'
                    if args.ruleset_id.startswith('mega_')
                    else args.ruleset_id.split('_')[1] + '-hypothesis')
        roster = _read(args.roster) if args.roster else None
        catalog = Catalog.pinned()
        if roster is not None:
            roster_diagnostics(catalog, roster)
        original_request = deepcopy(request)
        ensemble = None
        evidence_input = _read(args.opponent_evidence) if args.opponent_evidence else None
        if evidence_input is not None:
            if args.anchor and args.format_id is None:
                request["request"]["experiment"]["format_id"] = evidence_input.get("format_id")
            request, ensemble, holdout_request = attach_ensemble(catalog, request, evidence_input)
        if args.budget:
            request = budget_request(request, args.budget)
        collection_scope = None
        if args.owned_forms_only:
            request, collection_scope = owned_forms_request(catalog, request, roster)
        if args.continue_report and args.refine_report:
            raise ValueError("Choose --continue-report for coverage or --refine-report for targeted refinement")
        previous = _read(args.continue_report or args.refine_report) if args.continue_report or args.refine_report else None
        refinement = None
        if previous is not None:
            if args.refine_report:
                request, refinement = refinement_request(catalog, request, previous)
            else:
                request = continuation_request(catalog, request, previous)
        output = _private_path(Path(args.output_dir) / "request.json").parent
        output.mkdir(mode=0o700, parents=True, exist_ok=False)
        render = lambda value: json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
        _save(output, "request.json", render(request))
        if collection_scope is not None or args.budget or previous is not None or ensemble is not None:
            _save(output, "input-request.json", render(original_request))
        if ensemble is not None:
            _save(output, "opponent-evidence-input.json", render(evidence_input))
            _save(output, "opponent-ensemble.json", render(ensemble))
        if previous is not None:
            _save(output, "prior-report.json", render(previous))
        manifest = {"schema_version": 1, "state": "prepared", "request_file": "request.json",
                    "eligible_for_strategic_ranking": False}
        _save(output, "manifest.json", render(manifest))
        if holdout_request is not None:
            _save(output, "holdout-request.json", render(holdout_request))
        if roster is not None:
            _save(output, "roster.json", render(roster))
        print("Running declared experimental battery; results will be saved to " + str(output), file=sys.stderr)
        with ExperimentCache(args.db) as cache:
            report = run_request(catalog, request, cache=cache, loadout_atlas=args.loadout_atlas)
            if previous is not None and refinement is None:
                _save(output, "batch-report.json", render(report))
                _save(output, "report.json", render(report))
                manifest.update(state="discovery_complete", run_id=report["run_id"], report_file="report.json")
                _save(output, "manifest.json", render(manifest))
                report = combine_discovery(catalog, report, previous, request, cache=cache)
            if refinement is not None:
                other_results = report.get('finalist_moveset_comparison', {}).get('other_tested_results', [])
                other_results += report.get('best_combo_comparison', {}).get('other_tested_results', [])
                if not set(refinement["seed_team_ids"]) <= {row["team_id"] for row in report["results"] + other_results}:
                    raise ValueError("Refinement failed to retain its explicit parent finalists")
                best = report["results"][0]
                if tuple(best["battery_utility_bounds"]) < tuple(refinement["parent_best_lower_bound_objective"]):
                    raise ValueError("Refinement changed its matched parent objective")
                report["refinement"] = refinement
            if collection_scope is not None:
                report["collection_scope"] = collection_scope
            if args.budget:
                report["budget_profile"] = args.budget
            if ensemble is not None:
                report["opponent_evidence"] = ensemble
            _save(output, "report.json", render(report))
            overlay = overlay_request(catalog, {"format_id": report["format_id"],
                "teams": [{"team_id": row["team_id"], "team": row["team"]} for row in report["results"]],
                "roster": roster}) if roster is not None else None
            if overlay is not None:
                _save(output, "roster-overlay.json", render(overlay))
            # Persist discovery before holdout; a rejected holdout must not lose it.
            _save(output, "summary.md", summarize(catalog, report, top=args.top, roster_overlay=overlay))
            manifest.update(state="discovery_complete", run_id=report["run_id"],
                            dependencies=report["dependencies"], report_file="report.json", summary_file="summary.md")
            _save(output, "manifest.json", render(manifest))
            if holdout_request is not None:
                held = evaluate_frozen(catalog, report, holdout_request, cache=cache)
                _save(output, "holdout.json", render(held))
                _save(output, "summary.md", summarize(catalog, report, top=args.top, holdout=held, roster_overlay=overlay))
        manifest.update(state="complete", completed_at=datetime.now(timezone.utc).isoformat(),
                        holdout_file="holdout.json" if holdout_request is not None else None,
                        roster_overlay_file="roster-overlay.json" if roster is not None else None,
                        collection_scope=collection_scope, budget_profile=args.budget,
                        prior_report_file="prior-report.json" if previous is not None else None,
                        batch_report_file="batch-report.json" if args.continue_report else None,
                        refinement=refinement)
        if ensemble is not None:
            manifest.update(opponent_ensemble_file="opponent-ensemble.json",
                            opponent_evidence_input_file="opponent-evidence-input.json")
        _save(output, "manifest.json", render(manifest))
        print((output / "summary.md").read_text(encoding="utf-8"))
        print("Saved run: " + str(output))
        return 0
    except sqlite3.Error as exc:
        print("Cache storage error: " + str(exc) + ". Saved inputs/completed reports remain available; use a fresh --db and new output directory.", file=sys.stderr)
        return 1
    except (ValueError, TypeError, KeyError, OSError) as exc:
        print("Search failed: " + str(exc) + ". Any completed discovery files remain in the output directory.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Search interrupted; completed files and cached cells remain available.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
