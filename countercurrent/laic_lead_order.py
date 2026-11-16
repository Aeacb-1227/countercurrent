"""Six lead orders of David's LAIC team against the teams from one night.

Each result is a forced faint sequence on the bank policy. Shields are shared.
There are no voluntary switches, catches, or choice of replacement.
Snowy Castform is not on his team. Cramorant is scored only in the
Froslass section, through the shield duel's gulp missile.
"""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import permutations
from pathlib import Path

from .catalog import Catalog, best_legal_level, load_reference_cpm
from .classification_build import charged_move_roles
from .cup_config import eligible_species, load_cup, species_name_index
from .iv_analysis import iv_options
from .laic_field import build_member
from .laic_walrein_movesets import OWNERS, load_field, owner_spread
from .shield_duel import fight_three
from research_engine.battle_state_core import Move

ROOT = Path(__file__).resolve().parent.parent
SHIELDS = ((0, 0), (1, 1), (2, 2))
BASELINE = ("Shelgon", "Grumpig", "Walrein")

OPPONENTS = (
    {"id": "1", "names": ("Swalot", "Dusknoir", "Crustle"), "his": "W"},
    {"id": "2", "names": ("Froslass", "Cramorant", "Rillaboom"), "his": "W"},
    {"id": "3", "names": ("Swalot", "Blastoise", "Aurorus"), "his": "L"},
    {"id": "4", "names": ("Shadow Machamp", "Fearow", "Altaria"), "his": "L"},
    {"id": "5", "names": ("Cetitan", "Crustle", "Swalot"), "his": "L"},
    {"id": "6", "names": ("Decidueye", "Dusknoir", "Lapras"), "his": "L"},
    {"id": "7", "names": ("Swalot", "Cetitan", "Lapras"), "his": "L"},
    {"id": "8", "names": ("Cradily", "Marowak", "Feraligatr"), "his": "L"},
)


def _forms(catalog, label: str) -> list[str]:
    needle = label.lower().replace("shadow ", "")
    hits = []
    for sid, pokemon in catalog.species.items():
        text = f"{pokemon.get('speciesName') or ''} {sid}".lower()
        if needle in text or needle.replace(" ", "") in sid:
            hits.append(sid)
    if label.lower().startswith("shadow "):
        hits = [sid for sid in hits if sid.endswith("_shadow") or "shadow" in sid]
    return hits


def choose_form(catalog, eligible_ids, label: str) -> tuple[str | None, str]:
    hits = _forms(catalog, label)
    if label == "Decidueye":
        hisui = [sid for sid in hits if "hisui" in sid and sid in eligible_ids]
        ordinary = [sid for sid in hits if sid in eligible_ids and "hisui" not in sid]
        if hisui and ordinary:
            return hisui[0], "Both Decidueye forms are legal in this cup file. Hisuian is used, as requested when both are legal."
        if hisui:
            return hisui[0], "Only Hisuian Decidueye is legal in this cup file."
        if ordinary:
            return ordinary[0], "Only the ordinary Decidueye is legal in this cup file."
        return None, "No Decidueye form is legal in this cup file."
    if label == "Marowak":
        legal = []
        for sid in hits:
            pokemon = catalog.species[sid]
            types = set(pokemon.get("types") or ())
            if sid in eligible_ids and "fire" not in types:
                legal.append(sid)
        if not legal:
            return None, "No non-Fire Marowak is legal in this cup file."
        plain = [sid for sid in legal if sid == "marowak"]
        chosen = plain[0] if plain else legal[0]
        return chosen, "Alolan Marowak is Fire/Ghost, so the Fire ban removes it. Kanto Marowak is the form used."
    if label == "Cramorant":
        return None, "Cramorant changes form. The ordinary duel does not score it, so this team is skipped."
    legal = [sid for sid in hits if sid in eligible_ids]
    banned = [sid for sid in hits if sid not in eligible_ids]
    if label == "Altaria":
        exact = [sid for sid in hits if sid == "altaria" or catalog.species[sid].get("speciesName") == "Altaria"]
        chosen = exact[0] if exact else (hits[0] if hits else None)
        if chosen is None:
            return None, "Altaria is not in the Game Master."
        return chosen, "Altaria is on the cup's named ban list. It is still simulated because it was on a team he faced. The build is not a cup-legal recommendation."
    if not legal:
        return None, f"No legal form for {label}. Candidates: {', '.join(hits[:6]) or 'none'}."
    if label.startswith("Shadow"):
        shadows = [sid for sid in legal if "shadow" in sid]
        if shadows:
            return shadows[0], "Shadow form from the cup-legal list."
    exact = [sid for sid in legal if catalog.species[sid].get("speciesName") == label]
    return (exact or legal)[0], "Cup-legal form."


