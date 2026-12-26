"""Countercurrent research CLI. JSON output keeps assumptions inspectable."""
from __future__ import annotations
import argparse
from dataclasses import asdict
from datetime import date
import json
from pathlib import Path

from . import report_summary


def _ivs(token: str) -> tuple[int, int, int]:
    try:
        values = tuple(int(i) for i in token.split("/"))
    except ValueError as e:
        raise argparse.ArgumentTypeError("Use ATK/DEF/HP, e.g., 6/14/13") from e
    if len(values) != 3 or any(i < 0 or i > 15 for i in values):
        raise argparse.ArgumentTypeError("IVs must be three integers from 0 to 15")
    return values


def _opponent_override(token, *, parse=str):
    species, separator, value = token.partition(":")
    if not separator or not species.strip() or not value.strip():
        raise argparse.ArgumentTypeError("Use SPECIES:VALUE with both fields present")
    return species.strip(), parse(value.strip())


def make_parser(*, digest_only=False) -> argparse.ArgumentParser:
    p=argparse.ArgumentParser(prog="countercurrent")
    sub=p.add_subparsers(dest="command",required=True)
    report_summary.add_arguments(sub.add_parser("report-summary", help=report_summary.__doc__))
    # iv-check registers catalog-backed arguments. Keep the saved digest engine-free.
    if digest_only:
        return p
    from .sync import add_arguments as add_sync_arguments
    add_sync_arguments(sub)
    universe=sub.add_parser("candidate-universe",
            help="Exhaustive unranked source census; not game legality or team rankings")
    universe.add_argument("--species",
                          help="Show one species/form while still scanning the entire source")
    universe.add_argument("--summary-only",action="store_true")
    universe.add_argument("--list-sets",action="store_true",
                          help="Include all one/two charged-slot combinations for --species")
    cup_rules=sub.add_parser("source-cup-filters",
            help="Unranked pinned-source include/exclude audit; current legality unverified")
    cup_rules.add_argument("--cup",required=True)
    cup_rules.add_argument("--cap",type=int,default=1500)
    cup_rules.add_argument("--species")
    cup_rules.add_argument("--summary-only",action="store_true")
    from .iv_check import add_arguments as add_iv_check_arguments
    add_iv_check_arguments(sub.add_parser(
        "iv-check", help="Rank one IV spread and inspect CP and Elite TM flags"), _ivs)
    stats=sub.add_parser("stats",help="Inspect an explicit IV spread with exact CP arithmetic")
    stats.add_argument("species")
    stats.add_argument("--ivs",type=_ivs,required=True)
    stats.add_argument("--cap",type=int,default=1500)
    stats.add_argument("--max-level",type=float,default=50.)
    stats.add_argument("--min-level",type=float)
    mov=sub.add_parser("moves",help="Enumerate source-declared moves, never filter by rank")
    mov.add_argument("species")
    mov.add_argument("--list-sets",action="store_true")
    search=sub.add_parser("ivs",help="Evaluate all feasible IV spreads under an explicit level cap")
    search.add_argument("species")
    search.add_argument("--min-ivs",type=_ivs,default=(0,0,0))
    search.add_argument("--cap",type=int,default=1500)
    search.add_argument("--max-level",type=float,default=50.)
    search.add_argument("--top",type=int,default=10)
    search.add_argument("--stats-cache",
                        help="Optional SQLite path for repeated source IV calculations")
    meta=sub.add_parser("meta",help="Analyze only separately sourced empirical observations")
    meta.add_argument("--input",required=True)
    meta.add_argument("--format-id",required=True)
    meta.add_argument("--league",required=True)
    meta.add_argument("--source-kind",required=True)
    meta.add_argument("--as-of",type=date.fromisoformat,required=True)
    meta.add_argument("--rating-min",type=int)
    meta.add_argument("--rating-max",type=int)
    meta.add_argument("--days",type=int,default=30)
    importer=sub.add_parser("import-owner-log",
            help="Convert a reviewed owner battle CSV without inventing dates, leads, or missing Pokémon")
    importer.add_argument("--input",required=True)
    importer.add_argument("--format-id",required=True)
    importer.add_argument("--cup",required=True)
    importer.add_argument("--output",required=True)
    importer.add_argument("--source",default="owner-gbl-log")
    logs=sub.add_parser("analyze-battle-logs",
            help="Describe owner-log outcomes and annotation gaps; no causal team/play diagnosis")
    logs.add_argument("--log-dir",default="data/battle_logs")
    logs.add_argument("--league",choices=["great", "ultra", "master"])
    logs.add_argument("--cup")
    logs.add_argument("--my-lead")
    logs.add_argument("--min-sample",type=int,default=10,
                      help="Flag smaller W+L samples (default 10); not a significance test")
    pred=sub.add_parser("evaluate-shields",
            help="Chronological held-out evaluation of observed shield decisions only")
    pred.add_argument("--input",required=True)
    pred.add_argument("--format-id",required=True)
    pred.add_argument("--league",required=True)
    pred.add_argument("--source-kind",required=True)
    pred.add_argument("--role",choices=["opponent","self"],required=True)
    pred.add_argument("--as-of",type=date.fromisoformat,required=True)
    pred.add_argument("--rating-min",type=int)
    pred.add_argument("--rating-max",type=int)
    pred.add_argument("--days",type=int,default=30)
    action=sub.add_parser("evaluate-actions",
           help="Test observed legal charge/switch decisions on future held-out battles")
    action.add_argument("--input",required=True)
    action.add_argument("--format-id",required=True)
    action.add_argument("--league",required=True)
    action.add_argument("--source-kind",required=True)
    action.add_argument("--role",choices=["self","opponent"],required=True)
    action.add_argument("--kind",choices=["charge_timing","switch_timing"],required=True)
    action.add_argument("--as-of",type=date.fromisoformat,required=True)
    action.add_argument("--rating-min",type=int)
    action.add_argument("--rating-max",type=int)
    action.add_argument("--days",type=int,default=30)
    backline=sub.add_parser("observed-backlines",
           help="Show censored-aware observed teams, NOT a calibrated hidden-team posterior")
    backline.add_argument("--input",required=True)
    backline.add_argument("--format-id",required=True)
    backline.add_argument("--league",required=True)
    backline.add_argument("--source-kind",required=True)
    backline.add_argument("--lead",required=True)
    backline.add_argument("--revealed",action="append",default=[])
    backline.add_argument("--as-of",type=date.fromisoformat,required=True)
    backline.add_argument("--rating-min",type=int)
    backline.add_argument("--rating-max",type=int)
    backline.add_argument("--days",type=int,default=30)
    backline.add_argument("--top",type=int,default=10)
    cast=sub.add_parser("evaluate-casts",
           help="Evaluate observed charge-cast frequencies, not equipped movesets or bait intent")
    cast.add_argument("--input",required=True)
    cast.add_argument("--format-id",required=True)
    cast.add_argument("--league",required=True)
    cast.add_argument("--source-kind",required=True)
    cast.add_argument("--role",choices=["self","opponent"],required=True)
    cast.add_argument("--species",required=True)
    cast.add_argument("--as-of",type=date.fromisoformat,required=True)
    cast.add_argument("--rating-min",type=int)
    cast.add_argument("--rating-max",type=int)
    cast.add_argument("--days",type=int,default=30)
    matchup=sub.add_parser("compare-ivs",
           help="All-IV breakpoint/bulkpoint/CMP/HP scenarios vs mirror and selected opponents")
    matchup.add_argument("species")
    matchup.add_argument("--opponent",action="append",default=[])
    matchup.add_argument("--focal-fast")
    matchup.add_argument("--opponent-fast", action="append", default=[], type=_opponent_override, metavar="SPECIES:MOVE")
    matchup.add_argument("--opponent-ivs", action="append", default=[],
                         type=lambda token: _opponent_override(token, parse=_ivs), metavar="SPECIES:ATK/DEF/HP")
    matchup.add_argument("--ivs",action="append",type=_ivs,default=[],metavar="ATK/DEF/HP")
    matchup.add_argument("--cap",type=int,default=1500)
    matchup.add_argument("--max-level",type=float,default=50.)
    matchup.add_argument("--min-ivs",type=_ivs,default=(0,0,0))
    matchup.add_argument("--opponent-min-ivs",type=_ivs,default=(0,0,0))
    matchup.add_argument("--shadow",action=argparse.BooleanOptionalAction,default=None,
                         help="Explicit Shadow/non-Shadow hypothesis; default follows source form tags")
    matchup.add_argument("--opponent-shadow",action=argparse.BooleanOptionalAction,default=None,
                         help="Explicit override for opponents; default infers each form independently")
    matchup.add_argument("--top",type=int,default=12)
    matchup.add_argument("--stats-cache",
                         help="Optional SQLite path for source IV calculations")
    from .review_log import add_arguments
    add_arguments(sub.add_parser("review-log", help="Review logged GBL losses with modeled battles"))
    diagnose=sub.add_parser("diagnose-battle-log",
            help="Diagnose a pasted GBL log: lag-separated rates, variance honesty, hold/reorder/flex advice")
    diagnose.add_argument("--input", required=True, help="Plain text, CSV or JSON battle log; use - for stdin")
    diagnose.add_argument("--team", help="Own three Pokémon, comma-separated")
    diagnose.add_argument("--lead", help="Own lead if known")
    diagnose.add_argument("--format", default="great")
    diagnose.add_argument("--roster", help="Optional owned forms: comma-separated, JSON, or Poké Genie CSV path")
    diagnose.add_argument("--candidates", help="Optional flex candidate form IDs, comma-separated")
    diagnose.add_argument("--flex", action="store_true", help="Also score the optional 1-slot flex panel")
    diagnose.add_argument("--no-flex", action="store_true", help="Skip simulated 1-slot flex scoring")
    diagnose.add_argument("--min-sample", type=int, default=10)
    flex=sub.add_parser("flex-swap",
            help="Rank 1-slot flex swaps for a 2-Pokémon core under meta-shift perturbations")
    flex.add_argument("--core", required=True, help="Two core Pokémon, comma-separated")
    flex.add_argument("--flex", help="Current third-slot flex")
    flex.add_argument("--format", default="great")
    flex.add_argument("--log", help="Optional pasted battle log to blend observed frequencies")
    flex.add_argument("--roster", help="Optional owned forms")
    flex.add_argument("--candidates", help="Optional candidate form IDs")
    flex.add_argument("--meta-mode", choices=["blend", "log", "league"], default="blend")
    core=sub.add_parser("score-core",
            help="Score a 2-Pokémon core by worst-case / downside-resilient modeled utility")
    core.add_argument("--core", required=True)
    core.add_argument("--format", default="great")
    core.add_argument("--log")
    core.add_argument("--roster")
    core.add_argument("--candidates")
    core.add_argument("--meta-mode", choices=["blend", "log", "league"], default="blend")
    finder=sub.add_parser("find-cores",
            help="Rank 2-Pokémon cores from a declared pool by shift-resilient utility")
    finder.add_argument("--pool", required=True, help="Candidate pool, comma-separated")
    finder.add_argument("--format", default="great")
    finder.add_argument("--log")
    finder.add_argument("--roster")
    finder.add_argument("--meta-mode", choices=["blend", "log", "league"], default="blend")
    return p


