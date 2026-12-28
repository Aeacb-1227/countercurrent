"""Meta-resilient 2-Pokémon cores and 1-slot flex swaps.

Scores use the existing native 3v3 ``battle_cell`` path and lead-duel screen.
Utilities are experimental model outcomes on a declared opponent panel, not
ladder win probabilities. Unlisted roster members stay unknown, never unowned.
"""
from __future__ import annotations

from collections import Counter
from itertools import combinations
import json

from research_engine.battle_state_core import SpecialMechanicRequired, type_effectiveness

from .battle_log_diagnostics import diagnose_log, display_name, observed_distribution
from .box import CAP, FORMATS, POLICY, REPLY, SEASON, reference_kits
from .experiment_cache import digest
from .box_query import EXAMPLES
from .catalog import Catalog, load_reference_cpm
from .experiments import BATTLE_CMP_TIE, battle_cell, parse_build, parse_team, team_json
from .lead_duel import duel
from .moveset_dominance import prune_movesets, static_panel_score
from .pasted_battle_log import ForgivingNames
from .pokegenie_storage import Projections, read_scans
from .rulesets import is_mega_form, little_eligible, require_format_forms, require_released, ruleset_preflight
from .team_discovery import diversify_species, lead_permutations, select_role_kits


MAX_PANEL = 6
MAX_CANDIDATES = 8
MAX_CORE_POOL = 6
SPIKES = (0.05, 0.10)


def _format_id(value):
    if value in FORMATS:
        return value
    aliases = {
        "great league": "great", "gl": "great", "great-league": "great",
        "ultra league": "ultra", "ul": "ultra",
        "master league": "master", "ml": "master",
        "little": "little", "little cup": "little",
        "great-mega": "great-mega", "mega": "great-mega",
        "ultra-mega": "ultra-mega", "ultra league mega": "ultra-mega",
        "master-mega": "master-mega", "master league mega": "master-mega",
    }
    key = (value or "great").strip().casefold()
    if key in FORMATS:
        return key
    if key in aliases:
        return aliases[key]
    raise ValueError("Choose a supported format: " + ", ".join(FORMATS))


def _rules(fmt, catalog):
    return ruleset_preflight(dict(format_id=fmt, ruleset_id=FORMATS[fmt]), catalog=catalog)


def _kit_for(catalog, sid, kits):
    kit = kits.get(sid)
    if kit:
        try:
            return parse_build(catalog, kit if "species_id" in kit else dict(kit, species_id=sid))
        except (ValueError, KeyError, TypeError):
            kit = None
    moves = catalog.move_sets(sid)
    if not moves:
        raise ValueError(f"No legal moveset for {sid}")
    move_set = moves[0]
    return parse_build(catalog, dict(species_id=sid, fast_move=move_set.fast_move,
                                     charged_moves=list(move_set.charged_moves)))


def kit_basis(catalog, sid, kits):
    kit = kits.get(sid)
    if kit:
        try:
            parse_build(catalog, kit if "species_id" in kit else dict(kit, species_id=sid))
            return "reference_kit"
        except (ValueError, KeyError, TypeError):
            pass
    return "first_source_moveset"


def resolve_species(token, names):
    if token in names.ids:
        return token
    found = names.resolve(token)
    if not found:
        raise ValueError(f"Unresolved species or form: {token}")
    return found


def parse_roster_tokens(roster, catalog, names):
    """Return confirmed owned form IDs. Unlisted stays unknown."""
    if roster is None or roster == "":
        return None
    if isinstance(roster, dict):
        ids = []
        for flag in roster.get("flags") or []:
            if flag.get("ownership_state") == "owned_confirmed" and flag.get("species_id"):
                ids.append(resolve_species(flag["species_id"], names))
        for specimen in roster.get("specimens") or []:
            if specimen.get("species_id"):
                ids.append(resolve_species(specimen["species_id"], names))
        if not ids:
            raise ValueError("Roster object has no confirmed owned forms")
        return tuple(dict.fromkeys(ids))
    if isinstance(roster, (list, tuple)):
        return tuple(dict.fromkeys(resolve_species(item, names) for item in roster))
    if not isinstance(roster, str):
        raise ValueError("Roster must be a list, object, CSV text or comma-separated names")
    text = roster.strip()
    if not text:
        return None
    if text[:1] in {"{", "["}:
        return parse_roster_tokens(json.loads(text), catalog, names)
    if "Pokemon" in text.splitlines()[0] and "CP" in text.splitlines()[0]:
        from io import StringIO
        scans = list(read_scans(StringIO(text)))
        projections = Projections(catalog)
        ids = []
        for scan in scans:
            sid = projections.identify(scan)
            if sid:
                ids.append(sid)
        if not ids:
            raise ValueError("Poké Genie export contained no resolvable forms")
        return tuple(dict.fromkeys(ids))
    parts = [part.strip() for part in text.replace("|", ",").split(",") if part.strip()]
    return tuple(dict.fromkeys(resolve_species(part, names) for part in parts))


