"""Owner-only CLI for private recordings, roster imports and build gaps.

This tool does not upload footage, annotations or roster data to GitHub.
Use --vault at a local directory outside the source checkout.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .build_priorities import parse_ranked_jsonl, prioritize_build_gaps
from .catalog import Catalog
from .evidence_vault import EvidenceVault, _allowed_storage
from .roster import (Roster, load_roster_json, load_specimen_jsonl,
                     parse_ownership_csv, serialize_roster,
                     verify_specimen_moves)


def _write_private(target: Path, content: str):
    target=Path(target).expanduser().resolve()
    _allowed_storage(target.parent)
    if target.exists():
        raise ValueError("Private output already exists; select a new filename")
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open("x",encoding="utf-8") as handle:
        handle.write(content)
    target.chmod(0o600)
    return str(target)


def _choice(value):
    return {"allow":True,"deny":False}[value] if value is not None else None


def parser():
    root=argparse.ArgumentParser(description="Countercurrent local/private evidence and roster controls")
    sub=root.add_subparsers(dest="command",required=True)

    file=sub.add_parser("vault-add",help="Copy a recording/annotation into an external local vault")
    file.add_argument("--vault",required=True)
    file.add_argument("--input",required=True)
    file.add_argument("--kind",required=True,choices=["personal_video","external_video","annotation"])
    file.add_argument("--provenance",default="unknown",
         choices=["human_gbl","tournament","mixed_human_bot","self_report","unknown"])
    file.add_argument("--parent-id")
    file.add_argument("--days",type=int)
    file.add_argument("--label",default="")

    link=sub.add_parser("vault-add-reference",help="Save source metadata only; no remote download")
    link.add_argument("--vault",required=True)
    link.add_argument("--url",required=True)
    link.add_argument("--provenance",required=True,
         choices=["human_gbl","tournament","mixed_human_bot","self_report","unknown"])
    link.add_argument("--days",type=int)

    listing=sub.add_parser("vault-list",help="Show local evidence IDs and effective permissions")
    listing.add_argument("--vault",required=True)

    review=sub.add_parser("vault-set",help="Update a recording's review, consent and retention")
    review.add_argument("--vault",required=True)
    review.add_argument("--id",required=True)
    review.add_argument("--status",choices=["reviewed","unreviewed","disabled"])
    for flag in ("analysis","training","export","rights-confirmed"):
        review.add_argument("--"+flag,choices=["allow","deny"])
    review.add_argument("--days",type=int)

    erase=sub.add_parser("vault-purge",help="Permanently purge selected local evidence and derived files")
    erase.add_argument("--vault",required=True)
    erase.add_argument("--id",required=True)
    erase.add_argument("--yes",action="store_true",required=True)

    expire=sub.add_parser("vault-expire",help="Purge expired local source trees")
    expire.add_argument("--vault",required=True)
    expire.add_argument("--yes",action="store_true",required=True)

    imp=sub.add_parser("roster-import",help="Import positive ownership CSV into private JSON")
    imp.add_argument("--input",required=True)
    imp.add_argument("--output",required=True)

    add=sub.add_parser("roster-add-specimens",help="Add exact owned individuals from JSONL")
    add.add_argument("--roster",required=True)
    add.add_argument("--input",required=True)
    add.add_argument("--output",required=True)

    check=sub.add_parser("roster-audit",help="Review verified Elite/legacy moves and conflicts")
    check.add_argument("--roster",required=True)

    rank=sub.add_parser("build-gaps",help="Overlay local roster on an independent objective ranking")
    rank.add_argument("--roster",required=True)
    rank.add_argument("--candidates",required=True)
    rank.add_argument("--format-id",required=True)
    rank.add_argument("--output")
    return root


def execute(argv):
    args=parser().parse_args(argv)
    if args.command=="roster-import":
        flags=parse_ownership_csv(Path(args.input).read_text(encoding="utf-8"))
        roster=Roster(flags=flags)
        loc=_write_private(Path(args.output),serialize_roster(roster))
        return {"saved":loc,"species_flags":len(flags),
                "warning":"Unlisted species/forms remain ownership unknown; no move states inferred."}
    if args.command=="roster-add-specimens":
        roster=load_roster_json(Path(args.roster).read_text(encoding="utf-8"))
        records=load_specimen_jsonl(Path(args.input).read_text(encoding="utf-8").splitlines())
        updated=Roster(roster.flags,roster.specimens+records)
        loc=_write_private(Path(args.output),serialize_roster(updated))
        return {"saved":loc,"specimens":len(updated.specimens)}
    if args.command=="roster-audit":
        roster=load_roster_json(Path(args.roster).read_text(encoding="utf-8"))
        catalog=Catalog.pinned()
        return {"specimens":len(roster.specimens),"species_flags":len(roster.flags),
                "move_checks":verify_specimen_moves(roster,catalog)}
    if args.command=="build-gaps":
        roster=load_roster_json(Path(args.roster).read_text(encoding="utf-8"))
        candidates=parse_ranked_jsonl(Path(args.candidates).read_text(encoding="utf-8").splitlines())
        result=prioritize_build_gaps(candidates,roster,Catalog.pinned(),format_id=args.format_id)
        if args.output:
            result["saved"]=_write_private(Path(args.output),json.dumps(result,indent=2)+"\n")
        return result

    vault=EvidenceVault(Path(args.vault))
    if args.command=="vault-add":
        record=vault.add_file(Path(args.input),kind=args.kind,provenance=args.provenance,
                              parent_id=args.parent_id,keep_days=args.days,label=args.label)
        return {"id":record,"note":"Private local copy; analysis requires review, training/export require opt-in."}
    if args.command=="vault-add-reference":
        record=vault.add_reference(source_url=args.url,provenance=args.provenance,
                                   keep_days=args.days)
        return {"id":record,"note":"URL only, no download. External rights and training consent are unset."}
    if args.command=="vault-list":
        return {"records":vault.list_records()}
    if args.command=="vault-set":
        values={"status":args.status,"allow_analysis":_choice(args.analysis),
                "allow_training":_choice(args.training),
                "allow_export":_choice(args.export),
                "rights_confirmed":_choice(args.rights_confirmed),
                "keep_days":args.days}
        return {"id":args.id,"effective":vault.modify(args.id,**values)}
    if args.command=="vault-purge":
        return {"purged":vault.purge(args.id)}
    if args.command=="vault-expire":
        return {"purged":vault.purge_expired()}
    raise AssertionError("Unknown command")


def main():
    import sys
    try:
        result=execute(sys.argv[1:])
    except (OSError,ValueError,KeyError) as err:
        raise SystemExit(str(err)) from err
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
