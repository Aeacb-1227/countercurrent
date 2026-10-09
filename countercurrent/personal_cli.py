"""Local personal controls for Countercurrent; no GitHub upload capability."""
from __future__ import annotations
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
import tempfile

from .build_priorities import Candidate, build_priorities
from .catalog import Catalog
from .local_vault import Vault, default_root, PROJECT
from .roster import Specimen, import_legacy_flags, parse_roster_json, verify_move_access


def _private_path(path=None):
    target=Path(path).expanduser() if path else default_root()/"roster.json"
    target=target.resolve()
    if target==PROJECT or PROJECT in target.parents:
        raise ValueError("Personal roster cannot be saved inside Git checkout")
    return target


def _read_roster(path):
    file=_private_path(path)
    if not file.is_file():
        return ()
    return parse_roster_json(file.read_text(encoding="utf-8"))


def _write_roster(path, specimens):
    target=_private_path(path)
    if target.is_symlink():
        raise ValueError("Roster target cannot be a symlink")
    target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if target.parent.stat().st_mode & 0o077:
        raise ValueError("Roster directory must have private permissions (0700)")
    fd,name=tempfile.mkstemp(prefix=".roster-",dir=target.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as out:
            json.dump([asdict(x) for x in specimens],out,indent=2,sort_keys=True)
            out.write("\n")
        os.chmod(name,0o600)
        os.replace(name,target)
    finally:
        Path(name).unlink(missing_ok=True)


def _ivs(text):
    if text is None:
        return None
    try:
        values=tuple(int(x) for x in text.split("/"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("IV format is ATK/DEF/HP") from exc
    if len(values)!=3 or any(not 0<=v<=15 for v in values):
        raise argparse.ArgumentTypeError("IV format is ATK/DEF/HP, values 0–15")
    return values


def parser():
    p=argparse.ArgumentParser(description="Private roster, build wishlist, and evidence retention")
    sub=p.add_subparsers(dest="command",required=True)
    imp=sub.add_parser("roster-import")
    imp.add_argument("--csv",required=True)
    imp.add_argument("--roster")
    update=sub.add_parser("roster-set")
    update.add_argument("--roster")
    update.add_argument("--specimen-id",required=True)
    update.add_argument("--species",required=True)
    update.add_argument("--ownership",choices=["owned_confirmed","confirmed_unowned","unknown","owned_form_unresolved"],default="owned_confirmed")
    update.add_argument("--build",choices=["built_confirmed","not_built_confirmed","unknown"],default="unknown")
    update.add_argument("--fast")
    update.add_argument("--charged",action="append",default=[])
    update.add_argument("--confirmed-equipped",action="append",default=[])
    update.add_argument("--ivs",type=_ivs)
    update.add_argument("--evidence",choices=["user_confirmed","in_game_screenshot","game_export","historical_import"],default="user_confirmed")
    update.add_argument("--evidence-ref")
    delete=sub.add_parser("roster-delete")
    delete.add_argument("--roster")
    delete.add_argument("--specimen-id",required=True)
    delete.add_argument("--confirm",action="store_true",required=True)
    ls=sub.add_parser("roster-list")
    ls.add_argument("--roster")
    audit=sub.add_parser("roster-audit")
    audit.add_argument("--roster")
    audit.add_argument("--specimen-id")
    wish=sub.add_parser("wishlist")
    wish.add_argument("--roster")
    wish.add_argument("--candidates",required=True,help="JSON list scored independently of ownership")
    for cmd in ("vault-add","vault-list","vault-delete","vault-prune"):
        q=sub.add_parser(cmd)
        q.add_argument("--root")
        if cmd=="vault-add":
            q.add_argument("--file",required=True)
            q.add_argument("--kind",choices=["recording","derived","external"],required=True)
            q.add_argument("--origin",required=True)
            q.add_argument("--rights",required=True)
            q.add_argument("--url")
            q.add_argument("--parent")
            q.add_argument("--days",type=int)
            q.add_argument("--forever",action="store_true")
            q.add_argument("--consent",action="store_true",required=True)
        if cmd=="vault-delete":
            q.add_argument("--id",required=True)
            q.add_argument("--confirm",action="store_true",required=True)
        if cmd=="vault-prune":
            q.add_argument("--confirm",action="store_true",required=True)
    return p


def run(arguments):
    args=parser().parse_args(arguments)
    cmd=args.command
    if cmd=="roster-import":
        target=_private_path(args.roster)
        if target.exists():
            raise ValueError("Existing private roster; refusing import overwrite")
        entries=import_legacy_flags(Path(args.csv).read_text(encoding="utf-8"))
        _write_roster(target,entries)
        return {"status":"imported_private_roster","specimens":len(entries),"path":str(target),
                "verified_equipped_moves":0,
                "note":"Historical flags confirm some species/form ownership, not equipped moves or IVs"}
    if cmd=="roster-set":
        entries=list(_read_roster(args.roster))
        item=Specimen(args.specimen_id,args.species,args.ownership,args.build,
              args.fast,tuple(args.charged),tuple(args.confirmed_equipped),
              args.ivs,args.evidence,args.evidence_ref)
        if item.ownership=="owned_confirmed":
            catalog=Catalog.pinned()
            if item.species_id not in catalog.species:
                raise ValueError("Exact species/form not recognized in source; keep unresolved")
            checked=verify_move_access(item,catalog)
            if checked["status"]=="source_moveset_conflict":
                raise ValueError("Equipped moves conflict with pinned learnset: "+str(checked["moves_not_in_source"]))
        entries=[x for x in entries if x.specimen_id!=item.specimen_id]+[item]
        _write_roster(args.roster,entries)
        return {"status":"specimen_updated","specimen_id":item.specimen_id,
                "note":"User-reported moves are not independent video verification."}
    if cmd=="roster-delete":
        entries=list(_read_roster(args.roster))
        result=[x for x in entries if x.specimen_id!=args.specimen_id]
        if len(result)==len(entries):
            raise ValueError("Specimen not found")
        _write_roster(args.roster,result)
        return {"status":"specimen_deleted_from_local_roster","specimen_id":args.specimen_id}
    if cmd=="roster-list":
        entries=_read_roster(args.roster)
        return {"specimens":len(entries),"status_counts":{
            x:sum(s.ownership==x for s in entries)
            for x in ("owned_confirmed","confirmed_unowned","unknown","owned_form_unresolved")},
            "items":[{"id":s.specimen_id,"species":s.species_id,
                      "ownership":s.ownership,"build_state":s.build_state} for s in entries]}
    if cmd=="roster-audit":
        entries=_read_roster(args.roster)
        if args.specimen_id:
            entries=tuple(x for x in entries if x.specimen_id==args.specimen_id)
            if not entries: raise ValueError("Specimen not found")
        catalog=Catalog.pinned()
        return {"results":[{"specimen_id":s.specimen_id,"species":s.species_id,
                 "evidence_type":s.evidence_type,"source_ref":s.source_ref,
                 "move_audit":verify_move_access(s,catalog)} for s in entries]}
    if cmd=="wishlist":
        data=json.loads(Path(args.candidates).read_text(encoding="utf-8"))
        if not isinstance(data,list):raise ValueError("Candidates must be a JSON array")
        values=[Candidate(species_id=c["species_id"],fast_move=c["fast_move"],
            charged_moves=tuple(c["charged_moves"]),competitive_score=c["competitive_score"],
            evidence_ref=c["evidence_ref"],score_kind=c.get("score_kind","research_hypothesis"))
            for c in data]
        return build_priorities(values,_read_roster(args.roster),Catalog.pinned())
    with Vault(args.root) as v:
        if cmd=="vault-add":
            asset=v.add(args.file,kind=args.kind,origin=args.origin,rights=args.rights,
                  permission_confirmed=args.consent,url=args.url,parent=args.parent,
                  days=args.days,forever=args.forever)
            return {"status":"stored_locally","id":asset,"retention":v.records()[-1]["expires"]}
        if cmd=="vault-list":
            return {"assets":v.records()}
        if cmd=="vault-delete":
            return {"status":"deleted_local_copies","count":v.delete(args.id)}
        if cmd=="vault-prune":
            return {"status":"expired_local_copies_deleted","count":v.prune()}
    raise AssertionError("Unknown command")


def main():
    try:
        print(json.dumps(run(sys.argv[1:]),indent=2))
    except (ValueError, KeyError, OSError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__=="__main__":
    main()
