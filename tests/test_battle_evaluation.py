import unittest

from countercurrent.battle_evaluation import (
    BattleOutcome,
    BattleStateScore,
    score_state,
)


class BattleEvaluationTests(unittest.TestCase):
    def test_win_scores_above_loss(self):
        win = score_state(BattleStateScore(BattleOutcome.WIN, 1.0, 1.0))
        loss = score_state(BattleStateScore(BattleOutcome.LOSS))
        self.assertGreater(win, loss)

    def test_invalid_hp_rejected(self):
        with self.assertRaises(ValueError):
            score_state(BattleStateScore(BattleOutcome.WIN, 2.0))


if __name__ == "__main__":
    unittest.main()
