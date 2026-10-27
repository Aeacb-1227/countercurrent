"""Explicit experimental battle scope and source-release eligibility.

Source flags are a conservative input filter, not independently verified live
availability. Free-text labels never select a different battle implementation.
"""
from copy import deepcopy
import re

RULESET_ID = "ordinary_great_1500_v1"
MEGA_HALLOWEEN_ID = "mega_halloween_1500_v1"
HALLOWEEN_TYPES = frozenset({"bug", "poison", "ghost", "dark", "fairy"})
RULESETS = {
    RULESET_ID: ('great', 1500),
    'ordinary_little_500_v1': ('little', 500),
    'ordinary_ultra_2500_v1': ('ultra', 2500),
    'ordinary_master_uncapped_v1': ('master', None),
    MEGA_HALLOWEEN_ID: ('great', 1500),
}
ELIGIBILITY_MODES = ("source_released", "source_all")


def eligibility_mode(request):
    mode = request.get("eligibility_mode", "source_released")
    if type(mode) is not str or mode not in ELIGIBILITY_MODES:
        raise ValueError("eligibility_mode must be source_released or explicit source_all research")
    return mode


def ruleset_preflight(request, *, catalog=None):
    if type(request) is not dict:
        raise ValueError("Battle rules require a request object")
    label = request.get("format_id")
    if type(label) is not str or not label.strip():
        raise ValueError("Nonempty exact format identifier required")
    identity = request.get('ruleset_id', RULESET_ID)
    if type(identity) is not str or identity not in RULESETS:
        raise ValueError('Unsupported ruleset_id; supported: ' + ', '.join(RULESETS))
    league, expected = RULESETS[identity]
    mega_enabled = identity == MEGA_HALLOWEEN_ID
    cap = request.get('cp_cap', expected)
    if cap != expected or (cap is not None and type(cap) is not int):
        raise ValueError(f'Contradictory cp_cap for {identity}: expected {expected}')
    tokens = set(re.findall(r"[a-z0-9]+", label.lower()))
    unsupported = tokens & {"willpower", "retro", "fantasy", "premier", "classic"}
    if not mega_enabled:
        unsupported |= tokens & {"mega", "halloween"}
    elif not {"mega", "halloween"} <= tokens:
        unsupported.add("mega_halloween_label_required")
    if tokens & {'great', 'ultra', 'master', 'little'} - {league}:
        unsupported.add('contradictory_league')
    if 'cup' in tokens and league != 'little' and not mega_enabled:
        unsupported.add('cup')
    compact = "".join(re.findall(r"[a-z0-9]+", label.lower()))
    source_cups = {"".join(re.findall(r"[a-z0-9]+", cup["name"].lower()))
                   for cup in (getattr(catalog, 'raw', {}).get("cups", []) if catalog is not None else [])
                   if type(cup) is dict and type(cup.get("name")) is str and cup["name"] not in {"all", "custom", "gobattleleague"}}
    if league == 'little':
        source_cups -= {'little', 'littlecup'}
    if mega_enabled:
        source_cups -= {'mega', 'halloweenmega', 'megahalloween', 'halloweencupmega'}
    compact_league = next((name for name in ('great', 'ultra', 'master', 'little')
                           if compact.startswith(name+'league') or compact.startswith(name+'cup')), None)
    if (unsupported or compact in source_cups or tokens & source_cups or
            compact_league is not None and compact_league != league):
        raise ValueError("Unsupported format rules: " + label +
                         "; label contradicts the explicit ordinary ruleset or requests unsupported cup/Mega rules. "
                         "Use an explicit ordinary research label for hypothetical probes.")
    mode = eligibility_mode(request)
    return {"ruleset_id": identity, "schema_version": 1, 'league': league,
            "cp_cap": cap, "maximum_level": 51, 'automatic_reference_maximum_level': 50, "team_size": 3,
            'maximum_explicit_boosted_buddies_per_team': 1,
            "duplicate_pokedex_species_allowed": False,
            "mega_and_exceptional_state_adapters_supported": False,
            "mega_forms_supported": mega_enabled,
            "mega_limit_per_team": 1 if mega_enabled else 0,
            "cup_allowed_types": sorted(HALLOWEEN_TYPES) if mega_enabled else None,
            "mega_cp_model": ("mega_form_reference_or_exact_level_no_automatic_downscale_verified"
                              if mega_enabled else None),
            "mega_supermax_battle_level_bonus": 2 if mega_enabled else None,
            "charged_slots_per_member": [1, 2], "eligibility_mode": mode,
            "format_label": label, "format_label_selects_rules": False,
            "release_basis": "pinned_source_boolean_flag" if mode == "source_released" else "unrestricted_source_research",
            "move_access_basis": "source_declared_slots_not_current_TM_or_event_access",
            "live_format_legality_verified": False}


