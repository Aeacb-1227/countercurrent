"""Measured form diversification; representation is not exhaustive strategy search."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from countercurrent.adaptive_search import optimize_request
from countercurrent.catalog import Catalog
from countercurrent.experiments import form_coverage, search_candidates, source_pool
from countercurrent.run_search import budget_request, summarize

ROOT=Path(__file__).resolve().parents[1]
FORMS=['quagsire','melmetal','altaria','dunsparce','feraligatr','whimsicott']


class SpeciesCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()
        cls.pool=source_pool(cls.catalog,FORMS)

    def test_small_budget_represents_every_form_before_repeating(self):
        random_gap=False
        for seed in range(10):
            request={'max_candidates':2,'search_seed':seed,'sampling':'balanced'}
            candidates,coverage=search_candidates(self.catalog,request,prepared_pool=self.pool)
            ledger=coverage['form_coverage']
            self.assertEqual(len(candidates),2)
            self.assertEqual(set(ledger['represented_form_ids']),set(FORMS))
            self.assertEqual(ledger['unrepresented_form_ids'],[])
            self.assertTrue(ledger['all_eligible_forms_represented'])
            self.assertFalse(ledger['all_teams_moves_IVs_exhausted'])
            _,old=search_candidates(self.catalog,{**request,'sampling':'random'},prepared_pool=self.pool)
            random_gap |= old['form_coverage']['represented_forms']<6
        self.assertTrue(random_gap,'Controlled seeds should expose a gap in independent random draws')

    def test_restarts_prioritize_forms_missing_from_retained_teams(self):
        candidates,_=search_candidates(self.catalog,{'max_candidates':1,'sampling':'balanced'},
                                       prepared_pool=self.pool,previous_forms=FORMS[:3])
        self.assertEqual({member.species_id for member in candidates[0]},set(FORMS[3:]))

    def test_balanced_skips_least_exposed_build_that_blocks_both_team_slots(self):
        builds = [
            dict(species_id="sableye_mega", fast_move="SHADOW_CLAW", charged_moves=["FOUL_PLAY"],
                 ivs=[15, 15, 15], level=51),
            dict(species_id="sableye", fast_move="SHADOW_CLAW", charged_moves=["FOUL_PLAY"]),
            dict(species_id="gengar_mega", fast_move="SHADOW_CLAW", charged_moves=["SHADOW_BALL"]),
            dict(species_id="altaria", fast_move="DRAGON_BREATH", charged_moves=["SKY_ATTACK"],
                 ivs=[15, 15, 15], level=51),
        ]
        request = dict(format_id="master-mega-hypothesis", ruleset_id="mega_master_uncapped_v1",
                       candidate_builds=builds, max_candidates=2, sampling="balanced",
                       prior_forms=["sableye", "gengar_mega", "altaria"])
        teams, coverage = search_candidates(self.catalog, request)
        self.assertEqual(coverage["modelable_ordered_team_hypotheses"], 6)
        self.assertEqual(len(set(teams)), 2)
        self.assertTrue(all({b.species_id for b in team} == {"sableye", "gengar_mega", "altaria"}
                            for team in teams))

    def test_balanced_anchor_profile_leaves_room_for_required_boosted_partner(self):
        class FirstChoice:
            def __init__(self, seed):
                pass

            def choice(self, items):
                return items[0]

        mega = dict(species_id="gengar_mega", fast_move="SHADOW_CLAW",
                    charged_moves=["SHADOW_BALL"], ivs=[15, 15, 15])
        request = dict(
            format_id="master-mega-hypothesis", ruleset_id="mega_master_uncapped_v1",
            candidate_builds=[
                dict(mega, level=51), dict(mega, level=50),
                dict(species_id="altaria", fast_move="DRAGON_BREATH", charged_moves=["SKY_ATTACK"],
                     ivs=[15, 15, 15], level=51),
                dict(species_id="quagsire", fast_move="MUD_SHOT", charged_moves=["AQUA_TAIL"]),
            ],
            anchors=[dict(species_id="gengar_mega", slot=0)],
            max_candidates=1, sampling="balanced",
        )
        with patch("countercurrent.experiments.Random", FirstChoice):
            teams, coverage = search_candidates(self.catalog, request)
        self.assertEqual(coverage["modelable_ordered_team_hypotheses"], 2)
        self.assertEqual(len(teams), 1)
        self.assertEqual(teams[0][0].level, 50)
        self.assertEqual(sum(build.level == 51 for build in teams[0]), 1)

    def test_anchor_slot_moves_and_species_clause_are_preserved(self):
        forms=['ninetales','ninetales_alolan','quagsire','melmetal','altaria','dunsparce']
        pool=source_pool(self.catalog,forms)
        anchor={'species_id':'ninetales','slot':1,'fast_move':'FIRE_SPIN',
                'charged_moves':['WEATHER_BALL_FIRE','OVERHEAT'],'lock_moves':True}
        request={'max_candidates':2,'sampling':'balanced','anchors':[anchor]}
        candidates,coverage=search_candidates(self.catalog,request,prepared_pool=pool)
        for team in candidates:
            self.assertEqual(team[1].species_id,'ninetales')
            self.assertEqual(team[1].fast_move,'FIRE_SPIN')
            self.assertEqual(set(team[1].charged_moves),{'WEATHER_BALL_FIRE','OVERHEAT'})
            self.assertNotIn('ninetales_alolan',{m.species_id for m in team})
        self.assertEqual(coverage['form_coverage']['excluded_by_anchored_species_clause'],['ninetales_alolan'])
        self.assertEqual(coverage['form_coverage']['represented_forms'],5)

    def test_full_core_does_not_falsely_claim_other_forms_are_searchable(self):
        anchors=[{'species_id':sid} for sid in FORMS[:3]]
        teams,_=search_candidates(self.catalog,{'max_candidates':1,'anchors':anchors},prepared_pool=self.pool)
        ledger=form_coverage(self.catalog,teams,self.pool[1],anchors=anchors)
        self.assertEqual(ledger['eligible_modelable_forms'],3)
        self.assertTrue(ledger['all_eligible_forms_represented'])
        self.assertEqual(set(ledger['excluded_by_full_core']),set(FORMS[3:]))

    def test_multiround_ledger_matches_teams_actually_evaluated(self):
        raw=json.loads((ROOT/'examples/core-search.json').read_text())
        raw.update(max_candidates=9,candidate_species=FORMS,sampling='balanced',
                   own_policies=['protect_cheap'],opponent_policies=['protect_cheap'],seeds=[0])
        report=optimize_request(self.catalog,{'experiment':raw,'rounds':3,'beam_width':2})
        actual={m['species_id'] for row in report['results'] for m in row['team']}
        ledger=report['coverage']['form_coverage']
        self.assertEqual(set(ledger['represented_form_ids']),actual)
        self.assertEqual(set(ledger['unrepresented_form_ids']),set(FORMS)-actual)
        self.assertTrue(all(row['resolved_cells']==row['total_cells'] for row in report['results']))
        self.assertIn('Evaluated form coverage:',summarize(self.catalog,report))

    def test_budget_profile_preserves_battery_and_source_pool_without_mutation(self):
        original=json.loads((ROOT/'examples/agent-core.json').read_text())
        before=deepcopy(original)
        broad=budget_request(original,'broad')
        self.assertEqual(original,before)
        old=original['request']['experiment']
        new=broad['request']['experiment']
        for key in ('scenarios','own_policies','opponent_policies','seeds','anchors'):
            self.assertEqual(old[key],new[key])
        self.assertEqual(new['max_candidates'],200)
        self.assertEqual(new['sampling'],'balanced')
        self.assertNotIn('candidate_species',new)
        self.assertEqual(new['max_battles'],100000)

    def test_balanced_seed_is_reproducible_and_invalid_strategies_rejected(self):
        request={'max_candidates':3,'sampling':'balanced','search_seed':3}
        self.assertEqual(search_candidates(self.catalog,request,prepared_pool=self.pool),
                         search_candidates(self.catalog,request,prepared_pool=self.pool))
        with self.assertRaisesRegex(ValueError,'sampling'):
            search_candidates(self.catalog,{**request,'sampling':'popular'},prepared_pool=self.pool)
