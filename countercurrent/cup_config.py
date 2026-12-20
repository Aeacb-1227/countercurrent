"""Cup rules loaded from JSON so a new cup is a new file.

A cup file states the CP cap, who is banned, and where those rules were read.
It does not contain move powers or a damage formula. Species, types, and tags
still come from the pinned Game Master when the file is applied.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from .rulesets import little_eligible
from .source_cup_filters import source_cup_matching_ids

CUP_KEYS = frozenset({
    "cup_id", "title", "league", "cp_cap", "max_level", "allow_shadows",
    "allow_megas", "eligibility", "rules", "sources", "observed_format_ids",
    "usage_cups", "shield_scenarios", "team_model", "notes", "pvpoke_cup",
    "little_first_stage_only",
})
RULE_OPS = frozenset({"allow_types", "ban_types", "ban_tags", "ban_species", "allow_species_ids"})
LEAGUES = frozenset({"little", "great", "ultra", "master"})
REGIONAL_PREFIXES = ("Galarian", "Alolan", "Hisuian", "Paldean", "Shadow")

# Weights are a labeled model, not frequencies measured from battle logs.
# A cup file may override any of these keys.
DEFAULT_TEAM_MODEL = {
    "weights": {
        "best_answer": 0.50,
        "lead": 0.20,
        "switch": 0.15,
        "closer": 0.15,
    },
    "shared_weakness_penalty": 6.0,
    "timing_weight": 0.0,
    "strong_pool_size": 36,
    "surprise_gap": 20.0,
    "surprise_per_species": 2,
    "top_teams": 15,
    "top_surprise_teams": 10,
    "observed_weight": 0.0,
}
DEFAULT_SHIELDS = ((0, 0), (1, 1), (2, 2))
_CUPS = Path(__file__).resolve().parent.parent / "data" / "cups"


def name_variants(name: str) -> tuple[str, ...]:
    """Turn a page's 'Galarian Corsola' into the Game Master's 'Corsola (Galarian)'."""
    text = " ".join(str(name).split())
    variants = [text]
    for prefix in REGIONAL_PREFIXES:
        head = prefix + " "
        if text.startswith(head):
            variants.append(f"{text[len(head):]} ({prefix})")
    return tuple(dict.fromkeys(variants))


def related_form_ids(species_id: str, all_ids) -> frozenset[str]:
    """The named form plus its Shadow, Purified, Mega, and Primal forms.

    A regional form is not included. Banning Corsola does not ban
    Corsola (Galarian), and banning Galarian Corsola does not ban Corsola.
    """
    found = {species_id}
    prefix = species_id + "_"
    for sid in all_ids:
        if not sid.startswith(prefix):
            continue
        tail = sid[len(prefix):]
        if tail in {"shadow", "purified", "mega", "primal", "primal_purified"} or tail.startswith("mega_"):
            found.add(sid)
    return frozenset(found)


@dataclass(frozen=True)
class CupSpec:
    cup_id: str
    title: str
    league: str
    cp_cap: int
    max_level: float
    allow_shadows: bool
    allow_megas: bool
    eligibility: str
    rules: tuple
    sources: tuple
    observed_format_ids: tuple
    usage_cups: tuple
    shield_scenarios: tuple
    team_model: dict
    notes: tuple
    pvpoke_cup: str | None
    path: str
    little_first_stage_only: bool = True

    def as_public_dict(self) -> dict:
        return {
            "cup_id": self.cup_id,
            "title": self.title,
            "league": self.league,
            "cp_cap": self.cp_cap,
            "max_level": self.max_level,
            "allow_shadows": self.allow_shadows,
            "allow_megas": self.allow_megas,
            "eligibility": self.eligibility,
            "rules": self.rules,
            "sources": self.sources,
            "observed_format_ids": self.observed_format_ids,
            "usage_cups": self.usage_cups,
            "shield_scenarios": self.shield_scenarios,
            "team_model": self.team_model,
            "notes": self.notes,
            "pvpoke_cup": self.pvpoke_cup,
            "path": self.path,
            **({"little_first_stage_only": self.little_first_stage_only}
               if self.league == "little" else {}),
        }


def _positive_int(value, label: str) -> int:
    if type(value) is not int or isinstance(value, bool) or value < 1:
        raise ValueError(label + " must be a positive integer")
    return value


def _string_tuple(value, label: str) -> tuple[str, ...]:
    if type(value) is not list or any(type(item) is not str or not item.strip() for item in value):
        raise ValueError(label + " must be a list of strings")
    return tuple(item.strip() for item in value)


def load_cup(path: str | Path) -> CupSpec:
    path = Path(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    if type(raw) is not dict:
        raise ValueError("Cup config must be a JSON object")
    unknown = sorted(set(raw) - CUP_KEYS)
    if unknown:
        raise ValueError("Unknown cup config keys: " + ", ".join(unknown))
    for key in ("cup_id", "title", "league", "cp_cap", "rules", "sources"):
        if key not in raw:
            raise ValueError("Cup config requires " + key)
    league = raw["league"]
    if league not in LEAGUES:
        raise ValueError("Cup league must be little, great, ultra, or master")
    first_stage_only = raw.get("little_first_stage_only", True)
    if "little_first_stage_only" in raw and (league != "little" or type(first_stage_only) is not bool):
        raise ValueError("little_first_stage_only must be a boolean on Little Cup configs")
    cp_cap = _positive_int(raw["cp_cap"], "cp_cap")
    if cp_cap < 10:
        raise ValueError("cp_cap must be at least 10")
    max_level = raw.get("max_level", 50)
    if type(max_level) not in (int, float) or isinstance(max_level, bool) or not 1 <= max_level <= 55:
        raise ValueError("max_level must be a number from 1 to 55")
    if abs(max_level * 2 - round(max_level * 2)) > 1e-9:
        raise ValueError("max_level must be a half-level")
    eligibility = raw.get("eligibility", "source_released")
    if eligibility not in {"source_released", "source_all"}:
        raise ValueError("eligibility must be source_released or source_all")
    for flag in ("allow_shadows", "allow_megas"):
        if flag in raw and type(raw[flag]) is not bool:
            raise ValueError(flag + " must be true or false")
    rules = raw["rules"]
    if type(rules) is not list:
        raise ValueError("rules must be a list")
    checked_rules = []
    for index, rule in enumerate(rules):
        if type(rule) is not dict or rule.get("op") not in RULE_OPS:
            raise ValueError(f"Unsupported cup rule at {index}")
        extra = set(rule) - {"op", "types", "tags", "names", "ids", "note"}
        if extra:
            raise ValueError(f"Unknown keys on cup rule {index}: " + ", ".join(sorted(extra)))
        op = rule["op"]
        if op in ("ban_types", "allow_types"):
            _string_tuple(rule.get("types"), op)
        elif op == "ban_tags":
            _string_tuple(rule.get("tags"), "ban_tags")
        elif op == "ban_species":
            _string_tuple(rule.get("names"), "ban_species")
        elif op == "allow_species_ids":
            _string_tuple(rule.get("ids"), "allow_species_ids")
        checked_rules.append(rule)
    sources = raw["sources"]
    if type(sources) is not list or not sources:
        raise ValueError("Cup config needs at least one cited source")
    for index, source in enumerate(sources):
        if type(source) is not dict or type(source.get("title")) is not str or type(source.get("url")) is not str:
            raise ValueError(f"Cup source {index} needs a title and url")
        if not source["url"].startswith("https://"):
            raise ValueError(f"Cup source {index} url must be https")
    shields = raw.get("shield_scenarios", [list(pair) for pair in DEFAULT_SHIELDS])
    if (type(shields) is not list or not shields or
            any(type(pair) is not list or len(pair) != 2 or
                any(type(n) is not int or not 0 <= n <= 2 for n in pair) for pair in shields)):
        raise ValueError("shield_scenarios must be pairs of shield counts from 0 to 2")
    model = dict(DEFAULT_TEAM_MODEL)
    override = raw.get("team_model", {})
    if type(override) is not dict:
        raise ValueError("team_model must be an object")
    unknown_model = sorted(set(override) - set(DEFAULT_TEAM_MODEL))
    if unknown_model:
        raise ValueError("Unknown team_model keys: " + ", ".join(unknown_model))
    if "weights" in override:
        weights = override["weights"]
        if type(weights) is not dict or set(weights) != set(DEFAULT_TEAM_MODEL["weights"]):
            raise ValueError("team_model.weights must set best_answer, lead, switch, and closer")
        if any(type(v) not in (int, float) or isinstance(v, bool) or v < 0 for v in weights.values()):
            raise ValueError("team_model.weights must be non-negative numbers")
        model["weights"] = dict(weights)
    for key in ("shared_weakness_penalty", "timing_weight", "surprise_gap", "observed_weight"):
        if key in override:
            value = override[key]
            if type(value) not in (int, float) or isinstance(value, bool) or value < 0:
                raise ValueError("team_model." + key + " must be a non-negative number")
            model[key] = float(value)
    if not 0 <= model["observed_weight"] <= 1:
        raise ValueError("team_model.observed_weight must be between zero and one")
    for key in ("strong_pool_size", "surprise_per_species", "top_teams", "top_surprise_teams"):
        if key in override:
            model[key] = _positive_int(override[key], "team_model." + key)
    pvpoke = raw.get("pvpoke_cup")
    if pvpoke is not None and (type(pvpoke) is not str or not pvpoke.strip()):
        raise ValueError("pvpoke_cup must be a Game Master cup name or null")
    return CupSpec(
        cup_id=raw["cup_id"].strip(),
        title=raw["title"].strip(),
        league=league,
        cp_cap=cp_cap,
        max_level=float(max_level),
        allow_shadows=raw.get("allow_shadows", True),
        allow_megas=raw.get("allow_megas", False),
        eligibility=eligibility,
        rules=tuple(checked_rules),
        sources=tuple(sources),
        observed_format_ids=_string_tuple(raw.get("observed_format_ids", []), "observed_format_ids"),
        usage_cups=_string_tuple(raw.get("usage_cups", []), "usage_cups"),
        shield_scenarios=tuple(tuple(pair) for pair in shields),
        team_model=model,
        notes=_string_tuple(raw.get("notes", []), "notes"),
        pvpoke_cup=pvpoke.strip() if type(pvpoke) is str else None,
        path=str(path),
        little_first_stage_only=first_stage_only,
    )


def bundled_cups() -> tuple[Path, ...]:
    return tuple(sorted(_CUPS.glob("*.json")))


def species_name_index(catalog) -> dict[str, tuple[str, ...]]:
    index: dict[str, list[str]] = {}
    for sid, pokemon in catalog.species.items():
        index.setdefault(pokemon.get("speciesName") or "", []).append(sid)
        index.setdefault(sid, []).append(sid)
    return {key: tuple(dict.fromkeys(ids)) for key, ids in index.items() if key}


def resolve_published_name(index: dict[str, tuple[str, ...]], name: str) -> str:
    hits: list[str] = []
    for variant in name_variants(name):
        hits.extend(index.get(variant, ()))
    unique = tuple(dict.fromkeys(hits))
    if len(unique) != 1:
        raise ValueError(
            f"Cup species name {name!r} matched {len(unique)} Game Master forms: "
            + ", ".join(unique[:8])
        )
    return unique[0]


def banned_species_ids(catalog, rules, index) -> frozenset[str]:
    banned: set[str] = set()
    all_ids = catalog.species
    for rule in rules:
        if rule["op"] != "ban_species":
            continue
        for name in rule["names"]:
            base = resolve_published_name(index, name)
            banned.update(related_form_ids(base, all_ids))
    return frozenset(banned)


def eligible_species(catalog, cup: CupSpec) -> tuple[dict, dict]:
    """Return eligible species records and a small exclusion count.

    CP fit is not decided here. The caller drops anything that cannot reach
    the cap with the CP formula.
    """
    index = species_name_index(catalog)
    name_bans = banned_species_ids(catalog, cup.rules, index)
    required_groups = [set(rule["types"]) for rule in cup.rules if rule["op"] == "allow_types"]
    type_bans = set()
    tag_bans = set()
    allow_ids = None
    for rule in cup.rules:
        if rule["op"] == "ban_types":
            type_bans.update(rule["types"])
        elif rule["op"] == "ban_tags":
            tag_bans.update(rule["tags"])
        elif rule["op"] == "allow_species_ids":
            allow_ids = set(rule["ids"]) if allow_ids is None else allow_ids & set(rule["ids"])
    # A misspelled type, tag, or id would otherwise ban or allow nothing and
    # the cup would look valid. Check every rule value against the catalog.
    from research_engine.type_chart import TYPES
    for group in required_groups:
        if group - set(TYPES):
            raise ValueError("allow_types names unknown types: " + ", ".join(sorted(group - set(TYPES))))
    unknown_types = sorted(type_bans - set(TYPES))
    if unknown_types:
        raise ValueError("ban_types names unknown types: " + ", ".join(unknown_types))
    known_tags = {tag for pokemon in catalog.species.values() for tag in pokemon.get("tags") or ()}
    unknown_tags = sorted(tag_bans - known_tags)
    if unknown_tags:
        raise ValueError("ban_tags names tags no Pokémon has: " + ", ".join(unknown_tags))
    if allow_ids is not None:
        listed = set()
        for rule in cup.rules:
            if rule["op"] == "allow_species_ids":
                listed.update(rule["ids"])
        unknown_ids = sorted(listed - set(catalog.species))
        if unknown_ids:
            raise ValueError("allow_species_ids names unknown species ids: " + ", ".join(unknown_ids))
    if not cup.allow_megas:
        tag_bans.update({"mega", "supermega"})
    if not cup.allow_shadows:
        tag_bans.add("shadow")
    source_ids = None
    if cup.pvpoke_cup:
        source_ids = source_cup_matching_ids(catalog, cup.pvpoke_cup, cup.cp_cap)
    kept = []
    counts = {
        "unreleased": 0,
        "banned_name": 0,
        "banned_type": 0,
        "banned_tag": 0,
        "not_on_allow_list": 0,
        "outside_pvpoke_cup": 0,
        "no_moves": 0,
    }
    if required_groups:
        counts["outside_allowed_types"] = 0
    first_stage_only = cup.league == "little" and cup.little_first_stage_only
    if first_stage_only:
        counts["outside_little_evolution_rules"] = 0
    for sid, pokemon in catalog.species.items():
        if cup.eligibility == "source_released" and pokemon.get("released") is not True:
            counts["unreleased"] += 1
            continue
        if sid in name_bans:
            counts["banned_name"] += 1
            continue
        tags = set(pokemon.get("tags") or ())
        if tags & tag_bans:
            counts["banned_tag"] += 1
            continue
        if type_bans & set(pokemon.get("types") or ()):
            counts["banned_type"] += 1
            continue
        if any(group.isdisjoint(pokemon.get("types", ())) for group in required_groups):
            counts["outside_allowed_types"] += 1
            continue
        if allow_ids is not None and sid not in allow_ids:
            counts["not_on_allow_list"] += 1
            continue
        if source_ids is not None and sid not in source_ids:
            counts["outside_pvpoke_cup"] += 1
            continue
        if not pokemon.get("fastMoves") or not pokemon.get("chargedMoves"):
            counts["no_moves"] += 1
            continue
        if first_stage_only and not little_eligible(pokemon):
            counts["outside_little_evolution_rules"] += 1
            continue
        kept.append(pokemon)
    kept.sort(key=lambda pokemon: pokemon["speciesId"])
    return tuple(kept), counts