def little_eligible(p):
    family = p.get('family', {})
    return bool(family.get('evolutions')) and not family.get('parent')


def require_format_forms(catalog, species_ids, ruleset, *, context):
    if ruleset.get('mega_forms_supported'):
        rejected = sorted({sid for sid in species_ids
                           if not HALLOWEEN_TYPES.intersection(catalog.species[sid].get('types', ()))})
        if rejected:
            raise ValueError(context + ' contains forms outside Mega Halloween Cup types: ' + ', '.join(rejected))
    else:
        rejected = sorted({sid for sid in species_ids if 'mega' in catalog.species[sid].get('tags', ())})
        if rejected:
            raise ValueError(context + ' contains Mega forms unsupported by this ruleset: ' + ', '.join(rejected))
    if ruleset['league'] == 'little':
        rejected = sorted({sid for sid in species_ids if not little_eligible(catalog.species[sid])})
        if rejected:
            raise ValueError(context + ' contains forms outside Little Cup evolution rules: ' + ', '.join(rejected))


def require_released(catalog, species_ids, mode, *, context):
    if mode == "source_all":
        return
    rejected = sorted({sid for sid in species_ids if catalog.species[sid].get("released") is not True})
    if rejected:
        raise ValueError(context + " contains source-unreleased forms: " + ", ".join(rejected) +
                         "; use eligibility_mode=source_all only for explicit research")


def preflight_own_forms(catalog, request):
    """Reject unsupported declared releases before independent opponent sampling."""
    mode = eligibility_mode(request)
    ruleset = ruleset_preflight(request, catalog=catalog)
    sections = []
    for field in ("anchors", "team"):
        if field in request:
            sections.append((field, request[field]))
    if "alternatives" in request:
        if type(request["alternatives"]) is not list:
            raise ValueError("alternatives must be an array of exact teams")
        sections.extend(("alternative", team) for team in request["alternatives"])
    for context, members in sections:
        if type(members) is not list:
            raise ValueError(context + " must be an array of source members")
        for member in members:
            if (type(member) is not dict or type(member.get("species_id")) is not str or
                    member["species_id"] not in catalog.species):
                raise ValueError(context + " requires exact source species/forms")
        require_released(catalog, [m["species_id"] for m in members], mode, context=context)
        require_format_forms(catalog, [m['species_id'] for m in members], ruleset, context=context)


def filter_pool(catalog, pool, mode, ruleset=None):
    """Apply the same release boundary to supplied/reused candidate pools."""
    groups, census = deepcopy(pool)
    def allowed(sid):
        p = catalog.species[sid]
        return ((mode == 'source_all' or p.get('released') is True)
                and (ruleset is None or ruleset['league'] != 'little' or little_eligible(p))
                and (ruleset is None or ruleset.get('mega_forms_supported') or 'mega' not in p.get('tags', ()))
                and (ruleset is None or not ruleset.get('mega_forms_supported') or
                     bool(HALLOWEEN_TYPES.intersection(p.get('types', ())))))
    groups = {dex: [build for build in builds if allowed(build.species_id)]
              for dex, builds in groups.items()}
    for row in census:
        if not allowed(row['species_id']):
            row["modelable_loadouts"] = 0
            reason = ('source_unreleased_under_selected_eligibility'
                      if mode != 'source_all' and catalog.species[row['species_id']].get('released') is not True
                      else 'outside_little_evolution_rules' if ruleset is not None and ruleset['league'] == 'little' and not little_eligible(catalog.species[row['species_id']])
                      else 'mega_form_not_permitted' if ruleset is not None and not ruleset.get('mega_forms_supported') and 'mega' in catalog.species[row['species_id']].get('tags', ())
                      else 'outside_mega_halloween_types')
            row["exceptions"] = {reason: row["source_loadouts"]}
    return {dex: builds for dex, builds in groups.items() if builds}, census
