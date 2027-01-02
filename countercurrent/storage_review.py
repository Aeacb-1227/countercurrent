"""Poké Genie storage review: Keep, Transfer, or Edge, plus in-game search strings.

Ranks are computed from the catalog. Poké Genie rank and evolution columns are
ignored. Non-Mega paths treat the copy's current level as a floor. Mega paths
in Mega Edition leagues scale down for the battle, so they use the ideal rank.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
from itertools import product
from math import floor as floor_num, sqrt
from pathlib import Path
import json
import re
import urllib.request

from .catalog import battle_stats, best_legal_level, load_reference_cpm
from .live_catalog import load_dashboard_catalog
from .pokegenie_storage import (
    GENDER_EVOLUTIONS, Projections, read_scans, scan_gender,
)
from .rulesets import is_mega_form, little_eligible
from .season_schedule import schedule
from .storage_actions import iv_bucket, is_favorite

ROOT = Path(__file__).resolve().parents[1]
RANKINGS_PATH = ROOT / "data/reference/storage_rankings.json"
RARITY_PATH = ROOT / "data/reference/storage_rarity.json"
RULES_PATH = ROOT / "data/reference/storage_review_rules.json"
TAGS_PATH = ROOT / "data/reference/storage_tags.json"
RANKING_SOURCES = {
    "great": "all/overall/rankings-1500.json",
    "ultra": "all/overall/rankings-2500.json",
    "master": "all/overall/rankings-10000.json",
    "great-mega": "mega/overall/rankings-1500.json",
    "ultra-mega": "mega/overall/rankings-2500.json",
    "master-mega": "mega/overall/rankings-10000.json",
    "little": "little/overall/rankings-500.json",
    "fighting": "fighting/overall/rankings-1500.json",
    "holiday": "holiday/overall/rankings-1500.json",
    "mountain": "mountain/overall/rankings-1500.json",
    "catch": "catch/overall/rankings-1500.json",
    "fantasy": "fantasy/overall/rankings-1500.json",
    "laic2027": "laic2027/overall/rankings-1500.json",
    "laic2027gbl": "laic2027gbl/overall/rankings-1500.json",
    "euic2027": "euic2027/overall/rankings-1500.json",
}
CUP_MAP = {
    "fighting": "fighting", "holiday": "holiday", "mountain": "mountain",
    "mega-catch": "catch", "fantasy": "fantasy", "jungle": None, "love": None,
    "championship": None,
}
LEAGUES = (
    {"id": "great", "name": "Great League", "cap": 1500, "rank": "great", "mega": "great-mega"},
    {"id": "ultra", "name": "Ultra League", "cap": 2500, "rank": "ultra", "mega": "ultra-mega"},
    {"id": "master", "name": "Master League", "cap": None, "rank": "master", "mega": "master-mega"},
    {"id": "little", "name": "Little Cup", "cap": 500, "rank": "little", "mega": None},
)
ALL_IVS = tuple(product(range(16), repeat=3))
SPREADS = 4096
TRADE_EVOLUTIONS = {
    "alakazam", "machamp", "golem", "gengar", "gigalith", "conkeldurr",
    "gurdurr", "boldore", "kadabra", "machoke", "graveler", "haunter",
    "slowking", "politoed", "steelix", "scizor", "kingdra", "porygon2",
    "porygon_z", "huntail", "gorebyss", "milotic", "rhyperior", "electivire",
    "magmortar", "dusknoir", "probopass", "magnezone", "escavalier",
    "accelgor", "trevenant", "gourgeist", "slurpuff", "aromatisse",
}
SPECIAL_EVOLUTIONS = {
    "espeon", "umbreon", "leafeon", "glaceon", "sylveon", "gallade", "froslass",
    "weavile", "mamoswine", "probopass", "magnezone", "leafeon", "glaceon",
    "vikavolt", "crabominable", "sirfetchd", "runerigus", "overqwil",
    "sneasler", "annihilape", "kingambit", "hydrapple", "archaludon",
}
SAFE_EXCLUDES = (
    "!shiny", "!costume", "!dynamax", "!gigantamax", "!background", "!@special",
)
CORE_META_PATH = ROOT / "data/reference/storage_meta_core.json"
MEGAS_PATH = ROOT / "data/reference/storage_megas.json"
LEGENDARY_IDS = {
    "articuno", "zapdos", "moltres", "mewtwo", "mew", "raikou", "entei", "suicune",
    "lugia", "ho_oh", "celebi", "regirock", "regice", "registeel", "latias", "latios",
    "kyogre", "groudon", "rayquaza", "jirachi", "deoxys", "uxie", "mesprit", "azelf",
    "dialga", "palkia", "heatran", "regigigas", "giratina", "cresselia", "phione",
    "manaphy", "darkrai", "shaymin", "arceus", "victini", "cobalion", "terrakion",
    "virizion", "tornadus", "thundurus", "reshiram", "zekrom", "landorus", "kyurem",
    "keldeo", "meloetta", "genesect", "xerneas", "yveltal", "zygarde", "diancie",
    "hoopa", "volcanion", "type_null", "silvally", "tapu_koko", "tapu_lele",
    "tapu_bulu", "tapu_fini", "cosmog", "cosmoem", "solgaleo", "lunala", "nihilego",
    "buzzwole", "pheromosa", "xurkitree", "celesteela", "kartana", "guzzlord",
    "necrozma", "magearna", "marshadow", "poipole", "naganadel", "stakataka",
    "blacephalon", "zeraora", "meltan", "melmetal", "zacian", "zamazenta",
    "eternatus", "kubfu", "urshifu", "zarude", "regieleki", "regidrago", "glastrier",
    "spectrier", "calyrex", "enamorus", "ting_lu", "chien_pao", "wo_chien",
    "chi_yu", "koraidon", "miraidon", "ogerpon", "terapagos",
}
RARE_FEMALE_SPECIES = {
    "combee", "salandit", "burmy", "wormadam", "mothim", "vespiquen", "salazzle",
}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_rules(path=RULES_PATH):
    rules = load_json(path)
    if rules.get("schema_version") != 1:
        raise ValueError("Unknown storage review rules schema")
    return rules


def load_rarity(path=RARITY_PATH):
    rarity = load_json(path)
    if rarity.get("schema_version") != 1:
        raise ValueError("Unknown storage rarity schema")
    return rarity


def load_megas(path=MEGAS_PATH):
    payload = load_json(path)
    if payload.get("schema_version") != 1:
        raise ValueError("Unknown storage Mega schema")
    return payload


def mega_worth_caring(species_id, league_id, megas=None):
    megas = megas or load_megas()
    for entry in list(megas.get("entries") or ()) + list(megas.get("upcoming") or ()):
        if entry.get("species_id") == species_id and league_id in (entry.get("leagues") or ()):
            return entry
    return None


def cp_look_score(cp, league_id):
    """Higher is a nicer displayed CP. Looks never beat a practical win."""
    if league_id == "great":
        cap = 1500
    elif league_id == "ultra":
        cap = 2500
    else:
        return cp
    delta = cap - int(cp)
    table = {
        0: 100, 1: 90, 2: 88, 4: 86, 7: 84, 8: 82, 11: 80,
        6: 70, 3: 20, 5: 20, 9: 20, 10: 20,
    }
    if delta in table:
        return table[delta]
    if delta < 0:
        return 0
    if delta >= 12:
        return 10
    return 40


def load_tags(path=TAGS_PATH):
    tags = load_json(path)
    if tags.get("schema_version") != 1:
        raise ValueError("Unknown storage tag schema")
    return tags


def load_rankings(path=RANKINGS_PATH):
    rankings = load_json(path)
    if rankings.get("schema_version") != 1:
        raise ValueError("Unknown storage rankings schema")
    rankings["index"] = {
        fmt: {row["species_id"]: row for row in block["rows"]}
        for fmt, block in rankings["formats"].items()
    }
    return rankings


def compact_ranking_rows(rows):
    compact = []
    for rank, row in enumerate(rows, 1):
        moveset = list(row.get("moveset") or [])
        compact.append({
            "species_id": row["speciesId"], "rank": rank, "score": row.get("score"),
            "rating": row.get("rating"),
            "fast_move": moveset[0] if moveset else None,
            "charged_moves": [move for move in moveset[1:] if move and move != "none"],
            "moveset": moveset,
        })
    return compact


def refresh_rankings(*, output=RANKINGS_PATH, timeout=60):
    formats = {}
    for key, path in RANKING_SOURCES.items():
        url = "https://raw.githubusercontent.com/pvpoke/pvpoke/master/src/data/rankings/" + path
        with urllib.request.urlopen(url, timeout=timeout) as response:
            raw = response.read()
        rows = json.loads(raw)
        if not isinstance(rows, list) or not rows:
            raise ValueError("PvPoke ranking file is empty: " + path)
        formats[key] = {
            "source": url, "count": len(rows), "sha256": sha256(raw).hexdigest(),
            "rows": compact_ranking_rows(rows),
        }
    payload = {
        "schema_version": 1,
        "retrieved": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "source": "PvPoke overall rankings",
        "note": "Compact PvPoke overall rankings for storage review.",
        "cup_map": CUP_MAP, "formats": formats,
    }
    Path(output).write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return payload


def rank_percent(rank):
    return (SPREADS - rank + 1) / SPREADS * 100


def move_label(catalog, move_id):
    if not move_id or move_id == "none":
        return None
    return catalog.moves.get(move_id, {}).get("name") or move_id.replace("_", " ").title()


def species_label(catalog, species_id):
    record = catalog.species.get(species_id)
    return record["speciesName"] if record else species_id


def truthy(value):
    return str(value or "").strip().casefold() in {"1", "yes", "true", "y", "lucky"}


def status_flag(scan):
    raw = (scan.raw.get("Shadow/Purified") or "").strip().casefold()
    if raw in {"1", "shadow"}:
        return "shadow"
    if raw in {"2", "purified"}:
        return "purified"
    name = (scan.raw.get("Name") or "") + " " + (scan.raw.get("Form") or "")
    if re.search(r"\bshadow\b", name, re.I):
        return "shadow"
    if re.search(r"\bpurified\b", name, re.I):
        return "purified"
    return "ordinary"


def comparison_pool(status):
    return "shadow" if status == "shadow" else "regular"


class RankTables:
    def __init__(self, catalog, cpms):
        self.catalog = catalog
        self.cpms = cpms
        self._tables = {}

    def table(self, species_id, cap, max_level):
        key = (species_id, cap, max_level)
        cached = self._tables.get(key)
        if cached is not None:
            return cached
        species = self.catalog.species[species_id]
        scored = []
        cap_value = cap or 100_000
        floor = float(species.get("levelFloor", 1))
        max_idx = int(round((max_level - 1) * 2))
        floor_idx = int(round((floor - 1) * 2))
        base = species["baseStats"]
        for ivs in ALL_IVS:
            atk, defense, stamina = base["atk"] + ivs[0], base["def"] + ivs[1], base["hp"] + ivs[2]
            factor = atk * sqrt(defense) * sqrt(stamina)
            best_idx = None
            for idx in range(max_idx, floor_idx - 1, -1):
                mul = self.cpms[idx]
                if max(10, floor_num(factor * mul * mul / 10)) <= cap_value:
                    best_idx = idx
                    break
            if best_idx is None:
                continue
            mul = self.cpms[best_idx]
            product_value = (atk * mul) * (defense * mul) * max(10, floor_num(stamina * mul))
            scored.append((product_value, ivs))
        scored.sort(key=lambda row: -row[0])
        best = scored[0][0] if scored else 0
        ranks, previous, rank = {}, None, 0
        for index, (product_value, ivs) in enumerate(scored):
            if previous is None or abs(product_value - previous) > 1e-6:
                rank = index + 1
                previous = product_value
            ranks[ivs] = {
                "rank": rank, "rank_percent": rank_percent(rank),
                "stat_product": product_value,
                "stat_product_pct": (100 * product_value / best) if best else 0,
            }
        payload = {"best": best, "ranks": ranks, "products": [row[0] for row in scored]}
        self._tables[key] = payload
        return payload

    def rank_product(self, species_id, cap, max_level, product_value):
        table = self.table(species_id, cap, max_level)
        rank = 1 + sum(1 for value in table["products"] if value > product_value + 1e-6)
        best = table["best"]
        return {
            "rank": rank, "rank_percent": rank_percent(rank),
            "stat_product": product_value,
            "stat_product_pct": (100 * product_value / best) if best else 0,
        }


def reconcile_levels(scan, species, cpms):
    matched = tuple(level for level in scan.levels
                    if (stats := battle_stats(species, scan.ivs, level, cpms)).cp == scan.cp
                    and stats.hp == scan.hp)
    if matched:
        return matched, []
    derived = []
    for step in range(0, 101):
        level = 1 + step / 2
        stats = battle_stats(species, scan.ivs, level, cpms)
        if stats.cp == scan.cp and stats.hp == scan.hp:
            derived.append(level)
    issues = ["CP and HP do not match the listed level range"]
    if derived:
        issues.append("level was recovered from CP, HP and IVs")
        return tuple(derived), issues
    issues.append("CP or HP does not match the IVs at any level")
    return scan.levels, issues


def commonness(species_id, rarity):
    stem = re.sub(r"_(?:shadow|purified)$", "", species_id)
    markers = rarity.get("regional_form_markers") or ()
    rare = (set(rarity.get("rare_species_ids") or ())
            | set(rarity.get("twelve_km_egg_species_ids") or ()))
    if any(marker in stem for marker in markers):
        return "rare"
    if stem in set(rarity.get("very_common_species_ids") or ()):
        return "very_common"
    if stem in set(rarity.get("moderate_species_ids") or ()):
        return "moderate"
    if stem in set(rarity.get("uncommon_species_ids") or ()):
        return "moderate"
    if stem in rare:
        return "rare"
    return "very_common"


def iv_floor_for(copy, rules, league_id=None):
    floors = rules["iv_floors"]
    if league_id == "master":
        return tuple(floors.get("master_raid") or floors["egg_raid_research"])
    if copy["lucky"]:
        return tuple(floors["lucky_trade"])
    if copy["status"] == "shadow":
        return tuple(floors["giovanni_shadow"])
    if copy["commonness"] == "very_common":
        return tuple(floors["wild"])
    return tuple(floors["egg_raid_research"])


def species_stem(species_id):
    return re.sub(r"_(?:shadow|purified)$", "", species_id or "")


def ranking_rank(species_id, league_id, rankings, *, mega=False):
    fmt = {"great": "great-mega" if mega else "great",
           "ultra": "ultra-mega" if mega else "ultra",
           "master": "master-mega" if mega else "master",
           "little": "little"}[league_id]
    row = (rankings.get("index") or {}).get(fmt, {}).get(species_id)
    return None if not row else row["rank"]


def is_legendary(species_id):
    stem = species_stem(species_id)
    return stem in LEGENDARY_IDS or stem.split("_")[0] in LEGENDARY_IDS


def restricted_copy(copy, rarity):
    stem = species_stem(copy.get("species_id"))
    if copy.get("commonness") != "very_common":
        return True
    if any(marker in stem for marker in (rarity.get("regional_form_markers") or ())):
        return True
    if is_legendary(stem):
        return True
    if copy.get("gender") == "female" and stem in RARE_FEMALE_SPECIES:
        return True
    if stem in {"archen", "archeops", "tirtouga", "carracosta"}:
        return True
    if copy.get("level", 99) < 20 and is_legendary(stem):
        return True
    return False


def easily_findable(copy, rarity):
    return copy.get("commonness") == "very_common" and not restricted_copy(copy, rarity)


def ml_iv_band(copy, row):
    ivs = copy["ivs"]
    if ivs == (15, 15, 15) or row.get("hundo") or row.get("functional_hundo"):
        return True
    if is_legendary(row.get("species_id")) and min(ivs) >= 14 and sum(ivs) >= 43:
        return True
    return False


def league_keepable(row, copy, rankings, rules, engine):
    if not row or row.get("impossible") or row.get("rank") is None:
        return False
    league_id = row["league_id"]
    cap = {"great": 1500, "ultra": 2500, "little": 500, "master": None}[league_id]
    rank = ranking_rank(row["species_id"], league_id, rankings, mega=bool(row.get("mega")))
    row["meta_rank"] = rank
    if league_id == "ultra" and (rank is None or rank > int(rules.get("ultra_close_rank", 150))):
        row["stat_viability"] = {"viable": False, "stat_doomed": False, "net_wins": None}
        return False
    if league_id == "master" and (rank is None or rank > int(rules.get("master_viable_rank", 40))):
        row["stat_viability"] = {"viable": False, "stat_doomed": False, "net_wins": None}
        return False
    if league_id == "little":
        row["stat_viability"] = {"viable": False, "stat_doomed": False, "net_wins": None}
        return False
    viability = engine.species_viability(
        row["species_id"], league_id, cap, mega=bool(row.get("mega")),
        shadow=copy.get("status") == "shadow")
    row["stat_viability"] = viability
    if row.get("mega") and not mega_worth_caring(row["species_id"], league_id):
        return False
    if league_id == "great":
        meta_ok = rank is not None and rank <= int(rules.get("great_meta_rank", 200))
        stat_ok = bool(viability.get("viable")) and (
            (viability.get("net_wins") or -99) >= 2
            or (viability.get("bulk") or 0) >= 22000
        )
        return bool(meta_ok or stat_ok)
    if league_id == "ultra":
        close = int(rules.get("ultra_close_rank", 150))
        tight = int(rules.get("ultra_viable_rank", 120))
        if rank is not None and rank <= tight:
            return True
        return bool(rank is not None and rank <= close and (viability.get("net_wins") or -99) >= -12)
    if league_id == "master":
        tight = int(rules.get("master_viable_rank", 40))
        return bool(rank is not None and rank <= tight and ml_iv_band(copy, row))
    if league_id == "little":
        return bool(viability.get("viable") and (viability.get("net_wins") or -99) >= 0)
    return False


def attach_practical(copies, catalog, cpms, rankings, rules, cups):
    from .catalog import BattleStats
    from .storage_practical import PracticalMeta, practical_delta, practical_reason
    engine = PracticalMeta(catalog, cpms, rankings, rules, cups)
    benchmarks = {}
    for copy in copies:
        if copy.get("data_error"):
            continue
        for row in copy.get("evaluations") or ():
            if not row or row.get("impossible") or row.get("attack") is None:
                continue
            keepable = league_keepable(row, copy, rankings, rules, engine)
            row["keepable"] = keepable
            row["usable"] = keepable
            if not keepable:
                continue
            fast, charged = engine.kit(row["species_id"])
            if not fast or len(charged) < 1:
                continue
            row["ideal_kit"] = [fast, *charged]
            stats = BattleStats(row["species_id"], row["level"], copy["ivs"], row["cp"],
                                row["attack"], row["defense"], row["hp"])
            cap = {"great": 1500, "ultra": 2500, "little": 500, "master": None}[row["league_id"]]
            practical = engine.evaluate(
                stats, fast, charged, shadow=copy["status"] == "shadow",
                league_id=row["league_id"], cap=cap, mega=bool(row.get("mega")), wide=True)
            row["practical"] = practical
            floor = iv_floor_for(copy, rules, row["league_id"])
            bench_key = (row["species_id"], floor, fast, tuple(charged),
                         copy["status"] == "shadow", row["league_id"], cap, bool(row.get("mega")))
            if bench_key not in benchmarks:
                benchmarks[bench_key] = engine.benchmark(
                    row["species_id"], floor, fast, charged,
                    shadow=copy["status"] == "shadow", league_id=row["league_id"],
                    cap=cap, mega=bool(row.get("mega")))
            benchmark = benchmarks[bench_key]
            row["benchmark"] = {"best_ivs": benchmark.get("best_ivs"), "count": benchmark.get("count")}
            row["practical_delta"] = practical_delta(practical, benchmark.get("best"))
            row["practical_reason"] = practical_reason(row, row["practical_delta"], benchmark)
    return engine


def gender_matters(species_id, catalog):
    record = catalog.species.get(species_id) or {}
    family = record.get("family") or {}
    children = list(family.get("evolutions") or ())
    if species_id in {"espurr", "lechonk", "burmy", "salandit", "snorunt", "ralts",
                      "kirlia", "rockruff", "indeedee", "basculin"}:
        return True
    return any(GENDER_EVOLUTIONS.get(re.sub(r"_(?:shadow|purified)$", "", child).split("_")[0])
               or GENDER_EVOLUTIONS.get(re.sub(r"_(?:shadow|purified)$", "", child))
               for child in children)


def owned_moves(scan, catalog):
    by_name = {move.get("name", "").casefold(): move_id for move_id, move in catalog.moves.items()}
    found = []
    for key in ("Quick Move", "Charge Move", "Charge Move 2"):
        text = (scan.raw.get(key) or "").strip()
        if text:
            found.append(by_name.get(text.casefold()) or text.upper().replace(" ", "_"))
    return found


def elite_needs(catalog, species_id, moves):
    record = catalog.species[species_id]
    elite = set(record.get("eliteMoves") or ())
    legacy = set(record.get("legacyMoves") or ())
    flags = []
    for move in moves:
        if not move or move == "none" or (move not in elite and move not in legacy):
            continue
        slot = "Fast" if move in (record.get("fastMoves") or ()) else "Charged"
        kind = "legacy or Community Day" if move in legacy else "Elite"
        flags.append(f"needs an Elite {slot} TM for {move_label(catalog, move)} ({kind} move)")
    return flags


def ranking_hits(species_id, rankings, formats):
    hits = []
    for fmt in formats:
        row = rankings["index"].get(fmt, {}).get(species_id)
        if row:
            hits.append({"format": fmt, "rank": row["rank"], "score": row.get("score"),
                         "fast_move": row.get("fast_move"),
                         "charged_moves": row.get("charged_moves") or []})
    return hits


def usable_hit(hits, limit):
    return next((hit for hit in hits if hit["rank"] <= limit), None)


def functional_hundo(catalog, species_id, ivs, cpms):
    if ivs == (15, 15, 15):
        return True
    if 15 not in ivs[:2] and ivs[0] != 15 and ivs[1] != 15:
        pass
    species = catalog.species[species_id]
    target = battle_stats(species, (15, 15, 15), 50, cpms)
    current = battle_stats(species, ivs, 50, cpms)
    return (current.hp == target.hp and current.attack == target.attack
            and current.defense == target.defense)


def evaluate_path(copy, target, league, tables, catalog, rankings, rules, cups, *, mega_path=False):
    species = catalog.species[target]
    cap = league["cap"]
    current = copy["level"]
    floor = max(current, float(species.get("levelFloor", 1)))
    mega = is_mega_form(species) or mega_path
    impossible = False
    reason = None
    stats = None
    if league["id"] == "little" and not little_eligible(species):
        return None
    if mega and copy["status"] == "shadow":
        return {
            "species_id": target, "name": species_label(catalog, target),
            "league": league["name"] + " Mega Edition", "league_id": league["id"],
            "mega": True, "impossible": True,
            "impossible_reason": "Shadows cannot Mega until they are purified",
            "usable": False, "rank": None,
        }
    if cap is None:
        stats = battle_stats(species, copy["ivs"], max(floor, 50) if current <= 50 else current, tables.cpms)
        if current > 50:
            stats = battle_stats(species, copy["ivs"], min(current, 50), tables.cpms)
        stats = best_legal_level(species, copy["ivs"], tables.cpms, cp_cap=100_000,
                                 max_level=50, min_level=min(floor, 50))
    elif mega:
        # Mega Edition scales an over-cap Mega down for the battle only.
        stats = best_legal_level(species, copy["ivs"], tables.cpms, cp_cap=cap, max_level=50)
        if stats is None:
            impossible = True
            reason = f"{species_label(catalog, target)} cannot fit the {league['name']} Mega cap at any level"
    else:
        current_stats = battle_stats(species, copy["ivs"], min(current, 50), tables.cpms)
        if current_stats.cp > cap:
            impossible = True
            reason = (f"{species_label(catalog, target)} is already CP {current_stats.cp} at level {current:g}, "
                      f"over the {league['name']} cap")
        else:
            stats = best_legal_level(species, copy["ivs"], tables.cpms, cp_cap=cap,
                                     max_level=50, min_level=min(floor, 50))
            if stats is None:
                impossible = True
                reason = (f"{species_label(catalog, target)} cannot fit under the {league['name']} "
                          f"cap at or above level {floor:g}")
    formats = [league["mega"] if mega and league.get("mega") else league["rank"]]
    if not mega and league["id"] != "little":
        formats.append(league["rank"])
    hits = ranking_hits(target, rankings, [fmt for fmt in formats if fmt])
    cup_support = []
    if league["id"] == "great" and not mega:
        for cup in cups:
            cup_row = rankings["index"].get(cup, {}).get(target)
            if cup_row and cup_row["rank"] <= 50:
                cup_support.append(f"{cup} rank {cup_row['rank']}")
    usable = usable_hit(hits, rules["usable_pvpoke_rank"])
    family = species.get("family") or {}
    middle = bool(family.get("parent") and family.get("evolutions"))
    result = {
        "species_id": target, "name": species_label(catalog, target),
        "league": (league["name"] + " Mega Edition") if mega else league["name"],
        "league_id": league["id"], "mega": mega, "middle_stage": middle,
        "impossible": impossible, "impossible_reason": reason,
        "ranking_hits": hits, "cup_support": cup_support,
        "usable": (not impossible) and stats is not None,
        "usable_rank": None if not usable else usable["rank"],
        "recommended_moves": None, "elite_needs": [], "moves_note": None,
        "level_51": None, "future_buff": False,
    }
    if stats is None:
        return result
    ranked = tables.rank_product(target, cap, 50, stats.stat_product)
    result.update({
        "level": stats.level, "cp": stats.cp, "rank": ranked["rank"],
        "rank_percent": ranked["rank_percent"], "stat_product_pct": ranked["stat_product_pct"],
        "attack": stats.attack, "defense": stats.defense, "hp": stats.hp,
        "current_level": current,
    })
    kit = usable or (hits[0] if hits else None)
    if copy["moves_unknown"]:
        result["moves_note"] = "moves unknown, check in game"
    if kit:
        moves = [kit.get("fast_move"), *(kit.get("charged_moves") or [])]
        result["recommended_moves"] = [move_label(catalog, move) for move in moves if move and move != "none"]
        result["recommended_move_ids"] = [move for move in moves if move and move != "none"]
        result["elite_needs"] = elite_needs(catalog, target, moves)
        if copy["status"] == "shadow" and target != copy["species_id"]:
            result["frustration_note"] = (
                "Shadows with Frustration do not get Community Day moves on evolving "
                "unless Frustration is removed or the copy is purified"
            )
    if not result["usable"] and result.get("rank") is not None:
        result["future_buff"] = True
    buddy = best_legal_level(species, copy["ivs"], tables.cpms,
                             cp_cap=cap or 100_000, max_level=51,
                             min_level=min(max(floor, 1), 51))
    if buddy and buddy.level > 50:
        ranked51 = tables.rank_product(target, cap, 51, buddy.stat_product)
        over = cap is not None and battle_stats(species, copy["ivs"], 51, tables.cpms).cp > cap
        result["level_51"] = {
            "rank": ranked51["rank"], "rank_percent": ranked51["rank_percent"],
            "stat_product_pct": ranked51["stat_product_pct"], "level": 51, "cp": buddy.cp,
            "over_cap": over,
            "note": ("Best Buddy level 51 would push this copy over the cap"
                     if over else "Best Buddy level 51 result"),
        }
    if league["id"] == "master":
        result["functional_hundo"] = functional_hundo(catalog, target, copy["ivs"], tables.cpms)
        result["hundo"] = copy["ivs"] == (15, 15, 15)
    if copy.get("purify_preview"):
        result["purify_preview"] = copy["purify_preview"]
    return result


def purpose_text(row):
    if not row or row.get("rank") is None:
        return "No usable league path with strong enough effective IVs"
    bits = [row["league"], row["name"],
            f"{row['rank_percent']:.2f} percent", f"rank {row['rank']} of 4096",
            f"{row['stat_product_pct']:.2f} percent effective stat product"]
    if row.get("recommended_moves"):
        bits.append("recommended moveset " + ", ".join(row["recommended_moves"]))
    if row.get("moves_note"):
        bits.append(row["moves_note"])
    if row.get("elite_needs"):
        bits.extend(row["elite_needs"])
    if row.get("level_51"):
        bits.append(row["level_51"]["note"] + f": rank {row['level_51']['rank']} of 4096")
    return " · ".join(bits)


def tags_for(copy, catalog):
    tags = []
    folders = []
    decision = copy["decision"]
    best = copy.get("best_use")
    trophy = copy["ivs"] in {(15, 15, 15), (0, 0, 0)}
    if decision == "transfer":
        return ["a.transfer"], ["Transfer"]
    if decision == "error":
        return [], []
    target_id = (best or {}).get("species_id") or copy.get("species_id")
    species = catalog.species.get(target_id or "", {})
    family = species.get("family") or {}
    if best:
        league_tag = {"little": "l.little", "great": "l.great", "ultra": "l.ultra",
                      "master": "l.master"}[best["league_id"]]
        tags.append(league_tag)
        folders.append("Leagues")
    if copy["ivs"] == (0, 0, 0):
        tags.append("k.zero")
        folders.append("Keep")
    if best and best.get("mega"):
        tags.extend(["k.mega", "f.mega", "a.mega"])
        folders.extend(["Keep", "Form", "Action"])
    if best and best["league_id"] == "master":
        tags.extend(["k.max", "a.max"])
        folders.extend(["Keep", "Action"])
    if not family.get("parent"):
        tags.append("f.1")
    elif family.get("evolutions"):
        tags.append("f.2")
    else:
        tags.append("f.3")
    folders.append("Form")
    scanned = catalog.species.get(copy.get("species_id") or "", {})
    scanned_family = scanned.get("family") or {}
    if len(scanned_family.get("evolutions") or ()) > 1:
        tags.append("f.branch")
    needs_evolve = bool(best and best.get("species_id") != copy.get("species_id") and scanned_family.get("evolutions"))
    if needs_evolve and not trophy and decision != "transfer":
        tags.append("a.evolve")
        folders.append("Action")
    elite = (best or {}).get("elite_needs") or []
    target = (best or {}).get("species_id")
    if elite or target in TRADE_EVOLUTIONS or target in SPECIAL_EVOLUTIONS:
        if decision != "transfer":
            tags.append("a.special")
            folders.append("Action")
    if copy["status"] == "shadow":
        tags.append("a.frust")
        folders.append("Action")
        if copy.get("purify_preview", {}).get("better"):
            tags.append("a.purify")
    built = bool(best and copy["level"] + 0.1 >= (best.get("level") or copy["level"])
                 and abs((best.get("cp") or 0) - (1500 if best["league_id"] == "great" else
                                                 2500 if best["league_id"] == "ultra" else best.get("cp") or 0)) <= 15)
    if built:
        tags.append("s.built")
        folders.append("Status")
    elif best and copy["level"] + 0.1 < (best.get("level") or copy["level"]):
        tags.append("a.up")
        folders.append("Action")
    if copy.get("strictly_worse_than") and copy["level"] >= 30:
        tags.extend(["s.placeholder", "s.upgrade"])
        folders.append("Status")
    if decision == "edge":
        tags.append("s.placeholder")
        folders.append("Status")
    seen = []
    for tag in tags:
        if tag not in seen:
            seen.append(tag)
    folder_seen = []
    for folder in folders:
        if folder not in folder_seen:
            folder_seen.append(folder)
    return seen, folder_seen


def best_use_row(copy):
    held = [row for row in copy.get("evaluations") or ()
            if row and row.get("slot_winner") and row.get("keepable") and row.get("practical")]
    pool = held or [row for row in copy.get("evaluations") or ()
                    if row and row.get("keepable") and row.get("practical")]
    if not pool:
        pool = [row for row in copy.get("evaluations") or () if row and row.get("practical")]
    if not pool:
        return None
    def key(row):
        rank = row.get("meta_rank")
        rank_score = 0 if rank is None else -rank
        master_ok = row["league_id"] != "master" or row.get("hundo") or row.get("functional_hundo")
        great_hold = 1 if row["league_id"] == "great" and row.get("slot_winner") else 0
        mega_penalty = 1 if row.get("mega") and any(
            other.get("league_id") == "great" and not other.get("mega") and other.get("keepable")
            for other in pool) else 0
        return (
            1 if row.get("slot_winner") else 0,
            1 if master_ok else 0,
            great_hold,
            -mega_penalty,
            rank_score,
            (row.get("practical") or {}).get("score") or 0,
            row.get("stat_product_pct") or 0,
        )
    return max(pool, key=key)


def classify_copy(copy, rules):
    if copy.get("data_error"):
        return ("error",
                "Data Error: CP or HP does not match the IVs at the listed level. This row is excluded from every search string.",
                "Needs a rescan", None)
    if copy["always_keep"]:
        return "keep", copy["always_keep_reason"], copy.get("purpose") or "Collector copy", best_use_row(copy)
    if copy["gender_missing"]:
        return "edge", "Gender is blank and this species has gender-locked evolutions. Which gender is it?", "Needs a gender check", None
    if copy["issues"] and not copy["evaluations"]:
        return "edge", "WinCon could not finish this scan: " + "; ".join(copy["issues"]), "Needs a manual check", None
    invested = copy["level"] >= rules["invested_level"]
    built = copy.get("favorite") or invested
    best = best_use_row(copy)
    held = [row for row in copy.get("evaluations") or () if row and row.get("slot_winner") and row.get("keepable")]
    if held:
        best = best_use_row(copy)
        delta = (best or {}).get("practical_delta") or {}
        weak = (delta.get("matchups_lost") or 0) >= 2 or (delta.get("points_lost") or 0) >= 4
        rare_form = copy.get("commonness") == "rare" or (
            copy.get("gender") == "female" and species_stem(copy.get("species_id")) in RARE_FEMALE_SPECIES)
        poor_ivs = (best.get("rank_percent") or 0) < 80
        if (best.get("league_id") == "ultra" and is_legendary(best.get("species_id"))
                and (best.get("rank_percent") or 0) < 95
                and not any(row.get("league_id") == "great" and row.get("slot_winner")
                            for row in copy.get("evaluations") or () if row)):
            return ("edge",
                    "Ultra League is tight, and this restricted legendary is not a top-band copy. Your call.",
                    purpose_text(best), best)
        if poor_ivs and not rare_form and not is_legendary(copy.get("species_id")):
            return ("transfer",
                    f"Transfer {copy['label']} unless you have a reason to keep it (shiny, costume, etc.). "
                    "This is the best copy in the upload, but the IVs are not a real league build and a better copy is findable.",
                    purpose_text(best), best)
        reason = f"Keep for {best['league']} {best['name']}: {best.get('practical_reason') or 'best copy of this species slot'}."
        if best.get("cup_support"):
            reason += " Cup support: " + ", ".join(best["cup_support"]) + "."
        if copy.get("look_tiebreak"):
            reason += " " + copy["look_tiebreak"]
        if best.get("elite_needs"):
            reason += " " + "; ".join(best["elite_needs"]) + "."
        if copy["moves_unknown"]:
            reason += " Moves unknown, check in game."
        if copy["status"] == "purified":
            reason += " Purified copies are cheaper to power up and learn Return."
        if copy["lucky"]:
            reason += " This copy is lucky, so power-ups cost less."
        if best["league_id"] == "great" and (best.get("stat_viability") or {}).get("viable"):
            reason += " Great League keeps the top copy of a species whose stats can still be viable."
        return "keep", reason, purpose_text(best), best
    if copy.get("practically_identical") and copy.get("practically_worse_than"):
        return ("edge",
                f"Close call: copy {copy['practically_worse_than']} is practically identical. Your call.",
                purpose_text(best), best)
    if built and copy.get("practically_worse_than") and not copy.get("second_role"):
        return ("edge",
                f"Copy {copy['practically_worse_than']} is practically better, but this one is already built or favorited. Your call.",
                purpose_text(best), best)
    little_only = [row for row in copy.get("evaluations") or ()
                   if row and row.get("league_id") == "little" and row.get("keepable")]
    if little_only and not any(row.get("keepable") and row.get("league_id") != "little"
                               for row in copy.get("evaluations") or () if row):
        return ("edge",
                "The only strong path is Little Cup, which is low priority and not niche filler to auto-keep.",
                purpose_text(little_only[0]), little_only[0])
    doomed = all((row.get("stat_viability") or {}).get("stat_doomed", True)
                 for row in copy.get("evaluations") or () if row and row.get("league_id") == "great")
    restricted = copy.get("restricted")
    top_tier = any((row.get("rank_percent") or 0) >= 98
                   for row in copy.get("evaluations") or () if row and not row.get("impossible"))
    rare_or_hard = (copy.get("commonness") == "rare"
                    or is_legendary(copy.get("species_id"))
                    or species_stem(copy.get("species_id")) in {"archen", "archeops"}
                    or (copy.get("gender") == "female"
                        and species_stem(copy.get("species_id")) in RARE_FEMALE_SPECIES))
    if rare_or_hard and top_tier and (doomed or not any(
            row.get("keepable") for row in copy.get("evaluations") or () if row)):
        return ("edge",
                "Stat-doomed or hard-to-find species with top-tier IVs. Your call.",
                purpose_text(best), best)
    if copy.get("baseline_better"):
        return ("transfer",
                f"Transfer {copy['label']}. The baseline export already has a better copy of this species slot.",
                purpose_text(best), best)
    reason = (f"Transfer {copy['label']} unless you have a reason to keep it (shiny, costume, etc.). ")
    if copy.get("practically_worse_than"):
        reason += f"Copy {copy['practically_worse_than']} is the better copy of this species."
    elif doomed:
        reason += "This species is stat-doomed even with an ideal STAB kit."
    elif copy.get("easily_findable"):
        reason += "A better copy is easily findable from common wild spawns."
    else:
        reason += "This copy is not the top practical copy for a viable Great, Ultra or Master slot."
    if copy["lucky"]:
        reason += " This lucky copy has no current use."
    rare_form = copy.get("commonness") == "rare" or (
        copy.get("gender") == "female" and species_stem(copy.get("species_id")) in RARE_FEMALE_SPECIES)
    if rare_form or is_legendary(copy.get("species_id")):
        return ("edge",
                "Rare or restricted copy that is not a clear keep. Your call rather than a silent transfer.",
                purpose_text(best), best)
    return "transfer", reason, purpose_text(best), best


def _preference(copy, league_id=None):
    # Higher is better: CP look, already powered, purified discount.
    look = cp_look_score(copy["cp"], league_id) if league_id in {"great", "ultra"} else 0
    return (look, copy["level"], 1 if copy["status"] == "purified" else 0, copy["cp"],
            -int(copy["index"]) if str(copy["index"]).isdigit() else 0)


def _slot_score(copy, row):
    practical = row.get("practical") or {}
    master_bonus = 0
    if row.get("league_id") == "master":
        master_bonus = (1000 if row.get("hundo") or copy["ivs"] == (15, 15, 15) else
                        800 if row.get("functional_hundo") else
                        400 if min(copy["ivs"]) >= 14 else 0)
        master_bonus += (row.get("level") or 0)
    return (
        master_bonus,
        practical.get("score") or 0,
        practical.get("net_wins") or 0,
        practical.get("bulkpoints") or 0,
        practical.get("cmp_wins") or 0,
        row.get("stat_product_pct") or 0,
        _preference(copy, row.get("league_id")),
    )


def compare_practical_peers(copies, rules, catalog=None):
    from .storage_practical import role_signature
    slots = defaultdict(list)
    for copy in copies:
        copy["practically_worse_than"] = None
        copy["practically_identical"] = False
        copy["second_role"] = None
        copy["baseline_better"] = False
        if copy.get("data_error") or not copy.get("species_id"):
            continue
        gender = copy.get("gender") if catalog and gender_matters(copy["species_id"], catalog) else None
        for row in copy.get("evaluations") or ():
            if not row:
                continue
            row["slot_winner"] = False
            if not row.get("keepable") or not row.get("practical"):
                continue
            key = (row["species_id"], row["league_id"], bool(row.get("mega")), copy["pool"], gender)
            slots[key].append((copy, row))
    margin = int(rules.get("meaningful_matchup_margin", 1))
    for entries in slots.values():
        ranked = sorted(entries, key=lambda item: _slot_score(item[0], item[1]), reverse=True)
        winner_copy, winner_row = ranked[0]
        if winner_row.get("league_id") == "master":
            ranked = sorted(entries, key=lambda item: (
                2 if item[1].get("hundo") or item[0]["ivs"] == (15, 15, 15) else
                1 if item[1].get("functional_hundo") else 0,
                item[1].get("level") or 0,
                _slot_score(item[0], item[1]),
            ), reverse=True)
            winner_copy, winner_row = ranked[0]
        # Practical score wins first. Looks only break a practical tie.
        practical_tied = [item for item in ranked if (
            (item[1]["practical"].get("matchup_wins") or 0) == (winner_row["practical"].get("matchup_wins") or 0)
            and (item[1]["practical"].get("cmp_wins") or 0) == (winner_row["practical"].get("cmp_wins") or 0)
            and (item[1]["practical"].get("breakpoints") or 0) == (winner_row["practical"].get("breakpoints") or 0)
            and (item[1]["practical"].get("bulkpoints") or 0) == (winner_row["practical"].get("bulkpoints") or 0)
        )]
        if len(practical_tied) > 1 and winner_row.get("league_id") != "master":
            practical_tied.sort(key=lambda item: _preference(item[0], item[1].get("league_id")), reverse=True)
            if practical_tied[0][0] is not winner_copy:
                winner_copy, winner_row = practical_tied[0]
                winner_copy["look_tiebreak"] = (
                    f"Looks decided the tie: CP {winner_copy['cp']} looks better than the other practical equals."
                )
        winner_row["slot_winner"] = True
        winner_role = role_signature(winner_row.get("practical"))
        for copy, row in ranked[1:]:
            copy["practically_worse_than"] = winner_copy["index"]
            same = (
                abs((row["practical"].get("matchup_wins") or 0) - (winner_row["practical"].get("matchup_wins") or 0)) < margin
                and row["practical"].get("cmp_wins") == winner_row["practical"].get("cmp_wins")
                and row["practical"].get("breakpoints") == winner_row["practical"].get("breakpoints")
                and row["practical"].get("bulkpoints") == winner_row["practical"].get("bulkpoints")
            )
            copy["practically_identical"] = same
            bulk_role = (row.get("rank_percent") or 0) >= 99 and (winner_copy.get("ivs") or (0, 0, 0))[0] >= 5
            attack_role = copy["ivs"][0] >= 5 and (winner_row.get("rank_percent") or 0) >= 99
            if (not same and (role_signature(row.get("practical")) != winner_role or bulk_role or attack_role)
                    and (row.get("rank_percent") or 0) >= 90):
                copy["second_role"] = winner_copy["index"]
                row["slot_winner"] = True
            if copy.get("baseline"):
                continue
            if winner_copy.get("baseline"):
                copy["baseline_better"] = True
                row["slot_winner"] = False
                winner_row["slot_winner"] = True


def compare_peers(copies):
    groups = defaultdict(list)
    for copy in copies:
        if copy.get("species_id"):
            groups[(copy["species_id"], copy["pool"])].append(copy)
    best_for = []
    for group in groups.values():
        uses = defaultdict(list)
        for copy in group:
            for row in copy["evaluations"]:
                if not row or row.get("stat_product_pct") is None or row.get("impossible"):
                    continue
                uses[(row["league_id"], row["species_id"], row.get("mega"))].append((copy, row))
        winners = {}
        for key, rows in uses.items():
            rows.sort(key=lambda item: (-item[1]["stat_product_pct"], -item[0]["level"], item[0]["index"]))
            winners[key] = rows[0][0]["index"]
            best_for.append({
                "league": rows[0][1]["league"], "evolution": rows[0][1]["name"],
                "index": rows[0][0]["index"], "label": rows[0][0]["label"],
                "stat_product_pct": rows[0][1]["stat_product_pct"],
            })
        for copy in group:
            worse, champion, compared = True, None, False
            for key, rows in uses.items():
                mine = next((row for owner, row in rows if owner is copy), None)
                if mine is None:
                    continue
                compared = True
                winner_index = winners[key]
                if winner_index == copy["index"]:
                    worse = False
                    break
                winner_row = next(row for owner, row in rows if owner["index"] == winner_index)
                if winner_row["stat_product_pct"] <= mine["stat_product_pct"] + 1e-9:
                    worse = False
                    break
                champion = winner_index
            copy["strictly_worse_than"] = champion if compared and worse and champion else None
            copy["best_uses"] = [key for key, winner in winners.items() if winner == copy["index"]]
    return best_for


def scan_matches_token(copy, token):
    token = token.strip()
    if not token:
        return True
    if token.startswith("!"):
        return not scan_matches_token(copy, token[1:])
    lower = token.casefold()
    if lower == "lucky":
        return copy["lucky"]
    if lower in {"4*", "4"}:
        return copy["ivs"] == (15, 15, 15)
    if lower in {"0*", "0"}:
        return copy["ivs"] == (0, 0, 0)
    if lower == "shadow":
        return copy["status"] == "shadow"
    if lower == "purified":
        return copy["status"] == "purified"
    if lower == "favorite":
        return copy.get("favorite")
    if lower in {"shiny", "costume", "dynamax", "gigantamax", "background", "special", "@special"}:
        return False
    if lower in {"male", "female"}:
        return copy.get("gender") == lower
    for prefix, value in (("cp", copy["cp"]), ("hp", copy["hp"])):
        match = re.fullmatch(prefix + r"(\d+)(?:-(\d+))?", lower)
        if match:
            low = int(match.group(1))
            high = int(match.group(2) or match.group(1))
            return low <= value <= high
    bucket = re.fullmatch(r"([0-4])(?:-([0-4]))?(attack|defense|hp)", lower)
    if bucket:
        index = {"attack": 0, "defense": 1, "hp": 2}[bucket.group(3)]
        low = int(bucket.group(1))
        high = int(bucket.group(2) or bucket.group(1))
        return low <= iv_bucket(copy["ivs"][index]) <= high
    hay = " ".join([copy.get("name") or "", copy.get("form") or "",
                    copy.get("species_name") or "", str(copy.get("dex") or "")]).casefold()
    return lower in hay or lower.replace(" ", "") in hay.replace(" ", "")


def search_matches(copies, query):
    # Pokémon GO binds comma tighter than &: A,B&C means (A OR B) AND C.
    and_terms = [part.strip() for part in query.split("&") if part.strip()]
    matched = []
    for copy in copies:
        if copy.get("data_error") or copy.get("decision") == "error":
            continue
        ok = True
        for term in and_terms:
            alts = [alt.strip() for alt in term.split(",") if alt.strip()]
            if not any(scan_matches_token(copy, alt) for alt in alts):
                ok = False
                break
        if ok:
            matched.append(copy)
    return matched


def copy_selector(copy):
    bits = [copy["name"], f"cp{copy['cp']}", f"hp{copy['hp']}",
            f"{iv_bucket(copy['ivs'][0])}attack",
            f"{iv_bucket(copy['ivs'][1])}defense",
            f"{iv_bucket(copy['ivs'][2])}hp"]
    if copy.get("form"):
        bits.append(copy["form"])
    if copy.get("gender") in {"male", "female"}:
        bits.append(copy["gender"])
    elif copy.get("gender_missing"):
        bits.append("!male")
        bits.append("!female")
    bits.append("shadow" if copy["status"] == "shadow" else "!shadow")
    bits.append("purified" if copy["status"] == "purified" else "!purified")
    bits.append("lucky" if copy["lucky"] else "!lucky")
    bits.append("4*" if copy["ivs"] == (15, 15, 15) else "!4*")
    bits.append("favorite" if copy.get("favorite") else "!favorite")
    bits.extend(SAFE_EXCLUDES)
    return "&".join(bits)


def exclusion_suffix(copies):
    bits = list(SAFE_EXCLUDES)
    if all(copy["status"] != "shadow" for copy in copies):
        bits.append("!shadow")
    if all(copy["status"] != "purified" for copy in copies):
        bits.append("!purified")
    if all(not copy["lucky"] for copy in copies):
        bits.append("!lucky")
    if all(copy["ivs"] != (15, 15, 15) for copy in copies):
        bits.append("!4*")
    if all(not copy.get("favorite") for copy in copies):
        bits.append("!favorite")
    return "&".join(bits)


def batch_queries(parts, limit):
    # Never join multi-token selectors with commas. Each copy gets its own string.
    return list(parts)


def build_search_blocks(copies, rules):
    blocks = []
    transfers = [copy for copy in copies if copy["decision"] == "transfer"]
    lucky_transfers = [copy for copy in transfers if copy["lucky"]]
    ordinary_transfers = [copy for copy in transfers if not copy["lucky"]]
    limit = rules.get("search_batch_limit", 700)

    searchable = [copy for copy in copies if copy.get("decision") != "error" and not copy.get("data_error")]

    def add_group(kind, title, rows, extra_note=""):
        if not rows:
            return
        parts = [copy_selector(copy) for copy in rows]
        for query in batch_queries(parts, limit):
            intended = [copy["index"] for copy in rows if copy_selector(copy) == query]
            matched = search_matches(searchable, query)
            extras = [copy for copy in matched if copy["index"] not in set(intended)]
            matched_ids = [copy["index"] for copy in matched]
            blocks.append({
                "kind": kind, "title": title, "query": query,
                "expected_count": len(intended),
                "intended": intended,
                "caught": [{"index": copy["index"], "label": copy["label"], "decision": copy["decision"]}
                           for copy in matched],
                "extras": [{"index": copy["index"], "label": copy["label"], "decision": copy["decision"]}
                           for copy in extras],
                "verified": matched_ids == intended or (len(matched_ids) == len(intended) and not extras),
                "note": extra_note,
            })
            if len(matched) != len(intended) or extras:
                blocks[-1]["verified"] = False

    add_group("transfer", "Transfer these copies", ordinary_transfers,
              "Check the in-game count before transferring. Poké Genie history can include Pokémon already transferred.")
    add_group("transfer", "Lucky copies with no current use", lucky_transfers,
              "Lucky is not an automatic keep. These lucky copies have no current use.")
    tag_groups = defaultdict(list)
    for copy in copies:
        if copy["decision"] in {"transfer", "error"}:
            continue
        tag_groups[tuple(copy.get("tags") or ())].append(copy)
    for tags, rows in sorted(tag_groups.items(), key=lambda item: item[0]):
        if not tags:
            continue
        suffix = exclusion_suffix(rows)
        # Keepers may be lucky, shadow or purified, so drop those exclusions when needed.
        parts = [copy_selector(copy) for copy in rows]
        folders = rows[0].get("tag_folders") or []
        title = "Tag " + ", ".join(tags) + " · folders " + ", ".join(folders)
        for query in batch_queries(parts, limit):
            intended = [copy["index"] for copy in rows if copy_selector(copy) == query]
            matched = search_matches(searchable, query)
            extras = [copy for copy in matched if copy["index"] not in set(intended)]
            blocks.append({
                "kind": "tag", "title": title, "query": query, "tags": list(tags),
                "folders": folders, "expected_count": len(intended),
                "intended": intended,
                "caught": [{"index": copy["index"], "label": copy["label"], "decision": copy["decision"]}
                           for copy in matched],
                "extras": [{"index": copy["index"], "label": copy["label"], "decision": copy["decision"]}
                           for copy in extras],
                "verified": len(matched) == len(intended) and not extras,
                "note": "Apply these tags to every Pokémon this string finds.",
            })
    return blocks


def likely_better(copy, rules, baseline_species):
    floors = rules["iv_floors"]
    if copy["lucky"]:
        floor = floors["lucky_trade"]
    elif copy["status"] == "shadow":
        floor = floors["giovanni_shadow"]
    elif copy["commonness"] == "very_common":
        floor = floors["wild"]
    else:
        floor = floors["egg_raid_research"]
    if copy["commonness"] == "rare":
        return False
    if copy["species_id"] in baseline_species and copy["commonness"] != "very_common":
        return False
    return min(copy["ivs"]) <= max(floor) or copy["commonness"] == "very_common"


def purify_preview(copy, catalog, tables, rankings, rules, cups, projections):
    if copy["status"] != "shadow" or not copy.get("species_id"):
        return None
    ivs = tuple(min(15, iv + 2) for iv in copy["ivs"])
    level = max(copy["level"], 25)
    purified_id = copy["species_id"]
    if purified_id.endswith("_shadow"):
        purified_id = purified_id[: -len("_shadow")]
    preview = {
        "ivs": list(ivs), "level": level, "species_id": purified_id,
        "note": "Purifying adds 2 to each IV, capped at 15, raises the level to at least 25, and changes Frustration to Return.",
        "better": False, "uses": [],
    }
    fake = dict(copy, ivs=ivs, level=level, status="purified", species_id=purified_id,
                moves_unknown=True, purify_preview=None)
    gender = copy.get("gender")
    targets, _ = projections.reachable(purified_id, gender, ivs)
    uses = []
    for target in targets:
        if target not in catalog.species:
            continue
        for league in LEAGUES:
            row = evaluate_path(fake, target, league, tables, catalog, rankings, rules, cups,
                                mega_path=is_mega_form(catalog.species[target]))
            if row and row.get("stat_product_pct") is not None:
                uses.append(row)
    uses.sort(key=lambda row: -(row.get("stat_product_pct") or 0))
    preview["uses"] = [{
        "league": row["league"], "name": row["name"], "rank": row.get("rank"),
        "rank_percent": row.get("rank_percent"), "stat_product_pct": row.get("stat_product_pct"),
        "impossible": row.get("impossible"),
    } for row in uses[:6]]
    current_best = max((row.get("stat_product_pct") or 0) for row in copy["evaluations"] if row) if copy["evaluations"] else 0
    preview_best = uses[0]["stat_product_pct"] if uses else 0
    preview["better"] = preview_best > current_best + 0.5
    return preview


def review_csv(csv_text, *, catalog=None, rankings=None, rarity=None, rules=None,
               today=None, baseline_csv=None):
    catalog = catalog or load_dashboard_catalog()
    rankings = rankings or load_rankings()
    rarity = rarity or load_rarity()
    rules = rules or load_rules()
    tags_doc = load_tags()
    cpms = load_reference_cpm()
    projections = Projections(catalog)
    tables = RankTables(catalog, cpms)
    scans = list(read_scans(StringIO(csv_text)))
    baseline_species = set()
    baseline_copies = []
    if baseline_csv:
        baseline_report = review_csv(baseline_csv, catalog=catalog, rankings=rankings,
                                     rarity=rarity, rules=rules, today=today)
        for item in baseline_report["copies"]:
            item["baseline"] = True
            baseline_copies.append(item)
            if item.get("species_id"):
                baseline_species.add(item["species_id"])
    view = schedule(today)
    cups, missing_cups = [], []
    cup_map = rankings.get("cup_map") or CUP_MAP
    for item in list(view["current"]) + list(view["upcoming"][:8]):
        if not item.get("cup"):
            continue
        slug = cup_map.get(item["id"])
        if slug and slug in rankings["index"]:
            cups.append(slug)
        else:
            missing_cups.append(item.get("label") or item["id"])
    copies = []
    for scan in scans:
        gender = scan_gender(scan)
        species_id = projections.identify(scan)
        status = status_flag(scan)
        lucky = truthy(scan.raw.get("Lucky"))
        name = scan.raw.get("Name") or "Unknown"
        form = scan.raw.get("Form") or ""
        label = f"CP {scan.cp} {name}" + (f" ({form})" if form else "")
        moves = owned_moves(scan, catalog)
        copy = {
            "index": scan.index, "name": name, "form": form, "dex": scan.dex,
            "cp": scan.cp, "hp": scan.hp, "ivs": scan.ivs, "gender": gender,
            "lucky": lucky, "status": status, "pool": comparison_pool(status),
            "label": label, "species_id": species_id,
            "species_name": species_label(catalog, species_id) if species_id else name,
            "owned_moves": moves, "moves_unknown": not moves,
            "favorite": is_favorite(scan), "issues": [], "evaluations": [],
            "always_keep": False, "gender_missing": False, "catch_date": scan.raw.get("Catch Date") or "",
            "dust": scan.raw.get("Dust") or "", "data_error": False, "baseline": False,
        }
        if scan.ivs == (15, 15, 15):
            copy["always_keep"] = True
            copy["always_keep_reason"] = "Always keep a 15/15/15 or 4 star copy."
        elif scan.ivs == (0, 0, 0):
            copy["always_keep"] = True
            copy["always_keep_reason"] = "Always keep a 0/0/0 copy."
        if species_id is None:
            copy["issues"].append("could not match this scan to one catalog form")
            copy["level"] = scan.levels[0]
            copy["commonness"] = "very_common"
            copies.append(copy)
            continue
        if gender is None and gender_matters(species_id, catalog):
            copy["gender_missing"] = True
        species = catalog.species[species_id]
        levels, issues = reconcile_levels(scan, species, cpms)
        copy["issues"].extend(issues)
        if any("does not match the IVs at any level" in issue for issue in issues):
            copy["data_error"] = True
        copy["level"] = max(levels)
        copy["commonness"] = commonness(species_id, rarity)
        targets, missing = projections.reachable(species_id, gender, scan.ivs)
        copy["reachable"] = list(targets)
        copy["issues"].extend(missing)
        evaluations = []
        mega_targets = []
        if status == "shadow":
            for target in targets:
                stem = re.sub(r"_shadow$", "", target)
                mega_targets.extend(projections.megas.get(stem, ()))
        for target in list(targets) + mega_targets:
            if target not in catalog.species:
                continue
            record = catalog.species[target]
            mega = is_mega_form(record) or target in mega_targets
            for league in LEAGUES:
                if mega and league["id"] == "little":
                    continue
                if mega:
                    row = evaluate_path(copy, target, league, tables, catalog, rankings, rules, cups, mega_path=True)
                else:
                    row = evaluate_path(copy, target, league, tables, catalog, rankings, rules, cups)
                if row:
                    evaluations.append(row)
        copy["evaluations"] = evaluations
        copy["likely_better"] = likely_better(copy, rules, baseline_species)
        copy["restricted"] = restricted_copy(copy, rarity)
        copy["easily_findable"] = easily_findable(copy, rarity)
        copies.append(copy)
    for copy in copies:
        if copy["status"] == "shadow":
            copy["purify_preview"] = purify_preview(
                copy, catalog, tables, rankings, rules, cups, projections)
    compare_peers(copies)
    attach_practical(copies, catalog, cpms, rankings, rules, cups)
    compare_practical_peers(copies + baseline_copies, rules, catalog)
    for copy in copies:
        decision, reason, purpose, best = classify_copy(copy, rules)
        copy["decision"] = decision
        copy["reason"] = reason
        copy["purpose"] = purpose
        copy["best_use"] = best
        copy["tags"], copy["tag_folders"] = tags_for(copy, catalog)
        copy["impossible"] = [
            {"evolution": row["name"], "league": row["league"], "reason": row["impossible_reason"]}
            for row in copy["evaluations"] if row and row.get("impossible")
        ]
        if copy["status"] == "shadow":
            copy["shadow_cost_note"] = "Shadow power-ups cost 20 percent more stardust and candy."
        costs = []
        raw = next((scan.raw for scan in scans if scan.index == copy["index"]), {})
        for suffix, league in (("G", "Great League"), ("U", "Ultra League"), ("L", "Little Cup")):
            dust, candy = raw.get(f"Dust Cost ({suffix})"), raw.get(f"Candy Cost ({suffix})")
            if dust or candy:
                costs.append(f"{league}: {dust or 'unknown'} stardust, {candy or 'unknown'} candy")
        copy["build_costs"] = costs
    searches = build_search_blocks(copies, rules)
    counts = {key: sum(1 for copy in copies if copy["decision"] == key) for key in ("keep", "transfer", "edge", "error")}
    return {
        "schema_version": 1, "status": "ready", "scan_count": len(copies), "counts": counts,
        "rules": {key: rules[key] for key in rules if key != "note"},
        "rankings_retrieved": rankings.get("retrieved"),
        "season": view.get("season_name"),
        "current_formats": [row.get("label") for row in view["current"]],
        "upcoming_formats": [row.get("label") for row in view["upcoming"][:8]],
        "missing_cup_rankings": missing_cups,
        "tag_assumption": tags_doc.get("assumption", True),
        "tag_note": tags_doc.get("note"),
        "copies": copies, "search_blocks": searches,
        "lucky_without_use": [copy["index"] for copy in copies if copy["lucky"] and copy["decision"] == "transfer"],
        "warnings": [
            "Poké Genie scan history can include Pokémon you already transferred. Check each string's in-game count before transferring.",
            "Poké Genie rank columns were ignored. Every rank here was recomputed.",
            "Species names also match regional forms. These strings never use !alola, !galar, !hisui or !paldea.",
        ],
        "limits": [
            "Non-Mega paths use the current level as a floor. Mega paths in Mega Edition leagues use the scaled-down battle level.",
            "Commonness tiers and keep percentages are configurable.",
            "Tag meanings are conservative assumptions because the repository did not already define them.",
        ],
    }


def review_public_copy(copy):
    return {
        "index": copy["index"], "label": copy["label"], "name": copy["name"],
        "form": copy["form"], "cp": copy["cp"], "hp": copy["hp"], "ivs": list(copy["ivs"]),
        "level": copy["level"], "decision": copy["decision"], "purpose": copy.get("purpose"),
        "reason": copy["reason"], "commonness": copy.get("commonness"),
        "lucky": copy["lucky"], "status": copy["status"], "species_id": copy.get("species_id"),
        "tags": copy.get("tags") or [], "tag_folders": copy.get("tag_folders") or [],
        "impossible": copy.get("impossible") or [], "issues": copy.get("issues") or [],
        "purify_preview": copy.get("purify_preview"),
        "data_error": copy.get("data_error"),
        "baseline_better": copy.get("baseline_better"),
        "shadow_cost_note": copy.get("shadow_cost_note"),
        "build_costs": copy.get("build_costs") or [],
        "moves_unknown": copy.get("moves_unknown"),
        "evaluations": [
            {key: row.get(key) for key in (
                "species_id", "name", "league", "league_id", "impossible", "impossible_reason",
                "rank", "rank_percent", "stat_product_pct", "level", "cp", "usable",
                "usable_rank", "recommended_moves", "elite_needs", "moves_note",
                "level_51", "future_buff", "mega", "middle_stage", "frustration_note",
                "cup_support")}
            for row in copy.get("evaluations") or () if row
        ],
    }


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="Review a Poké Genie CSV for Keep, Transfer, or Edge")
    parser.add_argument("--input", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--refresh-rankings", action="store_true")
    parser.add_argument("--rules", type=Path, default=RULES_PATH)
    args = parser.parse_args(argv)
    if args.refresh_rankings:
        payload = refresh_rankings()
        print(f"Refreshed rankings retrieved {payload['retrieved']}")
        if not args.input:
            return 0
    if not args.input or not args.output_dir:
        parser.error("--input and --output-dir are required unless only refreshing rankings")
    report = review_csv(args.input.read_text(encoding="utf-8"),
                        baseline_csv=args.baseline.read_text(encoding="utf-8") if args.baseline else None,
                        rules=load_rules(args.rules))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    public = dict(report)
    public["copies"] = [review_public_copy(copy) for copy in report["copies"]]
    (args.output_dir / "report.json").write_text(json.dumps(public, indent=2), encoding="utf-8")
    print(f"{report['scan_count']} copies: {report['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
