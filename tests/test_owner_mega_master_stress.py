from fractions import Fraction
import unittest

from countercurrent.catalog import Catalog
from scripts.owner_mega_master_stress import FIRE_BLAST_ROWS, _bounds, build_panel


class OwnerMegaMasterStressTests(unittest.TestCase):
    def test_all_usable_rows_preserve_written_slots_and_declared_form_and_kit_alternatives(self):
        panel, source_sha = build_panel(Catalog.pinned())
        by_id = {row["battle_id"]: row for row in panel}
        self.assertEqual(len(source_sha), 64)
        self.assertEqual(len(by_id), len(panel))
        self.assertEqual(len(panel), 20)
        self.assertEqual(sum(len(row["cases"]) for row in panel), 41)
        self.assertNotIn("owner-2026-11-22-ml-09", by_id)
        self.assertNotIn("owner-2026-11-22-ml-15", by_id)
        keldeo = by_id["owner-2026-11-22-ml-08"]["cases"][0]["team"]
        self.assertEqual([member["species_id"] for member in keldeo],
                         ["necrozma_dusk_mane", "keldeo_ordinary", "ho_oh"])
        self.assertIn("SACRED_SWORD", keldeo[1]["charged_moves"])
        for row in panel:
            casts = [member["species_id"] for case in row["cases"]
                     for member in case["team"] if "FIRE_BLAST" in member["charged_moves"]]
            self.assertEqual(set(casts), {"palkia", "palkia_origin"}
                             if row["battle_id"] in FIRE_BLAST_ROWS else set())

    def test_bounds_preserve_unresolved_weight_and_half_credit_for_ties(self):
        values = [{"utility": 1}, {"utility": 0}, {"utility": .5}, {"utility": None}]
        self.assertEqual(_bounds(zip(values, (Fraction(1, 8), Fraction(1, 8),
                                              Fraction(1, 4), Fraction(1, 2)))),
                         {"W": .125, "L": .125, "T": .25, "unresolved": .5,
                          "score_bounds": [.25, .75]})


if __name__ == "__main__":
    unittest.main()
