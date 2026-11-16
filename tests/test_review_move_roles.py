import unittest

from countercurrent.catalog import Catalog
from countercurrent.classification_build import charged_move_roles
from countercurrent.shield_duel import charge_spec
from research_engine.battle_state_core import Move


class DebuffRoleReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_r29_reads_opponent_drops_from_the_pinned_legacy_vector(self):
        for move_id in ("ICY_WIND", "ACID_SPRAY"):
            with self.subTest(move=move_id):
                move = Move.from_gm(self.catalog.moves[move_id])
                self.assertEqual(move.buff_target, "opponent")
                self.assertEqual(move.buffs_opponent, (0, 0))
                self.assertEqual(
                    charged_move_roles((move,), ("normal",))["debuff_moves"],
                    (move_id,),
                )

    def test_r29_keeps_self_buffs_out_of_the_opponent_debuff_role(self):
        move = Move.from_gm(self.catalog.moves["POWER_UP_PUNCH"])
        self.assertEqual(charged_move_roles((move,), ("normal",))["debuff_moves"], ())

    def test_r29_raw_moves_and_normalized_charge_specs_have_the_same_debuffs(self):
        moves = tuple(Move.from_gm(self.catalog.moves[mid]) for mid in
                      ("ICY_WIND", "ACID_SPRAY", "OBSTRUCT", "POWER_UP_PUNCH"))
        specs = tuple(charge_spec(move, ("normal",)) for move in moves)
        self.assertEqual(
            charged_move_roles(moves, ("normal",))["debuff_moves"],
            charged_move_roles(specs, ("normal",))["debuff_moves"],
        )


if __name__ == "__main__":
    unittest.main()
