"""Personal and aggregate battle-pattern profiles for future recommendations.

Personal profiles stay on the local device. Aggregate profiles sum counts
across players after stripping player identity. Neither profile is a ladder
win rate or a fabricated score bonus.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path

from .battle_causes import CAUSE_LABELS, attribution_record
from .battle_log_diagnostics import MIN_SAMPLE, _rate_block, display_name
from .experiment_cache import digest
from .opponent_archetypes import (
    ARCHETYPE_LABELS, LEAGUE_FOR_FORMAT, league_thresholds, noted_moves_for_species,
    tag_species, tag_team,
)
from .today_log import _private_path


SCHEMA_VERSION = 1
PROFILE_NAME = "pattern_profile.personal.json"


def _empty_bucket():
    return {"wins": 0, "losses": 0, "ties": 0, "unattributed_losses": 0, "noted_losses": 0}


def _add_result(bucket, battle, attribution):
    if battle.result == "W":
        bucket["wins"] += 1
    elif battle.result == "L":
        bucket["losses"] += 1
        if attribution == "unattributed":
            bucket["unattributed_losses"] += 1
        elif attribution:
            bucket["noted_losses"] += 1
    elif battle.result == "T":
        bucket["ties"] += 1


def _finalize_bucket(bucket, *, minimum=MIN_SAMPLE):
    block = _rate_block(bucket["wins"], bucket["losses"], bucket["ties"], minimum=minimum)
    return {**bucket, **block}


def build_pattern_profile(battles, *, catalog, fmt="great", scope="personal",
                          player_id="local", min_sample=MIN_SAMPLE):
    if scope not in {"personal", "aggregate"}:
        raise ValueError("Pattern profile scope must be personal or aggregate")
    league = LEAGUE_FOR_FORMAT.get(fmt, fmt if fmt in
                                   {"little", "great", "ultra", "master"} else "great")
    thresholds = league_thresholds(catalog, league)
    attribution_losses = Counter()
    attribution_wins = Counter()
    cause_counts = Counter()
    archetype_overall = {name: _empty_bucket() for name in ARCHETYPE_LABELS}
    archetype_lead = {name: _empty_bucket() for name in ARCHETYPE_LABELS}
    archetype_backline = {name: _empty_bucket() for name in ARCHETYPE_LABELS}
    tagged_species = {}
    lead_known = 0
    lead_losses = 0
    annotated = []

    for battle in battles:
        record = attribution_record(battle)
        annotated.append(record)
        for cause in record["causes"]:
            cause_counts[cause] += 1
        if battle.result == "L":
            attribution_losses[record["loss_attribution"] or "unattributed"] += 1
        elif battle.result == "W" and record["causes"]:
            attribution_wins[record["causes"][0]] += 1

        seen = [(index, sid) for index, sid in enumerate(battle.opponents) if sid]
        observed = {}
        note_text = " ".join(part for part in (battle.note, battle.raw) if part)
        for _, sid in seen:
            noted = noted_moves_for_species(catalog, sid, note_text, league=league)
            if noted:
                observed[sid] = noted
        team_tags = tag_team(catalog, battle.opponents, fmt=fmt, thresholds=thresholds,
                             observed=observed)
        for index, sid in seen:
            tagged = tag_species(catalog, sid, fmt=fmt, thresholds=thresholds,
                                 observed=observed.get(sid))
            previous = tagged_species.get(sid)
            if previous is None or (tagged.get("moves_observed") and not previous.get("moves_observed")):
                tagged_species[sid] = tagged
        lead_id = battle.opponents[0]
        if lead_id:
            lead_known += 1
            if battle.result == "L" and not battle.lag:
                lead_losses += 1
        # Lag games stay in attribution. Archetype win/loss hints use clean games,
        # matching the diagnostics clean rate, lead tables and core-breaker counts.
        if not battle.lag:
            for tag in ARCHETYPE_LABELS:
                members = team_tags["members"]
                if any(row and tag in row["tags"] for row in members if row):
                    _add_result(archetype_overall[tag], battle, record["loss_attribution"])
                if members[0] and tag in members[0]["tags"]:
                    _add_result(archetype_lead[tag], battle, record["loss_attribution"])
                if any(row and tag in row["tags"] for row in members[1:] if row):
                    _add_result(archetype_backline[tag], battle, record["loss_attribution"])

    losses = sum(1 for battle in battles if battle.result == "L")
    attributed_losses = losses - attribution_losses.get("unattributed", 0)
    profile = {
        "schema_version": SCHEMA_VERSION,
        "status": "battle_pattern_profile",
        "scope": scope,
        "player_id": player_id if scope == "personal" else None,
        "format": fmt,
        "battles": len(battles),
        "wins": sum(1 for battle in battles if battle.result == "W"),
        "losses": losses,
        "ties": sum(1 for battle in battles if battle.result == "T"),
        "attribution": {
            "losses": {
                "total": losses,
                "attributed": attributed_losses,
                "unattributed": attribution_losses.get("unattributed", 0),
                "by_cause": dict(attribution_losses),
                "labels": {key: CAUSE_LABELS.get(key, key.replace("_", " "))
                           for key in attribution_losses},
            },
            "wins_with_notes": dict(attribution_wins),
            "cause_counts": dict(cause_counts),
            "unattributed_note": (
                "A loss with no explicit note stays unattributed. That usually means "
                "either a small execution miss or an ordinary lost-lead or neutral loss. "
                "The engine does not invent which of those happened."
            ),
        },
        "archetypes": {
            name: {
                "id": name,
                "label": ARCHETYPE_LABELS[name],
                "overall": _finalize_bucket(archetype_overall[name], minimum=min_sample),
                "lead": _finalize_bucket(archetype_lead[name], minimum=min_sample),
                "backline": _finalize_bucket(archetype_backline[name], minimum=min_sample),
            }
            for name in ARCHETYPE_LABELS
        },
        "lead_sensitivity": {
            "known_leads": lead_known,
            "losses_with_known_lead": lead_losses,
            "note": "Lead sensitivity uses only battles whose opposing lead was logged.",
        },
        "tagged_opponents": [
            {
                "species_id": sid,
                "name": display_name(catalog, sid),
                "tags": row["tags"],
                "tag_labels": row["tag_labels"],
                "equipment_basis": row["equipment_basis"],
                "moves_observed": bool(row.get("moves_observed")),
            }
            for sid, row in sorted(tagged_species.items())
        ],
        "recommendation_feed": recommendation_feed_from_counts(
            archetype_overall, min_sample=min_sample),
        "battle_annotations": annotated,
        "eligible_for_strategic_ranking": False,
        "utility_is_ladder_win_rate": False,
        "limits": [
            "Opponent moves are usually unknown. Archetype tags use source stats and a disclosed reference or first source moveset.",
            "Unseen backlines stay unknown and are not tagged.",
            "A small sample can show a pattern without proving a personal tendency.",
            "Applying this profile to later team search is optional and does not change the original battle scores.",
            "Lag-affected games stay in loss attribution and out of archetype win/loss hints.",
        ],
        "paste_sha256": digest([
            {"result": battle.result, "opponents": list(battle.opponents),
             "note": battle.note, "lag": battle.lag, "raw": battle.raw}
            for battle in battles
        ]),
    }
    return profile


def recommendation_feed_from_counts(archetype_overall, *, min_sample=MIN_SAMPLE):
    hints = []
    for name, bucket in archetype_overall.items():
        decisive = bucket["wins"] + bucket["losses"]
        if not decisive:
            continue
        loss_rate = bucket["losses"] / decisive
        status = "too_small" if decisive < min_sample else "descriptive_only"
        if bucket["losses"] >= 2 and loss_rate >= 0.55:
            hints.append({
                "archetype": name,
                "label": ARCHETYPE_LABELS[name],
                "wins": bucket["wins"],
                "losses": bucket["losses"],
                "decisive_battles": decisive,
                "loss_rate": loss_rate,
                "unattributed_losses": bucket["unattributed_losses"],
                "noted_losses": bucket["noted_losses"],
                "sample_status": status,
                "feed": (
                    f"Future team suggestions can optionally prefer answers to {ARCHETYPE_LABELS[name].lower()} "
                    f"opponents. This paste is {bucket['wins']}-{bucket['losses']} against that tag."
                ),
            })
    hints.sort(key=lambda row: (-row["loss_rate"], -row["decisive_battles"], row["archetype"]))
    return {
        "optional": True,
        "changes_original_battle_scores": False,
        "hints": hints,
        "note": (
            "Learned patterns can be applied later as a disclosed preference when ranking "
            "new teams. They do not rewrite the old team from this paste, and they are not "
            "a win-rate bonus."
        ),
    }


def merge_aggregate_profiles(profiles):
    """Sum personal profiles into an identity-stripped aggregate profile."""
    if not profiles:
        raise ValueError("Aggregate merge needs at least one profile")
    merged = deepcopy(profiles[0])
    merged["scope"] = "aggregate"
    merged["player_id"] = None
    merged["source_profiles"] = len(profiles)
    merged.pop("battle_annotations", None)
    for extra in profiles[1:]:
        merged["battles"] += extra.get("battles", 0)
        merged["wins"] += extra.get("wins", 0)
        merged["losses"] += extra.get("losses", 0)
        merged["ties"] += extra.get("ties", 0)
        for key in ("attributed", "unattributed", "total"):
            merged["attribution"]["losses"][key] = (
                merged["attribution"]["losses"].get(key, 0)
                + extra.get("attribution", {}).get("losses", {}).get(key, 0)
            )
        for cause, count in extra.get("attribution", {}).get("losses", {}).get("by_cause", {}).items():
            merged["attribution"]["losses"]["by_cause"][cause] = (
                merged["attribution"]["losses"]["by_cause"].get(cause, 0) + count
            )
        for cause, count in extra.get("attribution", {}).get("wins_with_notes", {}).items():
            merged["attribution"].setdefault("wins_with_notes", {})
            merged["attribution"]["wins_with_notes"][cause] = (
                merged["attribution"]["wins_with_notes"].get(cause, 0) + count
            )
        for cause, count in extra.get("attribution", {}).get("cause_counts", {}).items():
            merged["attribution"].setdefault("cause_counts", {})
            merged["attribution"]["cause_counts"][cause] = (
                merged["attribution"]["cause_counts"].get(cause, 0) + count
            )
        for name in ARCHETYPE_LABELS:
            for scope in ("overall", "lead", "backline"):
                dest = merged["archetypes"][name][scope]
                src = extra["archetypes"][name][scope]
                for field in ("wins", "losses", "ties", "unattributed_losses", "noted_losses"):
                    dest[field] = dest.get(field, 0) + src.get(field, 0)
                finalized = _finalize_bucket(dest)
                dest.update(finalized)
        merged["lead_sensitivity"]["known_leads"] += extra.get("lead_sensitivity", {}).get("known_leads", 0)
        merged["lead_sensitivity"]["losses_with_known_lead"] += extra.get(
            "lead_sensitivity", {}).get("losses_with_known_lead", 0)
    counts = {name: merged["archetypes"][name]["overall"] for name in ARCHETYPE_LABELS}
    merged["recommendation_feed"] = recommendation_feed_from_counts(counts)
    merged["limits"] = list(merged.get("limits") or []) + [
        "Aggregate profiles contain counts only. Player identity is removed."
    ]
    return merged


def merge_personal_profiles(existing, incoming):
    """Accumulate a new paste into the saved personal profile.

    Re-saving the same paste is idempotent. Distinct pastes add counts. The
    latest paste's annotations replace the previous annotation list.
    """
    if not existing:
        return incoming
    if existing.get("paste_sha256") and existing.get("paste_sha256") == incoming.get("paste_sha256"):
        return incoming
    merged = merge_aggregate_profiles([existing, incoming])
    merged["scope"] = "personal"
    merged["player_id"] = incoming.get("player_id") or existing.get("player_id") or "local"
    merged["battle_annotations"] = incoming.get("battle_annotations")
    merged["tagged_opponents"] = incoming.get("tagged_opponents") or existing.get("tagged_opponents")
    merged["paste_sha256"] = incoming.get("paste_sha256")
    merged["source_pastes"] = int(existing.get("source_pastes") or 1) + 1
    merged.pop("source_profiles", None)
    return merged


def save_personal_profile(data_dir, profile):
    path = _private_path(Path(data_dir) / PROFILE_NAME)
    path.parent.mkdir(parents=True, exist_ok=True)
    stored = merge_personal_profiles(load_personal_profile(data_dir), profile)
    path.write_text(json.dumps(stored, indent=2) + "\n", encoding="utf-8")
    return {"status": "saved_locally", "path_name": PROFILE_NAME, "scope": "personal"}


def load_personal_profile(data_dir):
    path = Path(data_dir) / PROFILE_NAME
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def apply_pattern_overlay(teams, profile, catalog, *, fmt="great"):
    """Score how candidate teams cover learned weak archetypes. Original scores stay."""
    if not profile:
        raise ValueError("No saved pattern profile is available")
    hints = (profile.get("recommendation_feed") or {}).get("hints") or []
    weak = [row["archetype"] for row in hints]
    league = LEAGUE_FOR_FORMAT.get(fmt, fmt if fmt in
                                   {"little", "great", "ultra", "master"} else "great")
    thresholds = league_thresholds(catalog, league)
    rows = []
    for team in teams:
        members = team.get("team") if isinstance(team, dict) else team
        tags = []
        for member in members:
            sid = member["species_id"] if isinstance(member, dict) else member
            tagged = tag_species(catalog, sid, fmt=fmt, thresholds=thresholds)
            tags.append(tagged)
        covered = []
        for archetype in weak:
            # Coverage is a disclosed trait match, not a simulated counter.
            if archetype in {"bulky", "spammy", "charged_move_pressure"}:
                if any("fast_move_pressure" in row["tags"] or "nuke" in row["tags"] for row in tags):
                    covered.append(archetype)
            elif archetype in {"glass_cannon", "fast_move_pressure", "nuke"}:
                if any("bulky" in row["tags"] or "charged_move_pressure" in row["tags"] for row in tags):
                    covered.append(archetype)
        rows.append({
            "team_id": team.get("team_id") if isinstance(team, dict) else None,
            "team": members,
            "covered_weak_archetypes": covered,
            "coverage_count": len(covered),
            "member_tags": [{"species_id": row["species_id"], "tags": row["tags"]} for row in tags],
        })
    rows.sort(key=lambda row: (-row["coverage_count"], str(row["team_id"] or "")))
    return {
        "status": "pattern_overlay",
        "weak_archetypes": weak,
        "teams_in_original_score_order_unless_requested": True,
        "overlay_order_is_optional": True,
        "changes_original_battle_scores": False,
        "results": rows,
        "note": (
            "This overlay only reports which tested teams carry traits that can answer "
            "the saved weak archetypes. It does not change battle utilities."
        ),
    }
