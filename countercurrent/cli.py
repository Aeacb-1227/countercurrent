"""Countercurrent research CLI. JSON output keeps assumptions inspectable."""
from __future__ import annotations
import argparse
from dataclasses import asdict
from datetime import date
import json
from pathlib import Path

from .catalog import Catalog, best_legal_level, battle_stats, load_reference_cpm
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
from .roster import (
    InventoryEntry, import_legacy_roster, load_inventory_json,
    save_inventory_json, overlay, priority_work_queue,
)
from dataclasses import replace


def _ivs(token: str) -> tuple[int, int, int]:
    try:
        values = tuple(int(i) for i in token.split("/"))
    except ValueError as e:
        raise argparse.ArgumentTypeError("Use ATK/DEF/HP, e.g., 6/14/13") from e
    if len(values) != 3 or any(i < 0 or i > 15 for i in values):
        raise argparse.ArgumentTypeError("IVs must be three integers from 0 to 15")
    return values


def make_parser() -> argparse.ArgumentParser:
    p=argparse.ArgumentParser(prog="countercurrent")
    sub=p.add_subparsers(dest="command",required=True)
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
            help="Convert reviewed owner CSV to self-reported evidence without inferring unknowns")
    importer.add_argument("--input",required=True)
    importer.add_argument("--format-id",required=True)
    importer.add_argument("--cup",required=True)
    importer.add_argument("--output",required=True)
    importer.add_argument("--source",default="owner-gbl-log")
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
    matchup.add_argument("--opponent-fast",action="append",default=[],metavar="SPECIES:MOVE")
    matchup.add_argument("--opponent-ivs",action="append",default=[],metavar="SPECIES:ATK/DEF/HP")
    matchup.add_argument("--ivs",action="append",type=_ivs,default=[],metavar="ATK/DEF/HP")
    matchup.add_argument("--cap",type=int,default=1500)
    matchup.add_argument("--max-level",type=float,default=50.)
    matchup.add_argument("--min-ivs",type=_ivs,default=(0,0,0))
    matchup.add_argument("--opponent-min-ivs",type=_ivs,default=(0,0,0))
    matchup.add_argument("--shadow",action="store_true")
    matchup.add_argument("--opponent-shadow",action="store_true")
    matchup.add_argument("--top",type=int,default=12)
    roster_import=sub.add_parser("roster-import",
            help="Import the legacy user ownership CSV to local ignored JSON (no move assumptions)")
    roster_import.add_argument("--input",required=True)
    roster_import.add_argument("--output",required=True)
    roster_set=sub.add_parser("roster-set",
            help="Set a positively verified specimen/form, build status or equipped moves")
    roster_set.add_argument("--roster",required=True)
    roster_set.add_argument("--species",required=True)
    roster_set.add_argument("--shadow",action="store_true")
    roster_set.add_argument("--ownership",choices=["owned_confirmed","absent_confirmed","unknown","owned_form_unresolved"])
    roster_set.add_argument("--build-status",choices=["built_confirmed","needs_build_confirmed","unknown"])
    roster_set.add_argument("--fast-move")
    roster_set.add_argument("--charged",action="append")
    roster_set.add_argument("--verification",choices=["not_verified","user_confirmed","recording_verified"])
    roster_set.add_argument("--ivs",type=_ivs)
    roster_set.add_argument("--note")
    roster_verify=sub.add_parser("roster-verify",
           help="Source-verify learned/Elite moves on a stored private roster")
    roster_verify.add_argument("--roster",required=True)
    roster_verify.add_argument("--species",required=True)
    roster_verify.add_argument("--shadow",action="store_true")
    queue=sub.add_parser("build-priorities",
           help="Attach ownership/build readiness to an independently ranked candidate file")
    queue.add_argument("--roster",required=True)
    queue.add_argument("--candidates",required=True)
    return p


