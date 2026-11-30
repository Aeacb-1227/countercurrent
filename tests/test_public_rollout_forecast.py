import unittest
from dataclasses import replace
from itertools import product

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiments import public_rollout_builder
from countercurrent.public_knowledge import public_combat_options
from countercurrent.rulesets import ruleset_preflight
from research_engine.ordinary_team_battle import PublicRolloutInputs, public_opponent_completions
from research_engine.public_battle_history import PublicHistory


class PublicRolloutForecastTests(unittest.TestCase):
    def test_projection_uses_observed_moves_and_legal_specimens(self):
        catalog = Catalog.pinned()
        cpms = load_reference_cpm()
        ruleset = ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=catalog)
        project = public_rollout_builder(catalog, cpms, ruleset)
        species = catalog.species['altaria']
        history = PublicHistory()
        history.observe_active('altaria', tuple(species['types']), (100, 100), 1, 0)
        history.observe_fast('DRAGON_BREATH', catalog.moves['DRAGON_BREATH']['energyGain'], 0)
        history.observe_charge('SKY_ATTACK', catalog.moves['SKY_ATTACK']['energy'], 1)
        snapshot = history.snapshot(2)
        seen = snapshot.members[0]
        for unknown in (replace(seen, fast_moves_seen=()), replace(seen, charged_moves_seen=())):
            with self.subTest(unknown=unknown):
                self.assertIsNone(project(unknown))

        models = public_opponent_completions(snapshot, 1, PublicRolloutInputs(project))
        self.assertTrue(models)
        for model in models:
            self.assertEqual(model.current.fast.move_id, 'DRAGON_BREATH')
            self.assertEqual(tuple(move.move_id for move in model.current.charged), ('SKY_ATTACK',))

        legal = set()
        floor = int(2 * species.get('levelFloor', 1))
        ceiling = int(2 * ruleset['maximum_level'])
        for ivs in product(range(16), repeat=3):
            for half_level in range(floor, ceiling + 1):
                stats = battle_stats(species, ivs, half_level / 2, cpms)
                if stats.cp > ruleset['cp_cap']:
                    break
                legal.add((stats.attack, stats.defense, stats.hp))

        public_stats = public_combat_options(catalog, seen.species_id, cpms, ruleset)
        independent_maxima = (public_stats.attack_range[1], public_stats.defense_range[1],
                              public_stats.max_hp_range[1])
        self.assertNotIn(independent_maxima, legal)
        projected = {(model.current.combatant.attack, model.current.combatant.defense,
                      model.current.combatant.max_hp) for model in models}
        self.assertEqual(projected - legal, set(), 'Forecast stats must come from legal Altaria specimens')
        self.assertGreater(len(projected), 1)
        self.assertEqual(len(projected), len(models))
