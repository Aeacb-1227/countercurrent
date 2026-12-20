"""Cup rules, complete saved baselines and offline dispatch."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from countercurrent import box, box_query

CUPS = ('little', 'love', 'fantasy', 'holiday')


class CupScreens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = box.Catalog.pinned(season=box.SEASON)

    def test_eligibility_boundaries(self):
        for name, admitted, excluded in [
            ('little', ['bronzor', 'vulpix'], ['marill', 'shuckle', 'smeargle', 'meltan']),
            ('love', ['wigglytuff', 'alomomola'], ['azumarill', 'charizard_mega_y']),
            ('fantasy', ['altaria', 'azumarill', 'registeel'], ['talonflame', 'steelix_mega']),
            ('holiday', ['talonflame', 'cradily'], ['azumarill', 'sableye_mega']),
        ]:
            with self.subTest(cup=name):
                cup = box.load_cup(box_query.PRESETS[name])
                allowed = {p['speciesId'] for p in box.eligible_species(self.catalog, cup)[0]}
                self.assertTrue(set(admitted) <= allowed)
                self.assertTrue(set(excluded).isdisjoint(allowed))
                self.assertEqual(cup.cp_cap, 500 if name == 'little' else 1500)
                for folder in ('baselines', 'meta'):
                    report = box.read(box.EXAMPLES / folder / (name + '.json'))
                    self.assertEqual(report['cup'], name)
                    self.assertEqual(report['format'], cup.league)
                    rules = box.ruleset_preflight(dict(format_id=cup.league,
                                                       ruleset_id=report['ruleset']), catalog=self.catalog)
                    self.assertEqual(rules['cp_cap'], cup.cp_cap)
                    cpms = box.load_reference_cpm()
                    for item in report['box']:
                        build = box.parse_build(self.catalog, item)
                        self.assertIn(build.species_id, allowed)
                        stats = box.modeled_stats(self.catalog.species[build.species_id], build, cpms, rules)
                        self.assertLessEqual(stats.cp, cup.cp_cap)
                        self.assertLessEqual(stats.level, cup.max_level)

    def test_offline_queries_and_status_are_consistent(self):
        code = """
import contextlib, io, json, sys
from countercurrent import box_query
rows = list(box_query.inventory())
for cup in sys.argv[1:]:
    for mode in ('box', 'meta'):
        selected = [r for r in rows if r['name'] == cup and r['mode'] == mode]
        assert len(selected) == 1 and selected[0]['status'] == 'saved'
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            box_query.main([cup, '--mode', mode])
        result = json.loads(out.getvalue())
        assert result['complete'] and result['cup'] == cup
        assert selected[0]['team'] == [b['species_id'] for b in result['results'][0]['team']]
assert not {'countercurrent.catalog', 'countercurrent.experiments', 'sqlite3'} & sys.modules.keys()
"""
        subprocess.run([sys.executable, '-B', '-c', code, *CUPS], cwd=box.ROOT, check=True)

    def test_little_over_cap_and_ineligible_additions_fail_before_scoring(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()), \
                patch.object(box, 'battle_cell', side_effect=AssertionError):
            build = box.reference_kits('little')['vulpix']
            over = json.dumps(dict(build, ivs=[15, 15, 15], level=50))
            for cup, addition in [('little', over), ('love', 'azumarill'), ('fantasy', 'talonflame')]:
                with self.subTest(cup=cup), self.assertRaises(SystemExit):
                    box.main([cup, '--add', addition, '--cache', str(Path(tmp) / 'cache.db')])

    def test_little_panel_preserves_preparation_loadouts(self):
        source = box.read(box.ROOT / 'examples/little-cup-preparation.json')
        scenarios = source['request']['experiment']['scenarios']
        panel = box.read(box.EXAMPLES / 'little.json')
        kits = box.reference_kits('little')
        for row, scenario in zip(panel, scenarios, strict=True):
            self.assertEqual(row['weight'], scenario['weight'])
            self.assertEqual([kits[s] for s in row['team']], scenario['team'])
