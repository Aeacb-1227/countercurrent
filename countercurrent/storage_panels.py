"""Season 29 storage panels derived from dated Countercurrent evidence."""
from collections import Counter
import csv
import json
from pathlib import Path

from .cup_config import eligible_species, load_cup
from .pokegenie_storage import LEAGUES, MASTER_CAP
from .rulesets import CUP_TYPES, MEGA_RULESETS, RULESETS, is_mega_form, little_eligible
from .source_cup_filters import source_cup_matching_ids
from .trait_index import SPECIAL_STATE_FORMS

ROOT = Path(__file__).resolve().parents[1]
GREAT = "examples/daydream-mega-marowak/battery.json"
STRESS = "examples/daydream-great-league/season-stress-draws.json"
MASTER = "data/reference/pvpoke_rankings_mega_10000_d02018e.json"
MASTER_USAGE = "data/meta/2026-11-19-ml-teams.csv"
LAIC = "data/cups/2026-go-laic.json"
LAIC_KITS = "docs/LAIC_2026_EXHAUSTIVE_TOP.md"
LITTLE = "examples/little-cup-preparation.json"
SEASON_START = "2026-12-01"
LEAGUE_FOR_CAP = {500: "Little League", **{cap or MASTER_CAP: league for league, cap in LEAGUES.items()}}


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def season29_panels(projections, as_of, *, include_dynamic=False):
    if as_of.isoformat() < SEASON_START:
        return []
    catalog = projections.catalog
    study = read_json(GREAT)
    stress = read_json(STRESS)
    ranked = read_json(MASTER)
    kits = {}
    for row in ranked:
        sid = row["speciesId"]
        if sid in catalog.species and row.get("moveset"):
            fast, *charged = row["moveset"]
            ordinary = catalog.species[sid]["chargedMoves"]
            kits[sid] = fast, tuple(move for move in charged if move in ordinary)[:2]
    for build in [member for draw in stress["draws"] for member in draw["team"]] + study["partner_kits"]:
        kits[build["species_id"]] = build["fast_move"], tuple(build["charged_moves"])

    def build_panel(name, allowed, cap, maximum, preferred, source, start, end, basis, **format_spec):
        league = LEAGUE_FOR_CAP[cap]
        opponents = []
        # Compatibility checks use the same target rules as the analyzer.
        for sid in dict.fromkeys(preferred):
            if sid not in allowed:
                continue
            record = catalog.species[sid]
            if not record.get("released") or not record["fastMoves"] or not record["chargedMoves"]:
                continue
            # Unmodeled extra-attack opponents cannot resolve a panel.
            if record.get("extraChargedMoves") or "supermega" in record.get("tags", ()):
                continue
            if not include_dynamic and (record.get("formChange") or record.get("nativeStatBuffs")
                                        or sid in SPECIAL_STATE_FORMS - {"smeargle"}):
                continue
            fast, charges = kits.get(sid, (None, ()))
            if fast not in record["fastMoves"] or not charges or not set(charges) <= set(record["chargedMoves"]):
                continue
            stats = projections.reference(sid, league, maximum)
            if stats is None:
                continue
            opponents.append({"species_id": sid, "fast_move": fast,
                              "charged_moves": charges, "ivs": stats.ivs, "level": stats.level})
            if len(opponents) == 8:
                break
        if not opponents:
            return None
        return {"name": name, "source": source, "observed_from": start, "observed_through": end,
                "basis": basis + ("" if include_dynamic else "; ordinary supported opponent kits only"),
                "opponents": opponents, **format_spec}

    laic_kits = {
        "jumpluff_shadow": ("FAIRY_WIND", ("AERIAL_ACE", "ENERGY_BALL")),
        "jumpluff": ("FAIRY_WIND", ("AERIAL_ACE", "ENERGY_BALL")),
        "runerigus": ("SHADOW_CLAW", ("ROCK_TOMB", "SHADOW_BALL")),
        "vigoroth": ("SCRATCH", ("BODY_SLAM", "BRICK_BREAK")),
        "vigoroth_shadow": ("SCRATCH", ("BODY_SLAM", "BRICK_BREAK")),
        "vigoroth_purified": ("SCRATCH", ("BODY_SLAM", "BRICK_BREAK")),
        "froslass_purified": ("POWDER_SNOW", ("AVALANCHE", "TRIPLE_AXEL")),
    }
    kits.update(laic_kits)
    little_teams = read_json(LITTLE)["request"]["experiment"]["scenarios"]
    little_ids = []
    for scenario in little_teams:
        for member in scenario["team"]:
            sid = member["species_id"]
            kits.setdefault(sid, (member["fast_move"], tuple(member["charged_moves"])))
            little_ids.append(sid)
    great_ids = []
    if as_of.isoformat() >= study["usage_window"]["snapshot_date"]:
        great_ids = list(study["usage_window"]["usage_tenths_percent"])
    great_ids += [draw["team"][0]["species_id"] for draw in stress["draws"]]
    master_counts = Counter()
    with (ROOT / MASTER_USAGE).open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            for sid in row["species_ids"].split("/"):
                master_counts[sid] += int(row["count"])
    master_ids = [sid for sid, _ in master_counts.most_common()] + [row["speciesId"] for row in ranked]
    # Put Season 29 study kits first for capped specialist cups, then allow
    # donors from the broader ranked pool when a cup filters out all leaders.
    ordinary_ids = great_ids + master_ids
    panels = []
    for rid, (league, cap) in RULESETS.items():
        limit = cap or MASTER_CAP
        allowed = {sid for sid, record in catalog.species.items()
                   if (rid in MEGA_RULESETS or not is_mega_form(record))
                   and (league != "little" or little_eligible(record))
                   and (rid not in CUP_TYPES or CUP_TYPES[rid].intersection(record["types"]))}
        from_usage = rid == "mega_great_1500_v1" and as_of.isoformat() >= study["usage_window"]["snapshot_date"]
        if league == "master":
            preferred = master_ids
            source, start, end = f"{MASTER_USAGE}; {MASTER}", "2026-11-19", "2026-11-19"
            basis = "prior-season Mega Master appearance evidence replayed with Season 29 mechanics"
        else:
            preferred = ordinary_ids if league != "ultra" else [
                "feraligatr_shadow", "giratina_altered", "corviknight", "cobalion", "jellicent",
                "gastrodon", "registeel", "clefable", *ordinary_ids]
            source = f"{GREAT}; {STRESS}; {MASTER}"
            start = SEASON_START
            end = study["usage_window"]["snapshot_date"] if as_of.isoformat() >= "2026-12-04" else SEASON_START
            basis = ("Season 29 Mega Great usage with study movesets and reference IVs" if from_usage
                     else "cross-format Season 29 matchup hypotheses")
        if league == "little":
            preferred = little_ids
            source, start, end = LITTLE, "2026-10-13", "2026-10-13"
            basis = "historical preparation kits replayed with Season 29 mechanics"
        maximum = 50 if league == "little" else 51
        panels.append(build_panel(rid, allowed, limit, maximum,
                                  preferred, source, start, end, basis, ruleset_id=rid,
                                  max_level=maximum))
    cup = load_cup(ROOT / LAIC)
    panels.append(build_panel(cup.cup_id, {p["speciesId"] for p in eligible_species(catalog, cup)[0]},
                              cup.cp_cap, cup.max_level,
                              [*laic_kits, *ordinary_ids], f"{LAIC}; {LAIC_KITS}",
                              "2026-11-10", "2026-11-10",
                              "reviewed cup rules with Season 29 matchup hypotheses", cup_file=str(ROOT / LAIC)))

    formats = {(row["cup"], row["cp"]) for row in catalog.raw["formats"]
               if row["cup"] not in {"custom", "mega", "little", "laic2027gbl"}}
    formats.update((name, 1500) for name in ("fantasy", "retro", "willpower", "colormega", "halloweenmega"))
    source_cups = {row["name"]: row for row in catalog.raw["cups"]}
    for name, cap in sorted(formats):
        limit = MASTER_CAP if cap == 10_000 else cap
        if limit not in LEAGUE_FOR_CAP:
            continue
        allowed = source_cup_matching_ids(catalog, name, cap)
        mega = name.endswith("mega")
        allowed = frozenset(sid for sid in allowed if mega or not is_mega_form(catalog.species[sid]))
        maximum = source_cups[name].get("levelCap", 51)
        if maximum not in (50, 51):
            continue
        panels.append(build_panel(f"source-{name}-{cap}", allowed, limit, maximum,
                                  master_ids if limit == MASTER_CAP else ordinary_ids,
                                  f"pinned cup {name}; {STRESS}; {MASTER}", SEASON_START, SEASON_START,
                                  "source cup filters with Season 29 matchup hypotheses",
                                  source_cup=name, source_cp=cap, source_maximum=maximum,
                                  allow_mega=mega))
    return [panel for panel in panels if panel is not None]