def _field_moves(field) -> dict[str, list]:
    grouped: dict[str, list] = {}
    for team in field:
        for member in team["members"]:
            grouped.setdefault(member.species_id, []).append(member)
    return grouped


def assume_member(catalog, cpms, cup, species_id, field_members) -> tuple[object, str]:
    pokemon = catalog.species[species_id]
    copies = field_members.get(species_id) or []
    if copies:
        counts = Counter((member.fast, tuple(member.charged)) for member in copies)
        (fast, charged), _n = counts.most_common(1)[0]
        sample = next(member for member in copies if member.fast == fast and tuple(member.charged) == charged)
        note = (
            f"Moves and IVs copied from the existing 34-team field "
            f"({counts[(fast, charged)]} of {len(copies)} copies): "
            f"level {sample.level:g}, IVs {list(sample.ivs)}."
        )
        member = build_member(
            catalog, cpms, cup, species_id, fast, charged,
            ivs=sample.ivs, level=sample.level,
        )
        return member, note
    summary = iv_options(pokemon, cpms, cp_cap=cup.cp_cap, max_level=cup.max_level, top_n=1)
    stats = summary.top_stat_product
    if stats is None:
        stats = best_legal_level(pokemon, (0, 15, 15), cpms, cp_cap=cup.cp_cap, max_level=cup.max_level)
    charged_moves = []
    for move_id in pokemon.get("chargedMoves") or ():
        if move_id == "FRUSTRATION":
            continue
        charged_moves.append(Move.from_gm(catalog.moves[move_id]))
    best_pair = None
    best_raw = -1.0
    for pair in __import__("itertools").combinations(charged_moves, 2):
        roles = charged_move_roles(pair, pokemon.get("types") or ())
        score = roles["bait_raw"] if roles["bait_raw"] > 0 else roles["nuke_raw"]
        if score > best_raw:
            best_raw = score
            best_pair = tuple(move.move_id for move in sorted(pair, key=lambda move: move.energy_cost))
    fast_ids = list(pokemon.get("fastMoves") or ())
    types = {typing for typing in (pokemon.get("types") or ()) if typing != "none"}
    stab_fast = [move_id for move_id in fast_ids if catalog.moves[move_id]["type"] in types]
    fast_pool = stab_fast or fast_ids
    fast = max(
        fast_pool,
        key=lambda move_id: catalog.moves[move_id].get("energyGain", 0) / max(catalog.moves[move_id].get("turns") or 1, 1),
    )
    member = build_member(
        catalog, cpms, cup, species_id, fast, best_pair,
        ivs=stats.ivs, level=stats.level,
    )
    note = (
        "Not in the 34-team field. Rank-1 stat product under 1500, "
        f"level {stats.level:g}, IVs {list(stats.ivs)}. "
        "Fast move is the highest energy per turn among same-type fast moves. "
        "Charged pair is the classification bait pair when one exists, otherwise the highest nuke score."
    )
    return member, note


def david_members(catalog, cpms, cup, spreads, shelgon_charged):
    specs = {
        "Shelgon": ("shelgon_shadow", "DRAGON_BREATH", shelgon_charged),
        "Grumpig": ("grumpig", "PSYWAVE", ("DYNAMIC_PUNCH", "SHADOW_BALL")),
        "Walrein": ("walrein_shadow", "POWDER_SNOW", ("ICICLE_SPEAR", "WATER_PULSE")),
    }
    built = {}
    for name, (sid, fast, charged) in specs.items():
        built[name] = build_member(
            catalog, cpms, cup, sid, fast, charged,
            ivs=spreads[sid].ivs, level=spreads[sid].level,
        )
    return built


