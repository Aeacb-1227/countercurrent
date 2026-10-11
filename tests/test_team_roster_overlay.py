from copy import deepcopy
import unittest

from countercurrent.catalog import Catalog
from countercurrent.team_roster_overlay import overlay_request

TEAM = [
    {"species_id": "talonflame", "fast_move": "INCINERATE", "charged_moves": ["FLAME_CHARGE", "FLY"]},
    {"species_id": "quagsire", "fast_move": "MUD_SHOT", "charged_moves": ["AQUA_TAIL", "STONE_EDGE"]},
    {"species_id": "altaria", "fast_move": "DRAGON_BREATH", "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
]


class TeamRosterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def request(self):
        return {"format_id": "great-hypothesis", "teams": [{"team_id": "original", "team": deepcopy(TEAM)},
            {"team_id": "reordered", "team": deepcopy(TEAM[::-1])}], "roster": {"flags": [], "specimens": []}}

    def test_overlay_preserves_order_inputs_and_unknown_ownership(self):
        request = self.request()
        before = deepcopy(request)
        result = overlay_request(self.catalog, request)
        self.assertEqual(request, before)
        self.assertEqual([x["team_id"] for x in result["teams_in_input_order"]], ["original", "reordered"])
        self.assertFalse(result["eligible_for_strategic_ranking"])
        self.assertFalse(result["discovery_modified"])
        self.assertEqual(result["teams_in_input_order"][0]["members"][0]["ownership_state"], "ownership_unknown")

    def test_owned_forms_do_not_claim_equipped_moves_or_ready_builds(self):
        request = self.request()
        request["roster"]["flags"] = [{"species_id": b["species_id"], "ownership_state": "owned_confirmed"} for b in TEAM]
        row = overlay_request(self.catalog, request)["teams_in_input_order"][0]
        self.assertTrue(row["all_forms_owned"])
        self.assertFalse(row["all_moves_and_requested_ivs_confirmed"])
        self.assertEqual(row["members"][0]["readiness_state"], "owned_no_specimen_details")

    def test_specimen_matching_respects_iv_zero_and_source_conflicts(self):
        request = self.request()
        request["teams"][0]["team"][0]["ivs"] = [0, 15, 14]
        specimen = {**TEAM[0], "specimen_id": "bird", "move_evidence": "user_confirmed", "ivs": [1, 15, 14], "build_ready": True}
        request["roster"]["specimens"] = [specimen]
        def member():
            return overlay_request(self.catalog, request)["teams_in_input_order"][0]["members"][0]
        self.assertFalse(member()["moves_and_requested_ivs_confirmed"])
        specimen["ivs"] = [0, 15, 14]
        self.assertEqual(member()["matching_specimen_ids"], ["bird"])
        specimen["charged_moves"] = ["HYDRO_CANNON"]
        self.assertFalse(member()["moves_and_requested_ivs_confirmed"])

    def test_rejects_duplicate_teams_and_misspelled_owned_forms(self):
        request = self.request()
        request["teams"][1]["team_id"] = "original"
        with self.assertRaisesRegex(ValueError, "Duplicate team"):
            overlay_request(self.catalog, request)
        request = self.request()
        request["roster"]["flags"] = [{"species_id": "talonflam", "ownership_state": "owned_confirmed"}]
        with self.assertRaisesRegex(ValueError, "Unknown exact roster form"):
            overlay_request(self.catalog, request)
