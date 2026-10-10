import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from countercurrent.decision_timeline import (
    Replay, ReplayEvent, decision_information_sets, main, replay_from_json,
)


def event(turn, kind, **kwargs):
    return ReplayEvent(turn, kind, **kwargs)


def sample():
    """Third is only revealed after two irreversible decisions."""
    return Replay("b-01", date(2026, 10, 10), "great-mega", (
        event(0, "opponent_reveal", opponent_seen_index=0, species_id="cradily"),
        event(0, "own_state_observation", own_hp=125, own_energy=0,
              own_shields=2, opponent_shields=2),
        event(7, "opponent_move_seen", opponent_seen_index=0,
              move_id="BULLET_SEED", move_kind="fast"),
        event(8, "decision", choice="shield"),
        event(8, "opponent_reveal", opponent_seen_index=1, species_id="charjabug"),
        event(8, "decision", choice="switch"),
        event(17, "opponent_energy_estimate", opponent_seen_index=1,
              energy_min=30, energy_max=60, energy_basis="player_inferred"),
        event(17, "decision", choice="charge"),
        event(21, "opponent_reveal", opponent_seen_index=2, species_id="skeledirge"),
        event(22, "end", result="loss"),
    ), source_kind="player_report")


class DecisionTimelineTests(unittest.TestCase):
    def test_no_hindsight_leak_from_later_revealed_pokemon(self):
        out = decision_information_sets(sample())
        self.assertEqual(len(out["decisions"]), 3)
        before, after, later = out["decisions"]
        self.assertEqual(before["known_opponent_by_first_sighting"],
                         ["cradily", None, None])
        self.assertEqual(before["unknown_opponent_count"], 2)
        self.assertEqual(after["known_opponent_by_first_sighting"],
                         ["cradily", "charjabug", None])
        self.assertEqual(later["known_opponent_by_first_sighting"],
                         ["cradily", "charjabug", None])
        for d in out["decisions"]:
            self.assertNotIn("skeledirge", json.dumps(d))
            self.assertTrue(d["future_backline_not_backfilled"])
            self.assertFalse(d["decision_quality_evaluated"])
        self.assertTrue(out["complete_backline_revealed_by_end"])
        self.assertFalse(out["currently_eligible_for_performance_ranking"])
        self.assertFalse(out["owner_roster_accessed"])
        self.assertEqual(out["reported_outcome"], "loss")

    def test_later_move_and_energy_estimate_are_not_backfilled(self):
        out = decision_information_sets(sample())
        before, after, later = out["decisions"]
        self.assertEqual(before["moves_actually_seen_at_decision"][0]["fast"],
                         ["BULLET_SEED"])
        self.assertEqual(after["moves_actually_seen_at_decision"][1]["charged"], [])
        self.assertEqual(after["opponent_energy_estimates_not_publicly_observed"],
                         [None, None, None])
        self.assertEqual(later["opponent_energy_estimates_not_publicly_observed"][1],
                         {"min": 30, "max": 60, "basis": "player_inferred"})
        self.assertIsNone(later["opponent_energy_estimates_not_publicly_observed"][2])

    def test_unknown_third_stays_unknown_even_after_the_end(self):
        row = sample()
        partial = Replay(row.battle_id, row.observed_date, row.format_id,
                         tuple(e for e in row.events if e.kind != "opponent_reveal"
                               or e.opponent_seen_index != 2),
                         row.source_kind)
        result = decision_information_sets(partial)
        self.assertFalse(result["complete_backline_revealed_by_end"])
        self.assertIsNone(result["decisions"][-1]["known_opponent_by_first_sighting"][2])

    def test_source_and_digest_roundtrip_are_stable(self):
        original = sample()
        payload = {
            "battle_id": original.battle_id,
            "observed_date": original.observed_date.isoformat(),
            "format_id": original.format_id,
            "events": [vars(e) for e in original.events],
            "source_kind": original.source_kind,
        }
        recovered = replay_from_json(json.loads(json.dumps(payload)))
        self.assertEqual(recovered, original)
        self.assertEqual(
            decision_information_sets(recovered)["events_digest_sha256"],
            decision_information_sets(original)["events_digest_sha256"])

    def test_unknown_or_late_information_never_becomes_a_public_fact(self):
        bad = [
            (event(0, "opponent_reveal", opponent_seen_index=0,
                   species_id="?"), "invent"),
            (event(0, "opponent_energy_estimate", opponent_seen_index=0,
                   energy_min=30, energy_max=50), "fields"),
            (event(0, "opponent_energy_estimate", opponent_seen_index=0,
                   energy_min=30, energy_max=50, energy_basis="observed"), "inferred"),
            (event(0, "decision", choice="predict_ghost_in_back"), "decision"),
            (event(0, "opponent_reveal", opponent_seen_index=0,
                   species_id="charjabug", own_energy=100), "fields"),
        ]
        for item, message in bad:
            with self.subTest(event=item), self.assertRaisesRegex(ValueError, message):
                event(0, "opponent_reveal", opponent_seen_index=0,
                      species_id="cradily") if False else Replay(
                    "bad", date(2026, 10, 10), "great-mega", (
                        event(0, "opponent_reveal", opponent_seen_index=0,
                              species_id="cradily"),
                        item,
                    )) if item.kind in ("opponent_energy_estimate", "decision") and False \
                    else ReplayEvent(**vars(item))
        with self.assertRaisesRegex(ValueError, "before reveal"):
            decision_information_sets(Replay(
                "bad", date(2026, 10, 10), "great-mega", (
                    event(0, "opponent_energy_estimate", opponent_seen_index=0,
                          energy_min=10, energy_max=20,
                          energy_basis="player_inferred"),
                )))

    def test_rejects_conflicting_or_unordered_sightings(self):
        cases = [
            (event(0, "opponent_reveal", opponent_seen_index=1,
                   species_id="charjabug"), "backline"),
            (event(0, "opponent_reveal", opponent_seen_index=0,
                   species_id="skeledirge"), "lead identity"),
            (event(0, "opponent_reveal", opponent_seen_index=2,
                   species_id="skeledirge"), "contiguous"),
            (event(0, "opponent_move_seen", opponent_seen_index=1,
                   move_id="BITE", move_kind="fast"), "unrevealed"),
        ]
        for item, msg in cases:
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, msg):
                decision_information_sets(Replay(
                    "bad", date(2026, 10, 10), "great-mega", (
                        event(0, "opponent_reveal", opponent_seen_index=0,
                              species_id="cradily"), item)))
        with self.assertRaisesRegex(ValueError, "chronological"):
            Replay("bad", date(2026, 10, 10), "great-mega",
                   (event(3, "decision", choice="charge"),
                    event(2, "decision", choice="wait")))
        with self.assertRaisesRegex(ValueError, "End event"):
            Replay("bad", date(2026, 10, 10), "great-mega",
                   (event(3, "end", result="loss"),
                    event(3, "decision", choice="shield")))

    def test_rejects_more_than_equipped_move_slots(self):
        events = [event(0, "opponent_reveal", opponent_seen_index=0,
                        species_id="cradily")]
        for i, mid in enumerate(("STONE_EDGE", "ROCK_SLIDE", "ROCK_TOMB")):
            events.append(event(i, "opponent_move_seen", opponent_seen_index=0,
                                move_id=mid, move_kind="charged"))
        with self.assertRaisesRegex(ValueError, "slots"):
            decision_information_sets(Replay(
                "b-1", date(2026, 10, 10), "great-mega", tuple(events)))

    def test_strict_json_schema_and_recording_claims(self):
        template = {"battle_id": "b-1", "observed_date": "2026-10-10",
                    "format_id": "great-mega",
                    "events": [{"kind": "decision", "turn": 0,
                                "choice": "stay"}]}
        for bad in ({**template, "unknown_species": "skeledirge"},
                    {**template, "events": "jsonl"},
                    {**template, "events": [{"turn": True, "kind": "decision",
                                             "choice": "stay"}]},
                    {**template, "events": [{"turn": 0, "kind": "decision",
                                             "choice": "stay", "future_third":
                                             "skeledirge"}]},
                    {**template, "source_kind": "recording_reviewed"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                replay_from_json(bad)

    def test_private_cli_reads_local_file_without_network_or_repo_write(self):
        original = sample()
        payload = {"battle_id": original.battle_id,
                   "observed_date": original.observed_date.isoformat(),
                   "format_id": original.format_id,
                   "events": [vars(e) for e in original.events]}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "private-replay.json"
            path.write_text(json.dumps(payload))
            self.assertEqual(main(["--input", str(path)]), 0)
        import countercurrent.today_log as log
        with self.assertRaisesRegex(ValueError, "outside the Git repository"):
            main(["--input", str(log.REPO_ROOT / "private-replay.json")])


if __name__ == "__main__":
    unittest.main()
