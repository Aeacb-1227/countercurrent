import unittest
from dataclasses import replace

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import public_rollout_builder
from countercurrent.public_knowledge import public_combat_options
from countercurrent.rulesets import ruleset_preflight
from research_engine.public_battle_history import PublicMember


class PublicRolloutForecastTests(unittest.TestCase):
    def test_projection_uses_observed_moves_and_public_stat_bounds(self):
        catalog = Catalog.pinned()
        cpms = load_reference_cpm()
        ruleset = ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=catalog)
        project = public_rollout_builder(catalog, cpms, ruleset)
        seen = PublicMember(0, 'altaria', ('dragon', 'flying'), (100, 100), 2,
                            fast_moves_seen=('DRAGON_BREATH',), charged_moves_seen=('SKY_ATTACK',))
        for unknown in (replace(seen, fast_moves_seen=()), replace(seen, charged_moves_seen=())):
            with self.subTest(unknown=unknown):
                self.assertIsNone(project(unknown))
        member = project(seen)
        self.assertEqual(member.fast.move_id, 'DRAGON_BREATH')
        self.assertEqual(tuple(move.move_id for move in member.charged), ('SKY_ATTACK',))
        public_stats = public_combat_options(catalog, seen.species_id, cpms, ruleset)
        self.assertEqual(
            (member.combatant.attack, member.combatant.defense, member.combatant.max_hp),
            (public_stats.attack_range[1], public_stats.defense_range[1], public_stats.max_hp_range[1]),
        )