def run(args: list[str]) -> dict:
    ns=make_parser().parse_args(args)
    if ns.command=="compare-ivs":
        other_moves={}
        for token in ns.opponent_fast:
            if ":" not in token:
                raise ValueError("Use --opponent-fast SPECIES:MOVE")
            species,move=token.split(":",1)
            other_moves[species]=move
        opponent_iv_map={}
        for token in ns.opponent_ivs:
            if ":" not in token:
                raise ValueError("Use --opponent-ivs SPECIES:ATK/DEF/HP")
            species,ivs_token=token.split(":",1)
            opponent_iv_map[species]=_ivs(ivs_token)
        return compare_ivs(Catalog.pinned(),ns.species,opponents=tuple(ns.opponent),
                 cp_cap=ns.cap,max_level=ns.max_level,min_ivs=ns.min_ivs,
                 opponent_min_ivs=ns.opponent_min_ivs,focal_fast=ns.focal_fast,
                 opponent_fast=other_moves,selected_ivs=tuple(ns.ivs),
                 opponent_ivs=opponent_iv_map,
                 focal_shadow=ns.shadow,opponent_shadow=ns.opponent_shadow,
                 top_n=ns.top)
    if ns.command=="roster-import":
        catalog=Catalog.pinned()
        owned,unresolved=import_legacy_roster(Path(ns.input),catalog)
        count=save_inventory_json(owned,Path(ns.output))
        return {"confirmed_exact_form_entries":count,"unresolved_records":unresolved,
                "output":ns.output,"warning":"Private JSON should not be committed. Builds/IVs/moves not inferred."}
    if ns.command=="roster-set":
        file=Path(ns.roster)
        entries=list(load_inventory_json(file)) if file.exists() else []
        catalog=Catalog.pinned()
        if ns.species not in catalog.species:
            raise ValueError("Unknown exact Pokémon/form in pinned Game Master")
        key=(ns.species,ns.shadow)
        previous=next((x for x in entries if x.key==key),None)
        if previous is None and ns.ownership is None:
            raise ValueError("New specimen requires an explicit ownership state")
        props={"species_id":ns.species,"shadow":ns.shadow}
        for name,value in (("ownership",ns.ownership),("build_status",ns.build_status),
                           ("fast_move",ns.fast_move),("charged_moves",ns.charged),
                           ("move_verification",ns.verification),
                           ("ivs",ns.ivs),("note",ns.note)):
            if value is not None:
                props[name]=tuple(value) if name=="charged_moves" else value
        entry=replace(previous,**props) if previous else InventoryEntry(**props)
        from .roster import verify_equipped
        check=verify_equipped(catalog,entry)
        if check["status"]=="review_required":
            raise ValueError("Reported moves do not match pinned source: "+repr(check))
        entries=[e for e in entries if e.key!=key]+[entry]
        save_inventory_json(entries,file,overwrite=True)
        return {"status":"stored_locally","entry":asdict(entry),
                "source_move_check":check,
                "warning":"No automatically verified player inventory or TM resource balance."}
    if ns.command=="roster-verify":
        from .roster import verify_equipped
        catalog=Catalog.pinned()
        found=next((e for e in load_inventory_json(Path(ns.roster))
                    if e.key==(ns.species,ns.shadow)),None)
        if found is None:
            return {"ownership":"unknown","build_status":"unknown",
                    "note":"Not in roster means unknown, never not owned."}
        return {"ownership":found.ownership,"build_status":found.build_status,
                "known_ivs":found.ivs,
                "reported_moves":verify_equipped(catalog,found),
                "source_elite_move_options":catalog.species[ns.species].get("eliteMoves",[])}
    if ns.command=="build-priorities":
        catalog=Catalog.pinned()
        order=json.loads(Path(ns.candidates).read_text(encoding="utf-8"))
        if type(order) is not list:
            raise ValueError("Independent strategy candidates must be an ordered JSON list")
        return priority_work_queue(catalog,load_inventory_json(Path(ns.roster)),order)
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
        s=iv_options(p,cpms,cp_cap=ns.cap,min_ivs=ns.min_ivs,
                     max_level=ns.max_level,top_n=ns.top)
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
    try:
        result=run(sys.argv[1:])
    except (ValueError,KeyError,OSError) as e:
        raise SystemExit(str(e)) from e
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
