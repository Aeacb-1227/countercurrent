"""Print per-hit Great League damage for the Season 29 power changes.

Usage: python scripts/season29_probe.py [GAMEMASTER_PATH]
(default: data/pvpoke/gamemaster.json)

Each attacker and defender uses the fixed level and IVs in BUILDS (PvPoke's
cp1500 defaults in the pre-season pin), so a later change to PvPoke's default
IVs cannot move the expected numbers. Base stats and moves come from the Game
Master being checked. Damage comes from Countercurrent's battle core
(research_engine.battle_state_core.ordinary_damage), so this probes the data
the engine actually reads. Expected outputs are recorded in
docs/SEASON29_MOVE_UPDATE.md.
"""
import json
import sys
from math import floor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research_engine"))
from battle_state_core import Combatant, Move, ordinary_damage  # noqa: E402

BUILDS = {"machamp": [18, 5, 15, 12], "registeel": [22.5, 8, 15, 14], "azumarill": [43, 4, 15, 13], "quagsire": [28.5, 4, 15, 10], "landorus_therian": [14, 6, 9, 15], "thundurus_therian": [15, 5, 12, 13], "tornadus_therian": [17, 6, 14, 12], "magcargo": [36.5, 5, 12, 15], "weezing_galarian": [24.5, 4, 14, 13], "gardevoir": [18, 4, 9, 15]}  # level, atk IV, def IV, hp IV

CASES = [
    ("machamp", "CROSS_CHOP", "registeel"),
    ("machamp", "ROCK_SLIDE", "azumarill"),
    ("quagsire", "MUD_BOMB", "registeel"),
    ("landorus_therian", "SANDSEAR_STORM", "registeel"),
    ("thundurus_therian", "WILDBOLT_STORM", "azumarill"),
    ("tornadus_therian", "BLEAKWIND_STORM", "azumarill"),
    ("magcargo", "HEAT_WAVE", "registeel"),
    ("weezing_galarian", "BRUTAL_SWING", "azumarill"),
    ("gardevoir", "SYNCHRONOISE", "azumarill"),
]


def main(path=None):
    gm_path = Path(path) if path else ROOT / "data/pvpoke/gamemaster.json"
    gm = json.loads(gm_path.read_text())
    cpm = json.loads((ROOT / "data/reference/cpms_pvpoke.json").read_text())
    species = {p["speciesId"]: p for p in gm["pokemon"]}
    moves = {m["moveId"]: m for m in gm["moves"]}

    def build(sid):
        p = species[sid]
        level, a, d, h = BUILDS[sid]
        m = cpm["values"][round((level - cpm["level_start"]) / cpm["level_step"])]
        b = p["baseStats"]
        hp = max(10, floor((b["hp"] + h) * m))
        types = tuple(t for t in p["types"] if t != "none")
        return Combatant(sid, types, (b["atk"] + a) * m, (b["def"] + d) * m, hp, hp)

    for atk, mid, dfn in CASES:
        mv = Move.from_gm(moves[mid])
        a, d = build(atk), build(dfn)
        dmg = ordinary_damage(a, d, mv)
        print(f"{atk} {mid} power={moves[mid]['power']} energy={moves[mid]['energy']} -> {dfn} "
              f"damage={dmg} defender_hp={d.max_hp} hits_to_ko={-(-d.max_hp // dmg)}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
