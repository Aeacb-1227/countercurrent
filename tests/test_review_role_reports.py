"""Synthetic complete report fixtures exercise real duels, without a search."""
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog
from countercurrent.cup_config import DEFAULT_TEAM_MODEL
from countercurrent.exhaustive_search import Loadout
from countercurrent.laic_field import _team_blocks, score_field
from countercurrent.laic_walrein_movesets import render_report, score_variant
from countercurrent.shield_duel import make_fighter
from research_engine.battle_state_core import Move


class RoleReportTests(unittest.TestCase):
    def field(self):
        fast = Move('TEST_FAST', 'normal', 10, energy_gain=1, turns=1)
        charge = Move('TEST_CHARGE', 'normal', 10, energy_cost=100)
        def member(sid, attack):
            fighter = make_fighter(sid, ('normal',), attack, 100, 10, False, fast, (charge,))
            return Loadout(sid, sid, 1, sid, 'TEST_FAST', ('TEST_CHARGE',), (), (),
                           False, False, 1, (0, 0, 0), 100, 100, fighter)
        ours = {'id': 'ours', 'origin': 'fixture', 'members': tuple(
            member(sid, attack) for sid, attack in
            (('shelgon_shadow', 200), ('grumpig', 100), ('walrein_shadow', 50)))}
        enemy = {'id': 'enemy', 'origin': 'fixture', 'members': tuple(
            member('enemy' + str(i), 100) for i in range(3))}
        stronger = {'id': 'stronger', 'origin': 'fixture', 'members': tuple(
            member('stronger' + str(i), 200) for i in range(3))}
        return ours, enemy, stronger

    def test_field_preserves_and_renders_each_role_mean(self):
        ours, enemy, stronger = self.field()
        row = next(row for row in score_field([ours, enemy, stronger], DEFAULT_TEAM_MODEL,
                                              scenarios=((0, 0),)) if row['id'] == 'ours')
        # The pinned scalars give fast hits 16 / 8 / 4. Lead wins with 2 HP,
        # switch double-faints, and closer leaves its opponent with 2 HP.
        expected = {'lead': 550, 'switch': 450, 'closer': 300}
        self.assertEqual(row['role_duel_means'], expected)
        self.assertEqual(row['against'][0]['role_duel_means'], {'lead': 600, 'switch': 500, 'closer': 400})
        self.assertEqual(row['against'][1]['role_duel_means'], {'lead': 500, 'switch': 400, 'closer': 200})
        row['described'] = []
        self.assertIn('Separate 1v1 means (lead / switch / closer): 550.0 / 450.0 / 300.0.',
                      '\n'.join(_team_blocks([row], [row], {})))
        solo = score_field([ours], DEFAULT_TEAM_MODEL, scenarios=((0, 0),))[0]
        self.assertIsNone(solo['role_duel_means'])
        solo['described'] = []
        self.assertIn('unavailable in this input', '\n'.join(_team_blocks([solo], [solo], {})))
        methods = (Path(__file__).resolve().parents[1] / 'docs/LAIC_2026_RANKING_METHODS.md').read_text()
        self.assertNotIn('best answer', methods.lower())
        self.assertIn('0.40 / 0.30 / 0.30', methods)
        self.assertIn('source-possible', methods)
        self.assertIn('Unknown move options', methods)
        self.assertNotIn('large share of remaining HP', methods)

    def test_walrein_preserves_and_renders_each_role_mean(self):
        ours, enemy, stronger = self.field()
        row = score_variant(ours['members'], [enemy, stronger], DEFAULT_TEAM_MODEL)
        expected = {'lead': 550, 'switch': 450, 'closer': 300}
        self.assertEqual(row['role_duel_means'], expected)
        self.assertEqual(row['against'][0]['role_duel_means'], {'lead': 600, 'switch': 500, 'closer': 400})
        self.assertEqual(row['against'][1]['role_duel_means'], {'lead': 500, 'switch': 400, 'closer': 200})
        row.update(fast='POWDER_SNOW', charged=('BLIZZARD', 'ICICLE_SPEAR'),
                   fast_name='Powder Snow', charged_names='Blizzard, Icicle Spear',
                   place=1, walrein_throws=[])
        text = render_report(Catalog.pinned(), {}, [row], [])
        self.assertIn('Separate 1v1 means (lead / switch / closer): 550.0 / 450.0 / 300.0.', text)
