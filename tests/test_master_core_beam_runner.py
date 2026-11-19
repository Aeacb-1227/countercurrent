"""Scoring contract for the dated native core-search runner."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from random import Random

from scripts.run_master_core_beam_20261119 import Runner, advance, can_advance
from countercurrent.catalog import Catalog
from countercurrent.experiments import parse_team, team_json


def cell(winner):
    return dict(status='resolved', reason='faint', winner=winner,
                utility=1 if winner == 'a' else 0 if winner == 'b' else .5, turns=1, events=[],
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
    def test_optimistic_bounds_preserve_equal_score_tie_order(self):
        threshold=dict(wins_equivalent=2, recommended_members=2, id='b')
        self.assertFalse(can_advance(2,dict(recommended_members=2,id='c'),threshold))
        self.assertTrue(can_advance(2,dict(recommended_members=2,id='a'),threshold))
        self.assertTrue(can_advance(2,dict(recommended_members=3,id='z'),threshold))
        self.assertTrue(can_advance(2.5,dict(recommended_members=0,id='z'),threshold))

    def test_racing_matches_full_screen_with_ties_and_repeat_draws(self):
        catalog=Catalog.pinned()
        kits=json.loads((Path(__file__).parents[1]/'data/meta/2026-11-19-ml-kits.json').read_text())['members']
        base=parse_team(catalog,[kits[s]['recommended'] for s in
                               ('dialga_origin','kyogre_primal','zacian_crowned_sword')])
        teams=[base[i:]+base[:i] for i in range(3)]
        sample=[dict(id=s) for s in ('x','x','y','x','y')]
        for seed in range(12):
            rng=Random(seed)
            outcomes={(own,opp):cell(rng.choice(('a','b',None))) for own in teams for opp in teams[:2]}
            class FixturePool:
                def map(self,function,tasks,chunksize):
                    for task in tasks:
                        yield outcomes[task],.001
            rows=[dict(id=str(i),trio=sorted(b.species_id for b in base),team=team_json(team),
                       recommended_members=rng.randrange(4)) for i,team in enumerate(teams)]
            with TemporaryDirectory() as tmp:
                def runner():
                    r=Runner.__new__(Runner);r.args=SimpleNamespace(output_dir=Path(tmp));r.deps={}
                    r.catalog=catalog;r.opponents={'x':teams[0],'y':teams[1]}
                    r.cache=MemoryCache();r.pool=FixturePool();r.native_done=0
                    return r
                with redirect_stdout(StringIO()):
                    full=runner().stage('full',rows,sample)
                    for keep in (1,2):
                        race=runner();screen=race.race('race',rows,sample,keep)
                        self.assertEqual(advance(full,keep),advance(screen,keep))
                        self.assertLessEqual(race.native_done,6)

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
