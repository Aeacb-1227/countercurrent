import json
from pathlib import Path
import unittest

from countercurrent.sync_sources import normalize, validate


FIXTURES = Path(__file__).parent / "fixtures/sync"
MASTER = (FIXTURES / "pokeminers.json").read_bytes()
HISTORY = (FIXTURES / "gobattlelog.json").read_bytes()


def parse(source, raw):
    data = normalize(source, raw, {"league": "great"})
    validate(source, data, {"origin": "import"})
    return data


class SyncSourceTests(unittest.TestCase):
    def test_keeps_pvp_moves_and_learnsets_without_noncombat_fields(self):
        data = parse("pokeminers", MASTER)
        mon = data["pokemon"]["V0087_POKEMON_DEWGONG"]
        self.assertEqual(mon["quickMoves"], ["FROST_BREATH_FAST"])
        self.assertEqual(mon["cinematicMoves"], ["ICY_WIND"])
        self.assertEqual(mon["stats"]["baseAttack"], 139)
        self.assertNotIn("pokedexHeightM", mon)
        moves = data["combat_moves"]
        self.assertEqual(len(moves), 2)
        self.assertNotIn("vfxName", moves["COMBAT_V0218_MOVE_FROST_BREATH_FAST"])
        self.assertEqual(moves["COMBAT_V0111_MOVE_ICY_WIND"], {
            "uniqueId": "ICY_WIND", "type": "POKEMON_TYPE_ICE", "power": 60,
            "energyDelta": -45, "buffs": {"targetAttackStatStageChange": -1,
                                          "buffActivationChance": 1},
        })

    def test_numeric_move_ids_must_still_resolve(self):
        raw = MASTER.replace(b'"ICY_WIND"', b"111")
        mon = parse("pokeminers", raw)["pokemon"]["V0087_POKEMON_DEWGONG"]
        self.assertEqual(mon["cinematicMoves"], [111])
        with self.assertRaises(ValueError):
            parse("pokeminers", raw.replace(b"[111]", b"[910]"))

    def test_rejects_inconsistent_or_partial_game_master(self):
        rows = json.loads(MASTER)
        for raw in (
            b"[]", json.dumps(rows + rows[:1]).encode(), json.dumps(rows[1:]).encode(),
            MASTER.replace(b"V0087_POKEMON_DEWGONG", b"OTHER", 1),
            MASTER.replace(b"ICY_WIND", b"UNKNOWN_MOVE", 1),
            MASTER.replace(b'"FROST_BREATH_FAST"', b'"ICY_WIND"', 1),
            MASTER.replace(b'"type": "POKEMON_TYPE_WATER"', b'"type": "WATER"'),
            json.dumps(rows + [json.loads(json.dumps(rows[0]).replace("V0087", "V0088"))]).encode(),
            MASTER.replace(b"139", b"true"), MASTER.replace(b"-45", b"-101"),
            MASTER.replace(b"60", b"1e999"), MASTER.replace(b"60", b"NaN"),
            MASTER.replace(b'"power": 60', b'"power": 60, "power": 70'),
            MASTER.replace(b'"buffActivationChance": 1', b'"buffActivationChance": 2'),
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse("pokeminers", raw)

    def test_only_complete_ordered_opponents_contribute_to_counts_and_utc_window(self):
        self.assertEqual(parse("gobattlelog", HISTORY), {
            "teams": [{"species_ids": ["azumarill", "skarmory", "altaria"], "count": 2}],
            "incomplete": 1, "window_start": "2024-12-31", "window_end": "2025-01-01",
        })

    def test_distinct_leads_stay_separate_regardless_of_record_order(self):
        feed = json.loads(HISTORY)
        feed["records"][0]["oppo_team"] = "altaria/skarmory/azumarill"
        teams = parse("gobattlelog", json.dumps(feed).encode())["teams"]
        self.assertEqual(teams, [
            {"species_ids": ["altaria", "skarmory", "azumarill"], "count": 1},
            {"species_ids": ["azumarill", "skarmory", "altaria"], "count": 1},
        ])
        feed["records"].reverse()
        self.assertEqual(parse("gobattlelog", json.dumps(feed).encode())["teams"], teams)

    def test_cannot_publish_only_incomplete_battles(self):
        feed = json.loads(HISTORY)
        feed["records"] = feed["records"][-1:]
        with self.assertRaises(ValueError):
            parse("gobattlelog", json.dumps(feed).encode())

    def test_rejects_invalid_history_without_echoing_private_data(self):
        for old, new in (
            (b"great", b"master"), (b'"idx": 1', b'"idx": 0'),
            (b"1735689600.25", b"-1"), (b"azumarill:", b"skarmory:"),
            (b"?/altaria", b"altaria"),
            (b"azumarill:", b"private-note-canary:"),
        ):
            with self.subTest(old=old, new=new), self.assertRaises(ValueError) as error:
                parse("gobattlelog", HISTORY.replace(old, new))
            self.assertNotIn("canary", str(error.exception))
