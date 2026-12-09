"""Explicit experimental battle scope and source-release eligibility.

Source flags are a conservative input filter, not independently verified live
availability. Free-text labels never select a different battle implementation.
"""
from copy import deepcopy
import re

from .legality import form_admitted, release_manifest

RULESET_ID = "ordinary_great_1500_v1"
RULESETS = {
    RULESET_ID: ('great', 1500),
    'ordinary_little_500_v1': ('little', 500),
    'ordinary_ultra_2500_v1': ('ultra', 2500),
    'ordinary_master_uncapped_v1': ('master', None),
    'mega_great_1500_v1': ('great', 1500),
    'mega_ultra_2500_v1': ('ultra', 2500),
    'mega_master_uncapped_v1': ('master', None),
    'mega_halloween_1500_v1': ('great', 1500),
    'mountain_great_1500_v1': ('great', 1500),
}
MEGA_RULESETS = frozenset({
    'mega_great_1500_v1', 'mega_ultra_2500_v1',
    'mega_master_uncapped_v1', 'mega_halloween_1500_v1',
})
CUP_TYPES = {
    'mega_halloween_1500_v1': frozenset({'bug', 'poison', 'ghost', 'dark', 'fairy'}),
    'mountain_great_1500_v1': frozenset({'ground', 'ice', 'rock', 'steel'}),
}


def default_format_label(identity):
    if identity == 'mega_halloween_1500_v1':
        return 'mega-halloween-cup-hypothesis'
    if identity == 'mountain_great_1500_v1':
        return 'mountain-cup-hypothesis'
    league = RULESETS[identity][0]
    return league + ('-mega-hypothesis' if identity in MEGA_RULESETS else '-hypothesis')


def is_mega_form(pokemon):
    """The pinned source marks Mega forms explicitly, including Super Mega forms."""
    return 'mega' in pokemon.get('tags', ())


def require_team_mega_limit(catalog, members, *, context):
    """Apply independently to each player's three Pokémon, never across both sides."""
    count = sum(is_mega_form(catalog.species[m['species_id'] if isinstance(m, dict) else m.species_id]) for m in members)
    if count > 1:
        raise ValueError(context + ' permits at most one Mega Evolution per team')

ELIGIBILITY_MODES = ("source_released", "source_all")


def eligibility_mode(request):
    mode = request.get("eligibility_mode", "source_released")
    if type(mode) is not str or mode not in ELIGIBILITY_MODES:
        raise ValueError("eligibility_mode must be source_released or explicit source_all research")
    return mode


def _cited_source(catalog):
    """A release citation needs the pinned Game Master, not a species-only stand-in."""
    if catalog is None:
        return False
    return type(getattr(catalog, "raw", None)) is dict and type(getattr(catalog, "species", None)) is dict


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
    cap = request.get('cp_cap', expected)
    if cap != expected or (cap is not None and type(cap) is not int):
        raise ValueError(f'Contradictory cp_cap for {identity}: expected {expected}')
    tokens = set(re.findall(r"[a-z0-9]+", label.lower()))
    mega_allowed = identity in MEGA_RULESETS
    halloween = identity == 'mega_halloween_1500_v1'
    mountain = identity == 'mountain_great_1500_v1'
    compact = ''.join(re.findall(r'[a-z0-9]+', label.lower()))
    unsupported = tokens & {"willpower", "retro", "fantasy", "premier", "classic", "color", "laic"}
    if ('mega' in tokens) != mega_allowed:
        unsupported.add('mega_format_label_mismatch')
    if ('halloween' in tokens) != halloween:
        unsupported.add('halloween_format_label_mismatch')
    if ('mountain' in tokens or compact.startswith('mountaincup')) != mountain:
        unsupported.add('mountain_format_label_mismatch')
    if tokens & {'great', 'ultra', 'master', 'little'} - {league}:
        unsupported.add('contradictory_league')
    if 'cup' in tokens and league != 'little' and identity not in CUP_TYPES:
        unsupported.add('cup')
    if compact in {"2026golaic", "golaic", "2026laic", "laic2026"}:
        unsupported.add("laic")
    source_cups = {"".join(re.findall(r"[a-z0-9]+", cup["name"].lower()))
                   for cup in (getattr(catalog, 'raw', {}).get("cups", []) if catalog is not None else [])
                   if type(cup) is dict and type(cup.get("name")) is str and cup["name"] not in {"all", "custom", "gobattleleague"}}
    if league == 'little':
        source_cups -= {'little', 'littlecup'}
    if mountain:
        source_cups -= {'mountain', 'mountaincup'}
    if mega_allowed:
        # PvPoke also lists a source cup literally named 'mega'. The token
        # names the supported mechanic here, not a separate unsupported cup.
        source_cups.discard('mega')
    compact_league = next((name for name in ('great', 'ultra', 'master', 'little')
                           if compact.startswith(name+'league') or compact.startswith(name+'cup')), None)
    if (unsupported or (compact in source_cups and not halloween) or
            (tokens & source_cups and not halloween) or
            compact_league is not None and compact_league != league):
        raise ValueError("Unsupported format rules: " + label +
                         "; label contradicts the explicit ruleset or requests unsupported cup rules. "
                         "Use a matching explicit ruleset and research label.")
    mode = eligibility_mode(request)
    return {"ruleset_id": identity, "schema_version": 1, 'league': league,
            "cp_cap": cap, "maximum_level": 51, 'automatic_reference_maximum_level': 50, "team_size": 3,
            'maximum_explicit_boosted_buddies_per_team': 1,
            "duplicate_pokedex_species_allowed": False,
            "mega_allowed": mega_allowed, "maximum_megas_per_team": 1 if mega_allowed else 0,
            "allowed_types": sorted(CUP_TYPES[identity]) if identity in CUP_TYPES else None,
            "ordinary_mega_battle_forms_supported": mega_allowed,
            "mega_plus_special_move_route_supported": mega_allowed,
            "mega_temporary_cp_scaling_model": (
                "highest_half_level_at_or_below_cap_hypothesis"
                if mega_allowed and cap is not None else None),
            "mega_cp_scaling_independently_verified": False,
            "mega_and_exceptional_state_adapters_supported": False,
            "mega_forms_supported": mega_allowed,
            "mega_limit_per_team": 1 if mega_allowed else 0,
            "cup_allowed_types": sorted(CUP_TYPES[identity]) if identity in CUP_TYPES else None,
            "mega_supermax_battle_level_bonus": (0 if cap is None else 2) if mega_allowed else None,
            "charged_slots_per_member": [1, 2], "eligibility_mode": mode,
            "format_label": label, "format_label_selects_rules": False,
            "release_basis": "pinned_source_boolean_flag" if mode == "source_released" else "unrestricted_source_research",
            "move_access_basis": "source_declared_slots_not_current_TM_or_event_access",
            "release_manifest": release_manifest(catalog, mode) if _cited_source(catalog) else None,
            "live_format_legality_verified": False}


