"""Guard against fabricated observations caused by string-to-tuple coercion."""
import json
import unittest
from dataclasses import replace
from datetime import date

from countercurrent.observations import Observation, read_jsonl
from countercurrent.decision_evidence import ShieldEvent, load_events
from countercurrent.action_evidence import ActionOpportunity, read_opportunities
from countercurrent.move_cast_evidence import CastContext, CastRecord, read_casts


def observation():
    return {
        "source": "source", "battle_id": "1", "observed_date": "2026-10-08",
        "format_id": "great-mega", "league": "great",
        "source_kind": "firsthand", "opponent_lead": "altaria",
        "opponent_backline": ["cramorant", None],
        "opponent_moves_seen": [["altaria", "DRAGON_BREATH"]],
    }


def shield():
    return {
        "source": "clip", "battle_id": "1", "event_id": "s1",
        "date": "2026-10-08", "format_id": "great-mega",
        "league": "great", "source_kind": "firsthand", "role": "opponent",
        "defender": "altaria", "attacker": "cramorant",
        "shields_available": 1, "action": "shield",
        "previous_attacks_seen": ["FLY"],
    }


def action():
    return {
        "source": "clip", "battle_id": "1", "event_id": "a1",
        "date": "2026-10-08", "format_id": "great-mega",
        "league": "great", "source_kind": "firsthand", "role": "opponent",
        "kind": "switch_timing", "actor_species": "altaria",
        "opposing_species": "cramorant", "action": "stay",
        "eligibility_proof": "timer_unlocked_and_bench_available",
        "actor_shields": 1, "opposing_shields": 1,
        "evidence_ref": "clip#00:30", "publicly_revealed_opponent": ["melmetal"],
    }


def cast():
    return {
        "source": "clip", "battle_id": "1", "event_id": "c1",
        "date": "2026-10-08",
        "context": {
            "format_id": "great-mega", "league": "great",
            "source_kind": "firsthand", "role": "opponent",
            "actor_species": "cramorant", "facing_species": "altaria",
            "actor_shields": 1, "opposing_shields": 1,
            "previously_revealed_casts": ["FLY"],
        },
        "cast_move": "DIVE", "evidence_ref": "clip#00:40",
    }


class EvidenceArrayShapeTests(unittest.TestCase):
    def test_valid_observation_arrays_preserve_positive_and_unknown_fields(self):
        result=read_jsonl([json.dumps(observation())])[0]
        self.assertEqual(result.opponent_backline, ("cramorant",None))
        self.assertEqual(result.opponent_moves_seen, (("altaria","DRAGON_BREATH"),))

    def test_backline_string_cannot_become_two_observed_members(self):
        sample=observation()
        sample["opponent_backline"]="ab"
        with self.assertRaisesRegex(ValueError,"opponent_backline.*JSON array"):
            read_jsonl([json.dumps(sample)])
        valid=read_jsonl([json.dumps(observation())])[0]
        with self.assertRaisesRegex(ValueError,"Backline"):
            replace(valid,opponent_backline="ab")  # scalar, not pair

    def test_move_sighting_strings_cannot_become_pair_of_characters(self):
        sample=observation()
        sample["opponent_moves_seen"]=["AB"]
        with self.assertRaisesRegex(ValueError,"opponent_moves_seen member.*JSON array"):
            read_jsonl([json.dumps(sample)])
        sample["opponent_moves_seen"]="AB"
        with self.assertRaisesRegex(ValueError,"opponent_moves_seen.*JSON array"):
            read_jsonl([json.dumps(sample)])
        valid=read_jsonl([json.dumps(observation())])[0]
        with self.assertRaisesRegex(ValueError,"Invalid moves-seen"):
            replace(valid,opponent_moves_seen=("AB",))

    def test_shield_history_must_be_array_not_string(self):
        sample=shield()
        sample["previous_attacks_seen"]="AB"
        with self.assertRaisesRegex(ValueError,"previous_attacks_seen.*JSON array"):
            load_events([json.dumps(sample)])
        valid=load_events([json.dumps(shield())])[0]
        self.assertEqual(valid.previous_attacks_seen,("FLY",))
        with self.assertRaisesRegex(ValueError,"Invalid revealed attack"):
            replace(valid,previous_attacks_seen="AB")

    def test_action_revealed_opponents_must_be_array_not_string(self):
        sample=action()
        sample["publicly_revealed_opponent"]="AB"
        with self.assertRaisesRegex(ValueError,"publicly_revealed_opponent.*JSON array"):
            read_opportunities([json.dumps(sample)])
        self.assertEqual(read_opportunities([json.dumps(action())])[0].publicly_revealed_opponent,
                         ("melmetal",))

    def test_cast_history_must_be_array_not_string(self):
        sample=cast()
        sample["context"]["previously_revealed_casts"]="AB"
        with self.assertRaisesRegex(ValueError,"previously_revealed_casts.*JSON array"):
            read_casts([json.dumps(sample)])
        self.assertEqual(read_casts([json.dumps(cast())])[0].context.previously_revealed_casts,
                         ("FLY",))

    def test_omitted_optional_array_fields_preserve_empty_defaults(self):
        obj=observation()
        obj.pop("opponent_backline")
        obj.pop("opponent_moves_seen")
        row=read_jsonl([json.dumps(obj)])[0]
        self.assertEqual(row.opponent_backline,(None,None))
        self.assertEqual(row.opponent_moves_seen,())
        sh=shield()
        sh.pop("previous_attacks_seen")
        self.assertEqual(load_events([json.dumps(sh)])[0].previous_attacks_seen,())
        act=action()
        act.pop("publicly_revealed_opponent")
        self.assertEqual(read_opportunities([json.dumps(act)])[0].publicly_revealed_opponent,())
        ca=cast()
        ca["context"].pop("previously_revealed_casts")
        self.assertEqual(read_casts([json.dumps(ca)])[0].context.previously_revealed_casts,())


if __name__=="__main__":
    unittest.main()
