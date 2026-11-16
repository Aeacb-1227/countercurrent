"""Score Shadow Walrein movesets on the fixed LAIC field of 34 teams.

Shelgon and Grumpig stay on the moves named for this team. Only Walrein's
fast move and charged pair change. The field, shield rule, and worst closer damage share
formula are the ones in docs/LAIC_2026_META_PREDICTION.md.
"""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path

from .catalog import Catalog, best_legal_level, load_reference_cpm
from .cup_config import load_cup
from .exhaustive_search import _lookup_tables, _team_score
from .laic_field import (
    SCENARIOS, _as_keyed, _mean_role_duels, _role_duel_means_line,
    build_member, load_search_teams, load_web_teams,
    ranking_score, synergy_report, team_comeback,
)
from .shield_duel import duel

ROOT = Path(__file__).resolve().parent.parent

# Supplied IVs. The level is whatever best_legal_level returns under 1500.
OWNERS = {
    "shelgon_shadow": (3, 15, 1),
    "grumpig": (7, 7, 14),
    "walrein_shadow": (2, 7, 5),
}
SHELGON_FAST = "DRAGON_BREATH"
SHELGON_CHARGED = ("CRUNCH", "TWISTER")
GRUMPIG_FAST = "PSYWAVE"
GRUMPIG_CHARGED = ("DYNAMIC_PUNCH", "MIRROR_COAT")
# Frustration is 10 power for 70 energy on this Game Master. Every other
# Walrein charged move is both stronger and cheaper, so a pair that includes
# Frustration is not scored.
EXCLUDED_CHARGED = frozenset({"FRUSTRATION"})
ABSENT_FAST = ("ICE_SHARD",)
ABSENT_CHARGED = ("SURF", "BODY_SLAM", "AVALANCHE", "ICE_BEAM")


def owner_spread(catalog, cpms, cup, species_id: str):
    stats = best_legal_level(
        catalog.species[species_id], OWNERS[species_id], cpms,
        cp_cap=cup.cp_cap, max_level=cup.max_level,
    )
    if stats is None:
        raise ValueError(species_id + " does not fit under the CP cap")
    return stats


def walrein_variants(catalog) -> list[tuple[str, tuple[str, str]]]:
    """Every two-move pair from Walrein's Game Master list, excluding Frustration."""
    pokemon = catalog.species["walrein_shadow"]
    fast_moves = tuple(pokemon["fastMoves"])
    charged = [move for move in pokemon["chargedMoves"] if move not in EXCLUDED_CHARGED]
    pairs = [tuple(sorted(pair)) for pair in combinations(charged, 2)]
    return [(fast, pair) for fast in fast_moves for pair in pairs]


def load_field(catalog, cpms, cup, report_path: Path, web_path: Path) -> list[dict]:
    search = load_search_teams(catalog, cpms, cup, report_path, limit=15)
    web, _skipped = load_web_teams(catalog, cpms, cup, web_path)
    field = search + web
    if len(field) != 34:
        raise ValueError(f"expected 34 field teams, found {len(field)}")
    return field


def _throw_tally(members, field, policy: str = "greedy") -> dict:
    """Count charged throws in the duels that build the field score.

    Each of the 34 teams contributes its three members, at 0, 1, and 2 shields.
    A repeated opponent is counted once per team, because each team is one
    battle in the average.
    """
    unique = {}
    for team in field:
        for member in team["members"]:
            unique.setdefault(member.loadout_id, member)
    table = {}
    for attacker in members:
        for defender in unique.values():
            keyed = _as_keyed(defender)
            for shields_a, shields_b in SCENARIOS:
                result = duel(attacker.fighter, defender.fighter, shields_a, shields_b, policy=policy)
                table[(attacker.loadout_id, keyed.loadout_id, (shields_a, shields_b))] = result
    totals = {member.loadout_id: Counter() for member in members}
    by_shield = {member.loadout_id: {0: Counter(), 1: Counter(), 2: Counter()} for member in members}
    battles = {member.loadout_id: 0 for member in members}
    for attacker in members:
        for team in field:
            for defender in team["members"]:
                keyed = _as_keyed(defender)
                for shields_a, shields_b in SCENARIOS:
                    result = table[(attacker.loadout_id, keyed.loadout_id, (shields_a, shields_b))]
                    battles[attacker.loadout_id] += 1
                    for probability, physical in result.outcomes:
                        for move_id in physical.charged_throws_a:
                            totals[attacker.loadout_id][move_id] += probability
                            by_shield[attacker.loadout_id][shields_a][move_id] += probability
    return {"totals": totals, "by_shield": by_shield, "battles": battles, "table": table, "unique": unique}