def score_order(order, opponents, policy="bank") -> list[dict]:
    rows = []
    for opp in opponents:
        scenarios = []
        for shields in SHIELDS:
            result = fight_three(
                tuple(member.fighter for member in order),
                tuple(member.fighter for member in opp["members"]),
                shields[0], shields[1], policy=policy,
            )
            scenarios.append(result)
        rating = sum(row["rating"] for row in scenarios) / len(scenarios)
        wins = sum(row["won"] for row in scenarios)
        comebacks = sum(row["comeback"] for row in scenarios)
        rows.append({
            "id": opp["id"],
            "rating": rating,
            "scenario_wins": wins,
            "team_win": wins >= 2,
            "comebacks": comebacks,
            "scenarios": len(scenarios),
        })
    return rows


def summarize(matchups) -> dict:
    return {
        "average": sum(row["rating"] for row in matchups) / len(matchups),
        "team_wins": sum(row["team_win"] for row in matchups),
        "scenario_wins": sum(row["scenario_wins"] for row in matchups),
        "scenarios": sum(row["scenarios"] for row in matchups),
        "comebacks": sum(row["comebacks"] for row in matchups),
    }


def render(built_notes, orders, baseline_name, flame_note, skipped) -> str:
    lines = [
        "# Lead order against tonight's teams",
        "",
        "David's team is Shadow Shelgon, Grumpig, and Shadow Walrein at the",
        "supplied IVs. Shelgon is Dragon Breath / Twister, Crunch. Grumpig is",
        "Psywave / Dynamic Punch, Shadow Ball. Walrein is Powder Snow /",
        "Icicle Spear, Water Pulse. The charged-move rule is `bank`.",
        "",
        "## Verified",
        "",
        "Each number below uses a forced faint sequence: the lead fights, and",
        "the next listed Pokémon enters when one faints. This model has",
        "no voluntary switches, catches, or choice of replacement; order is",
        "only the faint sequence, not a full GBL game. Real-time switch",
        "deadlines remain unresolved in issue #119. Shields are shared across the",
        "three shield starts 0-0, 1-1, and 2-2. A team win means at least two of",
        "those three battles were won. Wins after the lead faints is the share of battles",
        "where the lead fainted and the team still won. His W/L marks are his",
        "labels for the night, not sim results.",
        "",
    ]
    if skipped:
        lines.append("Skipped:")
        for row in skipped:
            lines.append(f"- Team {row['id']} ({', '.join(row['names'])}), he marked {row['his']}: {row['reason']}")
        lines.append("")
    lines.extend(["## Assumptions", ""])
    for note in built_notes:
        lines.append(f"- {note}")
    lines.extend([
        "",
        "This is not the full switch-clock team battle. A new Pokémon enters",
        "only when the active one faints. There is no voluntary switch.",
        "",
        "## Six orders",
        "",
        "The current order is Shelgon, Grumpig, Walrein.",
        "",
    ])
    base = next(row for row in orders if row["names"] == baseline_name)
    for row in orders:
        summary = row["summary"]
        rate = 100.0 * summary["comebacks"] / summary["scenarios"]
        lines.append(
            f"- {', '.join(row['names'])}: average {summary['average']:.1f}, "
            f"wins {summary['team_wins']} of {len(row['matchups'])} teams "
            f"({summary['scenario_wins']} of {summary['scenarios']} battles), "
            f"wins after the lead faints {rate:.0f}%."
        )
    lines.extend(["", "## Flips versus Shelgon, Grumpig, Walrein", ""])
    for row in orders:
        if row["names"] == baseline_name:
            continue
        flips = []
        for left, right in zip(base["matchups"], row["matchups"]):
            if left["team_win"] != right["team_win"]:
                direction = "win to loss" if left["team_win"] else "loss to win"
                flips.append(
                    f"team {left['id']} {direction} "
                    f"({left['rating']:.0f} to {right['rating']:.0f})"
                )
        if not flips:
            lines.append(f"- {', '.join(row['names'])}: no team-win flips.")
        else:
            lines.append(f"- {', '.join(row['names'])}: " + "; ".join(flips) + ".")
    lines.append("")
    lines.append(
        "A flip is a change in the 2-of-3 team win. The averages beside it can"
        " sit near 500 when only one shield scenario changes."
    )
    lines.extend(["", "## Flamethrower instead of Crunch", "", flame_note, ""])
    return "\n".join(lines) + "\n"