def _league_panel(fmt):
    path = EXAMPLES / (fmt + ".json")
    if not path.is_file():
        raise ValueError(f"No league example panel for {fmt}")
    rows = json.loads(path.read_text())
    if isinstance(rows, dict):
        rows = rows.get("teams") or []
    return rows


def _panel_from_observed(observed, names):
    rows = []
    for item in (observed or {}).get("teams") or []:
        team = item.get("team") or item
        if not isinstance(team, (list, tuple)) or len(team) != 3:
            continue
        try:
            ids = [resolve_species(slot, names) for slot in team]
        except ValueError:
            continue
        rows.append({"team": ids, "weight": int(item.get("count") or item.get("weight") or 1)})
    return rows


def build_panel(catalog, names, kits, rules, cpms, *, fmt, observed=None, meta_mode="blend",
                max_panel=MAX_PANEL):
    league_rows = _league_panel(fmt)
    log_rows = _panel_from_observed(observed, names)
    if meta_mode == "log":
        raw = log_rows or league_rows
        source = "pasted_log" if log_rows else "league_example_fallback"
    elif meta_mode == "league":
        raw = league_rows
        source = "league_example"
    else:
        raw = [*log_rows, *league_rows] if log_rows else league_rows
        source = "blended_log_and_league" if log_rows else "league_example"
    prepared = []
    skipped = []
    for row in raw:
        team = row["team"] if isinstance(row, dict) else row
        weight = row.get("weight", 1) if isinstance(row, dict) else 1
        try:
            builds = []
            for item in team:
                sid = item if isinstance(item, str) else item.get("species_id")
                sid = resolve_species(sid, names)
                require_released(catalog, [sid], rules["eligibility_mode"], context="Flex panel")
                require_format_forms(catalog, [sid], rules, context="Flex panel")
                builds.append(_kit_for(catalog, sid, kits) if isinstance(item, str) or "fast_move" not in item
                              else parse_build(catalog, item))
            parsed = parse_team(catalog, [build.json() for build in builds])
            prepared.append((parsed, int(weight)))
        except (ValueError, SpecialMechanicRequired, KeyError, TypeError) as exc:
            skipped.append(str(exc))
    merged = {}
    for team, weight in prepared:
        merged[team] = merged.get(team, 0) + weight
    ranked = sorted(merged.items(), key=lambda item: (-item[1], tuple(b.species_id for b in item[0])))
    panel = ranked[:max_panel]
    if not panel:
        raise ValueError("No modelable opponent teams for this format")
    return panel, {"source": source, "teams": len(panel), "skipped": skipped[:12],
                   "disclosed_limit": max_panel}


class BattleBook:
    def __init__(self, catalog, cpms, rules):
        self.catalog = catalog
        self.cpms = cpms
        self.rules = rules
        self.cache = {}

    def utility(self, own, opponent):
        key = digest([team_json(own), team_json(opponent),
                      self.rules["ruleset_id"], self.rules.get("eligibility_mode")])
        if key not in self.cache:
            cell = battle_cell(self.catalog, own, opponent, POLICY, REPLY, 0, BATTLE_CMP_TIE,
                               CAP, self.cpms, ruleset=self.rules, own_replacement="first")
            self.cache[key] = cell
        cell = self.cache[key]
        if cell.get("utility") is None:
            return None
        return float(cell["utility"])

    def weighted(self, own, panel, weights=None):
        total = 0.0
        mass = 0.0
        rows = []
        unresolved = 0
        for index, (opponent, weight) in enumerate(panel):
            w = weights[index] if weights is not None else weight
            util = self.utility(own, opponent)
            rows.append({"opponent": [b.species_id for b in opponent], "weight": w,
                         "utility": util, "unresolved": util is None})
            if util is None:
                unresolved += 1
                continue
            total += util * w
            mass += w
        rate = (total / mass) if mass else None
        return rate, rows


