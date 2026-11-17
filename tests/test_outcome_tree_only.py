"""The tree is the only selectable shield strategy across native/API paths."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.engine_contract import capabilities
from countercurrent.experiments import POLICIES, experiment_request
from research_engine.scenario_policy_battery import Policy, policies
from research_engine.ordinary_team_battle import Member, SideState
from research_engine.battle_state_core import Combatant, Move
from research_engine.special_mechanics_state import MimikyuState
from research_engine.shield_tree import closed_form, damage
from tests.test_experiments import request


class OutcomeTreeOnlyTests(unittest.TestCase):
    def test_removed_modes_rejected_and_battery_has_only_tree(self):
        for mode in ['protect','preserve','lethal','public_threat','team_reserve','disguise_first','counterplay']:
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, 'shield'):
                Policy(mode, 'cheap', 'throw_ready', 'stay', False, 'a')
        self.assertEqual({p.shield for p in policies()}, {'outcome_tree'})
        self.assertEqual({p.shield for p in POLICIES.values()}, {'outcome_tree'})
        self.assertFalse({'protect_cheap','preserve_expensive','public_threat_bank','team_reserve_bank'} & set(POLICIES))
        self.assertEqual(capabilities(Catalog.pinned())['shield_modes'], ['outcome_tree'])

    def test_survival_variants_express_a_real_switch_choice(self):
        self.assertEqual(POLICIES['shield_tree_survival'].charge,'survival')
        self.assertEqual(POLICIES['shield_tree_survival_pivot'].charge,'survival')
        self.assertEqual(POLICIES['shield_tree_survival_pivot'].switch,'after_charge_first')
        self.assertNotIn('shield_tree_survival_overfarm',POLICIES)

    def test_optional_fuzz_benchmark_names_a_distinct_current_policy(self):
        import json
        from contextlib import redirect_stdout
        from io import StringIO
        from tests.test_shield_tree_integration import ShieldTreeIntegrationTests
        output = StringIO()
        environment = dict(COUNTERCURRENT_SHIELD_TREE_BENCHMARK='1',
                           SHIELD_TREE_FUZZ_START='0', SHIELD_TREE_FUZZ_COUNT='1')
        with patch.dict('os.environ', environment), redirect_stdout(output):
            ShieldTreeIntegrationTests.test_catalog_crash_fuzz.__wrapped__(ShieldTreeIntegrationTests())
        result = json.loads(next(line[5:] for line in output.getvalue().splitlines() if line.startswith('FUZZ ')))
        self.assertEqual(result['benchmark'][0]['baseline_policy'], 'shield_tree_cheap')

    def test_disguise_compares_carried_form_and_damage_never_raw_nuke(self):
        fast = Move('fast','normal',1,energy_gain=1,turns=2)
        nuke = Move('nuke','normal',500,energy_cost=35)
        def side(label, special=None):
            return SideState(tuple(Member(Combatant(label+str(i),('normal',),100,100,50,50,energy=60),
                                          fast,(nuke,), special_state=special if i==0 else None) for i in range(3)))
        actor, defender = side('a'), side('b', MimikyuState())
        self.assertEqual(damage(actor,defender,nuke),1)
        self.assertIsNone(closed_form(actor,defender))
        busted=replace(defender, members=(replace(defender.current,special_state=MimikyuState(busted=True)),*defender.members[1:]))
        self.assertGreater(damage(actor,busted,nuke),50)

    def test_previous_experiment_cell_version_misses(self):
        from countercurrent.experiments import EXPERIMENT_CELL_VERSION
        from countercurrent.experiment_cache import ExperimentCache
        from pathlib import Path
        import tempfile
        raw=request(); raw.update(workers=1,max_candidates=1,max_turns=1)
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory)/'cache.sqlite') as cache:
            first=experiment_request(Catalog.pinned(),raw,cache=cache)
            with patch('countercurrent.experiments.EXPERIMENT_CELL_VERSION', EXPERIMENT_CELL_VERSION-1):
                experiment_request(Catalog.pinned(),raw,cache=cache)
            self.assertEqual(cache.hits,0)
            self.assertGreater(cache.misses,first['battery_cells'])
