"""Independent finite envelope checks and source-only tactical knowledge."""
from dataclasses import replace
from itertools import product
import unittest

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.public_knowledge import _stat_bounds, public_combat_options
from countercurrent.experiments import Build, battle_cell, modeled_member, parse_team
from countercurrent.rulesets import ruleset_preflight
from research_engine.pinned_pvpoke_scalars import MEGA_BONUS
from research_engine.public_combat import attack_priority


class PublicCombatKnowledgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()
        cls.daydream = Catalog.pinned(season='daydream-destinations')
        cls.mega_master = ruleset_preflight(
            {'format_id': 'mega-master-hypothesis', 'ruleset_id': 'mega_master_uncapped_v1'},
            catalog=cls.daydream)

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

    def test_mega_master_public_maxima_stop_at_the_boosted_buddy_level(self):
        for sid, species in self.daydream.species.items():
            if not species.get('released') or 'supermega' not in species.get('tags', ()):
                continue
            with self.subTest(species=sid):
                options = public_combat_options(self.daydream, sid, self.cpms, self.mega_master)
                maximum = battle_stats(species, (15, 15, 15), 51, self.cpms)
                self.assertEqual((options.attack_range[1], options.defense_range[1], options.max_hp_range[1]),
                                 (maximum.attack, maximum.defense, maximum.hp))
                self.assertEqual(options.mega_multiplier_range, (MEGA_BONUS[0], MEGA_BONUS[-1]))

    def test_level_50_dialga_wins_cmp_against_every_mega_skarmory_in_master(self):
        dialga = battle_stats(self.daydream.species['dialga'], (15, 15, 15), 50, self.cpms)
        skarmory = public_combat_options(self.daydream, 'skarmory_mega', self.cpms, self.mega_master)
        self.assertEqual(attack_priority(dialga.attack, skarmory.attack_range), 'own_first')

    def test_mega_master_shield_decision_excludes_level_53_hydro_cannon(self):
        def team(*kits):
            return parse_team(self.daydream, [dict(species_id=sid, fast_move=fast, charged_moves=charged)
                                              for sid, fast, *charged in kits])

        own = team(('groudon', 'MUD_SHOT', 'FIRE_PUNCH', 'PRECIPICE_BLADES'),
                   ('solgaleo', 'FIRE_SPIN', 'FLAMETHROWER', 'PSYCHIC_FANGS'),
                   ('melmetal', 'THUNDER_SHOCK', 'DOUBLE_IRON_BASH', 'DYNAMIC_PUNCH'))
        foe = team(('greninja_mega', 'BUBBLE', 'HYDRO_CANNON', 'BRUTAL_SWING'),
                   ('garchomp', 'DRAGON_TAIL', 'BREAKING_SWIPE', 'EARTH_POWER'),
                   ('gyarados', 'DRAGON_BREATH', 'AQUA_TAIL', 'CRUNCH'))
        result = battle_cell(self.daydream, own, foe, 'public_threat_bank', 'protect_cheap',
                             0, 'simultaneous', 900, self.cpms, ruleset=self.mega_master)
        # Four Bubbles leave Groudon at 132 HP. Hydro Cannon can deal at most
        # 130 at level 51, so Groudon can save its shield without seeing the move.
        first = next(e for e in result['events'] if e.startswith('b:charge:'))
        self.assertIn('BRUTAL_SWING:damage=61:shield=0', first)
        self.assertIn('reason=no_affordable_source_charge_can_ko:energy=44-44', first)
        self.assertTrue(first.endswith(':turn=13'))
        self.assertEqual(result['winner'], 'a')

    def test_capped_mega_keeps_super_max_levels_below_the_cp_cap(self):
        rules = ruleset_preflight({'format_id': 'mega-great-hypothesis', 'ruleset_id': 'mega_great_1500_v1'},
                                  catalog=self.catalog)
        # Lower the specimen limit so the CP cap cannot mask the two-level bonus.
        options = public_combat_options(self.catalog, 'beedrill_mega', self.cpms, dict(rules, maximum_level=10))
        boosted = battle_stats(self.catalog.species['beedrill_mega'], (15, 15, 15), 12, self.cpms)
        self.assertLess(boosted.cp, rules['cp_cap'])
        self.assertEqual(options.attack_range[1], boosted.attack)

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
