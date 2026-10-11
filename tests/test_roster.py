import json
import unittest
from dataclasses import asdict

from countercurrent.catalog import Catalog
from countercurrent.roster import (
    Roster, RosterFlag, Specimen, load_roster_json,
    load_specimen_jsonl, parse_ownership_csv,
    serialize_roster, verify_specimen_moves,
)


class RosterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_positive_overlay_unknown_is_not_missing(self):
        roster=Roster((RosterFlag("melmetal","owned_confirmed"),))
        self.assertEqual(roster.ownership("melmetal"),"owned_confirmed")
        self.assertEqual(roster.ownership("cramorant"),"ownership_unknown")

    def test_empty_roster_has_no_confirmed_ownership(self):
        roster=Roster()
        self.assertEqual(roster.flags,())
        self.assertEqual(roster.specimens,())
        self.assertEqual(roster.ownership("melmetal"),"ownership_unknown")

    def test_specimen_overrides_stale_unknown_flag(self):
        roster=Roster((RosterFlag("melmetal","ownership_unknown"),),
                      (Specimen("confirmed-1","melmetal"),))
        self.assertEqual(roster.ownership("melmetal"),"owned_confirmed")
        self.assertEqual(roster.ownership("altaria"),"ownership_unknown")

    def test_previous_csv_flags_import_without_inferring_absence(self):
        csv_text=("canonical_species_id,ownership_state,source_group,notes\n"
                  "melmetal,owned_confirmed,prior_log,\n"
                  "UNRESOLVED::arcanine,owned_form_unresolved,prior_log,\n")
        roster=Roster(flags=parse_ownership_csv(csv_text))
        self.assertEqual(roster.ownership("melmetal"),"owned_confirmed")
        self.assertEqual(roster.ownership("arcanine_hisuian"),"owned_form_unresolved")
        self.assertEqual(roster.ownership("arcanine"),"owned_form_unresolved")
        self.assertEqual(roster.ownership("altaria"),"ownership_unknown")

    def test_stated_elite_move_is_verified_against_catalog(self):
        individual=Specimen(
            "melmetal-dib","melmetal","THUNDER_SHOCK",
            ("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),"user_confirmed",
            build_ready=True,cp=1495,
        )
        roster=Roster((RosterFlag("melmetal","owned_confirmed"),),(individual,))
        report=verify_specimen_moves(roster,self.catalog)[0]
        self.assertEqual(report["status"],"equipped_moves_confirmed")
        self.assertEqual(report["elite_flags"],["DOUBLE_IRON_BASH"])
        self.assertEqual(report["legacy_flags"],[])

    def test_recording_verified_requires_traceable_source(self):
        with self.assertRaisesRegex(ValueError,"traceable source"):
            Specimen("m","melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH",),
                     move_evidence="recording_verified")
        specimen=Specimen("m","melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH",),
                          move_evidence="recording_verified",
                          source_ref="private-clip-001#00:31")
        self.assertEqual(specimen.source_ref,"private-clip-001#00:31")

    def test_unknown_move_evidence_is_not_verified(self):
        indiv=Specimen("m1","melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH",))
        report=verify_specimen_moves(Roster(specimens=(indiv,)),self.catalog)[0]
        self.assertEqual(report["status"],"source_compatible_unverified")

    def test_incorrect_stated_move_is_flagged(self):
        individual=Specimen("bad","melmetal","PECK",("DYNAMIC_PUNCH",),
                            move_evidence="user_confirmed")
        report=verify_specimen_moves(Roster(specimens=(individual,)),self.catalog)[0]
        self.assertEqual(report["status"],"moveset_source_conflict")
        self.assertEqual(report["unmatched_moves"],["PECK"])

    def test_fast_move_in_charged_slot_is_explicitly_reported(self):
        specimen=Specimen("wrong-slot","melmetal","THUNDER_SHOCK",("THUNDER_SHOCK",),
                          move_evidence="user_confirmed")
        report=verify_specimen_moves(Roster(specimens=(specimen,)),self.catalog)[0]
        self.assertEqual(report["status"],"moveset_source_conflict")
        self.assertEqual(report["unmatched_moves"],["THUNDER_SHOCK"])
        self.assertIn("ROCK_SLIDE",report["allowed_charged_moves"])
        self.assertEqual(report["species_id"],"melmetal")

    def test_roster_collections_require_arrays_of_objects(self):
        for data in ({"flags":{},"specimens":[]}, {"flags":[],"specimens":"bad"},
                     {"flags":["bad"],"specimens":[]}):
            with self.subTest(data=data), self.assertRaisesRegex(ValueError,"array of objects"):
                load_roster_json(json.dumps(data))

    def test_conflicting_owned_and_not_owned_rejected(self):
        with self.assertRaisesRegex(ValueError,"conflicts"):
            Roster((RosterFlag("melmetal","not_owned_confirmed"),),
                   (Specimen("a","melmetal"),))

    def test_specimen_jsonl_and_snapshot_roundtrip(self):
        original=Roster(
            flags=(RosterFlag("melmetal","owned_confirmed"),),
            specimens=(Specimen("m1","melmetal","THUNDER_SHOCK",
                               ("DOUBLE_IRON_BASH",), "user_confirmed",
                               ivs=(0,15,15),cp=1488,best_buddy=False),)
        )
        self.assertEqual(load_roster_json(serialize_roster(original)), original)
        encoded=json.dumps(asdict(original.specimens[0]))
        self.assertEqual(load_specimen_jsonl([encoded]), original.specimens)

    def test_do_not_invent_ivs(self):
        individual=Specimen("m","melmetal")
        self.assertIsNone(individual.ivs)
        self.assertIsNone(individual.cp)
        self.assertIsNone(individual.best_buddy)

    def test_duplicate_specimens_fail_closed(self):
        with self.assertRaisesRegex(ValueError,"Duplicate specimen"):
            Roster(specimens=(Specimen("one","melmetal"),Specimen("one","cramorant")))


if __name__=="__main__":
    unittest.main()
