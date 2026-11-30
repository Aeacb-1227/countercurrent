import unittest
from dataclasses import replace
from itertools import product

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiments import Build, modeled_member, public_rollout_builder
from countercurrent.public_knowledge import public_combat_options
from countercurrent.rulesets import ruleset_preflight
from research_engine.battle_state_core import Combatant, Move, ordinary_damage
from research_engine.ordinary_team_battle import PublicRolloutInputs, public_opponent_completions
from research_engine.public_battle_history import PublicHistory


def profile(combatant):
    return combatant.attack, combatant.defense, combatant.max_hp


def stat_profile(stats):
    return stats.attack, stats.defense, stats.hp


class PublicRolloutForecastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()
        cls.ruleset = ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=cls.catalog)
        cls.species = cls.catalog.species['altaria']

        # Independently scan half-levels and save the highest legal one per IV spread.
        cls.legal = set()
        ranked = []
        floor = int(2 * cls.species.get('levelFloor', 1))
        ceiling = int(2 * cls.ruleset['maximum_level'])
        for ivs in product(range(16), repeat=3):
            highest = None
            for half_level in range(floor, ceiling + 1):
                stats = battle_stats(cls.species, ivs, half_level / 2, cls.cpms)
                if stats.cp > cls.ruleset['cp_cap']:
                    break
                cls.legal.add(stat_profile(stats))
                highest = stats
            if highest is not None:
                ranked.append(highest)
        ranked.sort(key=lambda s: (s.attack * s.defense * s.hp, s.level, s.ivs), reverse=True)
        cls.band = ranked[:100]
        cls.excluded = {
            stat_profile(battle_stats(cls.species, ivs, level, cls.cpms))
            for ivs, level in (((15, 0, 0), 28), ((0, 15, 0), 30), ((14, 0, 0), 28))
        }

    def setUp(self):
        self.project = public_rollout_builder(self.catalog, self.cpms, self.ruleset)
        history = PublicHistory()
        history.observe_active('altaria', tuple(self.species['types']), (100, 100), 1, 0)
        history.observe_fast('DRAGON_BREATH', self.catalog.moves['DRAGON_BREATH']['energyGain'], 0)
        history.observe_charge('SKY_ATTACK', self.catalog.moves['SKY_ATTACK']['energy'], 1)
        self.snapshot = history.snapshot(2)

    def test_projection_uses_observed_moves_and_rank_one_without_an_own_member(self):
        seen = self.snapshot.members[0]
        for unknown in (replace(seen, fast_moves_seen=()), replace(seen, charged_moves_seen=())):
            with self.subTest(unknown=unknown):
                self.assertIsNone(self.project(unknown))

        models = public_opponent_completions(self.snapshot, 1, PublicRolloutInputs(self.project))
        self.assertTrue(models)
        for model in models:
            self.assertEqual(model.current.fast.move_id, 'DRAGON_BREATH')
            self.assertEqual(tuple(move.move_id for move in model.current.charged), ('SKY_ATTACK',))

        public_stats = public_combat_options(self.catalog, seen.species_id, self.cpms, self.ruleset)
        independent_maxima = (public_stats.attack_range[1], public_stats.defense_range[1],
                              public_stats.max_hp_range[1])
        self.assertNotIn(independent_maxima, self.legal)
        projected = {profile(model.current.combatant) for model in models}
        rank_one = self.band[0]
        self.assertEqual((rank_one.ivs, rank_one.level, rank_one.cp), ((0, 14, 15), 29, 1497))
        self.assertLessEqual(projected, self.legal)
        self.assertEqual(projected, {stat_profile(rank_one)})
        self.assertTrue(projected.isdisjoint(self.excluded))
        self.assertEqual(len(projected), len(models))

    def test_matchup_adds_highest_ranked_specimens_across_reachable_lines(self):
        own = modeled_member(
            self.catalog, Build('lapras', 'FROST_BREATH', ('BLIZZARD',), (0, 10, 14), 22),
            self.cpms, ruleset=self.ruleset)
        seen = replace(self.snapshot.members[0], hp_percent_range=(62, 64),
                       attack_stage_range=(1, 1), defense_stage_range=(-2, 0))
        snapshot = replace(self.snapshot, members=(seen,))
        band = tuple(
            Combatant('altaria', seen.types, s.attack, s.defense, s.hp, round(s.hp * 63 / 100),
                      attack_stage=1, defense_stage=-1)
            for s in self.band
        )
        rank_one = band[0]
        self.assertLess(rank_one.attack, own.combatant.attack)
        self.assertLess(own.combatant.attack, max(s.attack for s in band))
        cmp = next(profile(s) for s in band if s.attack > own.combatant.attack)

        # For each reachable change, find the first ranked spread across that line.
        def other_side(values):
            return {profile(next(s for s, value in zip(band, values)
                                 if (value >= line) != (values[0] >= line)))
                    for line in range(min(values) + 1, max(values) + 1)}

        breakpoints = set()
        for move_id in (*seen.fast_moves_seen, *seen.charged_moves_seen):
            move = Move.from_gm(self.catalog.moves[move_id])
            breakpoints.update(other_side([ordinary_damage(s, own.combatant, move) for s in band]))
        bulkpoints = set()
        for move in (own.fast, *own.charged):
            bulkpoints.update(other_side([(s.hp - 1) // ordinary_damage(own.combatant, s, move)
                                          for s in band]))
        self.assertTrue(breakpoints)
        self.assertTrue(bulkpoints)

        forecast = PublicRolloutInputs(lambda member: self.project(member, own_member=own))
        models = public_opponent_completions(snapshot, 1, forecast)
        projected = {profile(model.current.combatant) for model in models}
        self.assertLessEqual(projected, {profile(s) for s in band})
        self.assertEqual(projected, {profile(rank_one), cmp} | breakpoints | bulkpoints)
        self.assertTrue(projected.isdisjoint(self.excluded))
        self.assertEqual(len(projected), len(models))
