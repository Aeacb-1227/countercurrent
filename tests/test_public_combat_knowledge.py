"""Independent finite envelope checks and source-only tactical knowledge."""
from dataclasses import replace
from itertools import product
import unittest

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.public_knowledge import _stat_bounds, public_combat_options
from countercurrent.experiments import Build, modeled_member
from countercurrent.rulesets import ruleset_preflight


class PublicCombatKnowledgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()

    def test_monotone_extrema_match_exhaustive_iv_level_cartesian_space(self):
        # Enumerate the full space independently of the extremal-IV shortcut.
        p = {'speciesId': 'toy', 'baseStats': {'atk': 73, 'def': 81, 'hp': 103}}
        cpms = (.1, .2, .3, .4)
        values = [battle_stats(p, ivs, level, cpms) for ivs in product(range(16), repeat=3)
                  for level in (1, 1.5, 2, 2.5)]
        for cap in (None, 100, 120):
            with self.subTest(cap=cap):
                rows = [s for s in values if cap is None or s.cp <= cap]
                expected = tuple((min(getattr(s, key) for s in rows), max(getattr(s, key) for s in rows))
                                 for key in ('attack', 'defense', 'hp'))
                self.assertEqual(_stat_bounds((73, 81, 103), 1., cap, 2.5, cpms), expected)

    def test_legal_source_levels_ivs_shadows_and_mega_bonus_are_enclosed(self):
        scopes = [('ordinary_great_1500_v1', 'great-hypothesis', 'quagsire'),
                  ('ordinary_little_500_v1', 'little-hypothesis', 'torchic_shadow'),
                  ('ordinary_ultra_2500_v1', 'ultra-hypothesis', 'swampert'),
                  ('ordinary_master_uncapped_v1', 'master-hypothesis', 'mewtwo'),
                  ('mega_master_uncapped_v1', 'mega-master-hypothesis', 'beedrill_mega')]
        for ruleset_id, label, sid in scopes:
            rules = ruleset_preflight({'format_id': label, 'ruleset_id': ruleset_id}, catalog=self.catalog)
            options = public_combat_options(self.catalog, sid, self.cpms, rules)
            self.assertIsNotNone(options, sid)
            resolved = 0
            for ivs in ((0, 0, 0), (15, 15, 15), (15, 0, 15), (1, 14, 12)):
                for level in (self.catalog.species[sid].get('levelFloor', 1), 50, 51):
                    kwargs = {'mega_level': 4} if sid == 'beedrill_mega' else {}
                    build = Build(sid, self.catalog.species[sid]['fastMoves'][0],
                                  (self.catalog.species[sid]['chargedMoves'][0],), ivs, level, **kwargs)
                    try:
                        actual = modeled_member(self.catalog, build, self.cpms, ruleset=rules).combatant
                    except RuntimeError:
                        continue  # An over-cap explicit ordinary specimen is not legal.
                    resolved += 1
                    for value, bounds in ((actual.attack, options.attack_range),
                                          (actual.defense, options.defense_range),
                                          (actual.max_hp, options.max_hp_range)):
                        self.assertLessEqual(bounds[0], value)
                        self.assertGreaterEqual(bounds[1], value)
            self.assertEqual(options.shadow, 'shadow' in self.catalog.species[sid].get('tags', ()))
            self.assertGreater(resolved, 0, sid)
        self.assertGreater(options.mega_multiplier_range[1], 1.29)

    def test_master_super_max_envelope_stops_at_level_51(self):
        sid = 'mewtwo_mega_y'
        rules = ruleset_preflight({'format_id': 'mega-master-hypothesis',
                                   'ruleset_id': 'mega_master_uncapped_v1'}, catalog=self.catalog)
        source = public_combat_options(self.catalog, sid, self.cpms, rules)
        pokemon = self.catalog.species[sid]
        highest = battle_stats(pokemon, (15, 15, 15), 51, self.cpms)
        self.assertEqual(source.attack_range[1], highest.attack)
        self.assertEqual(source.defense_range[1], highest.defense)
        self.assertEqual(source.max_hp_range[1], highest.hp)
        self.assertGreater(source.mega_multiplier_range[1], 1.29)

    def test_capped_mega_encloses_downscaled_and_low_level_profiles(self):
        rules = ruleset_preflight({'format_id': 'mega-great-hypothesis', 'ruleset_id': 'mega_great_1500_v1'},
                                  catalog=self.catalog)
        options = public_combat_options(self.catalog, 'beedrill_mega', self.cpms, rules)
        for level in (1, 10, 30, 51):
            member = modeled_member(self.catalog, Build('beedrill_mega', 'BUG_BITE', ('AERIAL_ACE',),
                                     (15, 15, 15), level, 4), self.cpms, ruleset=rules)
            self.assertGreaterEqual(options.attack_range[1], member.combatant.attack)
            self.assertLessEqual(options.defense_range[0], member.combatant.defense)

    def test_source_changes_do_not_reuse_a_stale_stat_envelope(self):
        rules = ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=self.catalog)
        before = public_combat_options(self.catalog, 'quagsire', self.cpms, rules)
        changed = self.catalog.snapshot()
        changed.species['quagsire']['baseStats']['atk'] += 100
        after = public_combat_options(changed, 'quagsire', self.cpms, rules)
        self.assertNotEqual(before.attack_range, after.attack_range)
        self.assertEqual(public_combat_options(self.catalog, 'quagsire', self.cpms, rules), before)

    def test_all_unseen_moves_and_dynamic_variants_remain_in_source_options(self):
        rules = ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=self.catalog)
        options = public_combat_options(self.catalog, 'morpeko_full_belly', self.cpms, rules)
        self.assertIn('AURA_WHEEL_ELECTRIC', {m.move_id for m in options.charged})
        self.assertIn('AURA_WHEEL_DARK', {m.move_id for m in options.charged})
        self.assertIsNone(public_combat_options(self.catalog, 'minior_meteor', self.cpms, rules))
        changed = self.catalog.snapshot()
        changed.moves['MUD_SHOT'].pop('turns')
        self.assertIsNone(public_combat_options(changed, 'quagsire', self.cpms, rules))
        with self.assertRaises(ValueError): replace(options, attack_range=(float('nan'), 100))
        with self.assertRaises(ValueError): replace(options, fast=list(options.fast))


if __name__ == '__main__':
    unittest.main()