def _species_mass(panel):
    mass = Counter()
    lead_mass = Counter()
    for team, weight in panel:
        lead_mass[team[0].species_id] += weight
        for member in team:
            mass[member.species_id] += weight
    return mass, lead_mass


def perturb_weights(panel, *, species=None, lead=None, spike=0.10):
    weights = []
    for team, weight in panel:
        bump = 1.0
        ids = [member.species_id for member in team]
        if species and species in ids:
            bump += spike
        if lead and team[0].species_id == lead:
            bump += spike
        weights.append(weight * bump)
    return weights


def perturbation_scenarios(panel):
    mass, lead_mass = _species_mass(panel)
    top_species = [sid for sid, _ in mass.most_common(3)]
    top_lead = lead_mass.most_common(1)[0][0] if lead_mass else None
    scenarios = [{"id": "baseline", "weights": [weight for _, weight in panel], "spike": 0.0}]
    for sid in top_species:
        for spike in SPIKES:
            scenarios.append({
                "id": f"species_{sid}_plus_{int(spike * 100)}",
                "species": sid, "spike": spike,
                "weights": perturb_weights(panel, species=sid, spike=spike),
            })
    if top_lead:
        scenarios.append({
            "id": f"lead_{top_lead}_plus_10",
            "lead": top_lead, "spike": 0.10,
            "weights": perturb_weights(panel, lead=top_lead, spike=0.10),
        })
    return scenarios, top_species, top_lead


def roster_specimen_builds(roster, catalog, names):
    """Exact own-team builds from roster specimens. Missing moves stay unused."""
    builds = {}
    if not isinstance(roster, dict):
        return builds
    for specimen in roster.get("specimens") or []:
        sid = specimen.get("species_id")
        if not sid or not specimen.get("fast_move") or not specimen.get("charged_moves"):
            continue
        raw = {
            "species_id": resolve_species(sid, names),
            "fast_move": specimen["fast_move"],
            "charged_moves": list(specimen["charged_moves"]),
        }
        if specimen.get("ivs") is not None:
            raw["ivs"] = list(specimen["ivs"])
        if specimen.get("level") is not None:
            raw["level"] = specimen["level"]
        parsed = parse_build(catalog, raw)
        previous = builds.get(parsed.species_id)
        if previous is not None and previous != parsed:
            raise ValueError(
                "Roster has conflicting specimens for " + parsed.species_id +
                "; supply one exact build per form")
        builds[parsed.species_id] = parsed
    return builds


def _team_builds(catalog, names, kits, members, specimen_builds=None):
    specimen_builds = specimen_builds or {}
    rows = []
    for member in members:
        sid = resolve_species(member, names)
        if sid in specimen_builds:
            rows.append(specimen_builds[sid].json())
        else:
            rows.append(_kit_for(catalog, sid, kits).json())
    return parse_team(catalog, rows)


def score_team_resilience(book, team, panel):
    scenarios, top_species, top_lead = perturbation_scenarios(panel)
    scored = []
    for scenario in scenarios:
        rate, rows = book.weighted(team, panel, scenario["weights"])
        scored.append({"id": scenario["id"], "utility": rate, "spike": scenario.get("spike", 0.0),
                       "species": scenario.get("species"), "lead": scenario.get("lead")})
    resolved = [row["utility"] for row in scored if row["utility"] is not None]
    baseline = scored[0]["utility"]
    worst = min(resolved) if resolved else None
    downside = ((baseline + worst) / 2) if baseline is not None and worst is not None else None
    return {
        "baseline_utility": baseline,
        "worst_case_utility": worst,
        "downside_resilient_utility": downside,
        "resolved_scenario_count": len(resolved),
        "unresolved_scenario_count": len(scored) - len(resolved),
        "scenarios": scored,
        "top_meta_species": top_species,
        "top_meta_lead": top_lead,
        "utility_is_ladder_win_rate": False,
    }


def core_breaker_exposure(catalog, names, kits, rules, cpms, core, panel):
    members = [_kit_for(catalog, resolve_species(member, names), kits) for member in core]
    seen = []
    shared = []
    mass, _ = _species_mass(panel)
    for sid, weight in mass.most_common():
        enemy = _kit_for(catalog, sid, kits)
        outcomes = []
        for member in members:
            try:
                outcomes.append(duel(catalog, member, enemy, cpms, rules, 1))
            except (ValueError, SpecialMechanicRequired):
                outcomes.append("??")
        row = {"species": sid, "weight": weight, "lead_duels": outcomes,
               "beats_both": all(outcome == "LL" for outcome in outcomes)}
        seen.append(row)
        if row["beats_both"]:
            shared.append(row)
    return {"shared_core_breakers": shared, "screened": seen[:16],
            "shared_core_breaker_count": len(shared),
            "note": "Lead-duel LL means both CMP branches lost; this is a screen, not a 3v3 result."}


