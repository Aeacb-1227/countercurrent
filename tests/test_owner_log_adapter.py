import csv
import io
import unittest

from countercurrent.owner_log_adapter import parse_owner_log, export_observations
from countercurrent.observations import read_jsonl


FIELDS = [
    "battle_id","date_time_local","league","cup","elo_before",
    "opp_lead","opp_second","opp_third","result","reviewed","video_file_ref",
]

def csv_sample(rows):
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=FIELDS)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return out.getvalue()


def sample(**changes):
    row={
        "battle_id":"2026-10-08_morpeko_lead_001",
        "date_time_local":"2026-10-08 14:57",
        "league":"Great League",
        "cup":"Mega Edition",
        "elo_before":"",
        "opp_lead":"Morpeko",
        "opp_second":"",
        "opp_third":"?",
        "result":"L",
        "reviewed":"True",
        "video_file_ref":"",
    }
    row.update(changes)
    return row


class OwnerLogAdapterTests(unittest.TestCase):
    def parse(self,rows,cup="Mega Edition"):
        return parse_owner_log(csv_sample(rows),format_id="great-mega",expected_cup=cup)

    def test_reviewed_loss_preserves_unseen_pokemon_and_unknown_elo(self):
        rows=self.parse([sample()])
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0].opponent_lead,"Morpeko")
        self.assertEqual(rows[0].opponent_backline,(None,None))
        self.assertEqual(rows[0].rating,None)
        self.assertEqual(rows[0].result,"loss")
        self.assertEqual(rows[0].source_kind,"self_report")

    def test_video_reference_is_not_proof_video_review(self):
        rows=self.parse([sample(video_file_ref="example_recording.mp4")])
        self.assertEqual(rows[0].source_kind,"self_report")

    def test_separate_cups_never_pooled(self):
        rows=self.parse([sample(),sample(battle_id="other",cup="Color Cup")])
        self.assertEqual(len(rows),1)

    def test_unreviewed_record_ignored(self):
        self.assertFalse(self.parse([sample(reviewed="False")]))

    def test_known_observed_backline_and_rating(self):
        rows=self.parse([sample(opp_second="Altaria",elo_before="2050",result="W")])
        self.assertEqual(rows[0].opponent_backline,("Altaria",None))
        self.assertEqual(rows[0].rating,2050)
        self.assertEqual(rows[0].result,"win")

    def test_invalid_rating_fails_closed(self):
        with self.assertRaises(ValueError):
            self.parse([sample(elo_before="two thousand")])

    def test_export_round_trip(self):
        rows=self.parse([sample()])
        self.assertEqual(read_jsonl(export_observations(rows).splitlines()),rows)

    def test_conflicting_battle_id_rejected(self):
        with self.assertRaises(ValueError):
            self.parse([sample(),sample(opp_lead="Ninetales")])


if __name__=="__main__":
    unittest.main()