def _read_text(path):
    if path == "-":
        import sys
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8-sig")


def _roster_value(value):
    if not value:
        return None
    path = Path(value)
    if path.is_file():
        return path.read_text(encoding="utf-8-sig")
    return value


def _resilience_command(ns):
    from .meta_resilience import diagnose_and_advise, find_cores, flex_swap, score_core
    roster = _roster_value(getattr(ns, "roster", None))
    if ns.command == "diagnose-battle-log":
        team = [part.strip() for part in ns.team.split(",")] if ns.team else None
        return diagnose_and_advise(
            _read_text(ns.input), team=team, lead=ns.lead, fmt=ns.format,
            roster=roster, candidates=ns.candidates, run_flex=bool(ns.flex) and not ns.no_flex,
            min_sample=ns.min_sample)
    log = _read_text(ns.log) if getattr(ns, "log", None) else None
    if ns.command == "flex-swap":
        core = [part.strip() for part in ns.core.split(",") if part.strip()]
        return flex_swap(core=core, flex=ns.flex, fmt=ns.format, log=log, roster=roster,
                         candidates=ns.candidates, meta_mode=ns.meta_mode)
    if ns.command == "score-core":
        core = [part.strip() for part in ns.core.split(",") if part.strip()]
        return score_core(core=core, fmt=ns.format, log=log, roster=roster,
                          candidates=ns.candidates, meta_mode=ns.meta_mode)
    return find_cores(pool=ns.pool, fmt=ns.format, log=log, roster=roster, meta_mode=ns.meta_mode)


