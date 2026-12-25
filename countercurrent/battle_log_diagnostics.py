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


def _recommend(overall, clean, lag_losses, own_leads, alignment, core_breakers, team, lead):
    n = clean["decisive_battles"]
    recent = None
    action = "hold"
    reasons = []

    if n < MIN_SAMPLE:
        reasons.append(
            f"Only {n} decided clean games are in this paste. A 0-5 or a 2-3 bounce "
            "is still a tiny sample, so hold the team."
        )
        return {
            "action": "hold",
            "headline": "Hold steady — sample is too small to rebuild",
            "reasons": reasons,
            "suggested_lead": None,
            "swap_flex": False,
        }

    if lag_losses and overall["win_rate"] is not None and clean["win_rate"] is not None:
        if clean["win_rate"] - overall["win_rate"] >= 0.08 and clean["win_rate"] >= 0.48:
            reasons.append(
                f"{lag_losses} lag-affected battle(s) pull the raw record down. "
                f"Clean win rate is {clean['win_rate']:.0%} versus {overall['win_rate']:.0%} overall."
            )
            return {
                "action": "hold",
                "headline": "Hold steady — lag explains the dip",
                "reasons": reasons,
                "suggested_lead": None,
                "swap_flex": False,
            }

    if clean["variance_flag"] and n < REBUILD_SAMPLE:
        reasons.append(
            "The 95% interval is still wide. Treat the current record as noise until "
            f"at least {REBUILD_SAMPLE} decided clean games are logged."
        )
        return {
            "action": "hold",
            "headline": "Hold steady — variance, not a proven collapse",
            "reasons": reasons,
            "suggested_lead": None,
            "swap_flex": False,
        }

    if team and len(team) == 3 and own_leads:
        ranked = [row for row in own_leads if row["decisive_battles"] >= LEAD_SAMPLE]
        if len(ranked) >= 2:
            best = max(ranked, key=lambda row: (row["win_rate"] or 0, row["decisive_battles"]))
            current = next((row for row in ranked if lead and row["species"] == lead), None)
            if current is None and lead:
                current = next((row for row in own_leads if row["species"] == lead), None)
            if (current and best["species"] != current["species"]
                    and (best["win_rate"] or 0) - (current["win_rate"] or 0) >= 0.15):
                reasons.append(
                    f"{best['species']} led {best['wins']}-{best['losses']} while "
                    f"{current['species']} led {current['wins']}-{current['losses']}."
                )
                return {
                    "action": "reorder_lead",
                    "headline": f"Reorder lead to {best['species']}",
                    "reasons": reasons,
                    "suggested_lead": best["species"],
                    "swap_flex": False,
                }

    costly = [row for row in core_breakers if row["net_losses"] >= 2 and row["losses"] >= 2]
    if costly and n >= MIN_SAMPLE and (clean["win_rate"] or 0) < 0.5:
        top = costly[0]
        reasons.append(
            f"{top['species']} accounts for {top['losses']} losses and {top['wins']} wins "
            f"in this paste (net {top['net_losses']})."
        )
        reasons.append("Keep the core. Test a 1-slot flex swap against the observed frequencies.")
        return {
            "action": "swap_flex",
            "headline": f"Keep the core; test a flex swap for {top['species']}",
            "reasons": reasons,
            "suggested_lead": None,
            "swap_flex": True,
            "target_threat": top["species"],
        }

    if n >= REBUILD_SAMPLE and (clean["win_rate"] or 0) < 0.4 and (clean["sample_interval_95"] or [0, 1])[1] < 0.55:
        reasons.append(
            f"Clean win rate {clean['win_rate']:.0%} over {n} games stays below even, "
            "and the interval no longer looks like a one-set swing."
        )
        return {
            "action": "swap_flex",
            "headline": "Keep two members; evaluate a 1-slot flex swap",
            "reasons": reasons,
            "suggested_lead": None,
            "swap_flex": True,
        }

    reasons.append("The clean record is compatible with ordinary set variance. Keep playing the team.")
    if alignment.get("available") is False:
        reasons.append("Lead alignment is unknown because per-battle leads were not logged.")
    return {
        "action": "hold",
        "headline": "Hold steady",
        "reasons": reasons,
        "suggested_lead": None,
        "swap_flex": False,
    }


def diagnose_battles(battles, *, team=None, lead=None, unresolved=None, notes=None,
                     source_kind=None, min_sample=MIN_SAMPLE):
    wins, losses, ties, unknown = _counts(battles)
    overall = _rate_block(wins, losses, ties, minimum=min_sample)
    lag_battles = [b for b in battles if b.lag]
    clean_battles = [b for b in battles if not b.lag]
    lag_losses = sum(1 for b in lag_battles if b.result == "L")
    cw, cl, ct, _ = _counts(clean_battles)
    clean = _rate_block(cw, cl, ct, minimum=min_sample)

    lead_groups, species_groups = defaultdict(list), defaultdict(list)
    complete_teams = Counter()
    for battle in battles:
        if battle.opponents[0]:
            lead_groups[battle.opponents[0]].append(battle)
        seen = {slot for slot in battle.opponents if slot}
        for species in seen:
            species_groups[species].append(battle)
        if all(battle.opponents):
            complete_teams[battle.opponents] += 1

    opponent_leads = _group_table(lead_groups, key_name="species")
    opponent_species = _group_table(species_groups, key_name="species")
    for row in opponent_species:
        row["frequency"] = row["seen"] / len(battles) if battles else None
    core_breakers = [row for row in opponent_species if row["net_losses"] > 0]
    own_leads = _own_lead_table(battles)
    alignment = _lead_alignment(battles)
    current_team = team or next((b.team for b in reversed(battles) if b.team), None)
    current_lead = lead or next((b.lead for b in reversed(battles) if b.lead), None)
    recommendation = _recommend(overall, clean, lag_losses, own_leads, alignment,
                                core_breakers, current_team, current_lead)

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
            "note": "Lag-affected games stay in the raw record and are removed from the clean rate.",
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
        "limits": [
            "Self-reported W/L is not a calibrated ladder win rate.",
            "Unseen backlines and moves stay unknown.",
            "A recommendation to hold is the default when the sample is small or lag-distorted.",
            "Simulated flex swaps, when attached, are experimental model utilities, not live win probabilities.",
        ],
    }


def diagnose_log(source, *, team=None, lead=None, catalog=None, min_sample=MIN_SAMPLE):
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
        notes=parsed.notes, source_kind=parsed.source_kind, min_sample=min_sample)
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
