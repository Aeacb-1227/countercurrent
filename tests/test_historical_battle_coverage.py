"""Retained legal equipment must survive the full-team simulation boundary."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

from countercurrent.battle_catalog import expand_battle_catalog
from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.candidate_universe import source_candidate_census
from countercurrent.experiments import (Build, POLICIES, make_side,
                                        modeled_member, parse_build, source_pool)
from countercurrent.legality import move_access
from countercurrent.loadout_atlas import LoadoutAtlas
from countercurrent.rulesets import ruleset_preflight
from research_engine.ordinary_team_battle import run_battle


class HistoricalBattleCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()
        cls.source=Catalog.pinned(source_only=True)
        cls.cpms=load_reference_cpm()

    def test_expansion_preserves_upstream_and_its_reference_source_mode(self):
        raw=deepcopy(self.source.raw)
        expanded=expand_battle_catalog(raw)
        self.assertEqual(raw,self.source.raw)
        self.assertEqual(len(raw['pokemon']),1753)
        self.assertNotIn('RETURN',self.source.species['sableye']['chargedMoves'])
        self.assertNotIn('FRUSTRATION',self.source.species['bulbasaur_shadow']['chargedMoves'])
        self.assertEqual(expand_battle_catalog(expanded),expanded)
        self.assertFalse(expanded['battle_catalog']['all_historically_obtainable_options_verified'])

    def test_pinned_catalog_matches_detached_expansion_and_stays_independent(self):
        self.assertEqual(self.catalog.raw, expand_battle_catalog(self.source.raw))
        first = Catalog.pinned(season="daydream-destinations")
        second = Catalog.pinned(season="daydream-destinations")
        self.assertEqual(first.raw, second.raw)
        first.species["sableye"]["chargedMoves"].clear()
        self.assertTrue(second.species["sableye"]["chargedMoves"])

    def test_every_source_shadow_has_retained_frustration_and_separate_purified_identity(self):
        for sid,p in self.source.species.items():
            if 'shadow' not in p.get('tags',()):continue
            shadow=self.catalog.species[sid]
            pure=self.catalog.species[sid.removesuffix('_shadow')+'_purified']
            with self.subTest(form=sid):
                self.assertIn('FRUSTRATION',shadow['chargedMoves'])
                self.assertNotIn('RETURN',shadow['chargedMoves'])
                self.assertIn('RETURN',pure['chargedMoves'])
                self.assertNotIn('FRUSTRATION',pure['chargedMoves'])
                self.assertNotIn('shadow',pure['tags'])
                self.assertEqual(pure['released'],shadow['released'])
                self.assertEqual(pure['baseStats'],shadow['baseStats'])

    def test_purified_specimen_uses_supplied_final_stats_without_double_iv_or_shadow_bonus(self):
        b=Build('sableye_purified','SHADOW_CLAW',('RETURN','FOUL_PLAY'),(1,14,10),40.)
        m=modeled_member(self.catalog,b,self.cpms)
        stats=battle_stats(self.catalog.species['sableye'],b.ivs,b.level,self.cpms)
        self.assertEqual((m.combatant.attack,m.combatant.defense,m.combatant.max_hp),
                         (stats.attack,stats.defense,stats.hp))
        self.assertFalse(m.combatant.shadow)
        self.assertEqual({move.move_id for move in m.charged},{'RETURN','FOUL_PLAY'})

    def test_purified_and_shadow_moves_do_not_leak_to_normal_or_pre_shadow_legacy_pool(self):
        self.assertNotIn('ACID',self.catalog.species['grimer_purified']['fastMoves'])
        self.assertIn('ACID',self.catalog.species['grimer']['fastMoves'])
        for sid,fast,charges in [('sableye','SHADOW_CLAW',['RETURN']),
                                ('sableye_shadow','SHADOW_CLAW',['RETURN']),
                                ('sableye_purified','SHADOW_CLAW',['FRUSTRATION']),
                                ('grimer_purified','ACID',['RETURN'])]:
            with self.subTest(form=sid),self.assertRaises(ValueError):
                parse_build(self.catalog,dict(species_id=sid,fast_move=fast,charged_moves=charges))

    def test_all_three_retained_incarnate_moves_are_selectable_and_cited(self):
        for sid,mid in [('tornadus_incarnate','BLEAKWIND_STORM'),
                        ('thundurus_incarnate','WILDBOLT_STORM'),('landorus_incarnate','SANDSEAR_STORM')]:
            self.assertNotIn(mid,self.source.species[sid]['chargedMoves'])
            self.assertIn(mid,self.catalog.species[sid]['chargedMoves'])
            access=move_access(self.catalog.species[sid],mid,'charged')
            self.assertTrue(access['admitted'])
            self.assertIn('retained_go_tour_unova_2025_encounter',access['access_classes'])
            groups,_=source_pool(self.catalog,[sid],ruleset=ruleset_preflight(
                dict(format_id='master-hypothesis',ruleset_id='ordinary_master_uncapped_v1'),catalog=self.catalog))
            self.assertTrue(any(mid in b.charged_moves for group in groups.values() for b in group))

    def test_recent_mega_review_is_applied_with_all_levels_and_purified_return(self):
        rules=ruleset_preflight(dict(format_id='mega-great-hypothesis',ruleset_id='mega_great_1500_v1'),catalog=self.catalog)
        for sid,extra in [('sableye_mega','NIGHT_SHADE_PLUS'),('sableye_mega_purified','NIGHT_SHADE_PLUS'),
                          ('chandelure_mega','OMINOUS_WIND_PLUS'),
                          ('manectric_mega','DISCHARGE_PLUS'),
                          ('manectric_mega_purified','DISCHARGE_PLUS')]:
            self.assertTrue(self.catalog.species[sid]['released'])
            groups,census=source_pool(self.catalog,[sid],ruleset=rules)
            self.assertEqual(census[0]['mega_profile_coverage']['modelable_levels'],[1,2,3,4])
            for b in (b for group in groups.values() for b in group):
                self.assertEqual(modeled_member(self.catalog,b,self.cpms,ruleset=rules).charged[-1].move_id,extra)
        self.assertEqual(self.catalog.species['chandelure_mega']['baseStats']['def'],227)
        self.assertIn('RETURN',self.catalog.species['sableye_mega_purified']['chargedMoves'])

    def test_smeargle_has_only_single_charge_loadouts_at_every_entry_boundary(self):
        c=self.catalog
        groups,census=source_pool(c,['smeargle'])
        count=len(c.species['smeargle']['fastMoves'])*len(c.species['smeargle']['chargedMoves'])
        self.assertEqual(census[0]['modelable_loadouts'],count)
        self.assertTrue(all(len(b.charged_moves)==1 for group in groups.values() for b in group))
        self.assertTrue(all(len(row.charged_moves)==1 for row in c.move_sets('smeargle')))
        row=source_candidate_census(c,species_id='smeargle')['listed_species'][0]
        self.assertEqual(row['two_charge_slot_candidates'],0)
        bad=Build('smeargle','LOCK_ON',('FLYING_PRESS','V_CREATE'))
        with self.assertRaisesRegex(ValueError,'second Charged'):
            modeled_member(c,bad,self.cpms)
        with self.assertRaisesRegex(ValueError,'second Charged'):
            parse_build(c,bad.json())

    def test_new_options_execute_real_three_member_trajectories_and_saved_atlas_search(self):
        c=self.catalog
        partners=(Build('clodsire','POISON_STING',('EARTHQUAKE',)),Build('tinkaton','FAIRY_WIND',('BULLDOZE',)))
        for lead in [Build('sableye_purified','SHADOW_CLAW',('RETURN',)),
                     Build('sableye_shadow','SHADOW_CLAW',('FRUSTRATION',)),
                     Build('smeargle','LOCK_ON',('FLYING_PRESS',))]:
            a=make_side(c,(lead,*partners),self.cpms)
            a=a.replace_current(replace(a.current.combatant,energy=100))
            b=make_side(c,(Build('cradily','BULLET_SEED',('GRASS_KNOT',)),*partners),self.cpms)
            trace=run_battle(a,b,POLICIES['protect_cheap'],POLICIES['protect_cheap'],max_turns=30,chance_seed=0)
            self.assertTrue(any(lead.charged_moves[0] in e for e in trace.events),trace.events)
            self.assertGreater(trace.turns,0)
        with tempfile.TemporaryDirectory() as tmp:
            with LoadoutAtlas(Path(tmp)/'atlas.sqlite3') as atlas:
                ids=['sableye_purified','clodsire','tinkaton']
                atlas.build(c,species_ids=ids)
                request=dict(format_id='great-hypothesis',candidate_species=ids)
                pool,_=atlas.source_pool(c,request)
                self.assertEqual(pool,source_pool(c,ids))
                self.assertTrue(any('RETURN' in b.charged_moves for group in pool[0].values() for b in group))

    def test_released_but_pvpoke_disabled_ordinary_species_are_not_missing(self):
        for sid in ['spewpa','cosmog','cosmoem']:
            self.assertFalse(self.source.species[sid]['released'])
            self.assertTrue(self.catalog.species[sid]['released'])
            self.assertTrue(source_pool(self.catalog,[sid])[0])

    def test_infeasible_reference_cannot_exclude_feasible_traded_sinistcha(self):
        self.assertLess(self.catalog.species['sinistcha']['defaultIVs']['cp1500'][0],20)
        groups,census=source_pool(self.catalog,['sinistcha'])
        self.assertGreater(census[0]['modelable_loadouts'],0)
        b=next(iter(groups.values()))[0]
        member=modeled_member(self.catalog,b,self.cpms)
        self.assertGreater(member.combatant.hp,0)

    def test_coverage_trajectory_partners_respect_halloween_and_little_rules(self):
        from countercurrent.battle_coverage import audit_battle_coverage
        c=self.catalog.snapshot()
        ids=['sableye_purified','bulbasaur','weedle','caterpie','wurmple']
        c.species={sid:c.species[sid] for sid in ids}
        for rule in ['mega_halloween_1500_v1','ordinary_little_500_v1']:
            r=audit_battle_coverage(c,ruleset_id=rule,exercise_entries=True)
            self.assertTrue(r['no_unexpected_model_exclusions'])
            self.assertEqual(len(r['entry_trajectory_checks']),r['modelable_forms'])


if __name__=='__main__':unittest.main()
