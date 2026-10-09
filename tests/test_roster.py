import csv
import io
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from countercurrent.catalog import Catalog
from countercurrent.roster import (
    InventoryEntry, save_inventory_json, load_inventory_json,
    import_legacy_roster, verify_equipped, overlay, priority_work_queue,
)


class PrivateRosterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat=Catalog.pinned()

    def test_unlisted_species_is_unknown_not_absent(self):
        labeled=overlay(self.cat,[],[
            {"species_id":"cramorant","evidence_label":"candidate"},
            {"species_id":"melmetal","evidence_label":"candidate"}
        ])
        self.assertTrue(all(r["ownership"]=="unknown" for r in labeled))
        self.assertEqual([r["strategic_order"] for r in labeled],[1,2])
        self.assertIn("check_account",labeled[0]["readiness_action"])

    def test_ownership_does_not_reorder_ranked_candidates(self):
        roster=[InventoryEntry("melmetal",build_status="built_confirmed")]
        ranked=[{"species_id":"cramorant","strategy_rank":1},
                {"species_id":"melmetal","strategy_rank":2},
                {"species_id":"altaria","strategy_rank":3}]
        q=priority_work_queue(self.cat,roster,ranked)
        self.assertEqual([x["species_id"] for x in q["all_candidates_unbiased_order"]],
                        ["cramorant","melmetal","altaria"])
        self.assertEqual([x["species_id"] for x in q["account_review_queue"]],
                        ["cramorant","altaria"])
        self.assertEqual([x["species_id"] for x in q["already_built"]],["melmetal"])

    def test_built_confirmed_requires_positive_ownership(self):
        with self.assertRaises(ValueError):
            InventoryEntry("altaria",ownership="unknown",build_status="built_confirmed")

    def test_explicit_negative_not_assumed_negative(self):
        rows=overlay(self.cat,[
            InventoryEntry("melmetal",ownership="absent_confirmed")
        ],[{"species_id":"melmetal"},{"species_id":"cramorant"}])
        self.assertEqual(rows[0]["readiness_action"],"explicitly_confirmed_absent")
        self.assertEqual(rows[1]["ownership"],"unknown")

    def test_user_confirmed_elite_move_is_source_verified_not_magic_possession(self):
        e=InventoryEntry("melmetal",fast_move="THUNDER_SHOCK",
                         charged_moves=("DOUBLE_IRON_BASH",),
                         move_verification="user_confirmed",build_status="built_confirmed")
        v=verify_equipped(self.cat,e)
        self.assertEqual(v["status"],"source_compatible")
        self.assertIn("DOUBLE_IRON_BASH",v["source_elite_moves"])
        self.assertIn("not proof",v["note"])

    def test_source_elite_flag_alone_is_not_known_equipped(self):
        rows=overlay(self.cat,[],[{"species_id":"melmetal"}])
        self.assertIn("DOUBLE_IRON_BASH",rows[0]["source_elite_move_options"])
        self.assertIsNone(rows[0]["verified_equipped_moves"])

    def test_mismatched_move_flagged_for_review(self):
        v=verify_equipped(self.cat,InventoryEntry("altaria",charged_moves=("DOUBLE_IRON_BASH",),
                                                  move_verification="user_confirmed"))
        self.assertEqual(v["status"],"review_required")
        self.assertIn("DOUBLE_IRON_BASH",v["not_in_source_learnset"])

    def test_private_roster_roundtrip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"roster.json"
            rows=[InventoryEntry("cramorant",ivs=(1,4,15),build_status="built_confirmed")]
            self.assertEqual(save_inventory_json(rows,path),1)
            self.assertEqual(load_inventory_json(path),tuple(rows))
            with self.assertRaisesRegex(ValueError,"Refusing to overwrite"):
                save_inventory_json(rows,path)

    def test_duplicate_conflicting_entry_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"a.json"
            with self.assertRaisesRegex(ValueError,"Conflicting duplicate"):
                save_inventory_json([InventoryEntry("altaria"),
                    InventoryEntry("altaria",build_status="built_confirmed")],path)

    def test_legacy_csv_filters_unresolved_form_without_false_absence(self):
        with tempfile.TemporaryDirectory() as folder:
            filename=Path(folder)/"old.csv"
            filename.write_text(
                "canonical_species_id,shadow,ownership_state,overlay_eligible\n"
                "cramorant,False,owned_confirmed,True\n"
                "UNRESOLVED::arcanine,False,owned_form_unresolved,False\n"
                "melmetal,False,owned_confirmed,True\n"
            )
            records,unresolved=import_legacy_roster(filename,self.cat)
            self.assertEqual([x.species_id for x in records],["cramorant","melmetal"])
            self.assertEqual(len(unresolved),1)
            self.assertEqual(records[0].build_status,"unknown")

    def test_shadow_variants_remain_independent(self):
        rows=overlay(self.cat,[InventoryEntry("quagsire",shadow=True)],
           [{"species_id":"quagsire","shadow":False},
            {"species_id":"quagsire","shadow":True}])
        self.assertEqual(rows[0]["ownership"],"unknown")
        self.assertEqual(rows[1]["ownership"],"owned_confirmed")


if __name__=="__main__":
    unittest.main()