def run(args: list[str]) -> dict:
    return _run(make_parser(digest_only=args[:1] == ["report-summary"]).parse_args(args))


def _run(ns) -> dict:
    if ns.command == "report-summary":
        return report_summary.load_summary(ns)
    if ns.command == "review-log":
        from .review_log import run as review_log
        return review_log(ns)
    if ns.command == "sync":
        from .sync import run as run_sync
        return run_sync(ns)
    if ns.command == "iv-check":
        from .iv_check import run as run_iv_check
        return run_iv_check(ns)

    from .catalog import Catalog, best_legal_level, load_reference_cpm
    from .iv_analysis import iv_options
    from .observations import lead_distribution, read_jsonl
    from .owner_log_adapter import parse_owner_log, export_observations
    from .decision_evidence import load_events, scope_events
    from .shield_model import evaluate_temporally
    from .action_evidence import read_opportunities, scope_opportunities
    from .action_model import evaluate_actions
    from .backline_evidence import backline_evidence
    from .move_cast_evidence import read_casts, select_casts
    from .move_cast_model import evaluate_casts
    from .matchup_ivs import compare_ivs
    from .candidate_universe import source_candidate_census
    from .source_cup_filters import source_cup_filter_audit

    if ns.command=="source-cup-filters":
        return source_cup_filter_audit(Catalog.pinned(),cup_name=ns.cup,
                                        cp_cap=ns.cap,species_id=ns.species,
                                        summary_only=ns.summary_only)
    if ns.command=="candidate-universe":
        return source_candidate_census(Catalog.pinned(), species_id=ns.species,
                                        summary_only=ns.summary_only,
                                        list_sets=ns.list_sets)
    if ns.command=="compare-ivs":
        other_moves = dict(ns.opponent_fast)
        opponent_iv_map = dict(ns.opponent_ivs)
        if len(other_moves) != len(ns.opponent_fast) or len(opponent_iv_map) != len(ns.opponent_ivs):
            raise ValueError("An opponent may only have one override per flag")
        from .stat_precompute import StatCache
        stat_cache=StatCache(ns.stats_cache) if ns.stats_cache else None
        return compare_ivs(Catalog.pinned(),ns.species,opponents=tuple(ns.opponent),
                 cp_cap=ns.cap,max_level=ns.max_level,min_ivs=ns.min_ivs,
                 opponent_min_ivs=ns.opponent_min_ivs,focal_fast=ns.focal_fast,
                 opponent_fast=other_moves,selected_ivs=tuple(ns.ivs),
                 opponent_ivs=opponent_iv_map,
                 focal_shadow=ns.shadow,opponent_shadow=ns.opponent_shadow,
                 top_n=ns.top,stat_cache=stat_cache)
    if ns.command=="evaluate-casts":
        evidence=read_casts(Path(ns.input).read_text(encoding="utf-8").splitlines())
        rows=select_casts(evidence,as_of=ns.as_of,format_id=ns.format_id,
                    league=ns.league,source_kind=ns.source_kind,
                    role=ns.role,species=ns.species,max_age_days=ns.days,
                    rating_min=ns.rating_min,rating_max=ns.rating_max)
        catalog=Catalog.pinned()
        result=evaluate_casts(rows,catalog)
        return {"selected_casts":len(rows),"species":ns.species,
                "source_snapshot":catalog.raw.get("timestamp"),"validation":result,
                "note":"Observed casts, not the opponent's equipped moves or bait intention."}
    if ns.command=="evaluate-actions":
        events=read_opportunities(Path(ns.input).read_text(encoding="utf-8").splitlines())
        rows=scope_opportunities(events,as_of=ns.as_of,format_id=ns.format_id,
                    league=ns.league,source_kind=ns.source_kind,role=ns.role,
                    kind=ns.kind,max_age_days=ns.days,rating_min=ns.rating_min,
                    rating_max=ns.rating_max)
        return {"format_id":ns.format_id,"league":ns.league,"source_kind":ns.source_kind,
                "decision_kind":ns.kind,"selected_events":len(rows),
                "validation":evaluate_actions(rows),
                "note":"No field-tested prediction accuracy without real, independent source data."}
    if ns.command=="observed-backlines":
        observations=read_jsonl(Path(ns.input).read_text(encoding="utf-8").splitlines())
        return backline_evidence(observations,as_of=ns.as_of,format_id=ns.format_id,
                league=ns.league,source_kind=ns.source_kind,lead=ns.lead,
                revealed_backline=tuple(ns.revealed),
                rating_min=ns.rating_min,rating_max=ns.rating_max,
                max_age_days=ns.days,top_n=ns.top)
    if ns.command=="analyze-battle-logs":
        from .battle_log_analysis import analyze_directory
        return analyze_directory(ns.log_dir, league=ns.league, cup=ns.cup,
                                 my_lead=ns.my_lead, min_sample=ns.min_sample)
    if ns.command in {"diagnose-battle-log", "flex-swap", "score-core", "find-cores"}:
        return _resilience_command(ns)
    if ns.command=="import-owner-log":
        rows=parse_owner_log(Path(ns.input).read_text(encoding="utf-8"),
                             format_id=ns.format_id,expected_cup=ns.cup,source=ns.source)
        out=Path(ns.output)
        if out.exists():
            raise ValueError("Refusing to overwrite existing evidence file")
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_text(export_observations(rows),encoding="utf-8")
        return {"status":"imported","reviewed_battles":len(rows),"output":str(out),
                "source_quality":"self_report", "note":"No video verification or missing-team imputation"}
    if ns.command=="evaluate-shields":
        rows=load_events(Path(ns.input).read_text(encoding="utf-8").splitlines())
        selected=scope_events(rows,format_id=ns.format_id,league=ns.league,
                    source_kind=ns.source_kind,role=ns.role,as_of=ns.as_of,
                    max_age_days=ns.days,rating_min=ns.rating_min,rating_max=ns.rating_max)
        out={"selected_events":len(selected),"source_kind":ns.source_kind,
             "format_id":ns.format_id,"league":ns.league,"role":ns.role}
        if len({e.battle_key for e in selected})<2:
            out["status"]="insufficient_evidence"
            out["prediction_metrics"]=None
        else:
            out["prediction_metrics"]=evaluate_temporally(selected)
            out["status"]=out["prediction_metrics"]["status"]
        return out
    if ns.command=="meta":
        observations=read_jsonl(Path(ns.input).read_text(encoding="utf-8").splitlines())
        out=lead_distribution(observations,format_id=ns.format_id,league=ns.league,
                              source_kind=ns.source_kind,as_of=ns.as_of,
                              rating_min=ns.rating_min,rating_max=ns.rating_max,
                              max_age_days=ns.days)
        out["evidence_class"]="observed sample; not population estimates"
        return out

    cat=Catalog.pinned()
    if ns.species not in cat.species:
        raise ValueError("Species/form not in pinned source; update source before use: "+ns.species)
    p=cat.species[ns.species]
    common={
        "species":ns.species, "source_timestamp":cat.raw.get("timestamp"),
        "source_release_flag":p.get("released"),
        "game_availability": "NOT independently verified",
        "cup_eligibility": "NOT independently verified",
        "user_ownership": "unknown (not inferred)",
    }
    if ns.command=="moves":
        sets=cat.move_sets(ns.species)
        common.update({
            "fast_moves":p["fastMoves"],
            "charged_moves":p["chargedMoves"],
            "elite_moves":p.get("eliteMoves",[]),
            "legacy_moves":p.get("legacyMoves",[]),
            "dynamic_extra_moves":p.get("extraChargedMoves",[]),
            "form_change":p.get("formChange"),
            "distinct_source_declared_move_sets":len(sets),
            "move_access": "Not independently verified; legacy/Elite labels indicate restrictions",
        })
        if ns.list_sets:
            common["move_sets"]=[asdict(x) for x in sets]
        return common

    cpms=load_reference_cpm()
    if ns.command=="stats":
        reference=p.get("defaultIVs",{}).get("cp1500")
        calc=best_legal_level(p,ns.ivs,cpms,cp_cap=ns.cap,
                              max_level=ns.max_level,min_level=ns.min_level)
        common.update({
            "input_ivs":ns.ivs, "cp_cap":ns.cap, "max_level":ns.max_level,
            "source_level_floor":p.get("levelFloor",1),
            "best_cp_legal_stats":asdict(calc) if calc else None,
            "source_default_reference_spread":reference,
            "source_reference_below_level_floor":
                bool(reference and reference[0] < p.get("levelFloor",1)),
            "note":"CP/level legality is not proof of obtaining the specimen or move access.",
        })
        return common

    if ns.command=="ivs":
        from .stat_precompute import StatCache
        stat_cache=StatCache(ns.stats_cache) if ns.stats_cache else None
        s=iv_options(p,cpms,cp_cap=ns.cap,min_ivs=ns.min_ivs,
                     max_level=ns.max_level,top_n=ns.top,
                     stat_cache=stat_cache)
        common.update({
            "examined_spreads":s.examined, "feasible_spreads":s.eligible,
            "min_ivs":s.minimum_ivs,
            "stat_product_best":asdict(s.top_stat_product) if s.top_stat_product else None,
            "max_attack":asdict(s.top_attack) if s.top_attack else None,
            "max_defense_times_hp":asdict(s.top_defense_hp) if s.top_defense_hp else None,
            "top_stat_products":[asdict(x) for x in s.top_n_by_stat_product],
            "note":"These are individual statistical options, NOT practical matchup rankings.",
        })
        return common
    raise AssertionError("Unknown command")


def main() -> None:
    import sys
    if sys.argv[1:2] == ["review-log"]:
        from .review_log import main as review_log_main
        return review_log_main(sys.argv[2:])
    parser = make_parser(digest_only=sys.argv[1:2] == ["report-summary"])
    ns = parser.parse_args(sys.argv[1:])
    if ns.command == "report-summary":
        return report_summary.emit(parser, ns)
    try:
        result = _run(ns)
    except (ValueError,KeyError,OSError) as e:
        raise SystemExit(str(e)) from e
    print(json.dumps(result,indent=2,sort_keys=True))
    if ns.command == "sync" and not result["ok"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
