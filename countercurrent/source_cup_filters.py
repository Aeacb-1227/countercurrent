"""PvPoke-source cup filter audit, NOT verified current GO cup eligibility.

A declared cup is neither evidence that the cup is active nor independent
verification of its rules. This read-only check applies only documented
source include/exclude filters to ALL species/forms in the pinned Game Master.
No ownership, source-release, IV quality, popularity or viability filtering
is permitted here. Unknown filter syntax fails rather than guessing.
"""
from __future__ import annotations
from hashlib import sha256
import json

from .catalog import Catalog

TYPES=frozenset({"id","type","tag","move","evolution"})
RULE_KEYS=frozenset({"filterType","values","name","leagues"})
CUP_KEYS=frozenset({"name","title","include","exclude","rankingAlias",
                    "overrides","league","useDefaultMovesets","excludeLowPokemon",
                    "partySize","levelCap","presetOnly","link"})


def _filters(cup, name: str):
    value=cup.get(name, [])
    if type(value) is not list:
        raise ValueError(f"Invalid source cup {name} rules")
    entries=[]
    for i, rule in enumerate(value):
        if type(rule) is not dict or set(rule)-RULE_KEYS:
            raise ValueError(f"Unsupported source cup {name} rule schema at {i}")
        kind=rule.get("filterType")
        values=rule.get("values")
        if kind not in TYPES or type(values) is not list:
            raise ValueError(f"Unsupported source cup filter or values: {kind!r}")
        if kind=="evolution":
            if any(type(x) is not int or x not in (0,1) for x in values):
                raise ValueError("Evolution filter must use explicit 0/1 values")
        elif any(not isinstance(x,str) or not x for x in values):
            raise ValueError("Source cup filters require nonempty string values")
        leagues=rule.get("leagues", [])
        if type(leagues) is not list or any(
                type(x) is not int or x < 10 for x in leagues):
            raise ValueError("Invalid source cup filter leagues")
        entries.append((kind,tuple(values),tuple(leagues),f"{name}[{i}]"))
    return tuple(entries)


def _matches(pokemon, kind, values):
    if not values:
        return False
    options=set(values)
    if kind=="id":
        return pokemon["speciesId"] in options
    if kind=="type":
        return bool(options.intersection(pokemon.get("types", ())))
    if kind=="tag":
        return bool(options.intersection(pokemon.get("tags", ())))
    if kind=="move":
        normal=(*pokemon.get("fastMoves",()),*pokemon.get("chargedMoves",()),
                *pokemon.get("extraChargedMoves",()))
        return bool(options.intersection(normal))
    if kind=="evolution":
        can_evolve=bool((pokemon.get("family") or {}).get("evolutions"))
        return int(can_evolve) in options
    raise ValueError(f"Unsupported source cup filter type: {kind}")


def source_cup_matching_ids(catalog: Catalog, cup_name: str, cp_cap: int) -> frozenset[str]:
    """Species ids that pass one pinned Game Master cup's include/exclude lists.

    This is the same filter as the audit. It is not a live-legality ruling.
    """
    audit = source_cup_filter_audit(catalog, cup_name=cup_name, cp_cap=cp_cap)
    return frozenset(
        row["species_id"] for row in audit["listed_species"] if row["source_filter_matches"]
    )


def source_cup_filter_audit(catalog: Catalog, *, cup_name: str, cp_cap: int,
                            species_id: str | None = None,
                            summary_only: bool = False) -> dict:
    """Audit source filters with no release or owned-roster presumption.

    The live format, CP eligibility, team size, other rule fields and move
    access remain UNVERIFIED even when a source include/exclude test matches.
    """
    if type(cp_cap) is not int or cp_cap<10:
        raise ValueError("Source cup CP cap must be a positive integer at least 10")
    if not isinstance(cup_name,str) or not cup_name:
        raise ValueError("Explicit source cup name required")
    if species_id is not None and species_id not in catalog.species:
        raise ValueError("Unknown source-declared species/form: "+species_id)
    cups=[cup for cup in catalog.raw.get("cups",[]) if cup.get("name")==cup_name]
    if len(cups)!=1:
        raise ValueError("Source cup name absent or ambiguous: "+cup_name)
    cup=cups[0]
    included=_filters(cup,"include")
    excluded=_filters(cup,"exclude")
    def applicable(r):
        kind,values,leagues,ref=r
        return bool(values) and (not leagues or cp_cap in leagues)
    include_rules=tuple(x for x in included if applicable(x))
    exclude_rules=tuple(x for x in excluded if applicable(x))
    rows=[]
    matched=0
    excluded_count=0
    matches_without_moves=0
    for sid,pokemon in sorted(catalog.species.items()):
        in_reasons=[r[3] for r in include_rules if _matches(pokemon,r[0],r[1])]
        out_reasons=[r[3] for r in exclude_rules if _matches(pokemon,r[0],r[1])]
        included_by_source=not include_rules or bool(in_reasons)
        source_matches=included_by_source and not out_reasons
        matched+=int(source_matches)
        excluded_count+=int(not source_matches)
        if source_matches and (not pokemon["fastMoves"] or not pokemon["chargedMoves"]):
            matches_without_moves+=1
        if not summary_only and (species_id is None or sid==species_id):
            rows.append({
                "species_id":sid,
                "source_release_flag":pokemon["released"],
                "source_filter_matches":source_matches,
                "included_by":in_reasons if include_rules else ["no_active_include_filter"],
                "excluded_by":out_reasons,
                "live_cup_legality":"not_independently_verified",
            })
    unhandled=sorted(set(cup)-{"name","title","include","exclude"})
    unknown=sorted(set(cup)-CUP_KEYS)
    canonical=sha256(json.dumps(catalog.raw,sort_keys=True,
                  separators=(",",":"),ensure_ascii=False).encode("utf-8")).hexdigest()
    return {
        "status":"source_cup_filter_hypothesis_only",
        "cup_source_name":cup_name,
        "requested_cp_cap":cp_cap,
        "source_timestamp":catalog.raw.get("timestamp"),
        "canonical_source_sha256":canonical,
        "total_source_species":len(catalog.species),
        "source_filter_matches":matched,
        "source_filter_excludes":excluded_count,
        "matches_with_no_normal_source_move_pair":matches_without_moves,
        "listed_species":rows,
        "unapplied_cup_metadata_or_constraints":unhandled,
        "unknown_cup_metadata_keys":unknown,
        "unapplied_cp_and_obtainability_checks":True,
        "current_format_verified":False,
        "strategic_rankings":[],
        "build_priorities":[],
        "warning":(
            "This applies only PvPoke source include/exclude filters, not official "
            "active-rotation, in-game release, CP/level feasibility, move access, "
            "special mechanics, party size, source cup overrides or other rules. "
            "Source release flags are displayed but never exclude a species. "
            "Results must NOT be called currently legal or competitive teams."
        ),
    }
