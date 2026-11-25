"""Generated Mega profiles must cover the levels the battle adapter accepts."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import experiment_request, modeled_member, modeled_stats, parse_build, source_pool
from countercurrent.rulesets import ruleset_preflight
from countercurrent.run_search import summarize
from countercurrent.validation import evaluate_frozen
from research_engine.battle_state_core import MEGA_BONUS


MEGA = dict(species_id='beedrill_mega', fast_move='POISON_JAB',
            charged_moves=['DRILL_RUN', 'X_SCISSOR'])
PARTNERS = [dict(species_id='clodsire', fast_move='POISON_STING',
                 charged_moves=['EARTHQUAKE', 'STONE_EDGE']),
            dict(species_id='tinkaton', fast_move='FAIRY_WIND',
                 charged_moves=['BULLDOZE', 'GIGATON_HAMMER'])]
FORMATS = [('great', 'mega_great_1500_v1'), ('ultra', 'mega_ultra_2500_v1'),
           ('master', 'mega_master_uncapped_v1'), ('halloween', 'mega_halloween_1500_v1')]


def request(ruleset, level=None):
    own = [{**MEGA, **({'mega_level': level} if level is not None else {})}, *deepcopy(PARTNERS)]
    label = ('mega-halloween-cup-hypothesis' if 'halloween' in ruleset else
             ruleset.split('_')[1] + '-mega-hypothesis')
    return dict(mode='review', format_id=label, ruleset_id=ruleset,
                team=own, alternatives=[], max_candidates=1,
                scenarios=[dict(id='hypothetical-mirror', basis='hypothesis', team=deepcopy(own))],
                own_policies=['protect_cheap'], opponent_policies=['protect_cheap'],
                seeds=[0], max_battles=100)


class MegaProfileCoverageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()

    def test_all_supported_formats_generate_all_four_levels_and_correct_counts(self):
        p = self.catalog.species[MEGA['species_id']]
        f, c = len(set(p['fastMoves'])), len(set(p['chargedMoves']))
        slots = f * (c + c * (c - 1) // 2)
        for name, identity in FORMATS:
            with self.subTest(format=name):
                rules = ruleset_preflight(request(identity), catalog=self.catalog)
                groups, census = source_pool(self.catalog, [MEGA['species_id']], ruleset=rules)
                builds = [b for members in groups.values() for b in members]
                self.assertEqual({b.mega_level or 3 for b in builds}, {1, 2, 3, 4})
                # Keep the historical default/reference build; do not duplicate it with explicit 3.
                self.assertTrue(any(b.mega_level is None for b in builds))
                self.assertFalse(any(b.mega_level == 3 for b in builds))
                expected = slots * 4 * (2 if name == 'master' else 1)
                self.assertEqual(len(builds), expected)
                self.assertEqual(census[0]['source_loadouts'], expected)
                self.assertEqual(census[0]['modelable_loadouts'], expected)
                self.assertEqual(census[0]['mega_profile_coverage']['generated_levels'], [1, 2, 3, 4])

    def test_exhausted_fixed_three_team_search_contains_every_mega_level(self):
        raw = request('mega_great_1500_v1')
        raw.pop('team')
        raw.pop('alternatives')
        raw.update(mode='search', candidate_species=['beedrill_mega', 'clodsire', 'tinkaton'],
                   anchors=[{**MEGA, 'slot': 0},
                            *[{**b, 'slot': i + 1, 'lock_moves': True} for i, b in enumerate(PARTNERS)]],
                   max_candidates=4)
        report = experiment_request(self.catalog, raw)
        self.assertTrue(report['coverage']['exhaustive_in_declared_modelable_pool'])
        self.assertEqual({row['team'][0].get('mega_level', 3) for row in report['results']}, {1, 2, 3, 4})
        self.assertEqual(len(report['results']), 4)
        self.assertTrue(all(row['resolved_cells'] == row['total_cells'] for row in report['results']))
        for level in (1, 2, 3, 4):
            self.assertIn(f'Mega Level: {level}', summarize(self.catalog, report, top=4))

    def test_master_super_max_keeps_mega_plus_boost_without_bonus_battle_levels(self):
        rules = ruleset_preflight(request('mega_master_uncapped_v1'), catalog=self.catalog)
        self.assertEqual(rules['mega_supermax_battle_level_bonus'], 0)
        p = self.catalog.species[MEGA['species_id']]
        for supplied, expected in ((None, 50), (50, 50), (51, 51)):
            with self.subTest(supplied_level=supplied):
                specimen = {} if supplied is None else {'level': supplied, 'ivs': [15, 15, 15]}
                build = parse_build(self.catalog, {**MEGA, **specimen, 'mega_level': 4})
                stats = modeled_stats(p, build, self.cpms, rules)
                self.assertEqual(stats, battle_stats(p, (15, 15, 15), expected, self.cpms))
                member = modeled_member(self.catalog, build, self.cpms, ruleset=rules)
                self.assertEqual(member.mega_move_multiplier, MEGA_BONUS[3])

    def test_explicit_levels_keep_distinct_multipliers_and_frozen_cache_identity(self):
        for name, identity in FORMATS:
            for level in (1, 2, 3, 4):
                with self.subTest(format=name, level=level):
                    raw = request(identity, level)
                    rules = ruleset_preflight(raw, catalog=self.catalog)
                    member = modeled_member(self.catalog, parse_build(self.catalog, raw['team'][0]),
                                            self.cpms, ruleset=rules)
                    self.assertEqual(member.mega_move_multiplier, MEGA_BONUS[level - 1])
                    with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d) / 'cells.sqlite3') as cache:
                        original = experiment_request(self.catalog, raw, cache=cache)
                        repeated = experiment_request(self.catalog, raw, cache=cache)
                        self.assertEqual(original['results'], repeated['results'])
                        self.assertGreater(cache.hits, 0)
                        later = [{**raw['scenarios'][0], 'id': 'separate-hypothetical-order',
                                  'team': list(reversed(raw['scenarios'][0]['team']))}]
                        held = evaluate_frozen(self.catalog, original,
                            dict(format_id=raw['format_id'], scenarios=later, seeds=[0]), cache=cache)
                        self.assertEqual(held['frozen_discovery']['teams'][0]['team'][0]['mega_level'], level)
                        self.assertFalse(held['eligible_for_strategic_ranking'])


if __name__ == '__main__':
    unittest.main()
