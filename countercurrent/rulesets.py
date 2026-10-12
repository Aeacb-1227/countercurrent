"""Explicit experimental battle scope and source-release eligibility.

Source flags are a conservative input filter, not independently verified live
availability. Free-text labels never select a different battle implementation.
"""
from copy import deepcopy
import re

RULESET_ID = "ordinary_great_1500_v1"
ELIGIBILITY_MODES = ("source_released", "source_all")


def eligibility_mode(request):
    mode = request.get("eligibility_mode", "source_released")
    if type(mode) is not str or mode not in ELIGIBILITY_MODES:
        raise ValueError("eligibility_mode must be source_released or explicit source_all research")
    return mode


def ruleset_preflight(request):
    if type(request) is not dict:
        raise ValueError("Battle rules require a request object")
    label = request.get("format_id")
    if type(label) is not str or not label.strip():
        raise ValueError("Nonempty exact format identifier required")
    cap = request.get("cp_cap", 1500)
    if type(cap) is not int or cap != 1500:
        raise ValueError("Only the explicit 1500-CP research adapter is supported")
    if request.get("ruleset_id", RULESET_ID) != RULESET_ID:
        raise ValueError("Unsupported ruleset_id; supported: " + RULESET_ID)
    tokens = set(re.findall(r"[a-z0-9]+", label.lower()))
    unsupported = tokens & {"ultra", "master", "little", "mega", "willpower", "retro", "fantasy", "cup"}
    compact = "".join(re.findall(r"[a-z0-9]+", label.lower()))
    if unsupported or any(compact.startswith(x) for x in ("ultraleague", "masterleague", "littlecup", "greatmega", "greatleaguemega")):
        raise ValueError("Unsupported format rules: " + label +
                         "; this adapter models ordinary Great League only. "
                         "Use an explicit ordinary research label for hypothetical probes.")
    mode = eligibility_mode(request)
    return {"ruleset_id": RULESET_ID, "schema_version": 1,
            "cp_cap": 1500, "maximum_level": 50, "team_size": 3,
            "duplicate_pokedex_species_allowed": False,
            "mega_and_exceptional_state_adapters_supported": False,
            "charged_slots_per_member": [1, 2], "eligibility_mode": mode,
            "format_label": label, "format_label_selects_rules": False,
            "release_basis": "pinned_source_boolean_flag" if mode == "source_released" else "unrestricted_source_research",
            "move_access_basis": "source_declared_slots_not_current_TM_or_event_access",
            "live_format_legality_verified": False}


def require_released(catalog, species_ids, mode, *, context):
    if mode == "source_all":
        return
    rejected = sorted({sid for sid in species_ids if catalog.species[sid].get("released") is not True})
    if rejected:
        raise ValueError(context + " contains source-unreleased forms: " + ", ".join(rejected) +
                         "; use eligibility_mode=source_all only for explicit research")


def filter_pool(catalog, pool, mode):
    """Apply the same release boundary to supplied/reused candidate pools."""
    groups, census = deepcopy(pool)
    if mode == "source_all":
        return groups, census
    groups = {dex: [build for build in builds if catalog.species[build.species_id].get("released") is True]
              for dex, builds in groups.items()}
    for row in census:
        if catalog.species[row["species_id"]].get("released") is not True:
            row["modelable_loadouts"] = 0
            row["exceptions"] = {"source_unreleased_under_selected_eligibility": row["source_loadouts"]}
    return {dex: builds for dex, builds in groups.items() if builds}, census