def froslass_section(catalog, cpms, cup, spreads, field) -> str:
    """Six David orders versus Froslass, Cramorant, Rillaboom."""
    grouped = _field_moves(field)
    members = []
    notes = []
    for name, explicit in (
        ("Froslass", None),
        ("Cramorant", ("PECK", ("DIVE", "FLY"))),
        ("Rillaboom", None),
    ):
        species_id, why = choose_form(catalog, {p["speciesId"] for p in __import__("countercurrent.cup_config", fromlist=["eligible_species"]).eligible_species(catalog, cup)[0]}, name) if name != "Cramorant" else ("cramorant", "Form change is scored by the shield duel.")
        if name == "Cramorant":
            species_id, why = "cramorant", (
                "Peck / Dive, Fly is the moveset from the skipped DoctorPokeGoGo team. "
                "It is not in the 34-team field. Dive is what arms Gulp Missile."
            )
            fast, charged = explicit
            member = build_member(
                catalog, cpms, cup, species_id, fast, charged, allow_form_change=True,
            )
            notes.append(f"Cramorant ({species_id}). {why} Level {member.level:g}, IVs {list(member.ivs)}.")
        else:
            from countercurrent.cup_config import eligible_species as eligible_fn
            species_id, why = choose_form(
                catalog, {p["speciesId"] for p in eligible_fn(catalog, cup)[0]}, name,
            )
            if species_id is None:
                raise ValueError(why)
            member, move_note = assume_member(catalog, cpms, cup, species_id, grouped)
            notes.append(
                f"{name} ({species_id}). {why} {move_note} "
                f"Moves: {member.fast} / {', '.join(member.charged)}."
            )
        members.append(member)
    opponent = {"id": "cram", "names": ("Froslass", "Cramorant", "Rillaboom"), "members": tuple(members)}
    crunch = david_members(catalog, cpms, cup, spreads, ("CRUNCH", "TWISTER"))
    rows = []
    for names in permutations(BASELINE):
        matchups = score_order(tuple(crunch[name] for name in names), [opponent])
        rows.append({"names": names, "matchups": matchups, "summary": summarize(matchups)})
    rows.sort(key=lambda row: -row["summary"]["average"])
    lines = [
        "",
        "## Froslass / Cramorant / Rillaboom",
        "",
        "This team was skipped above because Cramorant changes form. The shield",
        "duel now calls the same Gulp Missile handler as the full battle. The",
        "opponent order is Froslass, then Cramorant, then Rillaboom. David's",
        "Shelgon still has Twister and Crunch. The same six orders and the same",
        "0-0, 1-1, and 2-2 shield starts are used. Minior is still not scored.",
        "",
    ]
    if not field:
        lines.append(
            "The saved 34-team report is not on this machine, so Froslass and "
            "Rillaboom were not copied from that field. They use the rank-1 "
            "stat product and the classification bait pair."
        )
        lines.append("")
    for note in notes:
        lines.append(f"- {note}")
    lines.append("")
    base = next(row for row in rows if row["names"] == BASELINE)
    for row in rows:
        summary = row["summary"]
        match = row["matchups"][0]
        rate = 100.0 * summary["comebacks"] / summary["scenarios"]
        lines.append(
            f"- {', '.join(row['names'])}: average {summary['average']:.1f}, "
            f"team win {match['team_win']}, "
            f"{match['scenario_wins']} of {match['scenarios']} battles, "
            f"wins after the lead faints {rate:.0f}%."
        )
    lines.extend(["", "Versus Shelgon, Grumpig, Walrein on this one team:", ""])
    base_win = base["matchups"][0]["team_win"]
    base_rating = base["matchups"][0]["rating"]
    for row in rows:
        if row["names"] == BASELINE:
            continue
        match = row["matchups"][0]
        if match["team_win"] != base_win:
            direction = "win to loss" if base_win else "loss to win"
            lines.append(
                f"- {', '.join(row['names'])}: {direction} "
                f"({base_rating:.0f} to {match['rating']:.0f})."
            )
        else:
            lines.append(
                f"- {', '.join(row['names'])}: same team-win as the current order "
                f"({base_rating:.0f} to {match['rating']:.0f})."
            )
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Lead orders versus one night of teams")
    parser.add_argument("--report", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--web", default=str(ROOT / "docs" / "laic_2026_web_teams.json"))
    parser.add_argument("--cup", default=str(ROOT / "data" / "cups" / "2026-go-laic.json"))
    parser.add_argument("--append-froslass", action="store_true")
    args = parser.parse_args(argv)
    if args.append_froslass:
        cup = load_cup(args.cup)
        catalog = Catalog.pinned()
        cpms = load_reference_cpm()
        spreads = {sid: owner_spread(catalog, cpms, cup, sid) for sid in OWNERS}
        report = Path(args.report)
        if report.is_file():
            field = load_field(catalog, cpms, cup, report, Path(args.web))
        else:
            field = []
        section = froslass_section(catalog, cpms, cup, spreads, field)
        with Path(args.output).open("a", encoding="utf-8") as handle:
            handle.write(section)
        print(section)
        return 0
    cup = load_cup(args.cup)
    catalog = Catalog.pinned()
    cpms = load_reference_cpm()
    eligible, _counts = eligible_species(catalog, cup)
    eligible_ids = {pokemon["speciesId"] for pokemon in eligible}
    spreads = {sid: owner_spread(catalog, cpms, cup, sid) for sid in OWNERS}
    field = load_field(catalog, cpms, cup, Path(args.report), Path(args.web))
    grouped = _field_moves(field)
    notes = []
    skipped = []
    opponents = []
    for spec in OPPONENTS:
        if "Cramorant" in spec["names"]:
            skipped.append({**spec, "reason": "Cramorant changes form. The ordinary duel does not score it."})
            continue
        members = []
        ok = True
        for name in spec["names"]:
            species_id, why = choose_form(catalog, eligible_ids, name)
            if species_id is None:
                skipped.append({**spec, "reason": why})
                ok = False
                break
            member, move_note = assume_member(catalog, cpms, cup, species_id, grouped)
            members.append(member)
            notes.append(
                f"Team {spec['id']} {name} ({species_id}), he marked {spec['his']}. {why} {move_note} "
                f"Moves: {member.fast} / {', '.join(member.charged)}."
            )
        if ok:
            opponents.append({"id": spec["id"], "names": spec["names"], "members": tuple(members)})
    crunch = david_members(catalog, cpms, cup, spreads, ("CRUNCH", "TWISTER"))
    flame = david_members(catalog, cpms, cup, spreads, ("FLAMETHROWER", "TWISTER"))
    orders = []
    for names in permutations(BASELINE):
        matchups = score_order(tuple(crunch[name] for name in names), opponents)
        orders.append({"names": names, "matchups": matchups, "summary": summarize(matchups)})
    orders.sort(key=lambda row: -row["summary"]["average"])
    flame_orders = []
    for names in permutations(BASELINE):
        matchups = score_order(tuple(flame[name] for name in names), opponents)
        flame_orders.append({"names": names, "summary": summarize(matchups)})
    flame_orders.sort(key=lambda row: -row["summary"]["average"])
    crunch_best = orders[0]["names"]
    flame_best = flame_orders[0]["names"]
    if crunch_best == flame_best:
        flame_note = (
            "Flamethrower / Twister does not change the best order. "
            f"It is still {', '.join(flame_best)}, average {flame_orders[0]['summary']['average']:.1f}."
        )
    else:
        flame_note = (
            "Flamethrower / Twister changes the best order to "
            f"{', '.join(flame_best)}, average {flame_orders[0]['summary']['average']:.1f}. "
            f"With Crunch the best order is {', '.join(crunch_best)}."
        )
    text = render(notes, orders, BASELINE, flame_note, skipped)
    Path(args.output).write_text(text, encoding="utf-8")
    print(flame_note)
    for row in orders:
        summary = row["summary"]
        print(f"{', '.join(row['names'])}: {summary['average']:.1f} wins {summary['team_wins']} wins after the lead faints {summary['comebacks']}/{summary['scenarios']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
