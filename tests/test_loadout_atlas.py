"""Persistent exact equipment facts are inputs to joint three-member search."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import sqlite3
import tempfile
import unittest

from countercurrent.catalog import Catalog
from countercurrent.candidate_universe import source_candidate_census
from countercurrent.experiments import source_pool
from countercurrent.loadout_atlas import LoadoutAtlas
from countercurrent.rulesets import ruleset_preflight
from countercurrent.run_search import run_request


class LoadoutAtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'atlas.sqlite3'
        self.atlas = LoadoutAtlas(self.path)
        self.addCleanup(self.atlas.close)

    def test_lossless_moveset_inventory_and_move_specific_effects_join_species_stats(self):
        built = self.atlas.build(self.catalog, species_ids=['cradily'])
        expected = len(self.catalog.move_sets('cradily', include_one_charge_variants=True))
        self.assertEqual(built['factual_rows'], expected)
        self.assertEqual(built['computed_forms_this_call'], 1)
        rows = self.atlas.query(self.catalog, species_id='cradily', limit=100)['results']
        self.assertEqual(len(rows), expected)
        self.assertEqual(len({r['loadout_key'] for r in rows}), expected)
        tomb = next(r for r in rows if r['fast_move'] == 'ACID' and
                    set(r['charged_moves']) == {'GRASS_KNOT', 'ROCK_TOMB'})
        slide = next(r for r in rows if r['fast_move'] == 'ACID' and
                     set(r['charged_moves']) == {'GRASS_KNOT', 'ROCK_SLIDE'})
        self.assertEqual(tomb['species_features'], slide['species_features'])
        self.assertIn('guaranteed_opponent_attack_drop', tomb['traits'])
        self.assertNotIn('guaranteed_opponent_attack_drop', slide['traits'])
        self.assertEqual(tomb['move_facts']['ROCK_TOMB']['opponent_stages'], [-1, 0])
        self.assertEqual(tomb['move_facts']['ROCK_TOMB']['effect_probability'], 1)
        self.assertIn('attack', tomb['species_features']['reference_cp1500'])
        self.assertIn('ruleset_stat_profiles', tomb['species_features'])
        self.assertFalse(tomb['contextual_roles_assigned'])
        self.assertIsNone(tomb['live_legal_verified'])

    def test_restart_and_query_paging_preserve_all_one_and_two_charge_rows(self):
        first = self.atlas.build(self.catalog, species_ids=['cradily', 'clodsire'], max_new_forms=1)
        self.assertEqual(first['computed_forms_this_call'], 1)
        self.atlas.close()
        self.atlas = LoadoutAtlas(self.path)
        self.addCleanup(self.atlas.close)
        second = self.atlas.build(self.catalog, species_ids=['cradily', 'clodsire'])
        self.assertEqual(second['reused_forms_this_call'], 1)
        self.assertEqual(second['computed_forms_this_call'], 1)
        seen, query = [], dict(species_id='cradily', limit=7)
        while True:
            page = self.atlas.query(self.catalog, **query)
            seen.extend(row['loadout_key'] for row in page['results'])
            if page['next_cursor'] is None:
                break
            query.update(cursor=page['next_cursor'], expected_version_id=page['version_id'],
                         expected_query_sha256=page['query_sha256'])
        self.assertEqual(seen, sorted(set(seen)))
        self.assertEqual(len(seen), 45)

    def test_new_moves_and_changed_effects_recompute_only_dependent_form_partitions(self):
        self.atlas.build(self.catalog, species_ids=['cradily', 'clodsire'])
        changed = self.catalog.snapshot()
        changed.species['cradily']['fastMoves'].append('THUNDER_SHOCK')
        changed.moves['ROCK_TOMB']['buffs'] = [-2, 0]
        result = self.atlas.build(changed, species_ids=['cradily', 'clodsire'])
        self.assertEqual(result['computed_forms_this_call'], 1)
        self.assertEqual(result['reused_forms_this_call'], 1)
        rows = self.atlas.query(changed, species_id='cradily', fast_move='THUNDER_SHOCK',
                                require_traits=['guaranteed_opponent_attack_drop'], limit=100)['results']
        self.assertTrue(rows)
        self.assertTrue(all(r['move_facts']['ROCK_TOMB']['opponent_stages'] == [-2, 0] for r in rows))
        pool,_=self.atlas.source_pool(changed,dict(format_id='great-hypothesis',candidate_species=['cradily']))
        self.assertTrue(any(b.fast_move=='THUNDER_SHOCK' for group in pool[0].values() for b in group))
        old = self.atlas.query(self.catalog, species_id='cradily', limit=1)
        with self.assertRaisesRegex(ValueError, 'version'):
            self.atlas.query(changed, species_id='cradily', cursor=old['results'][0]['loadout_key'],
                expected_version_id=old['version_id'], expected_query_sha256=old['query_sha256'])

    def test_smeargle_one_charge_facts_and_special_form_routes(self):
        report = self.atlas.build(self.catalog, species_ids=['smeargle', 'minior_core', 'aegislash_shield'])
        row = next(r for r in report['forms'] if r['species_id'] == 'smeargle')
        source = source_candidate_census(self.catalog, species_id='smeargle')['listed_species'][0]
        total = source['one_charge_slot_candidates'] + source['two_charge_slot_candidates']
        self.assertEqual(source['two_charge_slot_candidates'], 0)
        self.assertEqual(row['deferred_factual_rows'], 0)
        self.assertEqual(row['factual_rows'], total)
        self.assertFalse(report['all_source_loadouts_have_factual_profiles'])  # explicitly partial index
        query=self.atlas.query(self.catalog,species_id='smeargle',limit=1)
        self.assertTrue(query['all_query_scope_loadouts_profiled'])
        self.assertFalse(report['live_legality_verified'])
        for sid in ('minior_core', 'aegislash_shield'):
            result = self.atlas.query(self.catalog, species_id=sid, limit=1)['results'][0]
            self.assertGreater(result['modelable_profile_count'], 0)
            self.assertTrue(result['species_features']['dynamic_form_route'])

    def test_persisted_pool_matches_native_complete_loadout_pool_and_has_no_default_kit(self):
        ids = ['cradily', 'clodsire', 'tinkaton']
        self.atlas.build(self.catalog, species_ids=ids)
        request = dict(format_id='great-hypothesis', candidate_species=ids)
        pool, provenance = self.atlas.source_pool(self.catalog, request)
        rules = ruleset_preflight(request, catalog=self.catalog)
        native = source_pool(self.catalog, ids, ruleset=rules)
        self.assertEqual(pool, native)
        self.assertEqual(provenance['source_species_requested'], 3)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.atlas.source_pool(self.catalog, dict(format_id='great-hypothesis'))

    def test_indexed_mega_pool_keeps_all_levels_and_release_exclusions(self):
        identity='mega_great_1500_v1'
        ids=['beedrill_mega','chandelure_mega']
        catalog=self.catalog.snapshot()
        catalog.species['chandelure_mega']['released']=False
        self.atlas.build(catalog,species_ids=ids,ruleset_id=identity)
        raw=dict(format_id='great-mega-hypothesis',ruleset_id=identity,candidate_species=ids)
        pool,_=self.atlas.source_pool(catalog,raw)
        rules=ruleset_preflight(raw,catalog=catalog)
        self.assertEqual(pool,source_pool(catalog,ids,ruleset=rules))
        self.assertEqual({b.mega_level or 3 for group in pool[0].values() for b in group},{1,2,3,4})
        excluded=next(r for r in pool[1] if r['species_id']=='chandelure_mega')
        self.assertEqual(excluded['mega_profile_coverage']['modelable_levels'],[])

    def test_joint_search_uses_every_exact_moveset_and_matches_uncached_native_scores(self):
        ids = ['cradily', 'clodsire', 'tinkaton']
        self.atlas.build(self.catalog, species_ids=ids)
        partners = [dict(species_id='clodsire', fast_move='POISON_STING', charged_moves=['EARTHQUAKE','STONE_EDGE']),
                    dict(species_id='tinkaton', fast_move='FAIRY_WIND', charged_moves=['GIGATON_HAMMER','BULLDOZE'])]
        opponent = [dict(species_id='cradily', fast_move='ACID', charged_moves=['ROCK_TOMB','GRASS_KNOT']), *partners]
        request = dict(mode='search', format_id='great-hypothesis', candidate_species=ids,
            anchors=[dict(species_id='cradily', slot=0),
                     *[{**b, 'slot': i+1, 'lock_moves': True} for i,b in enumerate(partners)]],
            max_candidates=100, own_policies=['protect_cheap'], opponent_policies=['protect_cheap'],
            seeds=[0], max_battles=1000,
            scenarios=[dict(id='declared-hypothetical', basis='hypothesis', team=opponent)])
        native = run_request(self.catalog, request)
        indexed = run_request(self.catalog, request, loadout_atlas=self.atlas)
        self.assertEqual(indexed['results'], native['results'])
        self.assertEqual(indexed['coverage']['evaluated_candidate_teams'], 45)
        moves = {tuple(row['team'][0]['charged_moves']) for row in indexed['results']}
        self.assertIn(('GRASS_KNOT','ROCK_TOMB'), moves)
        self.assertIn(('GRASS_KNOT','ROCK_SLIDE'), moves)
        self.assertTrue(indexed['loadout_atlas']['all_requested_forms_indexed'])

    def test_corrupt_partition_is_preserved_and_refused(self):
        self.atlas.build(self.catalog, species_ids=['cradily'])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE loadouts SET payload='{}'")
        with self.assertRaisesRegex(ValueError, 'integrity'):
            self.atlas.query(self.catalog, species_id='cradily')
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertGreater(db.execute('SELECT COUNT(*) FROM loadouts').fetchone()[0], 0)

    def test_partial_query_reports_missing_source_scope_and_validates_selectors(self):
        self.atlas.build(self.catalog,species_ids=['cradily'])
        result=self.atlas.query(self.catalog,require_traits=['guaranteed_opponent_attack_drop'])
        self.assertFalse(result['all_query_scope_forms_indexed'])
        self.assertEqual(result['unindexed_forms_in_query_scope'],len(self.catalog.species)-1)
        for bad in (False,{},[{}],['unknown'],['guaranteed_opponent_attack_drop']*2):
            with self.subTest(selector=bad),self.assertRaises(ValueError):
                self.atlas.query(self.catalog,require_traits=bad)

    def test_lookup_corruption_cannot_hide_traits_as_zero_matches(self):
        self.atlas.build(self.catalog,species_ids=['cradily'])
        self.assertTrue(self.atlas.query(self.catalog,species_id='cradily',
            require_traits=['guaranteed_opponent_attack_drop'])['results'])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM loadout_traits WHERE trait='guaranteed_opponent_attack_drop'")
        with self.assertRaisesRegex(ValueError,'integrity'):
            self.atlas.query(self.catalog,species_id='cradily',require_traits=['guaranteed_opponent_attack_drop'])

    def test_query_output_cannot_mutate_cached_species_facts(self):
        self.atlas.build(self.catalog,species_ids=['cradily'])
        first=self.atlas.query(self.catalog,species_id='cradily',limit=1)['results'][0]
        expected=deepcopy(first['species_features'])
        first['species_features']['reference_cp1500']['attack']=99999
        second=self.atlas.query(self.catalog,species_id='cradily',limit=1)['results'][0]
        self.assertEqual(second['species_features'],expected)

    def test_open_search_jointly_varies_members_moves_and_order(self):
        # An explicitly reduced hypothetical source makes the entire joint
        # space tractable: two forms have 3 kits, two have 1; 144 ordered triples.
        c=self.catalog.snapshot()
        kits={'quagsire':('MUD_SHOT',['AQUA_TAIL','EARTHQUAKE']),
              'melmetal':('THUNDER_SHOCK',['DOUBLE_IRON_BASH','DYNAMIC_PUNCH']),
              'altaria':('DRAGON_BREATH',['MOONBLAST']),
              'clodsire':('POISON_STING',['STONE_EDGE'])}
        for sid,(fast,charged) in kits.items():
            c.species[sid]['fastMoves']=[fast];c.species[sid]['chargedMoves']=charged
            for key in ('eliteMoves','legacyMoves'):
                if key in c.species[sid]:
                    c.species[sid][key]=[m for m in c.species[sid][key] if m in [fast,*charged]]
        ids=list(kits)
        self.atlas.build(c,species_ids=ids)
        opposing=[dict(species_id=sid,fast_move=kits[sid][0],charged_moves=kits[sid][1]) for sid in ids[:3]]
        raw=dict(mode='search',format_id='great-hypothesis',candidate_species=ids,max_candidates=200,
                 own_policies=['protect_cheap'],opponent_policies=['protect_cheap'],seeds=[0],max_battles=1000,
                 scenarios=[dict(id='hypothetical-joint-benchmark',basis='hypothesis',team=opposing)])
        report=run_request(c,raw,loadout_atlas=self.atlas)
        self.assertEqual(len(report['results']),144)
        self.assertTrue(report['coverage']['exhaustive_in_declared_modelable_pool'])
        self.assertEqual(len({tuple(sorted(m['species_id'] for m in r['team'])) for r in report['results']}),4)
        self.assertTrue(all(r['resolved_cells']==r['total_cells'] for r in report['results']))
        self.assertTrue(all(not r['team_characteristics']['trait_totals_used_as_team_score'] for r in report['results']))


if __name__ == '__main__':
    unittest.main()
