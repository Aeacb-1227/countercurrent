import unittest
from dataclasses import replace
from itertools import product

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiments import Build, _public_specimen_band, modeled_member, public_rollout_builder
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
        cls.base_stats = tuple(cls.species['baseStats'][stat] for stat in ('atk', 'def', 'hp'))
        cls.legal, cls.band, cls.cutoff = cls.scan_band(cls.species)

    @classmethod
    def scan_band(cls, species):
        # Independently scan half-levels and save the highest legal one per IV spread.
        legal = set()
        ranked = []
        floor = int(2 * species.get('levelFloor', 1))
        ceiling = int(2 * cls.ruleset['maximum_level'])
        for ivs in product(range(16), repeat=3):
            highest = None
            for half_level in range(floor, ceiling + 1):
                stats = battle_stats(species, ivs, half_level / 2, cls.cpms)
                if stats.cp > cls.ruleset['cp_cap']:
                    break
                legal.add(stat_profile(stats))
                highest = stats
            if highest is not None:
                ranked.append(highest)
        ranked.sort(key=lambda s: (s.attack * s.defense * s.hp, s.level, s.ivs), reverse=True)
        top = ranked[0]
        cutoff = 0.98 * (top.attack * top.defense * top.hp)
        band = tuple(s for s in ranked if s.attack * s.defense * s.hp >= cutoff)
        return legal, band, cutoff

    def setUp(self):
        self.project = public_rollout_builder(self.catalog, self.cpms, self.ruleset)
        history = PublicHistory()
        history.observe_active('altaria', tuple(self.species['types']), (100, 100), 1, 0)
        history.observe_fast('DRAGON_BREATH', self.catalog.moves['DRAGON_BREATH']['energyGain'], 0)
        history.observe_charge('SKY_ATTACK', self.catalog.moves['SKY_ATTACK']['energy'], 1)
        self.snapshot = history.snapshot(2)

    def test_altaria_band_matches_independent_stat_product_cutoff(self):
        band = _public_specimen_band(
            'altaria', self.base_stats, float(self.species.get('levelFloor', 1)),
            self.ruleset['cp_cap'], self.ruleset['maximum_level'], self.cpms)
        self.assertEqual(len(band), len(self.band))
        self.assertEqual(band, self.band)
        for ivs in ((0, 0, 15), (0, 15, 0)):
            with self.subTest(ivs=ivs):
                axis = battle_stats(self.species, ivs, 30, self.cpms)
                self.assertEqual(axis in band, axis.attack * axis.defense * axis.hp >= self.cutoff)

    def test_band_keeps_rank_one_when_only_one_spread_is_legal(self):
        level = self.ruleset['maximum_level']
        rank_one = battle_stats(self.species, (0, 0, 0), level, self.cpms)
        # At this level and cap, increasing any IV makes the spread illegal.
        band = _public_specimen_band('altaria', self.base_stats, level, rank_one.cp, level, self.cpms)
        self.assertEqual(band, (rank_one,))

    def test_registeel_great_league_band_matches_independent_scan(self):
        registeel = self.catalog.species['registeel']
        _, expected, _ = self.scan_band(registeel)
        base_stats = tuple(registeel['baseStats'][stat] for stat in ('atk', 'def', 'hp'))
        band = _public_specimen_band(
            'registeel', base_stats, float(registeel.get('levelFloor', 1)),
            self.ruleset['cp_cap'], self.ruleset['maximum_level'], self.cpms)
        self.assertEqual(len(expected), 162)
        self.assertEqual((expected[0].ivs, expected[0].level, expected[0].cp), ((0, 8, 15), 24, 1500))
        self.assertEqual(band, expected)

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
        self.assertEqual(len(projected), len(models))

    def test_uncapped_rollout_roster_uses_unboosted_inferred_specimens(self):
        rules = ruleset_preflight({'format_id': 'master-hypothesis', 'ruleset_id': 'ordinary_master_uncapped_v1'},
                                  catalog=self.catalog)
        history = PublicHistory()
        for turn, (species_id, fast, charge) in enumerate((
            ('altaria', 'DRAGON_BREATH', 'SKY_ATTACK'),
            ('registeel', 'LOCK_ON', 'FOCUS_BLAST'),
        )):
            species = self.catalog.species[species_id]
            history.observe_active(species_id, tuple(species['types']), (100, 100), 2, turn)
            history.observe_fast(fast, self.catalog.moves[fast]['energyGain'], turn)
            history.observe_charge(charge, self.catalog.moves[charge]['energy'], turn)
        forecast = PublicRolloutInputs(public_rollout_builder(self.catalog, self.cpms, rules))
        model, = public_opponent_completions(history.snapshot(2), 1, forecast)
        for slot in model.remaining:
            fighter = model.members[slot].combatant
            expected = battle_stats(self.catalog.species[fighter.species_id],
                                    (15, 15, 15), 50, self.cpms)
            self.assertEqual(profile(fighter), stat_profile(expected))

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
        self.assertEqual(len(projected), len(models))