def _candidate_pool(core, *, roster, candidates, panel, flex=None, limit=MAX_CANDIDATES):
    blocked = set(core)
    pool = []
    source = "declared_candidates"
    if candidates:
        pool = [sid for sid in candidates if sid not in blocked]
        source = "declared_candidates"
    elif roster:
        pool = [sid for sid in roster if sid not in blocked]
        source = "supplied_roster"
    else:
        seen = []
        for team, _ in panel:
            for member in team:
                if member.species_id not in blocked and member.species_id not in seen:
                    seen.append(member.species_id)
        if flex and flex not in blocked and flex not in seen:
            seen.insert(0, flex)
        pool = seen
        source = "observed_or_league_panel_species_not_global_discovery"
    if flex and flex not in pool and flex not in blocked:
        pool.insert(0, flex)
    return pool[:limit], source


HOLE_FILL_DUEL_BUDGET = 240
HOLE_FILL_BREAKERS = 6


def _eligible_ids(catalog, rules):
    ids = []
    for sid, pokemon in catalog.species.items():
        if pokemon.get("released") is not True:
            continue
        if is_mega_form(pokemon) and not rules.get("mega_allowed"):
            continue
        if rules.get("league") == "little" and not little_eligible(pokemon):
            continue
        ids.append(sid)
    return ids


def _role_movesets(catalog, sid, kits, specimen):
    """Default kit plus fast-move alternates. A roster specimen stays locked."""
    if specimen is not None:
        return (specimen,)
    sets = catalog.move_sets(sid)
    kept, _removed = prune_movesets(sets, catalog.moves)
    if not kept:
        return ()
    reference = kits.get(sid)
    default_key = None
    if reference and reference.get("fast_move") and reference.get("charged_moves"):
        default_key = (reference["fast_move"], tuple(reference["charged_moves"]))
    chosen = select_role_kits(
        kept,
        score_of=lambda move_set: static_panel_score(
            catalog.moves[move_set.fast_move],
            [catalog.moves[move] for move in move_set.charged_moves],
            catalog.species[sid]["types"],
        ),
        move_type=lambda move_id: catalog.moves[move_id]["type"],
        cap=3,
        default_key=default_key,
    )
    builds = []
    for move_set in chosen:
        try:
            builds.append(parse_build(catalog, {
                "species_id": sid, "fast_move": move_set.fast_move,
                "charged_moves": list(move_set.charged_moves),
            }))
        except (ValueError, KeyError, TypeError):
            continue
    return tuple(builds)


def _screen_hole_fillers(catalog, universe, core_ids, breakers, kits, specimen_builds, cpms, rules,
                         *, limit, priority=()):
    """Duel role kits against the core's breakers. Returns (species, build, coverage, tags)."""
    priority = set(priority)
    breakers = list(dict.fromkeys(breakers))[:HOLE_FILL_BREAKERS]
    if not breakers or limit < 1:
        return []
    enemies = []
    for sid in breakers:
        try:
            enemies.append((sid, _kit_for(catalog, sid, kits)))
        except (ValueError, KeyError, TypeError, SpecialMechanicRequired):
            continue
    if not enemies:
        return []
    ranked = []
    duels = 0
    ordered = []
    for sid in universe:
        if sid in core_ids or sid not in catalog.species:
            continue
        builds = _role_movesets(catalog, sid, kits, specimen_builds.get(sid))
        if not builds:
            continue
        cover = 0
        for build in builds:
            attacks = [catalog.moves[build.fast_move]["type"],
                       *(catalog.moves[move]["type"] for move in build.charged_moves)]
            if any(
                type_effectiveness(attack, catalog.species[breaker]["types"]) > 1
                for attack in attacks for breaker, _enemy in enemies
            ):
                cover += 1
        ordered.append((-cover, sid, builds))
    ordered.sort()
    for _cover, sid, builds in ordered:
        default_fast = builds[0].fast_move
        best = None
        for build in builds:
            won = priority_won = 0
            for breaker, enemy in enemies:
                if duels >= HOLE_FILL_DUEL_BUDGET:
                    break
                try:
                    outcome = duel(catalog, build, enemy, cpms, rules, 1)
                except (ValueError, SpecialMechanicRequired):
                    outcome = "??"
                duels += 1
                if outcome not in {"LL", "??"}:
                    won += 1
                    if breaker in priority:
                        priority_won += 1
            if duels >= HOLE_FILL_DUEL_BUDGET and won == 0:
                break
            key = (won, priority_won, build.fast_move)
            if best is None or key > best[0]:
                best = (key, build, won)
        if best is None or best[2] <= 0:
            continue
        tags = ["hole_filler"]
        if best[1].fast_move != default_fast:
            tags.append("alternate_moveset")
        if sid.endswith("_shadow") or "shadow" in (catalog.species[sid].get("tags") or ()):
            tags.append("shadow")
        if is_mega_form(catalog.species[sid]):
            tags.append("mega")
        ranked.append((best[2], best[0][1], sid, best[1], tags))
    ranked.sort(key=lambda row: (-row[0], -row[1], row[2]))
    return [(sid, build, won, tags) for won, _priority, sid, build, tags in ranked[:limit]]


