from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiments import Build, experiment_request, make_side, parse_team, search_candidates, source_pool
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.guided_search import sample_opponents
from countercurrent.rulesets import ruleset_preflight
from countercurrent.validation import evaluate_frozen
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.adaptive_search import optimize_request
from countercurrent.team_pressure_audit import audit_team_request


def b(s,f,*c):return dict(species_id=s,fast_move=f,charged_moves=list(c))


GREAT=[b('quagsire','MUD_SHOT','AQUA_TAIL','STONE_EDGE'),
       b('melmetal','THUNDER_SHOCK','DOUBLE_IRON_BASH','DYNAMIC_PUNCH'),
       b('altaria','DRAGON_BREATH','MOONBLAST','FLAMETHROWER')]
LITTLE=[b('bulbasaur','VINE_WHIP','SEED_BOMB','SLUDGE_BOMB'),
        b('vulpix','EMBER','WEATHER_BALL_FIRE','BODY_SLAM'),
        b('bronzor','CONFUSION','PSYSHOCK','HEAVY_SLAM')]
MASTER=[b('garchomp','MUD_SHOT','EARTH_POWER','OUTRAGE'),
        b('dialga','DRAGON_BREATH','IRON_HEAD','DRACO_METEOR'),
        b('kyogre','WATERFALL','SURF','BLIZZARD')]
RULES={'great':'ordinary_great_1500_v1','little':'ordinary_little_500_v1',
       'ultra':'ordinary_ultra_2500_v1','master':'ordinary_master_uncapped_v1'}


def request(league):
    team=LITTLE if league=='little' else MASTER if league=='master' else GREAT
    return dict(mode='review',format_id=league+'-hypothesis',ruleset_id=RULES[league],
        team=deepcopy(team),alternatives=[],max_candidates=1,
        scenarios=[dict(id='declared_'+league,basis='hypothesis',team=deepcopy(team))],
        own_policies=['shield_tree_cheap'],opponent_policies=['shield_tree_cheap'],seeds=[0],max_battles=100)


class MultiLeagueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.catalog=Catalog.pinned();cls.cpms=load_reference_cpm()

    def test_all_four_leagues_execute_real_full_team_batteries(self):
        for league,cap in [('little',500),('great',1500),('ultra',2500),('master',None)]:
            with self.subTest(league=league):
                raw=request(league);rules=ruleset_preflight(raw,catalog=self.catalog)
                side=make_side(self.catalog,parse_team(self.catalog,raw['team']),self.cpms,ruleset=rules)
                result=experiment_request(self.catalog,raw)
                self.assertEqual(result['ruleset']['cp_cap'],cap)
                self.assertEqual(result['results'][0]['resolved_cells'],2)
                self.assertFalse(result['eligible_for_strategic_ranking'])
                if cap is None:
                    expected=battle_stats(self.catalog.species['garchomp'],(15,15,15),50,self.cpms)
                    self.assertEqual(side.current.combatant.hp,expected.hp)
                    self.assertEqual(side.current.combatant.attack,expected.attack)
                    self.assertGreater(expected.cp,4000)

    def test_little_evolution_rules_apply_to_own_opponents_and_candidates(self):
        rule=ruleset_preflight(request('little'),catalog=self.catalog)
        pool=source_pool(self.catalog,['bulbasaur','vulpix','bronzor','ivysaur','pikachu','shuckle'],ruleset=rule)
        counts={x['species_id']:x['modelable_loadouts'] for x in pool[1]}
        self.assertTrue(all(counts[x]>0 for x in ['bulbasaur','vulpix','bronzor']))
        self.assertTrue(all(counts[x]==0 for x in ['ivysaur','pikachu','shuckle']))
        for field in ['team','opponent']:
            raw=request('little');target=raw['team'] if field=='team' else raw['scenarios'][0]['team']
            target[0]=b('ivysaur','VINE_WHIP','POWER_WHIP')
            with self.assertRaisesRegex(ValueError,'Little Cup evolution'):experiment_request(self.catalog,raw)
        teams,_=search_candidates(self.catalog,{**request('little'),'mode':'search','team':None},prepared_pool=pool)
        self.assertTrue(all(m.species_id in {'bulbasaur','vulpix','bronzor'} for t in teams for m in t))

    def test_same_builds_in_different_caps_do_not_reuse_battle_cells(self):
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d)/'cache.sqlite3') as cache:
            experiment_request(self.catalog,request('great'),cache=cache)
            hits=cache.hits
            experiment_request(self.catalog,request('ultra'),cache=cache)
            self.assertEqual(cache.hits,hits)
            experiment_request(self.catalog,request('ultra'),cache=cache)
            self.assertEqual(cache.hits,hits+2)

    def test_uncapped_master_accepts_one_exact_level_51_buddy(self):
        raw=request('master');raw['team'][0].update(ivs=[15,15,15],level=51)
        rules=ruleset_preflight(raw,catalog=self.catalog)
        side=make_side(self.catalog,parse_team(self.catalog,raw['team']),self.cpms,ruleset=rules)
        expected=battle_stats(self.catalog.species['garchomp'],(15,15,15),51,self.cpms)
        self.assertEqual(side.current.combatant.attack,expected.attack)
        self.assertEqual(experiment_request(self.catalog,raw)['results'][0]['resolved_cells'],2)
        raw['team'][1].update(ivs=[15,15,15],level=51)
        with self.assertRaisesRegex(ValueError,'one explicitly boosted'):parse_team(self.catalog,raw['team'])

    def test_master_discovery_includes_level_51_with_exact_legal_space_count(self):
        rule=ruleset_preflight(request('master'),catalog=self.catalog)
        # One exact equipped profile per species at 50 and 51: 4 valid buddy
        # allocations (none or any one member), times six orders, equals 24.
        profiles=[]
        for member in MASTER:
            profiles += [dict(member,ivs=[15,15,15],level=level) for level in [50,51]]
        raw=dict(mode='search',format_id='master-hypothesis',ruleset_id=RULES['master'],candidate_builds=profiles,max_candidates=24)
        teams,coverage=search_candidates(self.catalog,raw)
        self.assertEqual(len(teams),24)
        self.assertTrue(coverage['exhaustive_in_declared_modelable_pool'])
        self.assertTrue(any(any(b.level==51 for b in t) for t in teams))
        self.assertTrue(all(sum(b.level>50 for b in t)<=1 for t in teams))
        groups,census=source_pool(self.catalog,['garchomp'],ruleset=rule)
        self.assertTrue(any(b.level==51 for choices in groups.values() for b in choices))

    def test_master_multiround_and_seeded_refinement_never_make_two_buddies(self):
        raw=request('master');raw.update(mode='search',candidate_species=['garchomp','dialga','kyogre'],max_candidates=12,max_battles=200)
        raw.pop('team');raw.pop('alternatives');raw['sampling']='balanced'
        parent=optimize_request(self.catalog,dict(experiment=raw,rounds=2,beam_width=3))
        for row in parent['results']:
            self.assertLessEqual(sum(m.get('level',50)>50 for m in row['team']),1)
        self.assertTrue(any(any(m.get('level')==51 for m in row['team']) for row in parent['results']))
        seeds=[r['team'] for r in parent['results'] if any(m.get('level')==51 for m in r['team'])][:2]
        refined=optimize_request(self.catalog,dict(experiment=raw,rounds=1,beam_width=3,initial_teams=seeds))
        self.assertTrue(refined['results'])

    def test_pressure_audit_uses_little_and_ultra_reference_stats(self):
        for league,cap in [('little',500),('ultra',2500),('master',None)]:
            raw=request(league)
            report=audit_team_request(self.catalog,dict(format_id=raw['format_id'],ruleset_id=raw['ruleset_id'],
                team=raw['team'],threats=[raw['team'][0]['species_id']]))
            self.assertEqual(report['cp_cap'],cap)

    def test_frozen_and_execution_keep_ultra_stats_and_rules(self):
        raw=request('ultra');parent=experiment_request(self.catalog,raw)
        later=deepcopy(raw['scenarios']);later[0]['id']='later';later[0]['team'].reverse()
        held=evaluate_frozen(self.catalog,parent,dict(format_id=raw['format_id'],scenarios=later,seeds=[0]))
        self.assertEqual(held['effective_holdout_request']['cp_cap'],2500)
        self.assertEqual(held['frozen_discovery']['ruleset_id'],RULES['ultra'])
        with self.assertRaisesRegex(ValueError,'match discovery'):
            evaluate_frozen(self.catalog,parent,dict(format_id=raw['format_id'],cp_cap=1500,scenarios=later))
        sensitive=evaluate_execution(self.catalog,parent,dict(profiles=[dict(id='no_errors')],execution_seeds=[0],max_cells=10))
        self.assertFalse(sensitive['eligible_for_strategic_ranking'])

    def test_cli_saves_little_rules_and_reference_statistics(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'request.json').write_text(json.dumps(request('little')))
            process=subprocess.run([sys.executable,'-m','countercurrent.run_search','--request',str(p/'request.json'),
                '--output-dir',str(p/'run'),'--db',str(p/'cache.sqlite3')],capture_output=True,text=True)
            self.assertEqual(process.returncode,0,process.stderr)
            saved=json.loads((p/'run/report.json').read_text())
            self.assertEqual(saved['ruleset']['cp_cap'],500)
