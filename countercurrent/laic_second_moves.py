"""David's LAIC team under the bank charged-move policy.

Shadow Shelgon, Grumpig, and Shadow Walrein use the supplied IVs. The opponent
field is the same 34 teams as the prediction, including Snowy Castform.
Snowy Castform is not one of his Pokémon, so it is not a recommendation.
"""
from __future__ import annotations

import argparse
from itertools import combinations
from pathlib import Path

from research_engine.battle_state_core import Move

from .catalog import Catalog, load_reference_cpm
from .classification_build import charged_move_roles
from .cup_config import load_cup
from .laic_field import build_member
from .laic_walrein_movesets import (
    load_field, owner_spread, score_variant, throw_lines,
)

ROOT = Path(__file__).resolve().parent.parent
POLICY = "bank"

SHELGON_SETS = (
    ("DRAGON_BREATH", ("CRUNCH", "TWISTER")),
    ("DRAGON_BREATH", ("DRAGON_PULSE", "TWISTER")),
    ("DRAGON_BREATH", ("FLAMETHROWER", "TWISTER")),
    ("DRAGON_BREATH", ("CRUNCH", "DRAGON_PULSE")),
)
WALREIN_FAST = "POWDER_SNOW"
WALREIN_ANCHOR = "ICICLE_SPEAR"
WALREIN_SECONDS = ("BLIZZARD", "EARTHQUAKE", "WATER_PULSE")
GRUMPIG_FASTS = ("PSYWAVE", "EXTRASENSORY")
GRUMPIG_CHARGED = ("DYNAMIC_PUNCH", "MIRROR_COAT", "PSYCHIC", "SHADOW_BALL")
NOT_ON_GRUMPIG = ("NIGHT_SHADE", "TRAILBLAZE")
NOT_ON_SHELGON = ("RETURN",)


def grid_specs(catalog) -> list[dict]:
    pokemon = catalog.species["grumpig"]
    missing = [move for move in NOT_ON_GRUMPIG if move not in set(pokemon["chargedMoves"])]
    if missing != list(NOT_ON_GRUMPIG):
        raise ValueError("expected Night Shade and Trailblaze to be absent")
    shelgon = catalog.species["shelgon_shadow"]
    if "RETURN" in set(shelgon.get("chargedMoves") or ()):
        raise ValueError("Shadow Shelgon has Return in this Game Master")
    if "FRUSTRATION" not in set(shelgon.get("chargedMoves") or ()):
        raise ValueError("Shadow Shelgon is missing Frustration")
    rows = []
    for second in WALREIN_SECONDS:
        charged = tuple(sorted((WALREIN_ANCHOR, second)))
        for fast, shelgon_charged in SHELGON_SETS:
            for gfast in GRUMPIG_FASTS:
                for pair in combinations(GRUMPIG_CHARGED, 2):
                    rows.append({
                        "walrein": (WALREIN_FAST, charged),
                        "shelgon": (fast, shelgon_charged),
                        "grumpig": (gfast, tuple(sorted(pair))),
                    })
    return rows


def _names(catalog, fast, charged) -> str:
    fast_name = catalog.moves[fast].get("name") or fast
    charged_names = ", ".join(catalog.moves[move].get("name") or move for move in charged)
    return f"{fast_name} / {charged_names}"


def score_grid(catalog, cpms, cup, spreads, field) -> list[dict]:
    scored = []
    for spec in grid_specs(catalog):
        members = []
        built = {}
        for species_id, key in (
            ("shelgon_shadow", "shelgon"),
            ("grumpig", "grumpig"),
            ("walrein_shadow", "walrein"),
        ):
            fast, charged = spec[key]
            member = build_member(
                catalog, cpms, cup, species_id, fast, charged,
                ivs=spreads[species_id].ivs, level=spreads[species_id].level,
            )
            built[key] = member
            members.append(member)
        result = score_variant(tuple(members), field, cup.team_model, policy=POLICY)
        result["spec"] = spec
        result["built"] = built
        result["label"] = " / ".join(
            f"{built[key].name} ({_names(catalog, *spec[key])})"
            for key in ("shelgon", "grumpig", "walrein")
        )
        scored.append(result)
    scored.sort(key=lambda row: -row["ranking_score"])
    for place, row in enumerate(scored, start=1):
        row["place"] = place
    return scored


