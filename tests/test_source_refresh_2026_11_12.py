"""The 2026-11-12 PvPoke pin versus the archived 2026-10-29 pin.

No network call. The numbers are the checked-in files.
"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "data" / "pvpoke" / "gamemaster.json"
ARCHIVE = ROOT / "data" / "pvpoke" / "gamemaster-2026-10-29.json"
MOVE_FIELDS = ("type", "power", "energy", "energyGain", "turns", "cooldown", "buffs", "buffApplyChance", "buffTarget")


class SourceRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live_raw = LIVE.read_bytes()
        cls.live = json.loads(cls.live_raw)
        cls.old = json.loads(ARCHIVE.read_text(encoding="utf-8"))

    def test_live_pin_identity(self):
        self.assertEqual(self.live["timestamp"], "2026-11-12 03:17:57")
        self.assertEqual((len(self.live["pokemon"]), len(self.live["moves"])), (1753, 357))
        self.assertEqual(
            hashlib.sha256(self.live_raw).hexdigest(),
            "1d8cac793e5828ee7f8e5bec784193fcb756a0a9c4fc012b4a07dd378583ca8d",
        )

    def test_existing_move_mechanics_did_not_change(self):
        old = {row["moveId"]: row for row in self.old["moves"]}
        new = {row["moveId"]: row for row in self.live["moves"]}
        self.assertEqual(sorted(new.keys() - old.keys()), ["MOONBLAST_PLUS", "NIGHT_SHADE_PLUS", "SOAK"])
        changed = []
        for move_id in old.keys() & new.keys():
            if any(old[move_id].get(field) != new[move_id].get(field) for field in MOVE_FIELDS):
                changed.append(move_id)
        self.assertEqual(changed, [])

    def test_only_mega_stats_changed_and_new_moves_are_mega_extras(self):
        old = {row["speciesId"]: row for row in self.old["pokemon"]}
        new = {row["speciesId"]: row for row in self.live["pokemon"]}
        self.assertEqual(sorted(new.keys() - old.keys()), ["clefable_mega"])
        stat_changes = [
            sid for sid in old.keys() & new.keys()
            if old[sid].get("baseStats") != new[sid].get("baseStats")
        ]
        self.assertEqual(stat_changes, ["chandelure_mega"])
        self.assertEqual(new["chandelure_mega"]["baseStats"]["def"], 227)
        learners = []
        for sid, pokemon in new.items():
            pool = set(pokemon.get("fastMoves") or []) | set(pokemon.get("chargedMoves") or [])
            if pool & {"MOONBLAST_PLUS", "NIGHT_SHADE_PLUS", "SOAK"}:
                learners.append(sid)
        self.assertEqual(learners, [])
        self.assertEqual(new["clefable_mega"]["extraChargedMoves"], ["MOONBLAST_PLUS"])
        self.assertEqual(new["sableye_mega"]["extraChargedMoves"], ["NIGHT_SHADE_PLUS"])

    def test_laic_gbl_cup_matches_the_project_ban_list(self):
        cup = next(row for row in self.live["cups"] if row["name"] == "laic2027gbl")
        banned_types = next(row["values"] for row in cup["exclude"] if row["filterType"] == "type")
        banned_tags = next(row["values"] for row in cup["exclude"] if row["filterType"] == "tag")
        banned_ids = next(row["values"] for row in cup["exclude"] if row["filterType"] == "id")
        self.assertEqual(sorted(banned_types), ["dark", "fairy", "fire", "steel"])
        self.assertEqual(sorted(banned_tags), ["legendary", "mega", "mythical", "ultrabeast"])
        self.assertEqual(sorted(banned_ids), [
            "altaria", "annihilape", "araquanid", "chansey", "clodsire", "corsola_galarian",
            "dusclops", "furret", "jellicent", "kingdra", "medicham", "oranguru", "snorlax",
            "wobbuffet",
        ])


if __name__ == "__main__":
    unittest.main()
