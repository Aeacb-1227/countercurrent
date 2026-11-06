"""Local positive ownership overlay and specimen/moveset verification.

The canonical PvP catalog and objective optimizer must NEVER use this module
to filter which Pokémon deserve strategic evaluation. Unknown is not absent.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from io import StringIO
import csv
import json
from math import isfinite

OWNERSHIP = frozenset({"owned_confirmed", "owned_form_unresolved",
                       "not_owned_confirmed", "ownership_unknown"})
MOVE_EVIDENCE = frozenset({"unknown", "user_confirmed", "recording_verified"})
RESOURCE_STATUS = frozenset({"unknown", "available_confirmed", "unavailable_confirmed"})


@dataclass(frozen=True)
class RosterFlag:
    species_id: str
    ownership_state: str
    source_group: str = ""
    notes: str = ""

    def __post_init__(self):
        if not isinstance(self.species_id, str) or not self.species_id:
            raise ValueError("Species identifier is required")
        if type(self.ownership_state) is not str or self.ownership_state not in OWNERSHIP:
            raise ValueError("Invalid ownership state")


@dataclass(frozen=True)
class Specimen:
    """Specific Pokémon; absent fields must NOT be filled from PvPoke defaults."""
    specimen_id: str
    species_id: str
    fast_move: str | None = None
    charged_moves: tuple[str, ...] = ()
    move_evidence: str = "unknown"
    build_ready: bool | None = None
    ivs: tuple[int, int, int] | None = None
    cp: int | None = None
    best_buddy: bool | None = None
    source_ref: str = ""
    level: float | None = None

    def __post_init__(self):
        if not all(isinstance(x,str) and x.strip() for x in (self.specimen_id,self.species_id)):
            raise ValueError("Specimen ID and exact form are required")
        if type(self.move_evidence) is not str or self.move_evidence not in MOVE_EVIDENCE:
            raise ValueError("Unsupported move evidence status")
        if type(self.source_ref) is not str:
            raise ValueError("Specimen source reference must be a string")
        if self.fast_move is not None and (not isinstance(self.fast_move,str) or not self.fast_move):
            raise ValueError("Invalid fast move")
        if (not isinstance(self.charged_moves,tuple) or len(self.charged_moves)>2 or
                any(not isinstance(x,str) or not x for x in self.charged_moves) or
                len(set(self.charged_moves))!=len(self.charged_moves)):
            raise ValueError("Charged move slots must contain at most two unique moves")
        if self.ivs is not None and (type(self.ivs) not in (tuple, list) or len(self.ivs)!=3 or any(type(x) is not int or not 0<=x<=15 for x in self.ivs)):
            raise ValueError("Invalid explicit IVs")
        if self.ivs is not None:
            object.__setattr__(self, "ivs", tuple(self.ivs))
        if self.level is not None and (type(self.level) not in (int, float) or
                not isfinite(self.level) or not 1 <= self.level <= 55 or
                self.level * 2 != int(self.level * 2)):
            raise ValueError("Effective specimen level must be a finite half-level in 1..55")
        if self.cp is not None and (type(self.cp) is not int or self.cp<10):
            raise ValueError("Invalid exact CP")
        if self.build_ready is not None and type(self.build_ready) is not bool:
            raise ValueError("Build readiness must be true, false or unknown")
        if self.best_buddy is not None and type(self.best_buddy) is not bool:
            raise ValueError("Best buddy status must be true, false or unknown")
        if self.move_evidence!="unknown" and not self.fast_move:
            raise ValueError("Confirmed move evidence requires the actual fast move")
        if self.move_evidence=="recording_verified" and not self.source_ref.strip():
            raise ValueError("Recording-verified moves require a traceable source reference")


@dataclass(frozen=True)
class Roster:
    flags: tuple[RosterFlag, ...] = ()
    specimens: tuple[Specimen, ...] = ()

    def __post_init__(self):
        for field, record_type in (("flags", RosterFlag), ("specimens", Specimen)):
            records = getattr(self, field)
            if type(records) not in (list, tuple) or any(not isinstance(x, record_type) for x in records):
                raise ValueError("Roster " + field + " must be an array of typed records")
            object.__setattr__(self, field, tuple(records))
        if len({x.species_id for x in self.flags})!=len(self.flags):
            raise ValueError("Conflicting duplicate species ownership flags")
        if len({x.specimen_id for x in self.specimens})!=len(self.specimens):
            raise ValueError("Duplicate specimen IDs")
        explicit={x.species_id: x.ownership_state for x in self.flags}
        for x in self.specimens:
            if explicit.get(x.species_id) in {"not_owned_confirmed","owned_form_unresolved"}:
                raise ValueError("Specimen conflicts with its ownership flag")

    def ownership(self, species_id: str) -> str:
        match=next((f for f in self.flags if f.species_id==species_id),None)
        # A concrete recorded specimen overrides a stale unknown flag.
        if match is not None and match.ownership_state != "ownership_unknown":
            return match.ownership_state
        if any(x.species_id==species_id for x in self.specimens):
            return "owned_confirmed"
        if match is not None:
            return "ownership_unknown"
        # An unresolved form may match, but NEVER infer a particular form from it.
        if any(f.ownership_state=="owned_form_unresolved" and (
                f.species_id=="UNRESOLVED::"+species_id or
                f.species_id.split("::")[-1]==species_id.split("_")[0])
               for f in self.flags):
            return "owned_form_unresolved"
        return "ownership_unknown"

    def specimens_for(self, species_id: str):
        return tuple(x for x in self.specimens if x.species_id==species_id)


def parse_ownership_csv(csv_text: str) -> tuple[RosterFlag, ...]:
    """Import prior positive roster flags; do not infer unlisted as unowned."""
    reader=csv.DictReader(StringIO(csv_text))
    if reader.fieldnames is None or not {
            "canonical_species_id","ownership_state"}.issubset(reader.fieldnames):
        raise ValueError("Missing required roster flag headers")
    flags=[]
    seen={}
    for rownum,row in enumerate(reader,2):
        species=(row.get("canonical_species_id") or "").strip()
        status=(row.get("ownership_state") or "").strip()
        if not species and not status:
            continue
        flag=RosterFlag(species,status,(row.get("source_group") or "").strip(),
                        (row.get("notes") or "").strip())
        if species in seen and flag!=seen[species]:
            raise ValueError(f"Conflicting ownership flags on row {rownum}")
        seen[species]=flag
    return tuple(seen.values())


def load_specimen_jsonl(lines) -> tuple[Specimen,...]:
    out={}
    for n,line in enumerate(lines,1):
        if not line.strip():
            continue
        try:
            x=json.loads(line)
            if type(x) is not dict or set(x)-set(Specimen.__dataclass_fields__):
                raise ValueError("Unexpected specimen fields")
            if type(x.get("charged_moves", [])) is not list:
                raise ValueError("Specimen charged_moves must be an array")
            x["charged_moves"]=tuple(x.get("charged_moves", []))
            if x.get("ivs") is not None:
                if type(x["ivs"]) is not list:
                    raise ValueError("Specimen ivs must be an array or null")
                x["ivs"]=tuple(x["ivs"])
            row=Specimen(**x)
        except (TypeError,ValueError,KeyError) as e:
            raise ValueError(f"Invalid specimen line {n}: {e}") from e
        if row.specimen_id in out and out[row.specimen_id]!=row:
            raise ValueError("Conflicting duplicate specimen")
        out[row.specimen_id]=row
    return tuple(out.values())


def verify_specimen_moves(roster: Roster, catalog) -> tuple[dict,...]:
    """Check stated moves against the pinned source; never fabricate access rights."""
    report=[]
    for s in roster.specimens:
        p=catalog.species.get(s.species_id)
        if p is None:
            report.append({"specimen_id":s.specimen_id,"species_id":s.species_id,
                           "status":"form_not_in_pinned_source",
                           "action":"Check the exact form ID against the pinned catalog; no form or moves were inferred."})
            continue
        known=[s.fast_move] if s.fast_move else []
        known+=list(s.charged_moves)
        fast_valid=s.fast_move is None or s.fast_move in p["fastMoves"]
        charged_valid=(all(x in p["chargedMoves"] for x in s.charged_moves)
                       and len(s.charged_moves)<=p.get('maximumChargedSlots',2))
        if not fast_valid or not charged_valid:
            report.append({"specimen_id":s.specimen_id,"status":"moveset_source_conflict",
                           "species_id":s.species_id,
                           "unmatched_moves":([s.fast_move] if not fast_valid else []) +
                                             [x for x in s.charged_moves if x not in p["chargedMoves"]],
                           "allowed_fast_moves":sorted(set(p["fastMoves"])),
                           "allowed_charged_moves":sorted(set(p["chargedMoves"])),
                           "action":"Verify the recorded form and move slots. Source compatibility does not establish current move access or TM requirements."})
            continue
        elite=[x for x in known if x in p.get("eliteMoves",())]
        legacy=[x for x in known if x in p.get("legacyMoves",())]
        report.append({"specimen_id":s.specimen_id,
                       "status":("equipped_moves_confirmed" if
                          s.move_evidence!="unknown" else "source_compatible_unverified"),
                       "elite_flags":elite,"legacy_flags":legacy,
                       "move_evidence":s.move_evidence,
                       "note":"Elite/legacy source flag is NOT proof a TM is needed or owned."})
    return tuple(report)


def serialize_roster(roster: Roster) -> str:
    from dataclasses import asdict
    return json.dumps(asdict(roster),indent=2,sort_keys=True)+"\n"


def load_roster_json(text: str) -> Roster:
    data=json.loads(text)
    if type(data) is not dict or set(data)!={"flags","specimens"}:
        raise ValueError("Unrecognized roster version")
    for field in ("flags", "specimens"):
        if type(data[field]) is not list or any(type(row) is not dict for row in data[field]):
            raise ValueError("Roster " + field + " must be an array of objects")
    for specimen in data["specimens"]:
        if type(specimen.get("charged_moves", [])) is not list:
            raise ValueError("Specimen charged_moves must be an array")
        if specimen.get("ivs") is not None and type(specimen["ivs"]) is not list:
            raise ValueError("Specimen ivs must be an array or null")
    try:
        return Roster(flags=tuple(RosterFlag(**f) for f in data["flags"]),
                      specimens=tuple(Specimen(**{
                          **s,"charged_moves":tuple(s.get("charged_moves", [])),
                          "ivs":tuple(s["ivs"]) if s.get("ivs") is not None else None,
                      }) for s in data["specimens"]))
    except TypeError as exc:
        raise ValueError("Invalid roster record fields: " + str(exc)) from exc
