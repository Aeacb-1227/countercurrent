from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.engine_contract import normalize_request
from countercurrent.verified_meta import resolve_opponents


ROOT = Path(__file__).resolve().parents[1]


class WeightedMetaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_weighted_battery_preserves_complete_observations_and_citations(self):
        request = json.loads((ROOT / 'examples/agent-open.json').read_text())['request']['experiment']
        resolved, audit = resolve_opponents(self.catalog, request)
        sources = [citation for s in resolved['scenarios'] for citation in s['source']]
        owner = [s for s in sources if s['source_id'] == 'owner']
        self.assertEqual(Counter(s['format_id'] for s in owner),
                         {'great': 6, 'great-mega': 78, 'great-mega-halloween': 47})
        self.assertEqual(Counter(s['weight'] for s in owner), {1.0: 80, .102: 4, .25: 47})
        self.assertEqual(sum(s['observed_count'] for s in sources if s['source_id'] == 'gbl-teams'), 1002)
        self.assertTrue(all(s['row'] >= 2 and (ROOT / s['path']).is_file() and s['sha256']
                            and s['weight'] > 0 for s in sources))
        self.assertTrue(all('2026-11-06-public' not in s['path'] for s in sources))
        self.assertEqual(len(audit['core_evidence']), 10)
        self.assertTrue(all(len(c['species_ids']) == 2 for c in audit['core_evidence']))
        self.assertTrue(all(self.catalog.species[b['species_id']]['released']
                            for s in resolved['scenarios'] for b in s['team']))
        self.assertEqual(audit['pvpoke_usage_weight'], 0)
        self.assertTrue(any(s['source_id'] == 'pokeshiori-term10-teams' for s in sources))
        self.assertTrue(any(s['source_id'] == 'pokeshiori-all-teams' for s in sources))
        for source in audit['sources']:
            self.assertTrue(source['sha256'] and source['window'] and source['sample_size'])
        self.assertEqual(request['opponent_source'], 'weighted_evidence')

    def test_missing_pin_fails_and_unreleased_usage_rows_are_excluded(self):
        import countercurrent.verified_meta as meta
        with TemporaryDirectory() as tmp, patch.object(meta, 'WEIGHTED_PIN', Path(tmp) / 'missing.json'):
            with self.assertRaisesRegex(ValueError, 'Missing weighted evidence snapshot'):
                resolve_opponents(self.catalog, {'format_id': 'great', 'opponent_source': 'weighted_evidence'})
        self.assertFalse(meta.public_open_form(self.catalog, 'Pecharunt'))
        self.assertFalse(meta.public_open_form(self.catalog, 'sableye_mega'))
        self.assertTrue(meta.public_open_form(self.catalog, 'Altaria'))

    def test_legacy_wrapper_detects_pinned_weighted_search_as_optimization(self):
        request = json.loads((ROOT / 'examples/agent-open.json').read_text())['request']
        request['finalist_movesets_per_member'] = 1
        self.assertEqual(normalize_request(request)[0], 'optimize')
