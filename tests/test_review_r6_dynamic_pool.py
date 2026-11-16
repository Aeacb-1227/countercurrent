import copy
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.cup_config import load_cup
from countercurrent.exhaustive_search import build_pool, run_exhaustive


class DynamicPoolTests(unittest.TestCase):
    def test_unsupported_public_charge_is_reported_instead_of_crashing(self):
        raw = copy.deepcopy(Catalog.pinned().raw)
        next(p for p in raw['pokemon'] if p['speciesId'] == 'venusaur')['chargedMoves'].append(
            'GULP_MISSILE_ARROKUDA')
        catalog = Catalog(raw)
        cup = replace(load_cup((Path(__file__).resolve().parents[1] / 'data/cups/open-great-league.json')),
                      rules=({'op': 'allow_species_ids', 'ids': ['venusaur']},))
        loadouts, unsupported, _ = build_pool(catalog, cup, load_reference_cpm())
        self.assertEqual(loadouts, ())
        self.assertEqual(unsupported, ({
            'species_id': 'venusaur',
            'reason': 'unsupported_public_damage_method',
            'moves': [{'move_id': 'GULP_MISSILE_ARROKUDA', 'damage_method': 'percentMaxHP'}],
        },))

    def test_report_retains_every_unsupported_species_beyond_the_sample(self):
        raw = copy.deepcopy(Catalog.pinned().raw)
        template = next(p for p in raw['pokemon'] if p['speciesId'] == 'venusaur')
        ids = []
        for index in range(31):
            pokemon = copy.deepcopy(template)
            pokemon['speciesId'] = f'dynamic_fixture_{index}'
            pokemon['chargedMoves'] = ['GULP_MISSILE_ARROKUDA']
            pokemon['eliteMoves'] = []
            pokemon['legacyMoves'] = []
            raw['pokemon'].append(pokemon)
            ids.append(pokemon['speciesId'])
        cup = load_cup((Path(__file__).resolve().parents[1] / 'data/cups/open-great-league.json')).as_public_dict()
        cup.pop('path', None)
        cup['rules'] = [{'op': 'allow_species_ids', 'ids': ids}]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'cup.json'
            path.write_text(json.dumps(cup))
            meta = root / 'meta'
            meta.mkdir()
            report = run_exhaustive(path, root / 'out', catalog=Catalog(raw), meta_dir=meta)
            self.assertEqual(len(report['special_unscored_sample']), 30)
            self.assertEqual({r['species_id'] for r in report['special_unscored']}, set(ids))
            self.assertEqual(report['counts']['loadouts_scored'], 0)

    def test_named_member_reports_unsupported_public_move_before_building(self):
        from countercurrent.laic_field import build_member
        raw = copy.deepcopy(Catalog.pinned().raw)
        next(p for p in raw['pokemon'] if p['speciesId'] == 'venusaur')['chargedMoves'].append(
            'GULP_MISSILE_ARROKUDA')
        with self.assertRaisesRegex(ValueError, 'unsupported_public_damage_method') as caught:
            build_member(Catalog(raw), load_reference_cpm(),
                         load_cup(Path(__file__).resolve().parents[1] / 'data/cups/open-great-league.json'),
                         'venusaur', 'VINE_WHIP', ('FRENZY_PLANT',))
        self.assertEqual(caught.exception.report, {
            'species_id': 'venusaur', 'reason': 'unsupported_public_damage_method',
            'moves': [{'move_id': 'GULP_MISSILE_ARROKUDA', 'damage_method': 'percentMaxHP'}],
        })
