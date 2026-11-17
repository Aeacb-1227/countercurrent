"""Source-conformant dynamic entries must work as members of complete teams."""
from copy import deepcopy
from dataclasses import replace
from math import ceil, floor
import unittest

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm, representative_stats
from countercurrent.experiments import (POLICIES, experiment_request, make_side,
                                        parse_team, source_pool)
from countercurrent.rulesets import ruleset_preflight
from research_engine.battle_state_core import SpecialMechanicRequired
from research_engine.ordinary_team_battle import _charge, _fast, _fast_completions, _policy_view


AEGIS = dict(species_id='aegislash_shield', fast_move='AEGISLASH_CHARGE_PSYCHO_CUT',
             charged_moves=['GYRO_BALL', 'SHADOW_BALL'])
MINIOR = dict(species_id='minior_core', fast_move='ROLLOUT',
              charged_moves=['POWER_GEM', 'ACROBATICS'])
MEL = dict(species_id='melmetal', fast_move='THUNDER_SHOCK',
           charged_moves=['DOUBLE_IRON_BASH', 'DYNAMIC_PUNCH'])
CLOD = dict(species_id='clodsire', fast_move='POISON_STING',
            charged_moves=['EARTHQUAKE', 'STONE_EDGE'])
ALT = dict(species_id='altaria', fast_move='DRAGON_BREATH',
           charged_moves=['SKY_ATTACK', 'MOONBLAST'])


class DynamicFormEntryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()

    def side(self, first, *, catalog=None):
        c = catalog or self.catalog
        return make_side(c, parse_team(c, [first, ALT if first['species_id'] == 'melmetal' else MEL, CLOD]), self.cpms)

    def test_aegislash_enters_in_shield_and_uses_form_specific_stats_and_fast(self):
        from research_engine.special_mechanics_state import AegislashState
        a, b = self.side(AEGIS), self.side(MINIOR)
        self.assertIsInstance(a.current.special_state, AegislashState)
        original = representative_stats(self.catalog.species['aegislash_shield'], self.cpms)
        blade_level = ceil(original.level * .5) + 1
        blade = battle_stats(self.catalog.species['aegislash_blade'], original.ivs, blade_level, self.cpms)
        while blade.cp > 1500:
            blade_level -= 1
            blade = battle_stats(self.catalog.species['aegislash_blade'], original.ivs, blade_level, self.cpms)
        self.assertEqual(a.current.aegislash_stats.blade_attack, blade.attack)
        self.assertEqual(_fast(a).energy_gain, 6)
        a = a.replace_current(replace(a.current.combatant, energy=100))
        a2, b2, _ = _charge(a, b, a.current.charged[0], POLICIES['shield_tree_cheap'],
                             POLICIES['shield_tree_expensive'], None, forced_shield=False)
        self.assertEqual(a2.current.special_state.form, 'blade')
        self.assertEqual(a2.current.combatant.attack, blade.attack)
        self.assertEqual(a2.current.combatant.defense, blade.defense)
        self.assertEqual(a2.current.combatant.max_hp, original.hp)
        self.assertEqual(_fast(a2).move_id, 'PSYCHO_CUT')
        self.assertEqual(_fast(a2).energy_gain, 9)
        view = _policy_view(a2, b2)
        self.assertEqual(view.own[0].fast.move_id, 'PSYCHO_CUT')

    def test_aegislash_actual_shield_and_switch_restore_shield_stats_but_keep_energy(self):
        a, b = self.side(AEGIS), self.side(MINIOR)
        a = a.replace_current(replace(a.current.combatant, energy=100))
        a, b, _ = _charge(a, b, a.current.charged[0], POLICIES['shield_tree_cheap'],
                          POLICIES['shield_tree_expensive'], None, forced_shield=False)
        b = b.replace_current(replace(b.current.combatant, energy=100))
        b, protected, event = _charge(b, a, b.current.charged[0], POLICIES['shield_tree_cheap'],
                                      POLICIES['shield_tree_cheap'], None, forced_shield=True)
        self.assertIn('shield=1', event)
        self.assertEqual(protected.current.special_state.form, 'shield')
        self.assertEqual(protected.current.combatant.attack, a.current.aegislash_stats.shield_attack)
        switched = a.swap(1)
        self.assertEqual(switched.members[0].special_state.form, 'shield')
        self.assertEqual(switched.members[0].combatant.energy, a.current.combatant.energy)
        self.assertEqual(switched.members[0].combatant.defense, a.current.aegislash_stats.shield_defense)

    def test_minior_starts_meteor_changes_strictly_below_half_and_stays_core_on_switch(self):
        from research_engine.ordinary_team_battle import _after_hp_change
        a = self.side(MINIOR)
        self.assertEqual(a.current.special_state.form, 'meteor')
        ref = representative_stats(self.catalog.species['minior_core'], self.cpms)
        meteor_level = floor((47 * ref.level / 25 + 1) * 2) / 2
        meteor = battle_stats(self.catalog.species['minior_meteor'], ref.ivs, meteor_level, self.cpms)
        while meteor.cp > 1500:
            meteor_level -= .5
            meteor = battle_stats(self.catalog.species['minior_meteor'], ref.ivs, meteor_level, self.cpms)
        self.assertEqual(a.current.combatant.attack, meteor.attack)
        self.assertEqual(a.current.combatant.max_hp, ref.hp)
        # Use an even HP total to exercise the exact 50% boundary independently.
        a = a.replace_current(replace(a.current.combatant, max_hp=120, hp=60, energy=33))
        self.assertEqual(_after_hp_change(a).current.special_state.form, 'meteor')
        core = _after_hp_change(a.replace_current(replace(a.current.combatant, hp=59)))
        self.assertEqual(core.current.special_state.form, 'core')
        self.assertEqual(core.current.combatant.attack, ref.attack)
        self.assertEqual(core.current.combatant.defense, ref.defense)
        self.assertEqual((core.current.combatant.hp, core.current.combatant.energy), (59, 33))
        self.assertEqual(core.swap(1).members[0].special_state.form, 'core')
        fainted = _after_hp_change(a.replace_current(replace(a.current.combatant, hp=0)))
        self.assertEqual(fainted.current.special_state.form, 'meteor')

    def test_minior_transition_is_applied_after_fast_and_charged_damage(self):
        a, b = self.side(MEL), self.side(MINIOR)
        b = b.replace_current(replace(b.current.combatant, max_hp=120, hp=60))
        _, after_fast = _fast_completions(replace(a, pending_fast=1), b)
        self.assertGreater(after_fast.current.combatant.hp, 0)
        self.assertEqual(after_fast.current.special_state.form, 'core')
        a = a.replace_current(replace(a.current.combatant, energy=100))
        _, after_charge, _ = _charge(a, b, a.current.charged[0], POLICIES['shield_tree_cheap'],
                                     POLICIES['shield_tree_cheap'], None, forced_shield=True)
        self.assertEqual(after_charge.current.combatant.hp, 59)
        self.assertEqual(after_charge.current.special_state.form, 'core')

    def test_source_pools_admit_entries_and_keep_battle_only_forms_out(self):
        groups, census = source_pool(self.catalog, ['aegislash_shield', 'aegislash_blade',
                                    'minior_core', 'minior_meteor'], eligibility='source_all')
        counts = {r['species_id']: r['modelable_loadouts'] for r in census}
        self.assertGreater(counts['aegislash_shield'], 0)
        self.assertGreater(counts['minior_core'], 0)
        self.assertEqual(counts['aegislash_blade'], 0)
        self.assertEqual(counts['minior_meteor'], 0)
        raw = dict(mode='review', format_id='great-hypothesis', team=[AEGIS, MINIOR, CLOD],
                   alternatives=[], max_candidates=1,
                   scenarios=[dict(id='hypothetical-specials', basis='hypothesis', team=[MEL, MINIOR, CLOD])],
                   own_policies=['shield_tree_cheap', 'shield_tree_pressure', 'shield_tree_survival'],
                   opponent_policies=['shield_tree_cheap'], seeds=[0], max_battles=30)
        report = experiment_request(self.catalog, raw)
        self.assertEqual(report['results'][0]['resolved_cells'], report['results'][0]['total_cells'])
        self.assertFalse(report['eligible_for_strategic_ranking'])

    def test_dynamic_equipment_and_masks_survive_frozen_execution(self):
        from countercurrent.execution_sensitivity import evaluate_execution
        raw = dict(mode='review', format_id='great-hypothesis', team=[AEGIS, MINIOR, CLOD],
                   alternatives=[], max_candidates=1, charge_strategy_mode='all_subsets',
                   scenarios=[dict(id='synthetic-dynamic-masks', basis='hypothesis', team=[MEL, MINIOR, CLOD])],
                   own_policies=['shield_tree_pressure'], opponent_policies=['shield_tree_cheap'],
                   seeds=[0], max_battles=100)
        parent = experiment_request(self.catalog, raw)
        self.assertEqual(len(parent['results'][0]['strategy_results']), 27)
        replay = evaluate_execution(self.catalog, parent,
            dict(profiles=[dict(id='zero')], execution_seeds=[0], max_cells=100))
        self.assertFalse(replay['eligible_for_strategic_ranking'])
        self.assertEqual(replay['teams_in_frozen_discovery_order'][0]['team'], parent['results'][0]['team'])

    def test_dynamic_form_stat_conversions_are_explicit_in_ultra_and_master(self):
        for identity, cap in [('ordinary_ultra_2500_v1', 2500), ('ordinary_master_uncapped_v1', None)]:
            rules = ruleset_preflight(dict(format_id='ultra-hypothesis' if cap else 'master-hypothesis',
                                           ruleset_id=identity), catalog=self.catalog)
            for build in (AEGIS, MINIOR):
                with self.subTest(ruleset=identity, species=build['species_id']):
                    side = make_side(self.catalog, parse_team(self.catalog, [build, MEL, CLOD]),
                                     self.cpms, ruleset=rules)
                    self.assertIsNotNone(side.current.special_state)
                    self.assertGreater(side.current.combatant.attack, 0)
                    self.assertFalse(_policy_view(side, side).own[0].dynamic_form_forecast_supported)

    def test_changed_dynamic_source_contract_is_rejected(self):
        for sid in ('aegislash_shield', 'minior_core'):
            c = self.catalog.snapshot()
            c.species[sid]['formChange']['resetOnSwitch'] = not c.species[sid]['formChange']['resetOnSwitch']
            with self.subTest(sid=sid), self.assertRaises(SpecialMechanicRequired):
                self.side(AEGIS if sid == 'aegislash_shield' else MINIOR, catalog=c)


if __name__ == '__main__':
    unittest.main()
