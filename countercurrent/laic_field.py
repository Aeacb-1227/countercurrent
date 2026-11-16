"""Score LAIC teams against each other with the current team model.

Search teams come from an exhaustive-search report. Web teams come from
docs/laic_2026_web_teams.json. A team that includes a form-change species is
listed and not given a number. The score is a model, not a ladder result.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from research_engine.battle_state_core import Move, type_effectiveness
from research_engine.type_chart import TYPES

from .catalog import Catalog, battle_stats, load_reference_cpm
from .cup_config import load_cup
from .exhaustive_search import Loadout, _lookup_tables, _team_score
from .iv_analysis import iv_options
from .shield_duel import FORM_ENTRIES, duel, make_fighter, timing_disclosure
from .special_adapters import form_configuration, special_state

SCENARIOS = ((0, 0), (1, 1), (2, 2))
ROOT = Path(__file__).resolve().parent.parent
# A last Pokémon should still be able to take about 40% of a likely closer's
# HP in the worst shield state. Shortfall below that is the dead-end penalty.
# These weights are a model. They are not fit to battle logs.
CLOSER_DAMAGE_TARGET = 0.40
DEAD_END_WEIGHT = 250.0
SYNERGY_WEIGHT = 40.0
HOLDS_UP_SHARE = 0.30


def damage_share(attacker, defender, shields: int, policy: str = "greedy") -> float:
    """Fraction of the defender's HP this attacker removes before the duel ends.

    Shields is the count each side starts with. A KO is 1. A hard wall stays
    near 0 even when the attacker throws everything it has.
    """
    result = duel(attacker.fighter, defender.fighter, shields, shields, policy=policy)
    removed = max(0, defender.fighter.hp - result.hp_b)
    return removed / defender.fighter.hp


def member_comeback(member, closers, policy: str = "greedy") -> dict:
    """Worst damage share for one member against every likely closer and shield count."""
    worst = 1.0
    worst_against = None
    worst_shields = None
    for closer in closers:
        for shields in (0, 1, 2):
            share = damage_share(member, closer, shields, policy=policy)
            if share < worst:
                worst = share
                worst_against = closer
                worst_shields = shields
    return {
        "species_id": member.species_id,
        "name": member.name,
        "worst_damage_share": worst,
        "worst_against": None if worst_against is None else worst_against.species_id,
        "worst_against_name": None if worst_against is None else worst_against.name,
        "worst_shields": worst_shields,
    }


def team_comeback(members, closers, policy: str = "greedy") -> dict:
    per_member = [member_comeback(member, closers, policy=policy) for member in members]
    worst = min(row["worst_damage_share"] for row in per_member) if per_member else 0.0
    return {"worst_member_share": worst, "members": per_member}


def move_types(member) -> list[str]:
    return [member.fighter.fast_type, *[move.move_type for move in member.fighter.charges]]


def synergy_report(members) -> dict:
    """How well the three cover one another's weaknesses.

    Answer rate: for each type that hits a member super-effectively, another
    member either resists that type or has a move that is super-effective
    against it. Shared weaknesses (one type hits two or more members) lower
    the score. The result is 0 to 1.
    """
    shared = 0
    for attack in TYPES:
        if sum(1 for member in members if type_effectiveness(attack, member.fighter.types) > 1) >= 2:
            shared += 1
    rates = []
    for member in members:
        weaknesses = [attack for attack in TYPES if type_effectiveness(attack, member.fighter.types) > 1]
        if not weaknesses:
            rates.append(1.0)
            continue
        covered = 0
        for attack in weaknesses:
            for other in members:
                if other.loadout_id == member.loadout_id:
                    continue
                resists = type_effectiveness(attack, other.fighter.types) < 1
                hits_back = any(type_effectiveness(move_type, (attack,)) > 1 for move_type in move_types(other))
                if resists or hits_back:
                    covered += 1
                    break
        rates.append(covered / len(weaknesses))
    answer = sum(rates) / len(rates) if rates else 0.0
    return {
        "answer_rate": answer,
        "shared_weakness_types": shared,
        "synergy": max(0.0, answer - 0.04 * shared),
    }


def ranking_score(field_score: float, synergy: float, worst_share: float) -> float:
    """Field duels, plus teammate coverage, minus a dead-end penalty.

    The penalty is the important term. A member who cannot hurt a likely
    closer pulls the team down even if the average duel looks fine.
    """
    shortfall = max(0.0, CLOSER_DAMAGE_TARGET - worst_share)
    return field_score + SYNERGY_WEIGHT * synergy - DEAD_END_WEIGHT * shortfall


class UnsupportedDamageMethod(ValueError):
    """A named member cannot enter the ordinary duel; retain pool-style evidence."""

    def __init__(self, report):
        self.report = report
        super().__init__(json.dumps(report, sort_keys=True))


def build_member(catalog, cpms, cup, species_id, fast_id, charged_ids, *, ivs=None, level=None,
                 allow_form_change: bool = False):
    pokemon = catalog.species[species_id]
    if pokemon.get("formChange") and (not allow_form_change or species_id not in FORM_ENTRIES):
        raise ValueError(species_id + " changes form and is not scored here")
    fast_pool = set(pokemon.get("fastMoves") or ())
    charged_pool = set(pokemon.get("chargedMoves") or ())
    if fast_id not in fast_pool or any(move not in charged_pool for move in charged_ids):
        raise ValueError(species_id + " does not have that moveset in the Game Master")
    unsupported = [
        {"move_id": mid, "damage_method": catalog.moves[mid]["damageMethod"]}
        for mid in (fast_id, *pokemon["chargedMoves"])
        if catalog.moves[mid].get("damageMethod")
    ]
    if unsupported:
        raise UnsupportedDamageMethod({
            "species_id": species_id, "reason": "unsupported_public_damage_method",
            "moves": unsupported,
        })
    if ivs is None or level is None:
        summary = iv_options(pokemon, cpms, cp_cap=cup.cp_cap, max_level=cup.max_level, top_n=1)
        stats = summary.top_stat_product
        if stats is None:
            raise ValueError(species_id + " does not fit under the CP cap")
    else:
        stats = battle_stats(pokemon, tuple(ivs), float(level), cpms)
    if pokemon.get("formChange"):
        special_state(catalog, species_id)
    forms = form_configuration(catalog, species_id, stats, cpms, cup.cp_cap)
    fast = Move.from_gm(catalog.moves[fast_id])
    charged = tuple(Move.from_gm(catalog.moves[move]) for move in charged_ids)
    tags = set(pokemon.get("tags") or ())
    fighter = make_fighter(
        species_id, tuple(pokemon["types"]), stats.attack, stats.defense, stats.hp,
        "shadow" in tags, fast, charged,
        public_charged=tuple(Move.from_gm(catalog.moves[mid]) for mid in pokemon["chargedMoves"]),
        **forms,
    )
    charged_key = "/".join(charged_ids)
    return Loadout(
        loadout_id=f"{species_id}|{fast_id}|{charged_key}|{stats.level}|{stats.ivs}",
        species_id=species_id,
        dex=int(pokemon["dex"]),
        name=pokemon.get("speciesName") or species_id,
        fast=fast_id,
        charged=tuple(charged_ids),
        elite=tuple(move for move in (fast_id, *charged_ids) if move in set(pokemon.get("eliteMoves") or ())),
        legacy=tuple(move for move in (fast_id, *charged_ids) if move in set(pokemon.get("legacyMoves") or ())),
        shadow="shadow" in tags,
        purified="purified" in tags,
        level=stats.level,
        ivs=tuple(stats.ivs),
        cp=stats.cp,
        turns_to_first_charge=fighter.turns_to_first_charge,
        fighter=fighter,
    )


def load_web_teams(catalog, cpms, cup, path: Path) -> tuple[list[dict], list[dict]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    ready, skipped = [], []
    for team in payload["teams"]:
        if team.get("skip_reason"):
            skipped.append({"id": team["id"], "reason": team["skip_reason"], "members": team["members"]})
            continue
        try:
            members = tuple(
                build_member(catalog, cpms, cup, row["species_id"], row["fast"], row["charged"])
                for row in team["members"]
            )
        except ValueError as exc:
            skipped.append({"id": team["id"], "reason": str(exc), "members": team["members"]})
            continue
        ready.append({
            "id": team["id"],
            "origin": "web",
            "source_rank": team.get("source_rank"),
            "members": members,
        })
    return ready, skipped


def load_search_teams(catalog, cpms, cup, report_path: Path, limit: int = 15) -> list[dict]:
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    rows = []
    for kind, key in (("search_best", "best_teams"), ("search_surprise", "surprise_teams")):
        cap = limit if kind == "search_best" else None
        for index, team in enumerate(report.get(key) or [], start=1):
            if cap is not None and index > cap:
                break
            try:
                members = tuple(
                    build_member(
                        catalog, cpms, cup, member["species_id"], member["fast_move"],
                        member["charged_moves"], ivs=member["ivs"], level=member["level"],
                    )
                    for member in team["order"]
                )
            except ValueError:
                continue
            if len(members) < 3:
                continue
            rows.append({
                "id": f"{kind}-{index}",
                "origin": kind,
                "search_score": team.get("score"),
                "members": members,
            })
    # Same species and same moves collapse to the higher search score.
    # A surprise moveset on the same Pokédex trio stays, so the off-meta
    # list can be ranked against the field instead of being dropped.
    best = {}
    for team in rows:
        key = tuple(
            (member.species_id, member.fast, tuple(member.charged))
            for member in team["members"]
        )
        current = best.get(key)
        if current is None or (team.get("search_score") or 0) > (current.get("search_score") or 0):
            best[key] = team
    return sorted(best.values(), key=lambda team: -(team.get("search_score") or 0))


def _duel_table(teams, scenarios, policy: str = "greedy"):
    members = []
    seen = set()
    for team in teams:
        for member in team["members"]:
            if member.loadout_id not in seen:
                seen.add(member.loadout_id)
                members.append(member)
    table = {}
    for attacker in members:
        for defender in members:
            for scenario in scenarios:
                result = duel(attacker.fighter, defender.fighter, scenario[0], scenario[1], policy=policy)
                table[(attacker.loadout_id, defender.loadout_id, scenario)] = result
    return table, members


def _as_keyed(member: Loadout) -> Loadout:
    from dataclasses import replace
    return replace(member, species_id=member.loadout_id)


def _mean_role_duels(opponents):
    """Average the same opponent-team contributions as the field score."""
    if not opponents:
        return None
    return {role: sum(row['role_duel_means'][role] for row in opponents) / len(opponents)
            for role in ('lead', 'switch', 'closer')}


def _role_duel_means_line(row):
    means = row.get('role_duel_means')
    prefix = 'Separate 1v1 means (lead / switch / closer): '
    if means is None:
        return prefix + 'unavailable in this input.'
    return prefix + ' / '.join(f'{means[role]:.1f}' for role in ('lead', 'switch', 'closer')) + '.'


def score_field(teams, model, scenarios=SCENARIOS, policy: str = "greedy") -> list[dict]:
    table, _members = _duel_table(teams, scenarios, policy=policy)
    # Team scoring looks opponents up by species_id. The loadout id is unique
    # when the same species appears with different moves.
    ranked = []
    for team in teams:
        keyed_opponents = tuple(
            _as_keyed(member)
            for other in teams if other["id"] != team["id"]
            for member in other["members"]
        )
        mean_of, focus_of = _lookup_tables(team["members"], keyed_opponents, table, scenarios)
        total = 0.0
        per_opponent = []
        groups = [other for other in teams if other["id"] != team["id"]]
        for other in groups:
            foes = tuple(_as_keyed(member) for member in other["members"])
            score, detail = _team_score(team["members"], foes, mean_of, focus_of, model)
            total += score
            per_opponent.append({"id": other["id"], "origin": other["origin"], "score": score,
                                 "role_duel_means": detail["role_duel_means"]})
        field_score = total / len(groups) if groups else 0.0
        closers = [
            other["members"][2]
            for other in groups
            if len(other["members"]) >= 3
        ]
        comeback = team_comeback(team["members"], closers, policy=policy) if closers else {
            "worst_member_share": 1.0, "members": [],
        }
        coverage = synergy_report(team["members"])
        ranked.append({
            "id": team["id"],
            "origin": team["origin"],
            "search_score": team.get("search_score"),
            "source_rank": team.get("source_rank"),
            "field_score": field_score,
            "role_duel_means": _mean_role_duels(per_opponent),
            "synergy": coverage["synergy"],
            "answer_rate": coverage["answer_rate"],
            "shared_weakness_types": coverage["shared_weakness_types"],
            "comeback_worst_share": comeback["worst_member_share"],
            "comeback_members": comeback["members"],
            "ranking_score": ranking_score(
                field_score, coverage["synergy"], comeback["worst_member_share"],
            ),
            "against": per_opponent,
            "members": [member.public() for member in team["members"]],
            "_members": team["members"],
        })
    web_scores = [row["field_score"] for row in ranked if row["origin"] == "web"]
    web_floor = sorted(web_scores)[len(web_scores) // 2] if web_scores else 0.0
    for row in ranked:
        row["holds_up"] = (
            row["comeback_worst_share"] >= HOLDS_UP_SHARE and row["field_score"] >= web_floor
        )
        row.pop("_members", None)
    ranked.sort(key=lambda row: -row["ranking_score"])
    return ranked


def describe_member(catalog, member: dict) -> dict:
    pokemon = catalog.species[member["species_id"]]
    types = [typing for typing in pokemon.get("types") or () if typing != "none"]
    fast = catalog.moves[member["fast_move"]]
    charged = []
    for move_id in member["charged_moves"]:
        move = catalog.moves[move_id]
        charged.append({
            "id": move_id,
            "name": move.get("name") or move_id,
            "type": move["type"],
        })
    return {
        "name": member["name"],
        "species_id": member["species_id"],
        "types": types,
        "fast_move": member["fast_move"],
        "fast_name": fast.get("name") or member["fast_move"],
        "fast_type": fast["type"],
        "charged": charged,
        "level": member["level"],
        "ivs": member["ivs"],
        "cp": member["cp"],
    }


def _pct(share: float) -> str:
    return f"{100.0 * share:.0f}%"


def _typed(name: str, move_type: str) -> str:
    pretty = move_type.capitalize()
    if name.endswith(f"({pretty})"):
        return name
    return f"{name} ({pretty})"


def _member_line(described: dict) -> str:
    types = "/".join(name.capitalize() for name in described["types"])
    charged = ", ".join(_typed(move["name"], move["type"]) for move in described["charged"])
    fast = _typed(described["fast_name"], described["fast_type"])
    built = ""
    if described.get("level") is not None:
        built = f" Level {described['level']:g}, IVs {list(described['ivs'])}, CP {described['cp']}."
    return f"{described['name']} ({types}) — {fast} / {charged}.{built}"


def _shield_text(shields) -> str:
    if shields is None:
        return "unknown shields"
    if shields == 1:
        return "1 shield each"
    return f"{shields} shields each"


def _worst_line(row: dict, names: dict) -> str:
    members = row.get("comeback_members") or []
    if not members:
        return "No closer was available to measure."
    worst = min(members, key=lambda item: item["worst_damage_share"])
    against = worst.get("worst_against_name") or names.get(worst.get("worst_against")) or worst.get("worst_against") or "unknown"
    share = worst["worst_damage_share"]
    bar = "This is under the uncalibrated 40% damage-share target, so the ranking subtracts a penalty."
    if share >= 0.40:
        bar = "This meets the uncalibrated 40% damage-share target."
    return (
        f"Worst case: {worst['name']} removes {_pct(share)} "
        f"from {against} at {_shield_text(worst.get('worst_shields'))}. {bar}"
    )


def render_prediction(payload: dict) -> str:
    """Plain-English shortlist. Numbers come from the field JSON, not from memory."""
    ranked = payload["ranked"]
    overall = ranked[:3]
    surprise = [
        row for row in ranked
        if row["origin"] == "search_surprise" and row.get("holds_up")
    ][:3]
    lines = [
        "# 2026 GO LAIC Cup — what to bring",
        "",
        "This is a model of the field we could actually name. It is not a ladder",
        "win rate, and the cup had no public usage sample when this was written.",
        "The ranking rules are in [LAIC_2026_RANKING_METHODS.md](LAIC_2026_RANKING_METHODS.md).",
        "The 1v1 search that supplied these teams is in",
        "[LAIC_2026_SEARCH_RERUN.md](LAIC_2026_SEARCH_RERUN.md). The earlier",
        "Jumpluff list in [LAIC_2026_EXHAUSTIVE_TOP.md](LAIC_2026_EXHAUSTIVE_TOP.md)",
        "used the previous duel rule and is not this shortlist.",
        "Timing uses 10.0 s per Charged Attack and 3.5 s per actual form change.",
        "Both durations are owner-MEASURED, not official; independent replay and",
        "throw-then-farm/switch deadlines remain unverified (issue #119).",
        "",
        "Worst closer damage share is the least damage any teammate deals to a modeled",
        "closer, across 0, 1, and 2 shields. It sits next to the ranking score.",
        "A published team uses the last Pokémon on the page as its closer, because",
        "those pages did not name one. The 40% damage-share target and 250-point",
        "penalty weight are uncalibrated assumptions, pending recorded-game evidence.",
        "",
    ]
    origins = {}
    for row in ranked:
        origins[row["origin"]] = origins.get(row["origin"], 0) + 1
    def _n(count, singular, plural):
        return f"{count} {singular if count == 1 else plural}"
    lines.append(
        "The comparison has "
        + _n(len(ranked), "team", "teams")
        + ": "
        + _n(origins.get("search_best", 0), "team from the top of the search", "teams from the top of the search")
        + ", "
        + _n(origins.get("search_surprise", 0), "surprise moveset", "surprise movesets")
        + ", and "
        + _n(origins.get("web", 0), "published team", "published teams")
        + "."
    )
    lines.append("")
    lines.extend(["## Top 3 overall", ""])
    names = {}
    for row in ranked:
        for member in row.get("members") or []:
            names[member.get("species_id")] = member.get("name")
    lines.extend(_team_blocks(overall, ranked, names))
    lines.extend(["## Top 3 surprise movesets that still hold up", ""])
    if surprise:
        lines.extend(_team_blocks(surprise, ranked, names))
    else:
        lines.append("No surprise moveset cleared the hold-up bar on this field.")
        lines.append("")
    first = next((row for row in ranked if row["id"] == "search_best-1"), None)
    if first is not None and first not in overall:
        place = ranked.index(first) + 1
        lead = " / ".join(member["name"] for member in first["described"])
        lines.append(
            f"The top 1v1 search team ({lead}, search score {first['search_score']:.1f}) "
            f"is number {place} on this field ranking, at {first['ranking_score']:.1f} "
            f"with worst closer damage share {_pct(first['comeback_worst_share'])}."
        )
        lines.append("")
    lines.extend(["## What to build", ""])
    if not overall:
        lines.append("No team was ranked.")
        lines.append("")
    for index, row in enumerate(overall, start=1):
        lines.append(f"{index}. " + " / ".join(member["name"] for member in row["described"]))
        for member in row["described"]:
            lines.append(f"   - {_member_line(member)}")
    lines.append("")
    skipped = payload.get("skipped_web_teams") or []
    if skipped:
        lines.append("## Published teams left out")
        lines.append("")
        for row in skipped:
            lines.append(f"- {row['id']}: {row['reason']}")
        lines.append("")
    lines.extend(["## Sources", ""])
    for source in payload.get("sources") or []:
        date = source.get("date") or source.get("retrieved") or ""
        lines.append(
            f"- {source['name']} ({source.get('credibility', 'unrated')}, {date}): "
            f"{source.get('what', '')} {source.get('url', '')}"
        )
    lines.append("")
    notes = payload.get("notes") or []
    if notes:
        lines.append("## Limits")
        lines.append("")
        for note in notes:
            lines.append(f"- {note}")
        lines.append("")
    return "\n".join(lines)


def _web_label(team_id: str, ranked: list[dict]) -> str:
    row = next((item for item in ranked if item["id"] == team_id), None)
    if row is None:
        return team_id
    title = " / ".join(member["name"] for member in row["described"])
    return f"{team_id} ({title})"


def _team_blocks(rows: list[dict], ranked: list[dict], names: dict) -> list[str]:
    lines = []
    for index, row in enumerate(rows, start=1):
        gap = ""
        position = next(i for i, item in enumerate(ranked) if item["id"] == row["id"])
        if position + 1 < len(ranked):
            nxt = ranked[position + 1]
            delta = row["ranking_score"] - nxt["ranking_score"]
            nxt_title = " / ".join(member["name"] for member in nxt["described"])
            shown = f"{delta:.1f}" if delta >= 0.1 else "under 0.1"
            gap = f" Gap to the next ranked team ({nxt_title}): {shown}."
        beaten = row.get("beats_web") or []
        web = ", ".join(_web_label(item, ranked) for item in beaten) or "none of the published teams in this field"
        missed = [
            _web_label(item["id"], ranked) for item in row.get("against") or []
            if item.get("origin") == "web" and item["id"] not in beaten
        ]
        title = " / ".join(member["name"] for member in row["described"])
        lines.append(
            f"### {index}. {title} — ranking {row['ranking_score']:.1f}, "
            f"worst closer damage share {_pct(row['comeback_worst_share'])}"
        )
        lines.append("")
        lines.append(f"Source {row['id']}.")
        search = row.get("search_score")
        search_text = "" if search is None else f" Search score {search:.1f}."
        lines.append(
            f"Field score {row['field_score']:.1f}. Synergy {row['synergy']:.2f}. "
            f"Worst closer damage share {row['comeback_worst_share']:.2f}.{search_text}{gap}"
        )
        lines.append(_role_duel_means_line(row))
        lines.append(_worst_line(row, names))
        lines.append(f"Beats these published teams on the team model: {web}.")
        if missed:
            lines.append("Head-to-head favors these published teams: " + ", ".join(missed) + ".")
        lines.append("")
        for member in row["described"]:
            lines.append(f"- {_member_line(member)}")
        lines.append("")
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="LAIC field round robin")
    parser.add_argument("--report", required=True)
    parser.add_argument("--web", default=str(ROOT / "docs" / "laic_2026_web_teams.json"))
    parser.add_argument("--cup", default=str(ROOT / "data" / "cups" / "2026-go-laic.json"))
    parser.add_argument("--output", required=True)
    parser.add_argument("--markdown", default="")
    parser.add_argument("--limit", type=int, default=15)
    args = parser.parse_args(argv)
    cup = load_cup(args.cup)
    catalog = Catalog.pinned()
    cpms = load_reference_cpm()
    search = load_search_teams(catalog, cpms, cup, Path(args.report), args.limit)
    web_path = Path(args.web)
    web, skipped = load_web_teams(catalog, cpms, cup, web_path)
    web_payload = json.loads(web_path.read_text(encoding="utf-8"))
    field = search + web
    ranked = score_field(field, cup.team_model)
    for row in ranked:
        row["described"] = [describe_member(catalog, member) for member in row["members"]]
        row["beats_web"] = [
            item["id"] for item in row["against"]
            if item["origin"] == "web" and _beats(ranked, row["id"], item["id"])
        ]
    payload = {
        "modeled": True,
        "timing": timing_disclosure(),
        "shield_scenarios": [list(pair) for pair in SCENARIOS],
        "skipped_web_teams": skipped,
        "sources": web_payload.get("sources_checked") or [],
        "notes": web_payload.get("notes") or [],
        "window": web_payload.get("window"),
        "ranked": ranked,
    }
    Path(args.output).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    if args.markdown:
        Path(args.markdown).write_text(render_prediction(payload), encoding="utf-8")
    print(f"ranked {len(ranked)} teams, skipped {len(skipped)}")
    return 0


def _beats(ranked, left_id, right_id) -> bool:
    left = next(row for row in ranked if row["id"] == left_id)
    right = next(row for row in ranked if row["id"] == right_id)
    left_vs = next(item["score"] for item in left["against"] if item["id"] == right_id)
    right_vs = next(item["score"] for item in right["against"] if item["id"] == left_id)
    return left_vs > right_vs


if __name__ == "__main__":
    raise SystemExit(main())
