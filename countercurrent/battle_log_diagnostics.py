"""Battle-log diagnostics with lag separation and sample-size honesty.

Win rates here describe the pasted sample. They are not ladder percentages,
causal matchup proofs, or a reason to scrap a team after a tiny set.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from .catalog import Catalog
from .observations import _wilson
from .pasted_battle_log import ForgivingNames, parse_pasted_log, resolve_battle_names
from .season_overlay import DAYDREAM_DESTINATIONS


MIN_SAMPLE = 10
REBUILD_SAMPLE = 20
RECENT_WINDOW = 5
LEAD_SAMPLE = 5
SAMPLE_STATUS_LABELS = {
    "no_decisive_results": "No decided games",
    "too_small": "Too few decided games",
    "wide_interval": "Wide 95% interval",
    "descriptive_only": "Descriptive sample only",
}


def display_name(catalog, species_id):
    if not species_id:
        return species_id
    if catalog is not None:
        row = catalog.species.get(species_id)
        if row:
            return row["speciesName"]
    return str(species_id).replace("_", " ").title()


def _rate_block(wins, losses, ties=0, *, minimum=MIN_SAMPLE):
    decisive = wins + losses
    rate = wins / decisive if decisive else None
    interval = list(_wilson(rate, decisive)) if decisive else None
    width = (interval[1] - interval[0]) if interval else None
    if not decisive:
        status = "no_decisive_results"
    elif decisive < minimum:
        status = "too_small"
    elif width is not None and width > 0.35:
        status = "wide_interval"
    else:
        status = "descriptive_only"
    return {
        "battles": wins + losses + ties,
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "decisive_battles": decisive,
        "win_rate": rate,
        "sample_interval_95": interval,
        "interval_width": width,
        "sample_status": status,
        "sample_status_label": SAMPLE_STATUS_LABELS[status],
        "variance_flag": status in {"too_small", "wide_interval", "no_decisive_results"},
    }


def _counts(battles):
    wins = sum(1 for b in battles if b.result == "W")
    losses = sum(1 for b in battles if b.result == "L")
    ties = sum(1 for b in battles if b.result == "T")
    unknown = sum(1 for b in battles if b.result not in {"W", "L", "T"})
    return wins, losses, ties, unknown


def _group_table(groups, *, key_name):
    rows = []
    for key, items in groups.items():
        wins, losses, ties, _ = _counts(items)
        block = _rate_block(wins, losses, ties)
        net_losses = losses - wins
        rows.append({key_name: key, **block, "net_losses": net_losses,
                     "seen": len(items)})
    rows.sort(key=lambda row: (-row["net_losses"], -row["seen"], str(row[key_name])))
    return rows


def _lead_alignment(battles):
    groups = defaultdict(list)
    missing = 0
    for battle in battles:
        if not battle.lead or not battle.opponents[0]:
            missing += 1
            continue
        groups[(battle.lead, battle.opponents[0])].append(battle)
    rows = []
    for (own, opp), items in groups.items():
        wins, losses, ties, _ = _counts(items)
        rows.append({"own_lead": own, "opponent_lead": opp, **_rate_block(wins, losses, ties)})
    rows.sort(key=lambda row: (-row["decisive_battles"], row["own_lead"], row["opponent_lead"]))
    return {"pairs": rows, "missing_lead_data": missing, "available": bool(rows)}


def _own_lead_table(battles):
    groups = defaultdict(list)
    for battle in battles:
        if battle.lead:
            groups[battle.lead].append(battle)
    return _group_table(groups, key_name="species")


def _recommend(overall, clean, lag_losses, own_leads, alignment, core_breakers, team, lead,
               *, catalog=None, min_sample=MIN_SAMPLE, pattern_profile=None):
    n = clean["decisive_battles"]
    reasons = []
    profile = pattern_profile or {}
    attribution = (profile.get("attribution") or {}).get("losses") or {}
    hints = ((profile.get("recommendation_feed") or {}).get("hints") or [])

    if n == 0:
        reasons.append("No decided clean games were parsed from this paste.")
        return {
            "action": "learn",
            "headline": "No battles to learn from yet",
            "reasons": reasons,
            "suggested_lead": None,
            "swap_flex": False,
        }

    if attribution:
        reasons.append(
            f"{attribution.get('attributed', 0)} "
            f"{'loss has' if attribution.get('attributed', 0) == 1 else 'losses have'} an explicit note; "
            f"{attribution.get('unattributed', 0)} "
            f"{'loss stays' if attribution.get('unattributed', 0) == 1 else 'losses stay'} unattributed."
        )
    if lag_losses:
        reasons.append(
            f"{lag_losses} lag-affected battle(s) stay in the raw record and out of the clean rate."
        )
    if n < min_sample:
        reasons.append(
            f"Only {n} decided clean games are in this paste. Patterns are recorded, "
            "but the sample is too small to treat as a personal tendency."
        )
        headline = "Patterns recorded — sample still too small for a personal tendency"
    elif hints:
        top = hints[0]
        reasons.append(top["feed"])
        headline = "Learned patterns ready for future team suggestions"
    else:
        reasons.append(
            "No opposing archetype in this paste has both repeated losses and a clear loss share."
        )
        headline = "Patterns recorded for future team suggestions"

    reasons.append(
        "These battles update the learned pattern profile. They do not prescribe a rebuild of the team that played them."
    )
    if alignment.get("available") is False:
        reasons.append("Lead alignment is unknown because per-battle leads were not logged.")
    return {
        "action": "learn",
        "headline": headline,
        "reasons": reasons,
        "suggested_lead": None,
        "swap_flex": False,
        "pattern_hints": hints,
    }


def diagnose_battles(battles, *, team=None, lead=None, unresolved=None, notes=None,
                     source_kind=None, min_sample=MIN_SAMPLE, catalog=None, fmt="great"):
    wins, losses, ties, unknown = _counts(battles)
    overall = _rate_block(wins, losses, ties, minimum=min_sample)
    lag_battles = [b for b in battles if b.lag]
    clean_battles = [b for b in battles if not b.lag]
    lag_losses = sum(1 for b in lag_battles if b.result == "L")
    cw, cl, ct, _ = _counts(clean_battles)
    clean = _rate_block(cw, cl, ct, minimum=min_sample)

    lead_groups, species_groups = defaultdict(list), defaultdict(list)
    clean_species_groups = defaultdict(list)
    complete_teams = Counter()
    for battle in battles:
        if battle.opponents[0]:
            lead_groups[battle.opponents[0]].append(battle)
        seen = {slot for slot in battle.opponents if slot}
        for species in seen:
            species_groups[species].append(battle)
            if not battle.lag:
                clean_species_groups[species].append(battle)
        if all(battle.opponents):
            complete_teams[battle.opponents] += 1

    opponent_leads = _group_table(lead_groups, key_name="species")
    opponent_species = _group_table(species_groups, key_name="species")
    clean_species = _group_table(clean_species_groups, key_name="species")
    for row in opponent_species:
        row["frequency"] = row["seen"] / len(battles) if battles else None
    core_breakers = [row for row in clean_species if row["net_losses"] > 0]
    own_leads = _own_lead_table(clean_battles)
    alignment = _lead_alignment(clean_battles)
    current_team = team or next((b.team for b in reversed(battles) if b.team), None)
    current_lead = lead or next((b.lead for b in reversed(battles) if b.lead), None)
    pattern_profile = None
    if catalog is not None:
        from .pattern_profile import build_pattern_profile
        pattern_profile = build_pattern_profile(
            battles, catalog=catalog, fmt=fmt, min_sample=min_sample)
    recommendation = _recommend(overall, clean, lag_losses, own_leads, alignment,
                                core_breakers, current_team, current_lead, catalog=catalog,
                                min_sample=min_sample, pattern_profile=pattern_profile)

    recent = clean_battles[-RECENT_WINDOW:]
    rw, rl, rt, _ = _counts(recent)
    return {
        "status": "battle_log_diagnostics",
        "evidence_class": "self_reported_sample_not_ladder_win_rate",
        "eligible_for_strategic_ranking": False,
        "source_kind": source_kind,
        "battles_parsed": len(battles),
        "unknown_results": unknown,
        "overall": overall,
        "clean": clean,
        "lag": {
            "battles": len(lag_battles),
            "losses": lag_losses,
            "wins": sum(1 for b in lag_battles if b.result == "W"),
            "note": "Lag-affected games stay in the raw record and in opponent sightings. They are removed from the clean win rate, lead tables and core-breaker counts.",
        },
        "recent_clean_window": _rate_block(rw, rl, rt, minimum=min_sample),
        "top_opposing_leads": opponent_leads[:8],
        "top_opposing_species": opponent_species[:12],
        "core_breakers": core_breakers[:8],
        "own_leads": own_leads,
        "lead_alignment": alignment,
        "complete_opponent_teams": [
            {"team": list(team_key), "count": count}
            for team_key, count in complete_teams.most_common(12)
        ],
        "observed_opponent_frequencies": {
            row["species"]: row["frequency"] for row in opponent_species if row.get("frequency")
        },
        "team": list(current_team) if current_team else None,
        "lead": current_lead,
        "unresolved_names": unresolved or [],
        "notes": notes or [],
        "recommendation": recommendation,
        "pattern_profile": pattern_profile,
        "limits": [
            "Self-reported W/L is not a calibrated ladder win rate.",
            "Unseen backlines and moves stay unknown.",
            "A loss with no explicit note stays unattributed.",
            "Learned patterns can optionally inform later team suggestions. They do not rebuild the team from this paste.",
            "Simulated flex swaps, when attached, are an optional secondary tool, not the main verdict.",
        ],
    }


def diagnose_log(source, *, team=None, lead=None, catalog=None, min_sample=MIN_SAMPLE, fmt="great"):
    catalog = catalog or Catalog.pinned(season=DAYDREAM_DESTINATIONS)
    names = ForgivingNames(catalog)
    parsed = parse_pasted_log(source, team=team, lead=lead, catalog=catalog)
    battles, unresolved = resolve_battle_names(parsed, names)
    resolved_team = None
    if parsed.team:
        resolved_team = tuple(names.resolve(member) or member for member in parsed.team)
    resolved_lead = (names.resolve(parsed.lead) or parsed.lead) if parsed.lead else None
    report = diagnose_battles(
        battles, team=resolved_team, lead=resolved_lead, unresolved=unresolved,
        notes=parsed.notes, source_kind=parsed.source_kind, min_sample=min_sample,
        catalog=catalog, fmt=fmt)
    report["ratings_after_set"] = parsed.ratings_after_set
    report["skipped"] = parsed.skipped
    return report


def observed_distribution(report):
    """Opponent frequencies from a diagnostics report, for the flex swapper."""
    return {
        "species": report.get("observed_opponent_frequencies") or {},
        "teams": report.get("complete_opponent_teams") or [],
        "leads": {row["species"]: row["seen"] for row in report.get("top_opposing_leads") or []},
    }
