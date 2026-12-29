"""First-class cached team search for the WinCon site and CLI.

Ranking uses the fast full-panel policy against the current opponent sample.
The slow realistic policy runs only on a small finalist set. Every stage is
stored in the shared experiment/prepared cache so a rerun or interrupted job
reuses unchanged work.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
from io import StringIO
from itertools import combinations, permutations
from pathlib import Path
import argparse
import json
import time

from research_engine.battle_state_core import SpecialMechanicRequired

from .box import EXAMPLES, load_sample, reference_kits
from .box_query import FORMATS
from .catalog import Catalog, battle_stats, load_reference_cpm
from .durable_cache import open_experiment_cache
from .experiment_cache import cached_battle_result, dependencies, digest, validate_battle_result
from .experiments import (
    BATTLE_CMP_TIE, battle_cell, check_cancelled, modeled_member, parse_build,
    parse_team, team_json,
)
from .lead_duel import duel
from .legality import form_admitted
from .pokegenie_storage import Projections, read_scans
from .rulesets import is_mega_form, little_eligible, ruleset_preflight
from .shared_store import open_shared_store
from .special_adapters import SUPPORTED_ENTRY_FORMS
from .switch_exceptions import switch_exceptions
from .team_coaching_contracts import source_species_key
from .trait_index import SPECIAL_STATE_FORMS
from .trade_list_dashboard import load_scans

SEARCH_VERSION = 1
FAST_OWN = "revealed_matchup_protect"
FAST_OPP = "public_threat_pressure"
REALISTIC_OWN = "public_rollout_switch"
REALISTIC_OPP = "public_threat_pressure"
CAP = 900
LATEST_KEY = "site_team_search_latest"
FORMAT_RULESET = dict(FORMATS)
FORMAT_LABEL = {
    "little": "little-hypothesis",
    "great": "great-hypothesis",
    "great-mega": "great-mega-hypothesis",
    "ultra": "ultra-hypothesis",
    "ultra-mega": "ultra-mega-hypothesis",
    "master": "master-hypothesis",
    "master-mega": "master-mega-hypothesis",
}
LEAGUE_FOR_KITS = {
    "little": "little", "great": "great", "great-mega": "great",
    "ultra": "ultra", "ultra-mega": "ultra",
    "master": "master", "master-mega": "master",
}
DEFAULT_FINALISTS = 3
OPEN_POOL_KEEP = 22
TRIO_SCREEN_KEEP = 24
FULL_PANEL_KEEP = 12
MOVESET_TRIOS = 8
KITS_PER_MEMBER = 2
PREFIX_OPPONENTS = 4


def _sha_text(text):
    return sha256(text.encode("utf-8")).hexdigest()


def normalize_request(payload):
    if type(payload) is not dict:
        raise ValueError("Best-team search requires a request object")
    allowed = {
        "site_team_search", "format", "mode", "exclusions", "finalists",
        "forms", "skip_realistic", "ruleset_id", "sample",
    }
    unknown = set(payload) - allowed
    if unknown:
        raise ValueError("Unknown best-team search fields: " + ", ".join(sorted(unknown)))
    fmt = payload.get("format")
    if fmt not in FORMAT_RULESET:
        raise ValueError("Choose little, great, ultra, master, or a Mega edition")
    mode = payload.get("mode", "open")
    if mode not in {"open", "owned"}:
        raise ValueError("Search mode must be open or owned")
    exclusions = payload.get("exclusions") or []
    if type(exclusions) is str:
        exclusions = [part.strip() for part in exclusions.split(",") if part.strip()]
    if type(exclusions) is not list or any(type(item) is not str or not item.strip() for item in exclusions):
        raise ValueError("Exclusions must be form IDs or names")
    finalists = payload.get("finalists", DEFAULT_FINALISTS)
    if type(finalists) is not int or not 3 <= finalists <= 5:
        raise ValueError("Finalist count must be 3, 4 or 5")
    forms = payload.get("forms")
    if forms is not None:
        if type(forms) is not list or not forms or any(type(item) is not str or not item for item in forms):
            raise ValueError("forms must be a nonempty list of exact form IDs")
        if len(set(forms)) != len(forms):
            raise ValueError("forms must be distinct")
    skip_realistic = bool(payload.get("skip_realistic", False))
    sample = payload.get("sample")
    if sample is not None:
        if type(sample) is not list or not sample:
            raise ValueError("sample must be a nonempty opponent list")
        for row in sample:
            if type(row) is not dict or type(row.get("team")) is not list or len(row["team"]) != 3:
                raise ValueError("Each sample row needs a three-member team")
    ruleset_id = payload.get("ruleset_id") or FORMAT_RULESET[fmt]
    if ruleset_id != FORMAT_RULESET[fmt]:
        raise ValueError("ruleset_id must match the selected format")
    return {
        "site_team_search": True,
        "format": fmt,
        "mode": mode,
        "exclusions": [item.strip() for item in exclusions],
        "finalists": finalists,
        "forms": forms,
        "skip_realistic": skip_realistic,
        "ruleset_id": ruleset_id,
        "sample": sample,
    }


def cache_identity(catalog, request, *, meta_sha256, roster_sha256):
    deps = dependencies(catalog)
    return {
        "kind": "site-team-search-v1",
        "search_version": SEARCH_VERSION,
        "format": request["format"],
        "ruleset_id": request["ruleset_id"],
        "mode": request["mode"],
        "exclusions": sorted({item.casefold() for item in request["exclusions"]}),
        "forms": request["forms"],
        "finalists": request["finalists"],
        "skip_realistic": request["skip_realistic"],
        "sample": request["sample"],
        "meta_sha256": meta_sha256,
        "roster_sha256": roster_sha256,
        "catalog_sha256": deps["catalog_sha256"],
        "cpm_sha256": deps["cpm_sha256"],
        "engine_sha256": deps["engine_sha256"],
    }


def stage_key(identity, stage, extra=None):
    payload = {"identity": identity, "stage": stage}
    if extra:
        payload["extra"] = extra
    return digest(payload)


def _ordinary_id(species_id):
    return species_id[:-9] if species_id.endswith("_purified") else species_id


def collapse_key(catalog, team):
    return tuple(sorted(source_species_key(catalog, _ordinary_id(member["species_id"]))
                        for member in team))


def _excluded(catalog, species_id, exclusions):
    if not exclusions:
        return False
    record = catalog.species.get(species_id) or {}
    name = str(record.get("speciesName") or species_id).casefold()
    sid = species_id.casefold()
    for raw in exclusions:
        token = raw.casefold().strip()
        if not token:
            continue
        if token == sid or token == name or token in sid or token in name:
            return True
        compact = token.replace(" ", "_").replace("-", "_")
        if compact in sid:
            return True
        if "mewtwo" in token and "mega" in token and "mewtwo" in sid and "mega" in sid:
            return True
    return False


def _modelable(catalog, species_id, rules):
    record = catalog.species[species_id]
    admitted, _ = form_admitted(record, rules["eligibility_mode"])
    if not admitted:
        return False
    if rules["league"] == "little" and not little_eligible(record):
        return False
    if is_mega_form(record) and not rules["mega_allowed"]:
        return False
    if not record.get("fastMoves") or not record.get("chargedMoves"):
        return False
    if (species_id not in SUPPORTED_ENTRY_FORMS
            and not (species_id == "smeargle" and record.get("copyAcquisition"))
            and (species_id in SPECIAL_STATE_FORMS or record.get("formChange")
                 or (record.get("extraChargedMoves") and not is_mega_form(record))
                 or record.get("nativeStatBuffs"))):
        return False
    return True


def _kit_payload(species_id, fast, charged, *, ivs=None, level=None, mega_level=None):
    payload = {"species_id": species_id, "fast_move": fast, "charged_moves": list(charged)}
    if ivs is not None:
        payload["ivs"] = list(ivs)
    if level is not None:
        payload["level"] = level
    if mega_level is not None:
        payload["mega_level"] = mega_level
    return payload


def _try_build(catalog, payload, cpms, rules, *, opponent=False):
    try:
        build = parse_build(catalog, payload)
        modeled_member(catalog, build, cpms, ruleset=rules, opponent=opponent)
        return build
    except (KeyError, ValueError, SpecialMechanicRequired, TypeError):
        return None


def screening_kits(catalog, species_id, kits, cpms, rules, specimen=None):
    """Reference kit plus elite/legacy signature kits such as Aeroblast."""
    record = catalog.species[species_id]
    options = []
    seen = set()

    def add(fast, charged, mega_level=None):
        charged = tuple(charged)
        if not fast or not charged:
            return
        payload = _kit_payload(
            species_id, fast, charged,
            ivs=None if specimen is None else specimen.get("ivs"),
            level=None if specimen is None else specimen.get("level"),
            mega_level=mega_level if mega_level is not None else (
                4 if is_mega_form(record) and "supermega" in record.get("tags", ())
                and record.get("extraChargedMoves") else None),
        )
        if specimen and specimen.get("mega_level") is not None:
            payload["mega_level"] = specimen["mega_level"]
        build = _try_build(catalog, payload, cpms, rules)
        if build is None:
            return
        marker = (build.fast_move, build.charged_moves, build.mega_level, build.ivs, build.level)
        if marker in seen:
            return
        seen.add(marker)
        options.append(build)

    reference = kits.get(species_id)
    if specimen and specimen.get("fast_move") and specimen.get("charged_moves"):
        add(specimen["fast_move"], specimen["charged_moves"], specimen.get("mega_level"))
    if reference:
        add(reference["fast_move"], reference["charged_moves"], reference.get("mega_level"))
    elite = set(record.get("eliteMoves") or ()) | set(record.get("legacyMoves") or ())
    signature = [move for move in record.get("chargedMoves") or () if move in elite]
    fast_moves = list(record.get("fastMoves") or ())
    charged = list(record.get("chargedMoves") or ())
    if reference:
        fast = reference["fast_move"] if reference["fast_move"] in fast_moves else fast_moves[0]
    else:
        fast = fast_moves[0]
    for move in signature:
        partner = next((other for other in charged if other != move), None)
        add(fast, [move] if partner is None else [move, partner])
    if not options:
        for move_set in catalog.move_sets(species_id):
            add(move_set.fast_move, move_set.charged_moves)
            if options:
                break
    return options


def all_legal_kits(catalog, species_id, cpms, rules, specimen=None):
    kits = []
    seen = set()
    mega_level = None
    record = catalog.species[species_id]
    if is_mega_form(record) and "supermega" in record.get("tags", ()) and record.get("extraChargedMoves"):
        mega_level = 4
    if specimen and specimen.get("mega_level") is not None:
        mega_level = specimen["mega_level"]
    locked = None
    if specimen and specimen.get("fast_move") and specimen.get("charged_moves") and specimen.get("lock_moves"):
        locked = [(specimen["fast_move"], tuple(specimen["charged_moves"]))]
    sources = locked or [(row.fast_move, row.charged_moves) for row in catalog.move_sets(species_id)]
    for fast, charged in sources:
        payload = _kit_payload(
            species_id, fast, charged,
            ivs=None if specimen is None else specimen.get("ivs"),
            level=None if specimen is None else specimen.get("level"),
            mega_level=mega_level,
        )
        build = _try_build(catalog, payload, cpms, rules)
        if build is None:
            continue
        marker = (build.fast_move, build.charged_moves)
        if marker in seen:
            continue
        seen.add(marker)
        kits.append(build)
    return kits


def _restore_meta(data_dir):
    if not data_dir:
        return
    try:
        from .meta_refresh import meta_status
        meta_status(data_dir)
    except (OSError, ValueError):
        return


def load_opponent_sample(fmt, data_dir=None):
    """Current opponent sample: live snapshot when present, else the bundled panel."""
    _restore_meta(data_dir)
    live_rows = None
    live_meta = None
    if data_dir and fmt != "little":
        cache = Path(data_dir) / "sync"
        if cache.is_dir():
            newest = None
            for path in cache.glob("gobattlelog-*.json"):
                try:
                    doc = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                scope = doc.get("scope") or {}
                if scope.get("league") != fmt:
                    continue
                teams = ((doc.get("data") or {}).get("teams")) or []
                if not teams:
                    continue
                stamp = path.stat().st_mtime
                if newest is None or stamp > newest[0]:
                    newest = (stamp, doc, teams)
            if newest:
                live_meta = {
                    "source": "live_gobattlelog",
                    "sha256": newest[1].get("sha256"),
                    "window_start": (newest[1].get("data") or {}).get("window_start"),
                    "window_end": (newest[1].get("data") or {}).get("window_end"),
                }
                live_rows = [{"team": row["species_ids"], "weight": row["count"]}
                             for row in newest[2]]
    if live_rows:
        rows = live_rows
        provenance = live_meta
    else:
        path = EXAMPLES / (fmt + ".json")
        rows = load_sample(path)
        provenance = {
            "source": "bundled_panel",
            "path": str(path.relative_to(EXAMPLES.parent.parent)),
            "sha256": sha256(path.read_bytes()).hexdigest(),
        }
    return rows, provenance


def build_opponent_panel(catalog, fmt, rows, kits, cpms, rules):
    panel = []
    skipped = []
    for row in rows:
        team = row["team"] if isinstance(row, dict) else row
        weight = row.get("weight", 1) if isinstance(row, dict) else 1
        builds = []
        ok = True
        for item in team:
            sid = item if isinstance(item, str) else item.get("species_id")
            if sid not in catalog.species:
                ok = False
                break
            if isinstance(item, dict) and item.get("fast_move"):
                payload = dict(item)
            else:
                kit = kits.get(sid)
                if kit is None:
                    record = catalog.species[sid]
                    if not record.get("fastMoves") or not record.get("chargedMoves"):
                        ok = False
                        break
                    kit = {"fast_move": record["fastMoves"][0],
                           "charged_moves": record["chargedMoves"][:2]}
                    if is_mega_form(record) and record.get("extraChargedMoves"):
                        kit["mega_level"] = 4
                payload = _kit_payload(sid, kit["fast_move"], kit["charged_moves"],
                                       mega_level=kit.get("mega_level"))
            build = _try_build(catalog, payload, cpms, rules, opponent=True)
            if build is None:
                ok = False
                break
            builds.append(build)
        if not ok or len(builds) != 3:
            skipped.append(team)
            continue
        try:
            parsed = parse_team(catalog, team_json(builds))
        except (ValueError, KeyError):
            skipped.append(team)
            continue
        panel.append((parsed, int(weight), team_json(parsed)))
    if not panel:
        raise ValueError("No opponent teams in the current sample could be modeled")
    return panel, skipped


def load_owned_specimens(catalog, data_dir, rules, cpms):
    csv_text = load_scans(data_dir) if data_dir else None
    if not csv_text:
        raise ValueError("Upload a Poké Genie CSV on the Trade list tab before an owned-roster search")
    projections = Projections(catalog)
    names = defaultdict(set)
    for mid, record in catalog.moves.items():
        names[record["name"].casefold()].add(mid)
        names[mid.casefold()].add(mid)

    def move_id(value):
        if not value:
            return None
        if value in catalog.moves:
            return value
        matches = names[value.casefold()]
        if len(matches) != 1:
            raise ValueError("Unresolved move name")
        return next(iter(matches))

    owned = {}
    excluded = Counter()
    for scan in read_scans(StringIO(csv_text)):
        sid = projections.identify(scan)
        if sid is None or sid not in catalog.species:
            excluded["unresolved form"] += 1
            continue
        if not _modelable(catalog, sid, rules):
            excluded["ineligible form"] += 1
            continue
        record = catalog.species[sid]
        levels = [level for level in scan.levels
                  if (stats := battle_stats(record, scan.ivs, level, cpms)).cp == scan.cp
                  and stats.hp == scan.hp]
        if len(levels) != 1:
            excluded["unresolved specimen level"] += 1
            continue
        level = levels[0]
        fast = scan.raw.get("Fast Move", "").strip()
        charge = scan.raw.get("Charge Move", "").strip()
        second = scan.raw.get("Charge Move 2", "").strip()
        specimen = {"species_id": sid, "ivs": list(scan.ivs), "level": level,
                    "scan_index": scan.index, "cp": scan.cp, "hp": scan.hp}
        try:
            if fast or charge or second:
                if not (fast and charge):
                    raise ValueError("Incomplete CSV move slots")
                specimen["fast_move"] = move_id(fast)
                specimen["charged_moves"] = [move_id(value) for value in (charge, second) if value]
                specimen["lock_moves"] = True
        except ValueError:
            excluded["unrecognized supplied kit"] += 1
            continue
        previous = owned.get(sid)
        product = scan.ivs[0] * scan.ivs[1] * scan.ivs[2]
        if previous is None or product > previous["_product"]:
            specimen["_product"] = product
            owned[sid] = specimen
    for row in owned.values():
        row.pop("_product", None)
    return owned, dict(excluded), _sha_text(csv_text)


def _progress(progress, done, total, stage, started):
    if progress is None:
        return
    elapsed = max(0.001, time.monotonic() - started)
    eta = None
    if done and total and done < total:
        eta = int(elapsed * (total - done) / done)
    label = stage if eta is None else f"{stage} · about {eta}s left"
    progress(done, total, label)


def _cached_stage(cache, key):
    if cache is None or not hasattr(cache, "get_prepared"):
        return None
    return cache.get_prepared(key)


def _store_stage(cache, key, value):
    if cache is not None and hasattr(cache, "put_prepared"):
        cache.put_prepared(key, value)


def _duel_outcome(cache, key, catalog, own, enemy, cpms, rules):
    if cache is not None:
        hit = cache.get(key)
        if isinstance(hit, dict) and isinstance(hit.get("outcome"), str) and len(hit["outcome"]) == 2:
            return hit["outcome"]
    outcome = duel(catalog, own, enemy, cpms, rules, 1)
    if cache is not None:
        cache.put(key, {"outcome": outcome})
    return outcome


def _duel_score(outcome):
    if not isinstance(outcome, str) or len(outcome) != 2:
        return 0.0
    points = {"W": 1.0, "D": 0.5, "L": 0.0, "?": 0.0}
    return (points.get(outcome[0], 0.0) + points.get(outcome[1], 0.0)) / 2


def _battle(cache, key, catalog, own, foe, policy, reply, cpms, rules, cancelled):
    cell = cached_battle_result(cache, key, max_turns=CAP) if cache is not None else None
    if cell is None:
        cell = battle_cell(catalog, own, foe, policy, reply, 0, BATTLE_CMP_TIE,
                           CAP, cpms, ruleset=rules, own_replacement="first" if policy == FAST_OWN else None,
                           cancelled=cancelled)
        validate_battle_result(cell, max_turns=CAP)
        if cache is not None:
            cache.put(key, cell)
    return cell


def _score_team(cache, identity, catalog, team, panel, policy, reply, cpms, rules,
                cancelled, progress, started, stage, done_base, total_base):
    wins = ties = unresolved = 0
    total_weight = sum(weight for _, weight, _ in panel)
    own = team_json(team)
    for index, (foe, weight, foe_json) in enumerate(panel):
        check_cancelled(cancelled)
        key = digest(["site-battle", identity["engine_sha256"], identity["catalog_sha256"],
                      identity["ruleset_id"], policy, reply, own, foe_json])
        cell = _battle(cache, key, catalog, team, foe, policy, reply, cpms, rules, cancelled)
        utility = cell.get("utility")
        if utility is None:
            unresolved += weight
        else:
            wins += weight * (utility == 1)
            ties += weight * (utility == 0.5)
        _progress(progress, done_base + index + 1, total_base, stage, started)
    decided = total_weight - unresolved
    score = ((wins + ties / 2) / total_weight) if total_weight else 0.0
    return {
        "wins": wins, "ties": ties, "losses": decided - wins - ties,
        "unresolved": unresolved, "weight": total_weight,
        "score": score, "win_pct": 100 * score,
    }


def _legal_trio(catalog, builds, rules):
    if len({source_species_key(catalog, build.species_id) for build in builds}) < 3:
        return False
    if sum(is_mega_form(catalog.species[build.species_id]) for build in builds) > 1:
        return False
    if sum((build.level or 0) > 50 for build in builds) > 1:
        return False
    return True


def _best_order(catalog, members, lead_scores):
    ordered = sorted(members, key=lambda build: (-lead_scores.get(build.species_id, 0), build.species_id))
    return tuple(ordered)


def _save_latest(data_dir, request, report):
    if not data_dir:
        return
    store = open_shared_store(data_dir)
    try:
        current = store.get(LATEST_KEY) or {"schema_version": 1, "results": {}}
        results = dict(current.get("results") or {})
        slot = request["format"] + ":" + request["mode"]
        results[slot] = report
        store.put(LATEST_KEY, {"schema_version": 1, "results": results})
    finally:
        store.close()


def latest_results(data_dir, fmt=None, mode=None):
    store = open_shared_store(data_dir)
    try:
        current = store.get(LATEST_KEY) or {"schema_version": 1, "results": {}}
    finally:
        store.close()
    results = current.get("results") or {}
    if fmt and mode:
        return results.get(fmt + ":" + mode)
    return {"schema_version": 1, "results": results}


def _ownership_overlay(team, owned):
    rows = []
    for member in team:
        sid = member["species_id"]
        specimen = owned.get(sid) or owned.get(_ordinary_id(sid))
        if specimen is None and sid.endswith("_purified"):
            specimen = owned.get(sid)
        if specimen is None:
            rows.append({"species_id": sid, "owned": False, "status": "needs_build"})
        else:
            rows.append({
                "species_id": sid, "owned": True, "status": "owned",
                "ivs": specimen.get("ivs"), "level": specimen.get("level"),
                "cp": specimen.get("cp"), "scan_index": specimen.get("scan_index"),
            })
    return rows


def _decorate_member(catalog, member):
    record = catalog.species[member["species_id"]]
    elite = set(record.get("eliteMoves") or ())
    legacy = set(record.get("legacyMoves") or ())
    marked = []
    for move in [member["fast_move"], *member["charged_moves"]]:
        marked.append(move + ("*" if move in elite or move in legacy else ""))
    return {
        **member,
        "name": record.get("speciesName") or member["species_id"],
        "marked_moves": marked,
        "elite_or_legacy": [move for move in [member["fast_move"], *member["charged_moves"]]
                            if move in elite or move in legacy],
    }


def run_search(catalog, request, *, cache=None, data_dir=None, progress=None, cancelled=None):
    request = normalize_request(request)
    started = time.monotonic()
    rules = ruleset_preflight(
        {"format_id": FORMAT_LABEL[request["format"]], "ruleset_id": request["ruleset_id"]},
        catalog=catalog)
    cpms = load_reference_cpm()
    kits = reference_kits(LEAGUE_FOR_KITS[request["format"]])
    if request.get("sample"):
        sample_rows = request["sample"]
        sample_meta = {"source": "caller_sample", "sha256": digest(sample_rows)}
    else:
        sample_rows, sample_meta = load_opponent_sample(request["format"], data_dir)
    meta_sha256 = digest({"sample": sample_rows, "provenance": sample_meta})
    owned = {}
    roster_sha256 = "open"
    owned_excluded = {}
    if request["mode"] == "owned" or data_dir:
        try:
            owned, owned_excluded, roster_sha256 = load_owned_specimens(
                catalog, data_dir, rules, cpms)
        except ValueError:
            if request["mode"] == "owned":
                raise
            owned, owned_excluded, roster_sha256 = {}, {}, "open"
    if request["mode"] == "open":
        roster_key = "open"
    else:
        roster_key = roster_sha256
    identity = cache_identity(catalog, request, meta_sha256=meta_sha256, roster_sha256=roster_key)
    result_key = stage_key(identity, "result")
    cached_result = _cached_stage(cache, result_key)
    if cached_result is not None:
        _progress(progress, 1, 1, "Loaded cached result", started)
        _save_latest(data_dir, request, cached_result)
        return cached_result

    panel_key = stage_key({k: identity[k] for k in (
        "kind", "search_version", "format", "ruleset_id", "meta_sha256",
        "catalog_sha256", "cpm_sha256", "engine_sha256")}, "panel")
    cached_panel = _cached_stage(cache, panel_key)
    if cached_panel is None:
        panel, skipped = build_opponent_panel(
            catalog, request["format"], sample_rows, kits, cpms, rules)
        _store_stage(cache, panel_key, {
            "panel": [{"team": team, "weight": weight} for _, weight, team in panel],
            "skipped": skipped, "provenance": sample_meta,
        })
    else:
        panel = [(parse_team(catalog, row["team"]), row["weight"], row["team"])
                 for row in cached_panel["panel"]]
        skipped = cached_panel.get("skipped") or []
        sample_meta = cached_panel.get("provenance") or sample_meta

    prefix = sorted(panel, key=lambda row: (-row[1], row[2][0]["species_id"]))[:PREFIX_OPPONENTS]
    opponent_builds = []
    seen_foes = set()
    for foe, _, _ in panel:
        for member in foe:
            marker = (member.species_id, member.fast_move, member.charged_moves)
            if marker not in seen_foes:
                seen_foes.add(marker)
                opponent_builds.append(member)

    # Stage: eligible pool
    if request["forms"]:
        candidates = list(request["forms"])
    elif request["mode"] == "owned":
        candidates = sorted(owned)
    else:
        candidates = sorted(catalog.species)
    eligible = []
    skipped_forms = []
    for sid in candidates:
        if sid not in catalog.species:
            skipped_forms.append({"species_id": sid, "reason": "unknown_form"})
            continue
        if _excluded(catalog, sid, request["exclusions"]):
            skipped_forms.append({"species_id": sid, "reason": "excluded"})
            continue
        if not _modelable(catalog, sid, rules):
            skipped_forms.append({"species_id": sid, "reason": "ineligible_or_unmodelable"})
            continue
        specimen = owned.get(sid) if request["mode"] == "owned" else None
        kits_for_form = screening_kits(catalog, sid, kits, cpms, rules, specimen)
        if not kits_for_form:
            skipped_forms.append({"species_id": sid, "reason": "no_legal_build"})
            continue
        eligible.append((sid, kits_for_form, specimen))

    if len(eligible) < 3:
        raise ValueError("Need at least three eligible forms after exclusions and roster filters")

    # Stage: kit/duel screen
    duel_key = stage_key(identity, "duel_screen")
    duel_stage = _cached_stage(cache, duel_key)
    if duel_stage is None:
        screened = []
        total = len(eligible)
        for index, (sid, form_kits, specimen) in enumerate(eligible):
            check_cancelled(cancelled)
            best = None
            for build in form_kits:
                wins = 0.0
                losses_to = []
                for enemy in opponent_builds:
                    key = digest(["site-duel", identity["engine_sha256"], identity["catalog_sha256"],
                                  identity["ruleset_id"], build.json(), enemy.json()])
                    outcome = _duel_outcome(cache, key, catalog, build, enemy, cpms, rules)
                    score = _duel_score(outcome)
                    wins += score
                    if score < 0.5:
                        losses_to.append(enemy.species_id)
                row = {
                    "species_id": sid, "build": build.json(), "specimen": specimen,
                    "duel_score": wins / max(1, len(opponent_builds)),
                    "losses_to": sorted(set(losses_to)),
                    "kits_screened": [item.json() for item in form_kits],
                }
                if best is None or row["duel_score"] > best["duel_score"]:
                    best = row
            screened.append(best)
            _progress(progress, index + 1, total, "Kit and duel screen", started)
        screened.sort(key=lambda row: (-row["duel_score"], row["species_id"]))
        duel_stage = {"screened": screened, "eligible_forms": len(eligible)}
        _store_stage(cache, duel_key, duel_stage)
    else:
        screened = duel_stage["screened"]
        _progress(progress, 1, 1, "Kit and duel screen cached", started)

    sample_forms = {member.species_id for foe, _, _ in panel for member in foe}
    selected = []
    selected_ids = set()
    for row in screened:
        if row["species_id"] in sample_forms and row["species_id"] not in selected_ids:
            selected.append(row)
            selected_ids.add(row["species_id"])
    for row in screened:
        if len(selected) >= max(OPEN_POOL_KEEP, len(sample_forms) + 6) and request["mode"] == "open" and not request["forms"]:
            break
        if row["species_id"] not in selected_ids:
            selected.append(row)
            selected_ids.add(row["species_id"])
    if request["mode"] == "owned" or request["forms"]:
        selected = list(screened)
        selected_ids = {row["species_id"] for row in selected}
    # Hole fillers: forms that beat leads the current pool loses to.
    pool_losses = set()
    for row in selected:
        pool_losses.update(row.get("losses_to") or [])
    for row in screened:
        if row["species_id"] in selected_ids:
            continue
        beats = [sid for sid in pool_losses if sid not in (row.get("losses_to") or [])]
        if beats:
            selected.append(row)
            selected_ids.add(row["species_id"])
        if len(selected) >= OPEN_POOL_KEEP + 4 and request["mode"] == "open" and not request["forms"]:
            break

    builds = {row["species_id"]: parse_build(catalog, row["build"]) for row in selected}
    lead_scores = {row["species_id"]: row["duel_score"] for row in selected}

    # Stage: pair scores
    pair_key = stage_key(identity, "pair_scores", extra=sorted(builds))
    pair_stage = _cached_stage(cache, pair_key)
    if pair_stage is None:
        pairs = []
        members = list(builds.values())
        total = max(1, len(members) * (len(members) - 1) // 2)
        done = 0
        for left, right in combinations(members, 2):
            check_cancelled(cancelled)
            if source_species_key(catalog, left.species_id) == source_species_key(catalog, right.species_id):
                continue
            cover = 0.0
            for enemy in opponent_builds:
                left_score = _duel_score(_duel_outcome(
                    cache, digest(["site-duel", identity["engine_sha256"], identity["catalog_sha256"],
                                   identity["ruleset_id"], left.json(), enemy.json()]),
                    catalog, left, enemy, cpms, rules))
                right_score = _duel_score(_duel_outcome(
                    cache, digest(["site-duel", identity["engine_sha256"], identity["catalog_sha256"],
                                   identity["ruleset_id"], right.json(), enemy.json()]),
                    catalog, right, enemy, cpms, rules))
                cover += max(left_score, right_score)
            pairs.append({
                "pair": [left.species_id, right.species_id],
                "score": cover / max(1, len(opponent_builds)),
            })
            done += 1
            _progress(progress, done, total, "Pair scores", started)
        pairs.sort(key=lambda row: (-row["score"], row["pair"]))
        pair_stage = {"pairs": pairs}
        _store_stage(cache, pair_key, pair_stage)
    else:
        pairs = pair_stage["pairs"]
        _progress(progress, 1, 1, "Pair scores cached", started)

    # Stage: trio scores
    trio_key = stage_key(identity, "trio_scores", extra=sorted(builds))
    trio_stage = _cached_stage(cache, trio_key)
    if trio_stage is None:
        candidates_trio = []
        pool_builds = list(builds.values())
        screened_trios = []
        total_trios = 0
        for trio in combinations(pool_builds, 3):
            if _legal_trio(catalog, trio, rules):
                total_trios += 1
        done = 0
        for trio in combinations(pool_builds, 3):
            if not _legal_trio(catalog, trio, rules):
                continue
            check_cancelled(cancelled)
            order = _best_order(catalog, trio, lead_scores)
            scored = _score_team(
                cache, identity, catalog, order, prefix, FAST_OWN, FAST_OPP, cpms, rules,
                cancelled, None, started, "Trio screen", done, max(1, total_trios))
            screened_trios.append({"team": team_json(order), "prefix": scored})
            done += 1
            _progress(progress, done, max(1, total_trios), "Trio screen", started)
        screened_trios.sort(key=lambda row: (-row["prefix"]["score"], -row["prefix"]["wins"],
                                             [m["species_id"] for m in row["team"]]))
        finalists_screen = screened_trios[:TRIO_SCREEN_KEEP]
        ranked = []
        total = len(finalists_screen) * 6
        done = 0
        for row in finalists_screen:
            members = [parse_build(catalog, item) for item in row["team"]]
            best = None
            for order in permutations(members):
                if not _legal_trio(catalog, order, rules):
                    continue
                scored = _score_team(
                    cache, identity, catalog, order, panel, FAST_OWN, FAST_OPP, cpms, rules,
                    cancelled, None, started, "Full-panel trio scores", done, max(1, total))
                done += 1
                _progress(progress, done, max(1, total), "Full-panel trio scores", started)
                candidate = {"team": team_json(order), "fast_panel": scored}
                if best is None or (scored["score"], scored["wins"]) > (best["fast_panel"]["score"], best["fast_panel"]["wins"]):
                    best = candidate
            if best:
                ranked.append(best)
        ranked.sort(key=lambda row: (-row["fast_panel"]["score"], -row["fast_panel"]["wins"],
                                     [m["species_id"] for m in row["team"]]))
        trio_stage = {"screened_trios": len(screened_trios), "ranked": ranked[:FULL_PANEL_KEEP]}
        _store_stage(cache, trio_key, trio_stage)
    else:
        ranked = trio_stage["ranked"]
        _progress(progress, 1, 1, "Trio scores cached", started)

    # Stage: moveset expansion
    move_key = stage_key(identity, "moveset_expansion",
                         extra=[row["team"] for row in ranked[:MOVESET_TRIOS]])
    move_stage = _cached_stage(cache, move_key)
    if move_stage is None:
        expanded = []
        parents = ranked[:MOVESET_TRIOS]
        total = max(1, len(parents))
        for index, row in enumerate(parents):
            check_cancelled(cancelled)
            members = []
            for slot, member in enumerate(row["team"]):
                specimen = owned.get(member["species_id"]) if request["mode"] == "owned" else None
                legal = all_legal_kits(catalog, member["species_id"], cpms, rules, specimen)
                scored_kits = []
                for build in legal:
                    wins = 0.0
                    for enemy in opponent_builds:
                        key = digest(["site-duel", identity["engine_sha256"], identity["catalog_sha256"],
                                      identity["ruleset_id"], build.json(), enemy.json()])
                        wins += _duel_score(_duel_outcome(cache, key, catalog, build, enemy, cpms, rules))
                    scored_kits.append((wins, build))
                scored_kits.sort(key=lambda item: (-item[0], item[1].fast_move, item[1].charged_moves))
                keep = [item[1] for item in scored_kits[:KITS_PER_MEMBER]]
                # Always keep elite/legacy signature kits.
                for _, build in scored_kits:
                    elite = set(catalog.species[build.species_id].get("eliteMoves") or ()) | set(
                        catalog.species[build.species_id].get("legacyMoves") or ())
                    if elite.intersection((build.fast_move, *build.charged_moves)) and build not in keep:
                        keep.append(build)
                        break
                if not keep:
                    keep = [parse_build(catalog, member)]
                members.append(keep)
            best = row
            best_combo = None
            for combo in _kit_product(members):
                if not _legal_trio(catalog, combo, rules):
                    continue
                order = _best_order(catalog, combo, lead_scores)
                scored = _score_team(
                    cache, identity, catalog, order, prefix, FAST_OWN, FAST_OPP, cpms, rules,
                    cancelled, None, started, "Moveset expansion", 0, 1)
                if best_combo is None or (scored["score"], scored["wins"]) > (
                        best_combo[1]["score"], best_combo[1]["wins"]):
                    best_combo = (combo, scored)
            if best_combo is not None:
                for order in permutations(best_combo[0]):
                    scored = _score_team(
                        cache, identity, catalog, order, panel, FAST_OWN, FAST_OPP, cpms, rules,
                        cancelled, None, started, "Moveset expansion", 0, 1)
                    candidate = {"team": team_json(order), "fast_panel": scored}
                    if (scored["score"], scored["wins"]) > (best["fast_panel"]["score"], best["fast_panel"]["wins"]):
                        best = candidate
            expanded.append(best)
            _progress(progress, index + 1, total, "Moveset expansion", started)
        expanded.sort(key=lambda row: (-row["fast_panel"]["score"], -row["fast_panel"]["wins"],
                                       [m["species_id"] for m in row["team"]]))
        # Keep unexpanded full-panel teams that still beat expanded ones.
        combined = expanded + [row for row in ranked if row not in expanded]
        combined.sort(key=lambda row: (-row["fast_panel"]["score"], -row["fast_panel"]["wins"],
                                       [m["species_id"] for m in row["team"]]))
        move_stage = {"ranked": combined}
        _store_stage(cache, move_key, move_stage)
    else:
        combined = move_stage["ranked"]
        _progress(progress, 1, 1, "Moveset expansion cached", started)

    collapsed = []
    seen_collapse = set()
    for row in combined:
        key = collapse_key(catalog, row["team"])
        if key in seen_collapse:
            continue
        seen_collapse.add(key)
        collapsed.append(row)

    finalists = collapsed[:request["finalists"]]
    realistic_rows = []
    if not request["skip_realistic"]:
        real_key = stage_key(identity, "finalist_realistic",
                             extra=[row["team"] for row in finalists])
        real_stage = _cached_stage(cache, real_key)
        if real_stage is None:
            total = max(1, len(finalists))
            for index, row in enumerate(finalists):
                check_cancelled(cancelled)
                team = parse_team(catalog, row["team"])
                scored = _score_team(
                    cache, identity, catalog, team, panel, REALISTIC_OWN, REALISTIC_OPP,
                    cpms, rules, cancelled, progress, started,
                    "Realistic finalist scores", index, total)
                realistic_rows.append({**row, "realistic_panel": scored})
                _progress(progress, index + 1, total, "Realistic finalist scores", started)
            real_stage = {"finalists": realistic_rows}
            _store_stage(cache, real_key, real_stage)
        else:
            realistic_rows = real_stage["finalists"]
            _progress(progress, 1, 1, "Realistic finalist scores cached", started)
    else:
        realistic_rows = [{**row, "realistic_panel": None} for row in finalists]

    results = []
    scenarios = [{"id": "opp-" + str(i), "team": team} for i, (_, _, team) in enumerate(panel[:12])]
    for rank, row in enumerate(realistic_rows, start=1):
        team = [_decorate_member(catalog, member) for member in row["team"]]
        exceptions = []
        try:
            exceptions = switch_exceptions(
                catalog, row["team"], scenarios,
                ruleset_id=request["ruleset_id"],
                format_id=FORMAT_LABEL[request["format"]],
                own_policy=FAST_OWN, opponent_policy=FAST_OPP).get("exceptions") or []
        except (ValueError, KeyError, SpecialMechanicRequired):
            exceptions = []
        results.append({
            "rank": rank,
            "lead": team[0]["species_id"],
            "team": team,
            "fast_panel": row["fast_panel"],
            "realistic_panel": row.get("realistic_panel"),
            "fast_policy": FAST_OWN,
            "realistic_policy": None if request["skip_realistic"] else REALISTIC_OWN,
            "switch_exceptions": exceptions,
            "ownership": _ownership_overlay(row["team"], owned),
        })

    report = {
        "status": "complete",
        "kind": "site_team_search",
        "request": request,
        "identity": identity,
        "sample": sample_meta,
        "opponents": len(panel),
        "sample_weight": sum(weight for _, weight, _ in panel),
        "skipped_opponent_teams": len(skipped),
        "eligible_forms_screened": duel_stage["eligible_forms"],
        "pool_forms": [row["species_id"] for row in selected],
        "pool_note": (
            "Every eligible released form entered the kit/duel screen. "
            "Trio search used the screened pool, opponent-sample forms and hole-fillers."
        ),
        "fast_policy": FAST_OWN,
        "fast_opponent_policy": FAST_OPP,
        "realistic_policy": None if request["skip_realistic"] else REALISTIC_OWN,
        "realistic_label": "realistic whole-battle policy on finalists only",
        "fast_label": "fast full-panel policy used for ranking",
        "owned_excluded": owned_excluded,
        "skipped_forms": skipped_forms[:80],
        "results": results,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "score_note": (
            "Win % is the weighted panel score under the named policy. "
            "It is a modeled result, not a ladder win rate."
        ),
    }
    _store_stage(cache, result_key, report)
    _save_latest(data_dir, request, report)
    _progress(progress, 1, 1, "Search complete", started)
    return report


def _kit_product(groups):
    if not groups:
        yield ()
        return
    for head in groups[0]:
        for tail in _kit_product(groups[1:]):
            yield (head, *tail)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Cached WinCon best-team search")
    parser.add_argument("--format", required=True, choices=sorted(FORMAT_RULESET))
    parser.add_argument("--mode", choices=("open", "owned"), default="open")
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--finalists", type=int, default=DEFAULT_FINALISTS)
    parser.add_argument("--forms", help="Comma-separated exact form IDs for a restricted pool")
    parser.add_argument("--skip-realistic", action="store_true")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--catalog-season", default="daydream-destinations")
    args = parser.parse_args(argv)
    catalog = Catalog.pinned(season=args.catalog_season)
    request = {
        "site_team_search": True,
        "format": args.format,
        "mode": args.mode,
        "exclusions": args.exclude,
        "finalists": args.finalists,
        "skip_realistic": args.skip_realistic,
    }
    if args.forms:
        request["forms"] = [item.strip() for item in args.forms.split(",") if item.strip()]
    data_dir = args.data_dir
    if data_dir is None:
        data_dir = Path.home() / ".local/share/countercurrent"
    data_dir.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()

    last = {"stage": None, "done": -1}

    def progress(done, total, stage=None):
        label = stage or "working"
        if label == last["stage"] and done != total and done % 25:
            return
        last["stage"], last["done"] = label, done
        print(f"{label} {done}/{total}", flush=True)

    with open_experiment_cache(data_dir) as cache:
        report = run_search(catalog, request, cache=cache, data_dir=data_dir, progress=progress)
    report["cli_elapsed_seconds"] = round(time.monotonic() - started, 3)
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
