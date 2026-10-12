from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiment_cache import dependencies
from countercurrent.experiments import Build, source_pool, modeled_member
from countercurrent.source_monitor import changes, validate
from countercurrent.team_coaching_contracts import TeamMember, validate_source_team_member

ROOT = Path(__file__).resolve().parents[1]


class ReviewedZoroarkSourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / 'data/pvpoke/gamemaster.json').read_bytes()
        cls.current = json.loads(cls.raw)
        cls.review = json.loads((ROOT / 'data/pvpoke/review-2026-10-12.json').read_text())
        cls.catalog = Catalog.pinned()

    def test_reviewed_pin_and_exact_reconstructable_prior_snapshot(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), self.review['promoted_sha256'])
        prior = deepcopy(self.current)
        row = next(p for p in prior['pokemon'] if p['speciesId'] == 'zoroark')
        row['fastMoves'].remove('SUCKER_PUNCH'); row.pop('eliteMoves'); row.pop('searchPriority')
        prior['timestamp'] = '2026-10-04 00:17:21'
        self.assertEqual(hashlib.sha256(json.dumps(prior, separators=(',', ':')).encode()).hexdigest(), self.review['previous_sha256'])
        self.assertEqual(changes(prior, self.current), self.review['diff'])
        validate(self.current); validate(prior)
        self.assertEqual(prior['moves'], self.current['moves'])
        self.assertEqual(prior['settings'], self.current['settings'])
        self.assertEqual(prior['cups'], self.current['cups'])
        self.assertFalse(self.review['independent_game_parity_verified'])
        self.assertFalse(self.review['announcement_scope']['current_regular_tm_or_elite_tm_access_verified'])

    def test_new_fast_move_is_source_valid_elite_disclosed_and_not_priority_filtered(self):
        validate_source_team_member(self.catalog, TeamMember('zoroark', 'SUCKER_PUNCH', ('FOUL_PLAY', 'SLUDGE_BOMB')))
        builds, census = source_pool(self.catalog, ['zoroark'])
        flat = [b for group in builds.values() for b in group]
        self.assertEqual({b.fast_move for b in flat}, {'SHADOW_CLAW', 'SNARL', 'SUCKER_PUNCH'})
        self.assertEqual(len(flat), 30)
        self.assertEqual(census[0]['source_loadouts'], 30)
        self.assertEqual(census[0]['modelable_loadouts'], 30)
        loadouts = self.catalog.move_sets('zoroark')
        self.assertTrue(all('SUCKER_PUNCH' in row.elite_moves for row in loadouts if row.fast_move == 'SUCKER_PUNCH'))

    def test_ordinary_adapter_retains_existing_move_values_and_new_dependency_hash(self):
        member = modeled_member(self.catalog, Build('zoroark', 'SUCKER_PUNCH', ('FOUL_PLAY', 'SLUDGE_BOMB')), load_reference_cpm())
        self.assertEqual((member.fast.move_id, member.fast.power, member.fast.energy_gain, member.fast.turns), ('SUCKER_PUNCH', 8, 7, 2))
        self.assertEqual(dependencies(self.catalog)['catalog_sha256'], self.review['promoted_catalog_dependency_sha256'])
        self.assertNotEqual(self.review['previous_catalog_dependency_sha256'], self.review['promoted_catalog_dependency_sha256'])


if __name__ == '__main__':
    unittest.main()
