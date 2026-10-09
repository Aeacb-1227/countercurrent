"""Private positive-ownership overlay, kept OUT of candidate discovery.

A missing row is UNKNOWN (not absent). User-confirmed moves are evidence of
possession, but a source 'eliteMoves' flag is a *move-access marker* and does
NOT independently verify that the user has the move or an Elite TM.

Do not commit generated private inventory or footage to source control.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass, replace
from pathlib import Path
import csv
import json

from .catalog import Catalog

OWNERSHIP={"owned_confirmed","owned_form_unresolved","unknown","absent_confirmed"}
BUILD={"built_confirmed","needs_build_confirmed","unknown"}


@dataclass(frozen=True)
class InventoryEntry:
    species_id: str
    shadow: bool = False
    ownership: str = "owned_confirmed"
    build_status: str = "unknown"
    fast_move: str | None = None
    charged_moves: tuple[str,...] = ()
    move_verification: str = "not_verified"
    ivs: tuple[int,int,int] | None = None
    note: str = ""

    def __post_init__(self):
        if not isinstance(self.species_id,str) or not self.species_id.strip():
            raise ValueError("Invalid species/form")
        if type(self.shadow) is not bool:
            raise ValueError("Shadow flag must be explicit boolean")
        if self.ownership not in OWNERSHIP or self.build_status not in BUILD:
            raise ValueError("Unknown ownership/build state")
        if self.build_status=="built_confirmed" and self.ownership!="owned_confirmed":
            raise ValueError("Built specimen requires positively confirmed exact-form ownership")
        if self.ownership=="absent_confirmed" and (
                self.fast_move or self.charged_moves or self.ivs is not None):
            raise ValueError("Cannot claim a known-equipped absent specimen")
        if self.move_verification not in ("not_verified","user_confirmed","recording_verified"):
            raise ValueError("Invalid move verification")
        if self.move_verification!="not_verified" and not (self.fast_move or self.charged_moves):
            raise ValueError("Move verification needs an actually specified move")
        if (not isinstance(self.charged_moves,tuple)
            or len(self.charged_moves)>2
            or len(self.charged_moves)!=len(set(self.charged_moves))
            or any(not isinstance(x,str) or not x for x in self.charged_moves)):
            raise ValueError("At most two named, nonduplicate charged moves")
        if self.ivs is not None and (
                len(self.ivs)!=3 or any(type(x) is not int or not 0<=x<=15 for x in self.ivs)):
            raise ValueError("Invalid IV spread")

    @property
    def key(self):
        return (self.species_id,self.shadow)


def load_inventory_json(path: Path):
    content=json.loads(Path(path).read_text(encoding="utf-8"))
    if type(content) is not dict or content.get("schema_version")!=1 or type(content.get("entries")) is not list:
        raise ValueError("Unrecognized private roster schema")
    rows=[]
    fields=set(InventoryEntry.__dataclass_fields__)
    for obj in content["entries"]:
        if type(obj) is not dict or set(obj)-fields:
            raise ValueError("Unexpected inventory fields")
        data=dict(obj)
        data["charged_moves"]=tuple(data.get("charged_moves",()))
        if "ivs" in data and data["ivs"] is not None:
            data["ivs"]=tuple(data["ivs"])
        rows.append(InventoryEntry(**data))
    return validate_inventory(rows)


def validate_inventory(entries):
    unique={}
    for e in entries:
        if e.key in unique and unique[e.key]!=e:
            raise ValueError("Conflicting duplicate inventory entry: "+str(e.key))
        unique[e.key]=e
    return tuple(unique.values())


def save_inventory_json(entries, path: Path, *, overwrite=False):
    path=Path(path)
    if path.exists() and not overwrite:
        raise ValueError("Refusing to overwrite a roster file")
    valid=validate_inventory(entries)
    path.parent.mkdir(parents=True,exist_ok=True)
    output={"schema_version":1,"entries":[asdict(e) for e in valid],
            "note":"Exact-form confirmed entries only. Unlisted is unknown."}
    path.write_text(json.dumps(output,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return len(valid)


def _flag(text):
    if text in ("True","true","1","yes"):
        return True
    if text in ("False","false","0","no",""):
        return False
    raise ValueError("Invalid Boolean value: "+str(text))


def import_legacy_roster(path: Path, catalog: Catalog):
    """Import owner's old V2 CSV conservatively; don't invent build status."""
    with Path(path).open(encoding="utf-8-sig",newline="") as stream:
        reader=csv.DictReader(stream)
        required={"canonical_species_id","shadow","ownership_state","overlay_eligible"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("Roster CSV is missing expected fields")
        results=[]
        unresolved=[]
        for line,row in enumerate(reader,2):
            species=(row["canonical_species_id"] or "").strip()
            state=(row["ownership_state"] or "").strip()
            shadow=_flag((row["shadow"] or "").strip())
            enabled=_flag((row["overlay_eligible"] or "").strip())
            if state=="owned_confirmed" and enabled and species in catalog.species:
                results.append(InventoryEntry(species_id=species,shadow=shadow,
                     note="Imported user-provided ownership; built status and moves not independently verified."))
            else:
                unresolved.append({"line":line,"species_id":species,
                                   "ownership_state":state,"reason":"unresolved form or unsupported source status"})
        return validate_inventory(results),unresolved


def verify_equipped(catalog: Catalog, entry: InventoryEntry):
    """Check user-reported moves against pinned learnset, not actual account."""
    if entry.species_id not in catalog.species:
        return {"status":"unresolved_species","species_id":entry.species_id}
    p=catalog.species[entry.species_id]
    moves=tuple([entry.fast_move] if entry.fast_move else [])+entry.charged_moves
    unknown=tuple(m for m in moves if m not in catalog.moves)
    expected_fast=set(p["fastMoves"])
    expected_charged=set(p["chargedMoves"])
    incompatible=tuple(
        m for m in ([entry.fast_move] if entry.fast_move else []) if m not in expected_fast
    )+tuple(m for m in entry.charged_moves if m not in expected_charged)
    special=tuple(m for m in moves if m in p.get("eliteMoves",()))
    legacy=tuple(m for m in moves if m in p.get("legacyMoves",()))
    return {"species_id":entry.species_id,"shadow":entry.shadow,
            "reported_moves":moves,"move_verification":entry.move_verification,
            "source_elite_moves":special,"source_legacy_moves":legacy,
            "unrecognized_move_ids":unknown,"not_in_source_learnset":incompatible,
            "status":"source_compatible" if not unknown and not incompatible else "review_required",
            "note":"Source compatibility is not proof of TM accessibility or possession."}


def overlay(catalog: Catalog, roster, candidates: list[dict]):
    """Apply account facts *after* a separate, independently ordered list.

    A candidate's merit order is NEVER re-scored by roster data. Build
    readiness is an extra field, not a substitute for strategic value.
    """
    records={e.key:e for e in validate_inventory(roster)}
    out=[]
    for index,item in enumerate(candidates):
        if not isinstance(item,dict) or not isinstance(item.get("species_id"),str):
            raise ValueError("Candidate must have exact species_id")
        species=item["species_id"]
        shadow=item.get("shadow",False)
        if type(shadow) is not bool:
            raise ValueError("Invalid shadow flag")
        if species not in catalog.species:
            raise ValueError("Candidate not in verified source: "+species)
        e=records.get((species,shadow))
        state=e.ownership if e else "unknown"
        built=e.build_status if e else "unknown"
        if state=="absent_confirmed":
            advice="explicitly_confirmed_absent"
        elif built=="built_confirmed":
            advice="already_built"
        elif state=="owned_confirmed" and built=="needs_build_confirmed":
            advice="confirmed_build_opportunity"
        elif state=="owned_confirmed":
            advice="verify_existing_build_and_moves"
        elif state=="owned_form_unresolved":
            advice="verify_exact_form"
        else:
            advice="check_account_ownership_and_build_status"
        out.append({
            "strategic_order":index+1,"species_id":species,"shadow":shadow,
            "ownership":state,"build_status":built,"readiness_action":advice,
            "verified_equipped_moves":verify_equipped(catalog,e) if e and
                e.move_verification!="not_verified" else None,
            "source_elite_move_options":list(catalog.species[species].get("eliteMoves",[])),
            "original_candidate":item,
        })
    return out


def priority_work_queue(catalog: Catalog, roster, independently_ranked_candidates):
    """Stable order from owner-agnostic team evaluation; no roster bias.

    'Build next' is not assigned without an independent matchup/strategy
    ranking and actual specimen availability. The queue differentiates
    confirmed opportunities from unresolved information.
    """
    labeled=overlay(catalog,roster,independently_ranked_candidates)
    return {
        "source":"externally_ordered_candidates_only",
        "account_review_queue":[r for r in labeled if
            r["readiness_action"] not in ("already_built","explicitly_confirmed_absent")],
        "already_built":[r for r in labeled if r["readiness_action"]=="already_built"],
        "confirmed_absent":[r for r in labeled if r["readiness_action"]=="explicitly_confirmed_absent"],
        "all_candidates_unbiased_order":labeled,
        "warning":"No new Pokémon is presumed absent. Ranking must be computed independently of account status. Unknown build status is not a confirmed missing build.",
    }