def _member_block(catalog, row, key) -> list[str]:
    member = row["built"][key]
    fast, charged = row["spec"][key]
    lines = [f"{member.name} — {_names(catalog, fast, charged)}"]
    lines.extend(
        "- " + line for line in throw_lines(
            catalog, charged, row["throws"][member.loadout_id],
            row["battles"][member.loadout_id], row["throws_by_shield"][member.loadout_id],
        )
    )
    return lines


def render(catalog, spreads, rows) -> str:
    lines = [
        "# Second charged moves on the LAIC field",
        "",
        "This uses the `bank` policy. The older `greedy` policy throws the first",
        "ready charged move and never reads the classification. `bank` reads",
        "bait, nuke, coverage, and debuff from `charged_move_roles`.",
        "",
        "## Verified from the Game Master and the CP formula",
        "",
        "Shadow Walrein's second moves here are Blizzard, Earthquake, and Water",
        "Pulse, each with Powder Snow and Icicle Spear. Shadow Shelgon does not",
        "have Return. Frustration is on Shadow Shelgon and is Normal, 10 power,",
        "70 energy, so it is not in the grid. The other Shelgon pairs are Twister",
        "with Crunch, Dragon Pulse, or Flamethrower, plus Dragon Pulse with Crunch.",
        "Grumpig's charged moves are Dynamic Punch, Mirror Coat, Psychic, and",
        "Shadow Ball. Night Shade and Trailblaze are not on Grumpig. The fast",
        "moves tried are Psywave and Extrasensory.",
        "",
    ]
    for species_id, stats in spreads.items():
        name = catalog.species[species_id].get("speciesName") or species_id
        lines.append(
            f"{name} IVs {list(stats.ivs)}: level {stats.level:g}, CP {stats.cp}."
        )
    lines.extend([
        "",
        "## Modeling assumptions",
        "",
        "Order is lead Shadow Shelgon, switch Grumpig, closer Shadow Walrein.",
        "The opponent field is the same 34 teams as the prediction, and Snowy",
        "Castform stays in that field. He has no Snowy Castform, so a team that",
        "includes one is not a recommendation for him. Throw counts are this",
        "model, not recorded presses. Each Pokémon is counted over 306 battles",
        "(34 teams, 3 opponents, 3 shield states).",
        "",
        "## Best sets under the bank policy",
        "",
    ])
    for row in rows[:5]:
        nxt = rows[row["place"]] if row["place"] < len(rows) else None
        gap = ""
        if nxt is not None:
            delta = row["ranking_score"] - nxt["ranking_score"]
            shown = "0, same score" if delta < 0.05 else f"{delta:.1f}"
            gap = f" Gap to the next set: {shown}."
        worst = min(row["comeback_members"], key=lambda item: item["worst_damage_share"])
        lines.append(
            f"### {row['place']}. ranking {row['ranking_score']:.1f}, "
            f"worst closer damage share {100 * row['comeback_worst_share']:.0f}%"
        )
        lines.append("")
        lines.append(
            f"Field score {row['field_score']:.1f}. Synergy {row['synergy']:.2f}. "
            f"Worst closer damage share {row['comeback_worst_share']:.2f}.{gap}"
        )
        lines.append(row["label"] + ".")
        lines.append(
            f"Worst case: {worst['name']} removes {100 * worst['worst_damage_share']:.0f}% "
            f"from {worst.get('worst_against_name') or worst.get('worst_against')}."
        )
        for key in ("shelgon", "grumpig", "walrein"):
            lines.extend(_member_block(catalog, row, key))
        lines.append("")
    lines.extend(["## Every scored set", ""])
    for row in rows:
        lines.append(
            f"- {row['place']}. ranking {row['ranking_score']:.1f}, "
            f"field {row['field_score']:.1f}, "
            f"worst closer damage share {100 * row['comeback_worst_share']:.0f}% — {row['label']}"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


DAVID_BEST = {
    "shelgon": ("DRAGON_BREATH", ("FLAMETHROWER", "TWISTER")),
    "grumpig": ("PSYWAVE", ("DYNAMIC_PUNCH", "SHADOW_BALL")),
    "walrein": ("POWDER_SNOW", ("ICICLE_SPEAR", "WATER_PULSE")),
}


def _has_castform(members) -> bool:
    return any("castform" in member.species_id for member in members)


def best_bait_pair(catalog, species_id):
    pokemon = catalog.species[species_id]
    charged = []
    for move_id in pokemon.get("chargedMoves") or ():
        if move_id == "FRUSTRATION":
            continue
        charged.append(Move.from_gm(catalog.moves[move_id]))
    best = None
    best_raw = 0.0
    for pair in combinations(charged, 2):
        roles = charged_move_roles(pair, pokemon.get("types") or ())
        if roles["bait_raw"] > best_raw:
            best_raw = roles["bait_raw"]
            best = tuple(sorted(move.move_id for move in pair))
    return best, best_raw


def nuke_candidates(catalog, cpms, cup, field) -> list[dict]:
    """One swap per species onto a field team, using that species' strongest bait pair.

    Greedy play never reaches the expensive move, so these sets were tied with
    the cheap-move-only version in the older search.
    """
    found = []
    for team in field:
        for index, member in enumerate(team["members"]):
            pair, raw = best_bait_pair(catalog, member.species_id)
            if not pair or raw <= 0:
                continue
            if tuple(sorted(member.charged)) == pair:
                continue
            found.append((raw, team, index, member, pair))
    found.sort(key=lambda item: -item[0])
    seen = set()
    extras = []
    for raw, team, index, member, pair in found:
        if member.species_id in seen:
            continue
        seen.add(member.species_id)
        swapped = build_member(
            catalog, cpms, cup, member.species_id, member.fast, pair,
            ivs=member.ivs, level=member.level,
        )
        members = list(team["members"])
        members[index] = swapped
        extras.append({
            "id": f"nuke-{member.species_id}",
            "origin": "nuke",
            "members": tuple(members),
            "bait_raw": raw,
            "source_team": team["id"],
        })
        if len(extras) >= 12:
            break
    return extras


def _candidate_row(catalog, members, field, model, team_id, origin, label):
    opponents = [team for team in field if team["id"] != team_id]
    scored = score_variant(tuple(members), opponents, model, policy=POLICY)
    scored.update({
        "id": team_id,
        "origin": origin,
        "label": label,
        "members": members,
        "castform": _has_castform(members),
    })
    return scored


def _team_label(catalog, members) -> str:
    parts = []
    for member in members:
        fast = catalog.moves[member.fast].get("name") or member.fast
        charged = ", ".join(catalog.moves[move].get("name") or move for move in member.charged)
        parts.append(f"{member.name} ({fast} / {charged})")
    return " / ".join(parts)


def rerank(catalog, cpms, cup, spreads, field, previous=None) -> str:
    rows = []
    for team in field:
        rows.append(_candidate_row(
            catalog, team["members"], field, cup.team_model, team["id"], team["origin"],
            _team_label(catalog, team["members"]),
        ))
    david_members = []
    for species_id, key in (
        ("shelgon_shadow", "shelgon"),
        ("grumpig", "grumpig"),
        ("walrein_shadow", "walrein"),
    ):
        fast, charged = DAVID_BEST[key]
        david_members.append(build_member(
            catalog, cpms, cup, species_id, fast, charged,
            ivs=spreads[species_id].ivs, level=spreads[species_id].level,
        ))
    rows.append(_candidate_row(
        catalog, tuple(david_members), field, cup.team_model, "david-best", "david",
        _team_label(catalog, david_members),
    ))
    for extra in nuke_candidates(catalog, cpms, cup, field):
        rows.append(_candidate_row(
            catalog, extra["members"], field, cup.team_model, extra["id"], "nuke",
            _team_label(catalog, extra["members"]) + f" (from {extra['source_team']})",
        ))
    rows.sort(key=lambda row: -row["ranking_score"])
    recommended = [row for row in rows if not row["castform"]]
    lines = [
        "",
        "## Rerank under the bank policy",
        "",
        "The 15 search teams, 10 surprise sets, and 9 published teams were scored",
        "again with `bank`. Snowy Castform teams stay in the opponent field and",
        "are left out of the recommendation list. Extra rows are the same teams",
        "with a species' classified bait-and-nuke pair swapped in, because greedy",
        "play never threw that expensive move.",
        "",
    ]
    best = recommended[0]
    david = next(row for row in rows if row["id"] == "david-best")
    still = best["id"] == "david-best"
    lines.append(
        "Shadow Shelgon / Grumpig / Shadow Walrein "
        + ("is" if still else "is not")
        + " the best Castform-free team. "
        f"Its ranking is {david['ranking_score']:.1f}, worst closer damage share "
        f"{100 * david['comeback_worst_share']:.0f}%. "
        f"The best Castform-free score is {best['ranking_score']:.1f} "
        f"({best['label']}). His score averages all 34 opponents. Each original "
        "team averages the other 33, so a team is not scored against itself."
    )
    lines.append("")
    lines.append("### Top 5 recommendations, Castform excluded")
    lines.append("")
    for place, row in enumerate(recommended[:5], start=1):
        nxt = recommended[place] if place < len(recommended) else None
        gap = ""
        if nxt is not None:
            delta = row["ranking_score"] - nxt["ranking_score"]
            shown = "0, same score" if delta < 0.05 else f"{delta:.1f}"
            gap = f" Gap to the next: {shown}."
        lines.append(
            f"{place}. ranking {row['ranking_score']:.1f}, field {row['field_score']:.1f}, "
            f"worst closer damage share {100 * row['comeback_worst_share']:.0f}%.{gap} {row['label']}"
        )
    lines.append("")
    castform_rows = [row for row in rows if row["castform"]]
    if castform_rows:
        leader = castform_rows[0]
        lines.append(
            f"Highest Snowy Castform team still in the field: {leader['label']} "
            f"at ranking {leader['ranking_score']:.1f}, worst closer damage share "
            f"{100 * leader['comeback_worst_share']:.0f}%. It is not recommended."
        )
        lines.append("")
    if previous:
        old_ids = [row["id"] for row in previous]
        new_ids = [row["id"] for row in rows if row["origin"] != "nuke" and row["id"] != "david-best"]
        moved = [
            team_id for team_id in old_ids
            if team_id in new_ids and old_ids.index(team_id) != new_ids.index(team_id)
        ]
        lines.append(
            f"Order changes among the original 34: {len(moved)} teams moved. "
            + (", ".join(moved[:12]) if moved else "None.")
        )
        lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Score second-move sets with the bank policy")
    parser.add_argument("--report", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--web", default=str(ROOT / "docs" / "laic_2026_web_teams.json"))
    parser.add_argument("--cup", default=str(ROOT / "data" / "cups" / "2026-go-laic.json"))
    parser.add_argument("--previous", default="")
    parser.add_argument("--rerank-only", action="store_true")
    args = parser.parse_args(argv)
    cup = load_cup(args.cup)
    catalog = Catalog.pinned()
    cpms = load_reference_cpm()
    spreads = {
        sid: owner_spread(catalog, cpms, cup, sid)
        for sid in ("shelgon_shadow", "grumpig", "walrein_shadow")
    }
    field = load_field(catalog, cpms, cup, Path(args.report), Path(args.web))
    output = Path(args.output)
    if not args.rerank_only:
        rows = score_grid(catalog, cpms, cup, spreads, field)
        output.write_text(render(catalog, spreads, rows), encoding="utf-8")
        print(f"scored {len(rows)} sets")
        for row in rows[:5]:
            print(f"{row['place']} {row['ranking_score']:.1f} {row['comeback_worst_share']:.2f} {row['label']}")
    previous = None
    if args.previous:
        import json
        previous = json.loads(Path(args.previous).read_text(encoding="utf-8"))["ranked"]
    section = rerank(catalog, cpms, cup, spreads, field, previous)
    with output.open("a", encoding="utf-8") as handle:
        handle.write(section)
    print(section.splitlines()[4] if len(section.splitlines()) > 4 else section[:400])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