def flex_swap(*, core, flex=None, fmt="great", log=None, roster=None, candidates=None,
              meta_mode="blend", catalog=None, max_panel=MAX_PANEL, max_candidates=MAX_CANDIDATES,
              hole_fill_universe=None):
    catalog = catalog or Catalog.pinned(season=SEASON)
    names = ForgivingNames(catalog)
    fmt = _format_id(fmt)
    rules = _rules(fmt, catalog)
    cpms = load_reference_cpm()
    kits = reference_kits(rules["league"])
    if isinstance(core, str):
        core = [part.strip() for part in core.replace("|", ",").split(",") if part.strip()]
    core_ids = tuple(resolve_species(member, names) for member in core)
    if len(core_ids) != 2 or len(set(core_ids)) != 2:
        raise ValueError("A core requires two distinct Pokémon")
    flex_id = resolve_species(flex, names) if flex else None
    roster_ids = parse_roster_tokens(roster, catalog, names)
    specimen_builds = roster_specimen_builds(roster if isinstance(roster, dict) else (
        json.loads(roster) if isinstance(roster, str) and roster.strip()[:1] == "{" else None
    ), catalog, names)
    candidate_ids = None
    if candidates:
        if isinstance(candidates, str):
            candidate_ids = [resolve_species(part.strip(), names)
                             for part in candidates.replace("|", ",").split(",") if part.strip()]
        else:
            candidate_ids = [resolve_species(item, names) for item in candidates]
    observed = None
    diagnostics = None
    if log:
        team = (*core_ids, flex_id) if flex_id else None
        diagnostics = diagnose_log(log, team=team, catalog=catalog)
        observed = observed_distribution(diagnostics)
    panel, panel_info = build_panel(catalog, names, kits, rules, cpms, fmt=fmt,
                                    observed=observed, meta_mode=meta_mode, max_panel=max_panel)
    pool, pool_source = _candidate_pool(core_ids, roster=roster_ids, candidates=candidate_ids,
                                        panel=panel, flex=flex_id, limit=max_candidates)
    if roster_ids:
        missing = [sid for sid in (*core_ids, *( [flex_id] if flex_id else [] )) if sid not in roster_ids]
        if missing:
            panel_info["roster_note"] = (
                "Core/flex members not listed on the supplied roster stay ownership-unknown: "
                + ", ".join(missing)
            )
    book = BattleBook(catalog, cpms, rules)
    exposure = core_breaker_exposure(catalog, names, kits, rules, cpms, core_ids, panel)
    shared_ids = {row["species"] for row in exposure["shared_core_breakers"]}
    screened_builds = {}
    screened_tags = {}
    screened = False
    if candidate_ids is None:
        breakers = [row["species"] for row in exposure["shared_core_breakers"]]
        priority = []
        if diagnostics:
            priority = [row["species"] for row in diagnostics.get("core_breakers") or []]
            breakers.extend(priority)
        if roster_ids:
            universe = [sid for sid in roster_ids if sid not in core_ids]
            source_name = "roster_hole_filler"
        elif hole_fill_universe is not None:
            universe = [resolve_species(sid, names) for sid in hole_fill_universe if sid not in core_ids]
            source_name = "full_pool_hole_filler"
        else:
            universe = [sid for sid in _eligible_ids(catalog, rules) if sid not in core_ids]
            source_name = "full_pool_hole_filler"
        if breakers:
            filled = _screen_hole_fillers(
                catalog, universe, core_ids, breakers, kits, specimen_builds, cpms, rules,
                limit=max(max_candidates, 1), priority=priority,
            )
            if filled:
                screened = True
                # One dex first, so Shadow and Purified copies of the same Pokémon
                # do not fill the whole shortlist. A later slot can still take a
                # variant when the cap leaves room.
                distinct = []
                seen_dex = set()
                deferred = []
                for row in filled:
                    dex = catalog.species[row[0]].get("dex", row[0])
                    if dex in seen_dex:
                        deferred.append(row)
                        continue
                    seen_dex.add(dex)
                    distinct.append(row)
                filled = distinct + deferred
                pool = [sid for sid, _build, _won, _tags in filled]
                screened_builds = {sid: build for sid, build, _won, _tags in filled}
                screened_tags = {sid: tags for sid, _build, _won, tags in filled}
                for sid in universe:
                    if sid not in pool and sid not in core_ids:
                        pool.append(sid)
                if flex_id and flex_id not in pool and flex_id not in core_ids:
                    pool.insert(0, flex_id)
                pool = pool[:max_candidates]
                pool_source = source_name
    ranked = []
    for sid in pool:
        try:
            if sid in screened_builds and sid not in specimen_builds:
                rows = []
                for member in (*core_ids, sid):
                    if member in specimen_builds:
                        rows.append(specimen_builds[member].json())
                    elif member == sid:
                        rows.append(screened_builds[sid].json())
                    else:
                        rows.append(_kit_for(catalog, member, kits).json())
                team = parse_team(catalog, rows)
            else:
                team = _team_builds(catalog, names, kits, (*core_ids, sid), specimen_builds)
        except (ValueError, SpecialMechanicRequired) as exc:
            ranked.append({"species": sid, "error": str(exc)})
            continue
        resilience = score_team_resilience(book, team, panel)
        covers = []
        try:
            flex_build = screened_builds.get(sid) or specimen_builds.get(sid) or _kit_for(catalog, sid, kits)
            for breaker in shared_ids:
                outcome = duel(catalog, flex_build, _kit_for(catalog, breaker, kits), cpms, rules, 1)
                if outcome != "LL":
                    covers.append(breaker)
        except (ValueError, SpecialMechanicRequired):
            covers = []
        flex_member = next(build for build in team if build.species_id == sid)
        tags = list(screened_tags.get(sid) or [])
        if shared_ids and covers:
            tags.append("abb")
        ranked.append({
            "species": sid,
            "team": [build.species_id for build in team],
            "builds": [build.json() for build in team],
            "fast_move": flex_member.fast_move,
            "charged_moves": list(flex_member.charged_moves),
            "tags": tags,
            "suggested_lead": sid if "abb" in tags else team[0].species_id,
            "equipment_basis": {
                member: (
                    "alternate_moveset" if member == sid and sid in screened_builds
                    and "alternate_moveset" in tags else kit_basis(catalog, member, kits)
                )
                for member in (*core_ids, sid)
            },
            "moves_observed": all(member in specimen_builds for member in (*core_ids, sid)),
            "own_specimen_builds_used": sorted(sid for sid in (*core_ids, sid) if sid in specimen_builds),
            "covers_core_breakers": covers,
            "covers_count": len(covers),
            **resilience,
        })
    usable = [row for row in ranked if "error" not in row and row.get("baseline_utility") is not None]
    usable.sort(key=lambda row: (
        -(row["downside_resilient_utility"] if row["downside_resilient_utility"] is not None else -1),
        -(row["worst_case_utility"] if row["worst_case_utility"] is not None else -1),
        -(row["baseline_utility"] if row["baseline_utility"] is not None else -1),
        -row["covers_count"],
        row["species"],
    ))
    usable = diversify_species(usable, len(usable), species_of=lambda row: row["species"])
    lead_orders = []
    if screened and usable:
        base = parse_team(catalog, usable[0]["builds"])
        for order in lead_permutations(base):
            rate, _rows = book.weighted(order, panel)
            lead_orders.append({
                "lead": order[0].species_id,
                "order": [member.species_id for member in order],
                "utility": rate,
            })
        lead_orders.sort(key=lambda row: (-(row["utility"] if row["utility"] is not None else -1), row["lead"]))
    current = None
    if flex_id:
        current = next((row for row in usable if row["species"] == flex_id), None)
        if current is None:
            try:
                team = _team_builds(catalog, names, kits, (*core_ids, flex_id), specimen_builds)
                current = {"species": flex_id, "team": [b.species_id for b in team],
                           **score_team_resilience(book, team, panel)}
            except (ValueError, SpecialMechanicRequired) as exc:
                current = {"species": flex_id, "error": str(exc)}

    bench = []
    threats = [row["species"] for row in exposure["shared_core_breakers"][:5]]
    if diagnostics:
        threats.extend(row["species"] for row in diagnostics.get("core_breakers") or [])
    seen_threats = []
    for threat in threats:
        if threat in seen_threats:
            continue
        seen_threats.append(threat)
        best = None
        for row in usable:
            threat_rows = [item for item in panel if any(m.species_id == threat for m in item[0])]
            if not threat_rows:
                # Fall back to overall resilient utility when the threat is absent from the panel.
                score = row["downside_resilient_utility"]
            else:
                team = parse_team(catalog, row["builds"])
                score, _ = book.weighted(team, threat_rows)
            if score is None:
                continue
            if best is None or score > best[1]:
                best = (row, score)
        if best:
            delta = None
            if current and current.get("baseline_utility") is not None and best[0].get("baseline_utility") is not None:
                delta = best[0]["baseline_utility"] - current["baseline_utility"]
            bench.append({
                "if_seeing_more": threat,
                "swap_slot_3_to": best[0]["species"],
                "threat_panel_utility": best[1],
                "expected_utility_delta_vs_current": delta,
                "covers_core_breakers": best[0].get("covers_count"),
                "guide": (
                    f"If seeing more {display_name(catalog, threat)}, swap slot 3 to "
                    f"{display_name(catalog, best[0]['species'])}"
                    + (f" ({delta:+.3f} modeled utility versus the current flex)" if delta is not None else "")
                    + f". Covers {best[0].get('covers_count', 0)} shared core-breaker"
                    + ("" if best[0].get("covers_count") == 1 else "s")
                    + "."
                ),
            })
        if len(bench) >= 5:
            break

    return {
        "status": "flex_swap_recommendation",
        "format": fmt,
        "core": list(core_ids),
        "current_flex": flex_id,
        "current": current,
        "candidates": usable,
        "failed_candidates": [row for row in ranked if "error" in row or row.get("baseline_utility") is None],
        "flex_bench": bench,
        "core_breaker_exposure": exposure,
        "panel": panel_info,
        "candidate_pool": {"source": pool_source, "evaluated": [row["species"] for row in usable],
                           "limit": max_candidates,
                           "untested_forms_remain_unknown": True},
        "diagnostics": diagnostics,
        "discovery": {
            "screened": screened,
            "shared_core_breakers": sorted(shared_ids),
            "anti_meta": sorted({
                *(row["species"] for row in (diagnostics or {}).get("core_breakers") or []),
                *shared_ids,
            }),
            "lead_orders": lead_orders,
            "recommended_order": lead_orders[0]["order"] if lead_orders else None,
            "strategies": [
                "hole_filler", "alternate_moveset", "abb", "lead_order",
                "shadow_or_mega_variant", "anti_meta", "diversity",
            ],
        },
        "policies": {"own": POLICY, "opponent": REPLY},
        "eligible_for_strategic_ranking": False,
        "utility_is_ladder_win_rate": False,
        "limits": [
            "Modeled utilities use disclosed reference kits or the first source moveset unless exact builds are supplied. Those assumed moves are not observed equipment.",
            "Unresolved battles stay unresolved. They are not filled in as 50% outcomes.",
            "Perturbations spike observed or example usage; they are not a forecast of next week's meta.",
            "A declared candidate list is scored as given. Without that list, a hole-filler screen checks the roster or the eligible pool, including alternate fast moves, before the 3v3 panel.",
            "Ownership filters apply only when a roster is supplied.",
            "Downside-resilient utility is the average of baseline and worst-case modeled utility.",
            "Lead-order utilities are modeled 3v3 results for the top screened team. They are not ladder win rates.",
        ],
    }


