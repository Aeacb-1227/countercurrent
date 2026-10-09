"""Private roster evidence overlay. Not an input to unbiased candidate discovery."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
import csv
from io import StringIO
import json
from pathlib import Path

OWNERSHIP = {"owned_confirmed","confirmed_unowned","unknown","owned_form_unresolved"}
BUILD = {"built_confirmed","not_built_confirmed","unknown"}
EVIDENCE = {"user_confirmed","in_game_screenshot","game_export","historical_import"}
MOVE_STATES = {"equipped_verified","previously_equipped_confirmed","unknown"}
UNKNOWN = "unknown"


@dataclass(frozen=True)
class Specimen:
    specimen_id: str
    species_id: str
    ownership: str = UNKNOWN
    build_state: str = UNKNOWN
    fast_move: str | None = None
    charged_moves: tuple[str,...] = ()
    verified_moves: tuple[str,...] = ()
    ivs: tuple[int,int,int] | None = None
    evidence_type: str = "user_confirmed"
    source_ref: str | None = None

    def __post_init__(self):
        if not self.specimen_id or not self.species_id:
            raise ValueError("Species and specimen ID required")
        if self.ownership not in OWNERSHIP or self.build_state not in BUILD:
            raise ValueError("Unsupported ownership/build status")
        if self.evidence_type not in EVIDENCE:
            raise ValueError("Unsupported evidence")
        if (self.evidence_type in {"in_game_screenshot","game_export"}
                and not (isinstance(self.source_ref,str) and self.source_ref.strip())):
            raise ValueError("Visual/export move confirmation requires evidence reference")
        if self.species_id.startswith("UNRESOLVED::") and self.ownership == "owned_confirmed":
            raise ValueError("Unresolved form cannot verify a specific species")
        if self.ownership != "owned_confirmed" and self.build_state == "built_confirmed":
            raise ValueError("A confirmed build needs confirmed exact-form ownership")
        if self.ivs is not None and (
            len(self.ivs) != 3 or any(type(i) is not int or not 0 <= i <= 15 for i in self.ivs)
        ):
            raise ValueError("Unverified or malformed IVs")
        equipped=tuple(x for x in (self.fast_move,*self.charged_moves) if x)
        if any(not isinstance(m,str) or not m for m in equipped+self.verified_moves):
            raise ValueError("Malformed equipped/verified moves")
        if len(set(equipped)) != len(equipped) or len(set(self.verified_moves)) != len(self.verified_moves):
            raise ValueError("Duplicated equipped/verified moves")
        if len(self.charged_moves)>2:
            raise ValueError("At most two charged moves can be equipped")
        if any(m not in equipped for m in self.verified_moves):
            raise ValueError("A verified equipped move must be on this specimen")


def parse_roster_json(text: str) -> tuple[Specimen,...]:
    value=json.loads(text)
    if type(value) is not list:
        raise ValueError("Roster JSON must be an array")
    seen={}
    for row in value:
        if type(row) is not dict or set(row)-set(Specimen.__dataclass_fields__):
            raise ValueError("Unrecognized specimen field")
        v=dict(row)
        if "charged_moves" in v:
            v["charged_moves"]=tuple(v["charged_moves"])
        if "verified_moves" in v:
            v["verified_moves"]=tuple(v["verified_moves"])
        if v.get("ivs") is not None:
            v["ivs"]=tuple(v["ivs"])
        s=Specimen(**v)
        if s.specimen_id in seen and seen[s.specimen_id]!=s:
            raise ValueError("Conflicting specimen identifiers")
        seen[s.specimen_id]=s
    return tuple(seen.values())


def import_legacy_flags(text: str) -> tuple[Specimen,...]:
    """Import confirmed ownership flags; no invented specimen IVs or attacks."""
    reader=csv.DictReader(StringIO(text))
    required={"canonical_species_id","ownership_state","display_name"}
    if reader.fieldnames is None or not required.issubset(reader.fieldnames):
        raise ValueError("Unknown historical roster CSV schema")
    out=[]
    for i,row in enumerate(reader,1):
        species=row["canonical_species_id"].strip()
        state=row["ownership_state"].strip()
        if state not in OWNERSHIP or not species:
            raise ValueError(f"Invalid historical entry at row {i}")
        if species.startswith("UNRESOLVED::"):
            state="owned_form_unresolved"
        out.append(Specimen(
            specimen_id=f"legacy-{i}",species_id=species,ownership=state,
            evidence_type="historical_import",source_ref="GBL_OWNED_ROSTER_FLAGS_V2.csv"
        ))
    return tuple(out)


def verify_move_access(specimen: Specimen, catalog) -> dict:
    """Check equipped moves against learnsets; source legality != possession proof."""
    if specimen.species_id not in catalog.species:
        return {"status":"unresolved_form_or_missing_source","elite_equipped_verified":[],
                "legacy_equipped_verified":[],"unverified_equipped_moves":[]}
    species=catalog.species[specimen.species_id]
    known=set(species["fastMoves"]+species["chargedMoves"])
    equipped=[x for x in (specimen.fast_move,*specimen.charged_moves) if x]
    invalid=[x for x in equipped if x not in known]
    if invalid:
        return {"status":"source_moveset_conflict","moves_not_in_source":invalid,
                "elite_equipped_verified":[],"legacy_equipped_verified":[]}
    verified=set(specimen.verified_moves)
    return {
        "status":"checked_against_pinned_source_not_live_legal_certification",
        "evidence_type":specimen.evidence_type,
        "evidence_ref":specimen.source_ref,
        "confirmation_strength":("user_attestation_only" if
             specimen.evidence_type in {"user_confirmed","historical_import"} else
             "user_supplied_evidence_reference_not_independently_reviewed"),

        "elite_equipped_verified":sorted(verified.intersection(species.get("eliteMoves",[]))),
        "legacy_equipped_verified":sorted(verified.intersection(species.get("legacyMoves",[]))),
        "unverified_equipped_moves":sorted(set(equipped)-verified),
        "source_elite_options":species.get("eliteMoves",[]),
        "source_legacy_options":species.get("legacyMoves",[]),
        "note":"An Elite-eligible move is not proof this account's specimen has it.",
    }


def save_roster_local(specimens: tuple[Specimen,...], output: Path) -> None:
    """Never overwrite evidence; caller must provide an ignored/private path."""
    output=Path(output).expanduser()
    from dataclasses import asdict
    project=Path(__file__).resolve().parent.parent
    resolved=output.resolve()
    if resolved==project or project in resolved.parents:
        raise ValueError("Personal roster cannot be saved inside the Git checkout")
    if output.is_symlink():
        raise ValueError("Cannot write roster through a symlink")
    if output.exists():
        raise ValueError("Refusing to overwrite prior roster")
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x",encoding="utf-8") as f:
        json.dump([asdict(s) for s in specimens],f,indent=2)
        f.write("\n")
    output.chmod(0o600)
