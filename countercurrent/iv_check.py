"""Exact arithmetic and stat-product ranks for a single PvP IV spread."""

from dataclasses import asdict
import re

from .catalog import Catalog, battle_stats, check_ivs, load_reference_cpm
from .iv_analysis import iv_options
from .legality import move_access
from .rulesets import is_mega_form


LEAGUE_CAPS = {"little": 500, "great": 1500, "ultra": 2500, "master": None}


def _base_form(catalog, species):
    if not is_mega_form(species):
        return None
    species_id = species["speciesId"]
    stem = re.split(r"_(?:mega|primal)(?:_|$)", species_id, maxsplit=1)[0]
    base_id = stem + ("_purified" if species_id.endswith("_purified") else "")
    if base_id == species_id or base_id not in catalog.species:
        raise ValueError(f"No catalog base form for {species_id}")
    return catalog.species[base_id]


def _move_flags(species, fast_move, charged_moves):
    def classify(move, slot):
        row = move_access(species, move, slot)
        if not row["admitted"]:
            raise ValueError(f"{move} is outside the source {slot} move pool for {species['speciesId']}")
        classes = row["access_classes"]
        elite = "source_elite" in classes
        row["elite_tm_required"] = elite if elite or classes == ["source_declared_slot"] else None
        row["elite_tm_type"] = slot if elite else None
        return row

    requested = []
    if fast_move is not None:
        requested.append(classify(fast_move, "fast"))
    requested.extend(classify(move, "charged") for move in charged_moves)
    elite = [classify(move, slot) for slot in ("fast", "charged")
             for move in dict.fromkeys(species.get(slot + "Moves", ()))
             if move in species.get("eliteMoves", ())]
    return {"requested": requested, "source_elite_moves": elite}


def iv_check(catalog, species_id, ivs, *, cp_cap=1500, best_buddy=False, level=None,
             fast_move=None, charged_moves=()):
    """Rank the spread among every feasible IV triple for the same exact form."""
    check_ivs(ivs)
    if cp_cap is not None and (type(cp_cap) is not int or cp_cap < 10):
        raise ValueError("CP cap must be an integer of at least 10")
    if species_id not in catalog.species:
        raise ValueError(f"Unknown catalog species ID {species_id!r}")
    species = catalog.species[species_id]
    base = _base_form(catalog, species)
    flags = _move_flags(species, fast_move, charged_moves)
    cpms = load_reference_cpm()
    ivs = tuple(ivs)

    def describe(stats):
        if stats is None:
            return None
        row = dict(asdict(stats), stat_product=stats.stat_product,
                   exceeds_cp_cap=cp_cap is not None and stats.cp > cp_cap,
                   requires_best_buddy=stats.level > 50)
        if base is not None:
            base_cp = battle_stats(base, ivs, stats.level, cpms).cp
            exceeds = cp_cap is not None and base_cp > cp_cap
            row["base_form_cp"] = base_cp
            row["base_form_exceeds_cp_cap"] = exceeds
            if exceeds:
                row["base_form_warning"] = "Base-form CP exceeds the cap at this level."
        return row

    specimen = None
    if level is not None:
        if not species.get("levelFloor", 1) <= level <= (51 if best_buddy else 50):
            raise ValueError("Level must respect the source floor and the selected L50/L51 ceiling")
        specimen = describe(battle_stats(species, ivs, level, cpms))

    def rank_at(max_level):
        if species.get("levelFloor", 1) > max_level:
            return dict(max_level=max_level, rank=None, examined_spreads=4096,
                        feasible_spreads=0, best=None)
        # The 15/15/15 spread's CP at this ceiling bounds every spread in uncapped play.
        cap = cp_cap if cp_cap is not None else battle_stats(
            species, (15, 15, 15), max_level, cpms).cp
        ranks = iv_options(species, cpms, cp_cap=cap, max_level=max_level, top_n=4096)
        for rank, stats in enumerate(ranks.top_n_by_stat_product, 1):
            if stats.ivs == ivs:
                break
        else:
            rank, stats = None, None
        return dict(max_level=max_level, rank=rank, examined_spreads=ranks.examined,
                    feasible_spreads=ranks.eligible, best=describe(stats))

    result = dict(species_id=species_id, species_name=species["speciesName"], ivs=ivs,
                  cp_cap=cp_cap, level_50=rank_at(50), specimen=specimen,
                  move_access=flags)
    if base is not None:
        result["base_form_id"] = base["speciesId"]
    if best_buddy:
        result["level_51"] = rank_at(51)
    return result


def add_arguments(parser, parse_ivs):
    parser.add_argument("species", help="exact catalog species or form ID")
    parser.add_argument("--ivs", type=parse_ivs, required=True, metavar="ATK/DEF/HP")
    cap = parser.add_mutually_exclusive_group()
    cap.add_argument("--league", choices=tuple(LEAGUE_CAPS), default="great")
    cap.add_argument("--cap", type=int, help="custom CP cap")
    parser.add_argument("--best-buddy", action="store_true", help="also rank with an L51 ceiling")
    parser.add_argument("--level", type=float, help="inspect exact CP at this specimen half-level")
    parser.add_argument("--fast-move", help="exact fast move ID to check")
    parser.add_argument("--charged-move", action="append", default=[], help="exact charged move ID to check")


def run(args):
    cap = args.cap if args.cap is not None else LEAGUE_CAPS[args.league]
    return iv_check(Catalog.pinned(), args.species, args.ivs, cp_cap=cap,
                    best_buddy=args.best_buddy, level=args.level, fast_move=args.fast_move,
                    charged_moves=args.charged_move)