def score_core(*, core, fmt="great", log=None, roster=None, candidates=None, meta_mode="blend",
               catalog=None, max_panel=MAX_PANEL):
    result = flex_swap(core=core, flex=None, fmt=fmt, log=log, roster=roster,
                       candidates=candidates, meta_mode=meta_mode, catalog=catalog,
                       max_panel=max_panel)
    best = result["candidates"][0] if result["candidates"] else None
    return {
        "status": "meta_resilient_core_score",
        "format": result["format"],
        "core": result["core"],
        "best_tested_flex": best,
        "worst_case_utility": best["worst_case_utility"] if best else None,
        "downside_resilient_utility": best["downside_resilient_utility"] if best else None,
        "baseline_utility": best["baseline_utility"] if best else None,
        "shared_core_breaker_count": result["core_breaker_exposure"]["shared_core_breaker_count"],
        "shared_core_breakers": result["core_breaker_exposure"]["shared_core_breakers"],
        "flex_bench": result["flex_bench"],
        "panel": result["panel"],
        "candidate_pool": result["candidate_pool"],
        "eligible_for_strategic_ranking": False,
        "utility_is_ladder_win_rate": False,
        "limits": result["limits"],
    }


def find_cores(*, pool, fmt="great", log=None, roster=None, meta_mode="blend", catalog=None,
               max_panel=MAX_PANEL, max_pool=MAX_CORE_POOL):
    catalog = catalog or Catalog.pinned(season=SEASON)
    names = ForgivingNames(catalog)
    roster_ids = parse_roster_tokens(roster, catalog, names) if roster else None
    if isinstance(pool, str):
        members = [resolve_species(part.strip(), names)
                   for part in pool.replace("|", ",").split(",") if part.strip()]
    else:
        members = [resolve_species(item, names) for item in pool]
    if roster_ids:
        members = [sid for sid in members if sid in roster_ids]
    members = list(dict.fromkeys(members))[:max_pool]
    if len(members) < 3:
        raise ValueError("Core finding needs at least three pool members")
    ranked = []
    for core in combinations(members, 2):
        remaining = [sid for sid in members if sid not in core]
        scored = score_core(core=core, fmt=fmt, log=log, roster=roster, candidates=remaining,
                            meta_mode=meta_mode, catalog=catalog, max_panel=max_panel)
        ranked.append(scored)
    ranked.sort(key=lambda row: (
        -(row["downside_resilient_utility"] or 0),
        row["shared_core_breaker_count"],
        -(row["baseline_utility"] or 0),
        tuple(row["core"]),
    ))
    return {
        "status": "meta_resilient_core_finder",
        "format": _format_id(fmt),
        "pool": members,
        "pool_limit": max_pool,
        "cores": ranked,
        "eligible_for_strategic_ranking": False,
        "utility_is_ladder_win_rate": False,
        "limits": [
            "Only the declared pool was searched. Untested pairs remain unknown.",
            "A supplied roster filters the pool; it does not prove the rest of the collection is empty.",
        ],
    }


