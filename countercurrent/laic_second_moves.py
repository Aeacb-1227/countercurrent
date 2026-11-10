"""David's LAIC team under the bank charged-move policy.

Shadow Shelgon, Grumpig, and Shadow Walrein use the supplied IVs. The opponent
field is the same 34 teams as the prediction, including Snowy Castform.
Snowy Castform is not one of his Pokémon, so it is not a recommendation.
"""
from __future__ import annotations

import argparse
from itertools import combinations
from pathlib import Path

from .catalog import Catalog, load_reference_cpm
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
            f"comeback {100 * row['comeback_worst_share']:.0f}%"
        )
        lines.append("")
        lines.append(
            f"Field score {row['field_score']:.1f}. Synergy {row['synergy']:.2f}. "
            f"Comeback worst share {row['comeback_worst_share']:.2f}.{gap}"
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
            f"comeback {100 * row['comeback_worst_share']:.0f}% — {row['label']}"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Score second-move sets with the bank policy")
    parser.add_argument("--report", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--web", default=str(ROOT / "docs" / "laic_2026_web_teams.json"))
    parser.add_argument("--cup", default=str(ROOT / "data" / "cups" / "2026-go-laic.json"))
    args = parser.parse_args(argv)
    cup = load_cup(args.cup)
    catalog = Catalog.pinned()
    cpms = load_reference_cpm()
    spreads = {
        sid: owner_spread(catalog, cpms, cup, sid)
        for sid in ("shelgon_shadow", "grumpig", "walrein_shadow")
    }
    field = load_field(catalog, cpms, cup, Path(args.report), Path(args.web))
    rows = score_grid(catalog, cpms, cup, spreads, field)
    Path(args.output).write_text(render(catalog, spreads, rows), encoding="utf-8")
    print(f"scored {len(rows)} sets")
    for row in rows[:5]:
        print(f"{row['place']} {row['ranking_score']:.1f} {row['comeback_worst_share']:.2f} {row['label']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