def little_eligible(p):
    family = p.get('family', {})
    return bool(family.get('evolutions')) and not family.get('parent')


def require_format_forms(catalog, species_ids, ruleset, *, context):
    if ruleset['league'] == 'little':
        rejected = sorted({sid for sid in species_ids if not little_eligible(catalog.species[sid])})
        if rejected:
            raise ValueError(context + ' contains forms outside Little Cup evolution rules: ' + ', '.join(rejected))
    if not ruleset['mega_allowed']:
        rejected = sorted({sid for sid in species_ids if is_mega_form(catalog.species[sid])})
        if rejected:
            raise ValueError(context + ' contains Mega forms in a non-Mega ruleset: ' + ', '.join(rejected))
    allowed_types = ruleset['allowed_types']
    if allowed_types is not None:
        rejected = sorted({sid for sid in species_ids
                           if not set(catalog.species[sid]['types']).intersection(allowed_types)})
        if rejected:
            raise ValueError(context + ' contains forms outside the cup type restriction: ' + ', '.join(rejected))


def require_released(catalog, species_ids, mode, *, context):
    missing, unreleased = [], []
    for sid in sorted(set(species_ids)):
        admitted, reason = form_admitted(catalog.species[sid], mode)
        if admitted:
            continue
        (missing if reason == "source_release_flag_missing_or_not_boolean" else unreleased).append(sid)
    if missing:
        raise ValueError(context + " contains forms without a boolean source release flag: " +
                         ", ".join(missing))
    if unreleased:
        raise ValueError(context + " contains source-unreleased forms: " + ", ".join(unreleased) +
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
        require_team_mega_limit(catalog, members, context=context)


def filter_pool(catalog, pool, mode, ruleset=None):
    """Apply the same release boundary to supplied/reused candidate pools."""
    groups, census = deepcopy(pool)
    def allowed(sid):
        p = catalog.species[sid]
        admitted, _reason = form_admitted(p, mode)
        return (admitted
                and (ruleset is None or ruleset['league'] != 'little' or little_eligible(p))
                and (ruleset is None or ruleset['mega_allowed'] or not is_mega_form(p))
                and (ruleset is None or ruleset['allowed_types'] is None
                     or bool(set(p['types']).intersection(ruleset['allowed_types']))))
    groups = {dex: [build for build in builds if allowed(build.species_id)]
              for dex, builds in groups.items()}
    for row in census:
        if not allowed(row['species_id']):
            row["modelable_loadouts"] = 0
            if 'mega_profile_coverage' in row:
                row['mega_profile_coverage']['modelable_levels'] = []
            p = catalog.species[row['species_id']]
            admitted, release_reason = form_admitted(p, mode)
            reason = (release_reason if not admitted
                      else 'outside_little_evolution_rules'
                      if ruleset is not None and ruleset['league'] == 'little' and not little_eligible(p)
                      else 'mega_not_allowed_by_ruleset'
                      if ruleset is not None and not ruleset['mega_allowed'] and is_mega_form(p)
                      else 'outside_cup_type_restriction')
            row["exceptions"] = {reason: row["source_loadouts"]}
    return {dex: builds for dex, builds in groups.items() if builds}, census
