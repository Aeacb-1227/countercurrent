import unittest

from countercurrent.opponent_scenario import OpponentScenario
from countercurrent.policy_evaluator import (
    BattleObservation,
    PolicyDecision,
    PolicyEvaluator,
)


class PolicyScenarioTests(unittest.TestCase):
    def test_scenario_validation(self):
        scenario = OpponentScenario(("A", "B", "C"))
        scenario.validate()

    def test_policy_only_receives_observation(self):
        def policy(obs):
            return PolicyDecision(action=obs.active_opponent)

        result = PolicyEvaluator(policy).decide(
            BattleObservation("self", "opponent", 1, 1)
        )
        self.assertEqual(result.action, "opponent")


if __name__ == "__main__":
    unittest.main()