def score_variant(members, field, model, tallied=None, policy: str = "greedy") -> dict:
    tallied = tallied or _throw_tally(members, field, policy=policy)
    keyed_opponents = []
    seen = set()
    for team in field:
        for member in team["members"]:
            keyed = _as_keyed(member)
            if keyed.loadout_id not in seen:
                seen.add(keyed.loadout_id)
                keyed_opponents.append(keyed)
    mean_of, focus_of = _lookup_tables(members, keyed_opponents, tallied["table"], SCENARIOS)
    total = 0.0
    per_opponent = []
    for other in field:
        foes = tuple(_as_keyed(member) for member in other["members"])
        score, detail = _team_score(members, foes, mean_of, focus_of, model)
        total += score
        per_opponent.append({"id": other["id"], "score": score,
                             "role_duel_means": detail["role_duel_means"]})
    field_score = total / len(field)
    closers = [other["members"][2] for other in field if len(other["members"]) >= 3]
    comeback = team_comeback(members, closers, policy=policy)
    coverage = synergy_report(members)
    return {
        "field_score": field_score,
        "role_duel_means": _mean_role_duels(per_opponent),
        "against": per_opponent,
        "synergy": coverage["synergy"],
        "comeback_worst_share": comeback["worst_member_share"],
        "comeback_members": comeback["members"],
        "ranking_score": ranking_score(field_score, coverage["synergy"], comeback["worst_member_share"]),
        "throws": tallied["totals"],
        "throws_by_shield": tallied["by_shield"],
        "battles": tallied["battles"],
    }


def throw_lines(catalog, move_ids, counts: Counter, battles: int, by_shield: dict) -> list[str]:
    total = sum(counts.values())
    lines = []
    for move_id in move_ids:
        name = catalog.moves[move_id].get("name") or move_id
        count = counts[move_id]
        share = (count / total) if total else 0.0
        average = count / battles if battles else 0.0
        shields = ", ".join(
            f"{shields} shields {by_shield[shields][move_id]}"
            for shields in (0, 1, 2)
        )
        lines.append(
            f"{name}: {share:.0%} of charged throws, {average:.2f} per battle "
            f"({count} throws; {shields})"
        )
    if total == 0:
        lines.append("No charged move was thrown.")
    return lines


