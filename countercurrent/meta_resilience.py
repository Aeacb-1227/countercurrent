"""Meta-resilient 2-Pokémon cores and 1-slot flex swaps.

Scores use the existing native 3v3 ``battle_cell`` path and lead-duel screen.
Utilities are experimental model outcomes on a declared opponent panel, not
ladder win probabilities. Unlisted roster members stay unknown, never unowned.
"""
from __future__ import annotations

from collections import Counter
from itertools import combinations
import json

from research_engine.battle_state_core import SpecialMechanicRequired

from .battle_log_diagnostics import diagnose_log, observed_distribution
from .box import CAP, FORMATS, POLICY, REPLY, SEASON, reference_kits
from .box_query import EXAMPLES
from .catalog import Catalog, load_reference_cpm
from .experiments import BATTLE_CMP_TIE, battle_cell, parse_build, parse_team, team_json
from .lead_duel import duel
from .pasted_battle_log import ForgivingNames
from .pokegenie_storage import Projections, read_scans
from .rulesets import require_format_forms, require_released, ruleset_preflight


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
        path = EXAMPLES / "great.json"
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
        key = (tuple(b.species_id for b in own), tuple(b.species_id for b in opponent),
               tuple((b.fast_move, b.charged_moves) for b in own),
               tuple((b.fast_move, b.charged_moves) for b in opponent))
        if key not in self.cache:
            cell = battle_cell(self.catalog, own, opponent, POLICY, REPLY, 0, BATTLE_CMP_TIE,
                               CAP, self.cpms, ruleset=self.rules, own_replacement="first")
            self.cache[key] = cell
        cell = self.cache[key]
        if cell.get("utility") is None:
            return 0.5
        return float(cell["utility"])

    def weighted(self, own, panel, weights=None):
        total = 0.0
        mass = 0.0
        rows = []
        for index, (opponent, weight) in enumerate(panel):
            w = weights[index] if weights is not None else weight
            util = self.utility(own, opponent)
            total += util * w
            mass += w
            rows.append({"opponent": [b.species_id for b in opponent], "weight": w, "utility": util})
        return (total / mass if mass else None), rows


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


def _team_builds(catalog, names, kits, members):
    return parse_team(catalog, [_kit_for(catalog, resolve_species(member, names), kits).json()
                                for member in members])


def score_team_resilience(book, team, panel):
    scenarios, top_species, top_lead = perturbation_scenarios(panel)
    scored = []
    for scenario in scenarios:
        rate, rows = book.weighted(team, panel, scenario["weights"])
        scored.append({"id": scenario["id"], "utility": rate, "spike": scenario.get("spike", 0.0),
                       "species": scenario.get("species"), "lead": scenario.get("lead")})
    baseline = scored[0]["utility"]
    worst = min(row["utility"] for row in scored if row["utility"] is not None)
    return {
        "baseline_utility": baseline,
        "worst_case_utility": worst,
        "downside_resilient_utility": (0.5 * baseline + 0.5 * worst) if baseline is not None else None,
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


def flex_swap(*, core, flex=None, fmt="great", log=None, roster=None, candidates=None,
              meta_mode="blend", catalog=None, max_panel=MAX_PANEL, max_candidates=MAX_CANDIDATES):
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
        diagnostics = diagnose_log(log, catalog=catalog)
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
    ranked = []
    for sid in pool:
        try:
            team = _team_builds(catalog, names, kits, (*core_ids, sid))
        except (ValueError, SpecialMechanicRequired) as exc:
            ranked.append({"species": sid, "error": str(exc)})
            continue
        resilience = score_team_resilience(book, team, panel)
        covers = []
        try:
            flex_build = _kit_for(catalog, sid, kits)
            for breaker in shared_ids:
                outcome = duel(catalog, flex_build, _kit_for(catalog, breaker, kits), cpms, rules, 1)
                if outcome != "LL":
                    covers.append(breaker)
        except (ValueError, SpecialMechanicRequired):
            covers = []
        ranked.append({
            "species": sid,
            "team": [build.species_id for build in team],
            "covers_core_breakers": covers,
            "covers_count": len(covers),
            **resilience,
        })
    usable = [row for row in ranked if "error" not in row]
    usable.sort(key=lambda row: (
        -(row["downside_resilient_utility"] or 0),
        -(row["worst_case_utility"] or 0),
        -(row["baseline_utility"] or 0),
        -row["covers_count"],
        row["species"],
    ))
    current = None
    if flex_id:
        current = next((row for row in usable if row["species"] == flex_id), None)
        if current is None:
            try:
                team = _team_builds(catalog, names, kits, (*core_ids, flex_id))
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
                team = _team_builds(catalog, names, kits, (*core_ids, row["species"]))
                score, _ = book.weighted(team, threat_rows)
            if best is None or (score or 0) > (best[1] or 0):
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
                    f"If seeing more {threat}, swap slot 3 to {best[0]['species']}"
                    + (f" → {delta:+.1%} modeled utility" if delta is not None else "")
                    + f" / covers {best[0].get('covers_count', 0)} shared core-breaker"
                    + ("" if best[0].get("covers_count") == 1 else "s")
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
        "failed_candidates": [row for row in ranked if "error" in row],
        "flex_bench": bench,
        "core_breaker_exposure": exposure,
        "panel": panel_info,
        "candidate_pool": {"source": pool_source, "evaluated": [row["species"] for row in usable],
                           "limit": max_candidates,
                           "untested_forms_remain_unknown": True},
        "diagnostics": diagnostics,
        "policies": {"own": POLICY, "opponent": REPLY},
        "eligible_for_strategic_ranking": False,
        "utility_is_ladder_win_rate": False,
        "limits": [
            "Modeled utilities use reference kits unless exact builds are supplied elsewhere.",
            "Perturbations spike observed or example usage; they are not a forecast of next week's meta.",
            "Without a roster, candidates come from the declared panel, not a global species ranking.",
            "Ownership filters apply only when a roster is supplied.",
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
                        candidates=None, catalog=None, run_flex=True, min_sample=10):
    catalog = catalog or Catalog.pinned(season=SEASON)
    report = diagnose_log(source, team=team, lead=lead, catalog=catalog, min_sample=min_sample)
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
        rec = report["recommendation"]
        if rec.get("swap_flex") and flex.get("candidates"):
            best = flex["candidates"][0]
            if best["species"] != current_flex:
                rec = dict(rec)
                rec["suggested_flex"] = best["species"]
                rec["headline"] = (
                    f"Keep {core[0]} / {core[1]}; test slot 3 as {best['species']}"
                )
                rec["reasons"] = list(rec.get("reasons") or []) + [
                    f"Best tested flex on the declared panel is {best['species']} "
                    f"(downside-resilient utility {best['downside_resilient_utility']:.3f})."
                ]
                report["recommendation"] = rec
    report["flex"] = flex
    report["format"] = _format_id(fmt)
    return report