def diagnose_and_advise(source, *, team=None, lead=None, fmt="great", roster=None,
                        candidates=None, catalog=None, run_flex=False, min_sample=10,
                        persist_profile=False, data_dir=None):
    catalog = catalog or Catalog.pinned(season=SEASON)
    report = diagnose_log(source, team=team, lead=lead, catalog=catalog, min_sample=min_sample,
                          fmt=_format_id(fmt))
    names = ForgivingNames(catalog)
    resolved_team = None
    if report.get("team"):
        try:
            resolved_team = [resolve_species(member, names) for member in report["team"]]
        except ValueError:
            resolved_team = None
    elif team:
        resolved_team = [resolve_species(member.strip(), names) for member in
                         (team if not isinstance(team, str) else team.replace("|", ",").split(","))
                         if str(member).strip()]
    flex = None
    if run_flex and resolved_team and len(resolved_team) == 3:
        core = resolved_team[:2]
        current_flex = resolved_team[2]
        # If a lead reorder is suggested, keep the same three and only advise order.
        flex = flex_swap(core=core, flex=current_flex, fmt=fmt, log=source, roster=roster,
                         candidates=candidates, catalog=catalog)
        rec = dict(report["recommendation"])
        rec["optional_flex_available"] = bool(flex.get("candidates"))
        report["recommendation"] = rec
    report["flex"] = flex
    report["format"] = _format_id(fmt)
    if persist_profile and data_dir and report.get("pattern_profile"):
        from .pattern_profile import save_personal_profile
        report["pattern_profile_saved"] = save_personal_profile(data_dir, report["pattern_profile"])
    return report