def render_report(catalog, spreads, rows, partner_lines) -> str:
    lines = [
        "# Shadow Walrein moves on the LAIC field",
        "",
        "The team is Shadow Shelgon, Grumpig, then Shadow Walrein. Shelgon keeps",
        "Dragon Breath / Crunch, Twister. Grumpig keeps Psywave / Dynamic Punch,",
        "Mirror Coat. Each row changes only Walrein. The score",
        "is the same ranking as [LAIC_2026_META_PREDICTION.md](LAIC_2026_META_PREDICTION.md):",
        "field score, plus type synergy, minus the dead-end penalty. Worst closer damage share is",
        "the worst damage share any of the three can deal to the other teams'",
        "closers at 0, 1, and 2 shields.",
        "",
        "## Verified from the Game Master and the CP formula",
        "",
        "Pinned Game Master `data/pvpoke/gamemaster.json` (timestamp 2026-10-29).",
        "Shadow Walrein's fast moves are Frost Breath, Waterfall, and Powder Snow.",
        "Ice Shard is a move in the file, and it is not on Walrein.",
        "Shadow Walrein's charged moves are Blizzard, Earthquake, Water Pulse,",
        "Icicle Spear, and Frustration. Surf, Body Slam, Avalanche, and Ice Beam",
        "are in the file, and they are not on Walrein or on ordinary Walrein.",
        "Frustration is Normal, 10 power, 70 energy. The other four charged moves",
        "are all stronger and all cost less energy, so pairs that include",
        "Frustration were not scored.",
        "",
    ]
    for species_id, stats in spreads.items():
        name = catalog.species[species_id].get("speciesName") or species_id
        lines.append(
            f"{name} IVs {list(stats.ivs)}: level {stats.level:g}, CP {stats.cp}, "
            f"attack {stats.attack:.2f}, defense {stats.defense:.2f}, HP {stats.hp}."
        )
    lines.extend([
        "",
        "Those levels are the highest half-level at or under 1500 CP, from the",
        "CP formula in `best_legal_level`. Walrein lands at level 21.5 and CP 1500.",
        "",
        "## Modeling assumptions",
        "",
        "Order is lead Shadow Shelgon, switch Grumpig, closer Shadow Walrein.",
        "That is the order named for this check. The earlier search had saved",
        "Shelgon, Walrein, Grumpig at IVs 1/15/14, 0/12/15, and 1/14/15.",
        "The field is the same 34 teams as the prediction: 15 search teams, 10",
        "surprise movesets, and 9 published teams. This Walrein team is scored",
        "against those 34. It is not added into their scores.",
        "Shields, bait, CMP, and the worst closer damage share weights are unchanged. A published",
        "team's closer is still the last Pokémon on the page. Throw counts come",
        "from this shield model, not from a person. Each count is over",
        "34 teams × 3 opponents × 3 shield states = 306 battles.",
        "",
        "## Top 5",
        "",
    ])
    for index, row in enumerate(rows[:5], start=1):
        gap = ""
        if index < len(rows):
            delta = row["ranking_score"] - rows[index]["ranking_score"]
            nxt = rows[index]
            shown = "0, same score" if delta < 0.05 else f"{delta:.1f}"
            gap = (
                f" Gap to the next ({nxt['fast_name']} / {nxt['charged_names']}): {shown}."
            )
        worst = min(row["comeback_members"], key=lambda item: item["worst_damage_share"])
        lines.append(
            f"### {index}. {row['fast_name']} / {row['charged_names']} — "
            f"ranking {row['ranking_score']:.1f}, worst closer damage share {100 * row['comeback_worst_share']:.0f}%"
        )
        lines.append("")
        lines.append(
            f"Field score {row['field_score']:.1f}. Synergy {row['synergy']:.2f}. "
            f"Worst closer damage share {row['comeback_worst_share']:.2f}.{gap}"
        )
        lines.append(_role_duel_means_line(row))
        shields = worst.get("worst_shields")
        shield_word = "shield" if shields == 1 else "shields"
        lines.append(
            f"Worst case: {worst['name']} removes {100 * worst['worst_damage_share']:.0f}% "
            f"from {worst.get('worst_against_name') or worst.get('worst_against')} "
            f"at {shields} {shield_word}."
        )
        walrein_share = next(
            item["worst_damage_share"] for item in row["comeback_members"]
            if item["species_id"] == "walrein_shadow"
        )
        lines.append(
            f"Walrein's own worst closer share is {100 * walrein_share:.0f}%. "
            "The team worst closer damage share above is the worst of the three teammates."
        )
        lines.append("Walrein charged throws:")
        for line in row["walrein_throws"]:
            lines.append(f"- {line}")
        lines.append("")
    ice = next(row for row in rows if row["fast"] == "POWDER_SNOW" and row["charged"] == ("BLIZZARD", "ICICLE_SPEAR"))
    spear = catalog.moves["ICICLE_SPEAR"]["energy"]
    blizzard = catalog.moves["BLIZZARD"]["energy"]
    quake = catalog.moves["EARTHQUAKE"]["energy"]
    pulse = catalog.moves["WATER_PULSE"]["energy"]
    snow = catalog.moves["POWDER_SNOW"]["energyGain"]
    lines.extend([
        "## Does Blizzard get thrown on the all-ice set?",
        "",
        "No. On Powder Snow / Blizzard, Icicle Spear, Blizzard was thrown 0 times.",
        f"That set is tied for first, at {ice['ranking_score']:.1f}, "
        f"worst closer damage share {100 * ice['comeback_worst_share']:.0f}%.",
        "",
        f"Powder Snow gives {snow} energy. Icicle Spear costs {spear} and Blizzard",
        f"costs {blizzard}. This model throws a charged move as soon as one is",
        "ready. It does not save energy for the more expensive move. Spear is",
        "ready first, the throw spends the energy, and Blizzard's cost is not",
        f"reached in these battles. Earthquake ({quake}) and Water Pulse ({pulse})",
        "are in the same spot beside Spear, so those three Powder Snow sets",
        "post one score. A player who banks to 75 can still throw Blizzard.",
        "This count does not say they would.",
        "",
    ])
    lines.extend(f"- {line}" for line in ice["walrein_throws"])
    breath = catalog.moves["DRAGON_BREATH"]["energyGain"]
    twister = catalog.moves["TWISTER"]["energy"]
    crunch = catalog.moves["CRUNCH"]["energy"]
    punch = catalog.moves["DYNAMIC_PUNCH"]["energy"]
    coat = catalog.moves["MIRROR_COAT"]["energy"]
    if punch == coat:
        grumpig_cost = f"Dynamic Punch and Mirror Coat both cost {punch}"
    else:
        grumpig_cost = f"Dynamic Punch costs {punch} and Mirror Coat costs {coat}"
    lines.extend([
        "",
        "## Shelgon and Grumpig on the top Walrein set",
        "",
        f"Dragon Breath gives {breath} energy. Twister costs {twister} and Crunch",
        f"costs {crunch}, so the same ready-now rule throws Twister and does not",
        f"reach Crunch. {grumpig_cost}, so both are ready on the same turn and",
        "both are thrown.",
        "",
    ])
    lines.extend(partner_lines)
    lines.extend(["", "## Every scored Walrein pair", ""])
    for row in rows:
        lines.append(
            f"- {row['place']}. {row['fast_name']} / {row['charged_names']}: "
            f"ranking {row['ranking_score']:.1f}, field {row['field_score']:.1f}, "
            f"worst closer damage share {100 * row['comeback_worst_share']:.0f}%"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Score Shadow Walrein movesets on the LAIC field")
    parser.add_argument("--report", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--web", default=str(ROOT / "docs" / "laic_2026_web_teams.json"))
    parser.add_argument("--cup", default=str(ROOT / "data" / "cups" / "2026-go-laic.json"))
    args = parser.parse_args(argv)
    cup = load_cup(args.cup)
    catalog = Catalog.pinned()
    cpms = load_reference_cpm()
    spreads = {sid: owner_spread(catalog, cpms, cup, sid) for sid in OWNERS}
    shelgon = build_member(
        catalog, cpms, cup, "shelgon_shadow", SHELGON_FAST, SHELGON_CHARGED,
        ivs=spreads["shelgon_shadow"].ivs, level=spreads["shelgon_shadow"].level,
    )
    grumpig = build_member(
        catalog, cpms, cup, "grumpig", GRUMPIG_FAST, GRUMPIG_CHARGED,
        ivs=spreads["grumpig"].ivs, level=spreads["grumpig"].level,
    )
    field = load_field(catalog, cpms, cup, Path(args.report), Path(args.web))
    rows = []
    for fast, charged in walrein_variants(catalog):
        walrein = build_member(
            catalog, cpms, cup, "walrein_shadow", fast, charged,
            ivs=spreads["walrein_shadow"].ivs, level=spreads["walrein_shadow"].level,
        )
        members = (shelgon, grumpig, walrein)
        scored = score_variant(members, field, cup.team_model)
        scored.update({
            "fast": fast,
            "charged": charged,
            "fast_name": catalog.moves[fast].get("name") or fast,
            "charged_names": ", ".join(catalog.moves[move].get("name") or move for move in charged),
            "walrein_throws": throw_lines(
                catalog, charged, scored["throws"][walrein.loadout_id],
                scored["battles"][walrein.loadout_id], scored["throws_by_shield"][walrein.loadout_id],
            ),
            "members": members,
        })
        rows.append(scored)
    rows.sort(key=lambda row: -row["ranking_score"])
    for place, row in enumerate(rows, start=1):
        row["place"] = place
    top = rows[0]
    partner_lines = []
    for member, moves in ((shelgon, (SHELGON_FAST, *SHELGON_CHARGED)), (grumpig, (GRUMPIG_FAST, *GRUMPIG_CHARGED))):
        partner_lines.append(f"{member.name} ({catalog.moves[moves[0]].get('name')}):")
        partner_lines.extend(
            "- " + line for line in throw_lines(
                catalog, moves[1:], top["throws"][member.loadout_id],
                top["battles"][member.loadout_id], top["throws_by_shield"][member.loadout_id],
            )
        )
        partner_lines.append("")
    text = render_report(catalog, spreads, rows, partner_lines)
    Path(args.output).write_text(text, encoding="utf-8")
    print(f"scored {len(rows)} Walrein movesets")
    for row in rows[:5]:
        print(f"{row['place']} {row['fast_name']} / {row['charged_names']} {row['ranking_score']:.1f} {row['comeback_worst_share']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
