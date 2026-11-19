"""Scoring contract for the dated native core-search runner."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from scripts.run_master_core_beam_20261119 import Runner
from countercurrent.catalog import Catalog
from countercurrent.experiments import parse_team, team_json


def cell(winner):
    return dict(status='resolved', reason='faint', winner=winner,
                utility=1 if winner == 'a' else 0, turns=1, events=[],
                eligible_for_strategic_ranking=False,
                remaining_hp={s: [1, 0, 0] if s == winner else [0, 0, 0]
                              for s in ('a', 'b')})


class MemoryCache:
    def __init__(self):
        self.values = {}

    def get(self, key):
        return self.values.get(key)

    def put(self, key, value):
        self.values[key] = value


class KnownOutcomes:
    def map(self, function, tasks, chunksize):
        for _, opponent in tasks:
            yield cell('a' if opponent[0].species_id == 'dialga_origin' else 'b'), 0.01


class CoreBeamScoringTests(unittest.TestCase):
    def test_repeat_draws_keep_frequency_without_repeating_native_cells(self):
        catalog = Catalog.pinned()
        kits = json.loads((Path(__file__).parents[1] / 'data/meta/2026-11-19-ml-kits.json').read_text())['members']
        own = parse_team(catalog, [kits[s]['recommended'] for s in
                                  ('dialga_origin', 'kyogre_primal', 'zacian_crowned_sword')])
        swapped = (own[1], own[0], own[2])
        row = dict(id='fixture', trio=sorted(b.species_id for b in own), team=team_json(own),
                   recommended_members=3)
        with TemporaryDirectory() as tmp:
            run = Runner.__new__(Runner)
            run.args = SimpleNamespace(output_dir=Path(tmp))
            run.deps, run.catalog = {}, catalog
            run.opponents = {'win': own, 'loss': swapped}
            run.cache, run.pool, run.native_done = MemoryCache(), KnownOutcomes(), 0
            sample = [dict(id=s) for s in ('win', 'win', 'loss')]
            with redirect_stdout(StringIO()):
                first = run.stage('fixture', [row], sample)[0]
                second = run.stage('cached', [row], sample)[0]
            self.assertEqual(run.native_done, 2)
            self.assertEqual((first['strict_wins'], first['losses'], first['draws']), (2, 1, 3))
            self.assertAlmostEqual(first['score'], 2 / 3)
            self.assertAlmostEqual(first['estimated_bo3'], 20 / 27)
            self.assertEqual(first, second)


if __name__ == '__main__':
    unittest.main()
