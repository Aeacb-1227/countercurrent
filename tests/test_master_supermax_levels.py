"""Super Max must grant no Master League CP bonus.

The official rule is published at
https://pokemongo.com/news/go-battle-league-twilight-trails
"""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiments import Build, modeled_member
from countercurrent.public_knowledge import public_combat_options
from countercurrent.rulesets import ruleset_preflight
from research_engine.pinned_pvpoke_scalars import MEGA_BONUS


class MasterSuperMaxLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()
        cls.rules = ruleset_preflight({
            'format_id': 'master-mega',
            'ruleset_id': 'mega_master_uncapped_v1',
        }, catalog=cls.catalog)

    def test_supermax_preserves_the_declared_master_level(self):
        for sid in ('mewtwo_mega_x', 'mewtwo_mega_y'):
            for level in (50, 51):
                with self.subTest(species_id=sid, level=level):
                    expected = battle_stats(self.catalog.species[sid],
                                            (15, 15, 15), level, self.cpms)
                    build = Build(sid, 'PSYCHO_CUT',
                                  ('PSYSTRIKE', 'THUNDERBOLT'),
                                  (15, 15, 15), level, 4)
                    actual = modeled_member(self.catalog, build, self.cpms,
                                            ruleset=self.rules).combatant
                    print(f'{sid} input_level={level} MegaLevel=4 '
                          f'expected_atk={expected.attack} '
                          f'actual_atk={actual.attack} '
                          f'expected_hp={expected.hp} actual_hp={actual.hp}',
                          flush=True)
                    self.assertEqual(
                        (actual.attack, actual.defense, actual.max_hp),
                        (expected.attack, expected.defense, expected.hp),
                        'Master Super Max must not add Pokemon levels')

    def test_public_threat_envelope_stops_at_the_master_buddy_cap(self):
        sid = 'mewtwo_mega_y'
        expected = battle_stats(self.catalog.species[sid], (15, 15, 15),
                                51, self.cpms)
        actual = public_combat_options(self.catalog, sid, self.cpms, self.rules)
        print(f'{sid} public maximum expected_atk={expected.attack} '
              f'actual_atk={actual.attack_range[1]}', flush=True)
        self.assertLessEqual(actual.attack_range[1], expected.attack,
                             'Public Master bounds must not include level 53')

    def test_master_keeps_supermax_move_power_and_capped_rules_keep_their_model(self):
        sid = 'mewtwo_mega_y'
        build = Build(sid, 'PSYCHO_CUT', ('PSYSTRIKE', 'THUNDERBOLT'),
                      (15, 15, 15), 50, 4)
        member = modeled_member(self.catalog, build, self.cpms, ruleset=self.rules)
        self.assertEqual(member.mega_move_multiplier, MEGA_BONUS[3])
        self.assertIn('FUTURE_SIGHT_PLUS', [m.move_id for m in member.charged])
        bounds = public_combat_options(self.catalog, sid, self.cpms, self.rules)
        self.assertEqual(bounds.mega_multiplier_range, (MEGA_BONUS[0], MEGA_BONUS[3]))
        self.assertEqual(self.rules['mega_supermax_battle_level_bonus'], 0)
        capped = ruleset_preflight({'format_id': 'great-mega',
                                   'ruleset_id': 'mega_great_1500_v1'}, catalog=self.catalog)
        self.assertEqual(capped['mega_supermax_battle_level_bonus'], 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
