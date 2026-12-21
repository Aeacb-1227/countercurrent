"""Release and format boundaries exercised through real search entry points."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request, search_candidates, source_pool
from countercurrent.adaptive_search import optimize_request
from countercurrent.guided_search import guided_request
from countercurrent.validation import evaluate_frozen
from countercurrent.rulesets import require_format_forms, ruleset_preflight
from test_experiments import request


class RulesetPreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.forms = ['quagsire', 'altaria', 'melmetal', 'manaphy']
        cls.pool = source_pool(cls.catalog, cls.forms, eligibility="source_all")

    def test_contradictory_formats_fail_before_source_enumeration_or_battles(self):
        for label in ('ultra', 'Master League', 'great-mega', 'great_mega', 'little', 'retro', 'Fantasy Cup', 'UltraLeague', 'cauldron', 'catch', 'trail-hypothesis'):
            raw = request(); raw['format_id'] = label
            with self.subTest(label=label), patch('countercurrent.experiments.battle_cell') as battle:
                with self.assertRaisesRegex(ValueError, 'Unsupported format'):
                    experiment_request(self.catalog, raw)
                battle.assert_not_called()

    def test_mountain_cup_applies_type_and_mega_rules(self):
        raw = {'format_id': 'Mountain Cup: Great League Edition',
               'ruleset_id': 'mountain_great_1500_v1'}
        rules = ruleset_preflight(raw, catalog=self.catalog)
        self.assertEqual(rules['cp_cap'], 1500)
        self.assertEqual(rules['allowed_types'], ['ground', 'ice', 'rock', 'steel'])
        require_format_forms(self.catalog, ['swampert', 'corviknight', 'lapras', 'geodude'], rules,
                             context='Mountain fixtures')
        with self.assertRaisesRegex(ValueError, 'outside the cup type restriction'):
            require_format_forms(self.catalog, ['altaria'], rules, context='Mountain fixtures')
        with self.assertRaisesRegex(ValueError, 'Mega forms in a non-Mega ruleset'):
            require_format_forms(self.catalog, ['swampert_mega'], rules, context='Mountain fixtures')
        for mismatch in ({'format_id': 'Mountain Cup'}, {**raw, 'format_id': 'great-hypothesis'}):
            with self.assertRaisesRegex(ValueError, 'Unsupported format'):
                ruleset_preflight(mismatch, catalog=self.catalog)

    def test_optimizer_and_guided_preflight_before_pool_generation(self):
        for engine in (optimize_request, guided_request):
            raw = request(); raw.update(mode='search', format_id='ultra'); raw.pop('team')
            if engine is guided_request: raw.pop('scenarios')
            with self.subTest(engine=engine.__name__), patch('countercurrent.guided_search.source_pool') as guided_pool, patch('countercurrent.adaptive_search.source_pool') as adaptive_pool:
                with self.assertRaisesRegex(ValueError, 'Unsupported format'):
                    engine(self.catalog, {'experiment': raw})
                guided_pool.assert_not_called(); adaptive_pool.assert_not_called()

    def test_default_pool_excludes_unreleased_and_retains_census(self):
        teams, coverage = search_candidates(self.catalog, {'max_candidates': 40}, prepared_pool=self.pool)
        self.assertTrue(all(b.species_id != 'manaphy' for t in teams for b in t))
        row = next(r for r in coverage['census'] if r['species_id'] == 'manaphy')
        self.assertEqual(row['modelable_loadouts'], 0)
        self.assertIn('source_unreleased_under_selected_eligibility', row['exceptions'])
        self.assertTrue(row['source_loadouts'])
        self.assertEqual(coverage['eligibility_mode'], 'source_released')

    def test_explicit_source_all_retains_unreleased_research_eligibility(self):
        teams, coverage = search_candidates(self.catalog, {'max_candidates': 20, 'sampling': 'balanced', 'eligibility_mode': 'source_all'}, prepared_pool=self.pool)
        self.assertTrue(any(b.species_id == 'manaphy' for t in teams for b in t))
        self.assertEqual(coverage['eligibility_mode'], 'source_all')
        self.assertTrue(next(r for r in coverage['census'] if r['species_id']=='manaphy')['modelable_loadouts'])

    def test_unreleased_anchor_does_not_bypass_filtered_pool(self):
        raw = {'anchors': [{'species_id': 'manaphy', 'fast_move': 'WATERFALL', 'charged_moves': ['SURF'], 'lock_moves': True}]}
        with self.assertRaisesRegex(ValueError, 'source-unreleased'):
            search_candidates(self.catalog, raw, prepared_pool=self.pool)

    def test_unreleased_submitted_or_opposing_build_requires_explicit_research(self):
        for side in ('own', 'opponent'):
            raw = request(); raw['max_candidates'] = 1
            target = raw['team'] if side == 'own' else raw['scenarios'][0]['team']
            target[0] = {'species_id':'manaphy', 'fast_move':'WATERFALL', 'charged_moves':['SURF']}
            with self.subTest(side=side), patch('countercurrent.experiments.battle_cell') as battle:
                with self.assertRaisesRegex(ValueError, 'source-unreleased'):
                    experiment_request(self.catalog, raw)
                battle.assert_not_called()
            raw['eligibility_mode'] = 'source_all'
            report = experiment_request(self.catalog, raw)
            self.assertEqual(report['ruleset']['eligibility_mode'], 'source_all')
            self.assertFalse(report['live_format_legality_verified'])

    def test_exact_candidate_pool_respects_release_mode(self):
        builds = [b.json() for b in (*[next(v[0] for v in self.pool[0].values() if v[0].species_id==sid) for sid in self.forms],)]
        teams, _ = search_candidates(self.catalog, {'candidate_builds':builds, 'max_candidates':24})
        self.assertEqual(len(teams), 6)
        teams, _ = search_candidates(self.catalog, {'candidate_builds':builds, 'max_candidates':24, 'eligibility_mode':'source_all'})
        self.assertEqual(len(teams), 24)

    def test_rule_identity_and_mode_are_strict_and_reported(self):
        for field, value in [('ruleset_id','ultra'), ('ruleset_id',False), ('eligibility_mode',True), ('eligibility_mode',[])]:
            raw = request(); raw[field]=value
            with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                experiment_request(self.catalog, raw)
        report = experiment_request(self.catalog, request())
        self.assertEqual(report['ruleset']['cp_cap'],1500)
        self.assertEqual(report['ruleset']['ruleset_id'],'ordinary_great_1500_v1')
        self.assertFalse(report['ruleset']['format_label_selects_rules'])

    def test_frozen_holdout_preserves_eligibility_and_rules(self):
        raw = request(); raw.update(max_candidates=1,eligibility_mode='source_all')
        raw['team'][0]={'species_id':'manaphy','fast_move':'WATERFALL','charged_moves':['SURF']}
        parent=experiment_request(self.catalog,raw)
        later={'format_id':raw['format_id'],'scenarios':deepcopy(raw['scenarios']), 'seeds':[0]}
        later['scenarios'][0]['id']='later';later['scenarios'][0]['team'].reverse()
        result=evaluate_frozen(self.catalog,parent,later)
        self.assertEqual(result['frozen_discovery']['eligibility_mode'],'source_all')
        later['eligibility_mode']='source_released'
        with self.assertRaisesRegex(ValueError,'match discovery'):
            evaluate_frozen(self.catalog,parent,later)


class GuidedReleasePreflightTests(unittest.TestCase):
    def test_unreleased_own_anchor_fails_before_generating_opponents(self):
        catalog=Catalog.pinned()
        payload={'experiment':{'mode':'search','format_id':'great-hypothesis','anchors':[{'species_id':'manaphy'}]}}
        with patch('countercurrent.guided_search.source_pool') as pool:
            with self.assertRaisesRegex(ValueError,'source-unreleased'):
                guided_request(catalog,payload)
            pool.assert_not_called()
