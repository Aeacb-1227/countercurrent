"""Compare Countercurrent's 1v1 duel against PvPoke's own battle code.

Steps (see README.md in this folder):

  python scripts/pvpoke_parity/parity.py make-cases --out /tmp/cases.json
  node scripts/pvpoke_parity/run_pvpoke.js <pvpoke checkout> \
      data/pvpoke/gamemaster.json /tmp/cases.json /tmp/pvpoke_out.json
  python scripts/pvpoke_parity/parity.py compare /tmp/cases.json /tmp/pvpoke_out.json

Cases use one Charged Attack per side by default, so Charged Attack choice
cannot differ and the comparison isolates timing, damage, and energy. Moves
with a buff chance between 0 and 1, special damage methods, Return,
Frustration, and form-change species are skipped.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from countercurrent.catalog import Catalog, load_reference_cpm  # noqa: E402
from countercurrent.iv_analysis import iv_options  # noqa: E402
from countercurrent.shield_duel import duel, make_fighter  # noqa: E402
from research_engine.battle_state_core import Combatant, Move  # noqa: E402

GM = ROOT / "data" / "pvpoke" / "gamemaster.json"


def _plain(catalog, move_id):
    move = Move.from_gm(catalog.moves[move_id])
    return not move.damage_method and move.buff_apply_chance in (0, 1)


def make_cases(seed: int, count: int, charged: int, shields, cp_cap: int, max_level: float):
    catalog = Catalog.pinned(source_only=True)
    cpms = load_reference_cpm()
    rng = random.Random(seed)
    pool = [p for p in catalog.raw["pokemon"]
            if p.get("released") and not p.get("formChange")
            and "mega" not in (p.get("tags") or ())]
    rng.shuffle(pool)
    picks = []
    for pokemon in pool:
        if len(picks) >= count:
            break
        best = iv_options(pokemon, cpms, cp_cap=cp_cap, max_level=max_level, top_n=1).top_stat_product
        if best is None:
            continue
        fast = [m for m in pokemon["fastMoves"] if m != "TRANSFORM" and _plain(catalog, m)]
        charged_pool = [m for m in pokemon["chargedMoves"]
                        if m not in ("RETURN", "FRUSTRATION") and _plain(catalog, m)]
        if not fast or len(charged_pool) < charged:
            continue
        picks.append({
            "species_id": pokemon["speciesId"], "types": pokemon["types"],
            "shadow": "shadow" in (pokemon.get("tags") or ()),
            "level": best.level, "ivs": list(best.ivs),
            "attack": best.attack, "defense": best.defense, "hp": best.hp,
            "fast_move": rng.choice(fast), "charged_moves": rng.sample(charged_pool, charged),
        })
    cases = []
    for i in range(len(picks)):
        for j in range(i + 1, len(picks)):
            for pair in shields:
                cases.append({"a": picks[i], "b": picks[j], "shields": list(pair), "cp_cap": cp_cap})
    return {
        "seed": seed, "species": len(picks), "charged_per_side": charged,
        "gamemaster_sha256": sha256(GM.read_bytes()).hexdigest(), "cases": cases,
    }


def _fighter(catalog, side):
    return make_fighter(
        side["species_id"], tuple(side["types"]), side["attack"], side["defense"], side["hp"],
        side["shadow"], Move.from_gm(catalog.moves[side["fast_move"]]),
        tuple(Move.from_gm(catalog.moves[m]) for m in side["charged_moves"]),
    )


def _winner(hp_a, hp_b):
    if hp_a > 0 and hp_b <= 0:
        return "a"
    if hp_b > 0 and hp_a <= 0:
        return "b"
    return None


def compare(cases_payload: dict, pvpoke: list) -> dict:
    catalog = Catalog.pinned(source_only=True)
    cases = cases_payload["cases"]
    if len(cases) != len(pvpoke):
        raise ValueError("PvPoke output does not match the case count")
    by_shield: dict[str, Counter] = {}
    examples = []
    for case, theirs in zip(cases, pvpoke):
        a, b = case["a"], case["b"]
        # Fail loudly if PvPoke did not build the same Pokémon.
        if (abs(theirs["attack_a"] - a["attack"]) > 1e-9 or theirs["hp_max_a"] != a["hp"]
                or abs(theirs["attack_b"] - b["attack"]) > 1e-9 or theirs["hp_max_b"] != b["hp"]
                or theirs["moves_a"] != [a["fast_move"], *a["charged_moves"]]
                or theirs["moves_b"] != [b["fast_move"], *b["charged_moves"]]):
            raise ValueError("PvPoke built a different Pokémon for " + a["species_id"] + " vs " + b["species_id"])
        ours = duel(_fighter(catalog, a), _fighter(catalog, b), *case["shields"])
        key = "{}-{}".format(*case["shields"])
        tally = by_shield.setdefault(key, Counter())
        tally["cases"] += 1
        same_hp = ours.hp_a == theirs["hp_a"] and ours.hp_b == theirs["hp_b"]
        tally["same_final_hp"] += same_hp
        tally["same_winner"] += ours.winner == _winner(theirs["hp_a"], theirs["hp_b"])
        if not same_hp and len(examples) < 20:
            examples.append({
                "a": f"{a['species_id']} {a['fast_move']} {'+'.join(a['charged_moves'])}",
                "b": f"{b['species_id']} {b['fast_move']} {'+'.join(b['charged_moves'])}",
                "shields": case["shields"],
                "countercurrent_hp": [ours.hp_a, ours.hp_b],
                "pvpoke_hp": [theirs["hp_a"], theirs["hp_b"]],
            })
    return {"by_shields": {k: dict(v) for k, v in sorted(by_shield.items())}, "examples": examples}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("make-cases")
    make.add_argument("--out", required=True)
    make.add_argument("--seed", type=int, default=7)
    make.add_argument("--species", type=int, default=30)
    make.add_argument("--charged", type=int, choices=(1, 2), default=1)
    make.add_argument("--shields", default="0-0", help="comma list such as 0-0,1-1,2-2")
    make.add_argument("--cp-cap", type=int, default=1500)
    make.add_argument("--max-level", type=float, default=51)
    cmp_ = sub.add_parser("compare")
    cmp_.add_argument("cases")
    cmp_.add_argument("pvpoke_out")
    args = parser.parse_args(argv)
    if args.command == "make-cases":
        shields = [tuple(int(x) for x in item.split("-")) for item in args.shields.split(",")]
        payload = make_cases(args.seed, args.species, args.charged, shields, args.cp_cap, args.max_level)
        Path(args.out).write_text(json.dumps(payload), encoding="utf-8")
        print(f"species {payload['species']} cases {len(payload['cases'])}")
        return 0
    report = compare(json.loads(Path(args.cases).read_text(encoding="utf-8")),
                     json.loads(Path(args.pvpoke_out).read_text(encoding="utf-8")))
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
