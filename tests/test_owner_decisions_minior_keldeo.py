"""Owner decisions 2026-11-16: locked Minior form-change time; Keldeo R44."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

from countercurrent.catalog import Catalog
from countercurrent.shield_duel import duel
from research_engine import elapsed_clock
import test_review_minior_duel as minior_review


class MiniorLockedTimingTests(unittest.TestCase):
    def test_locked_estimate_is_mean_of_sourced_inputs_on_turn_grid(self):
        inputs = elapsed_clock.FORM_CHANGE_ESTIMATE_INPUTS
        self.assertEqual(len(inputs), 4)
        self.assertTrue(all(row['source'] for row in inputs))
        mean = sum(row['seconds'] for row in inputs) / len(inputs)
        self.assertEqual(round(mean * 2) / 2, elapsed_clock.FORM_CHANGE_ANIMATION_DURATION)
        self.assertEqual(elapsed_clock.FORM_CHANGE_ANIMATION_DURATION, 3.5)

    def test_minior_shell_break_charges_locked_form_change_time(self):
        helper = minior_review.MiniorDuelReviewTests()
        shell, foe = helper.pair()
        hit = helper.damage(100, helper.stats.meteor_defense)
        result = duel(shell, foe, turn_cap=1, start_hp_a=49 + hit)
        self.assertEqual(result.form_a, 'core')
        timing = result.timing
        self.assertEqual(timing['elapsed']['form_changes'], 1)
        self.assertEqual(timing['form_change_animation_duration_ms'], 3500)
        self.assertEqual(timing['form_change_applies_to'],
                         'every_actual_in_battle_form_change_including_minior')
        self.assertEqual(timing['form_change_estimate']['locked_ms'], 3500)
        self.assertFalse(timing['form_change_estimate']['minior_specific_measurement_found'])


class KeldeoR44Tests(unittest.TestCase):
    """Owner: Keldeo never changes form in battle; Resolute has Secret Sword."""
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_resolute_has_secret_sword_and_ordinary_has_sacred_sword(self):
        resolute = self.catalog.species['keldeo_resolute']
        ordinary = self.catalog.species['keldeo_ordinary']
        self.assertIn('SECRET_SWORD', resolute['chargedMoves'])
        self.assertNotIn('SACRED_SWORD', resolute['chargedMoves'])
        self.assertIn('SACRED_SWORD', ordinary['chargedMoves'])
        self.assertNotIn('SECRET_SWORD', ordinary['chargedMoves'])
        secret = self.catalog.moves['SECRET_SWORD']
        self.assertEqual((secret['type'], secret['power'], secret['energy']), ('fighting', 70, 35))

    def test_keldeo_has_no_in_battle_form_change(self):
        for sid in ('keldeo_ordinary', 'keldeo_resolute'):
            self.assertIsNone(self.catalog.species[sid].get('formChange'), sid)


if __name__ == '__main__':
    unittest.main()
