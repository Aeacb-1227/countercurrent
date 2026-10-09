import unittest

from special_mechanics_state import (
    AegislashFormStats, AegislashHandler, AegislashState, CramorantHandler, CramorantState,
    MimikyuHandler, MimikyuState, MorpekoHandler, MorpekoState, derive_smeargle_copy_pairs,
)


class SpecialMechanicsTests(unittest.TestCase):
    def test_aegislash_shield_fast_and_transitions(self):
        h=AegislashHandler(AegislashFormStats(90,200,200,90))
        s=AegislashState("shield")
        self.assertEqual(h.shield_fast_result(s,"AEGISLASH_CHARGE_PSYCHO_CUT"),(1,6))
        self.assertEqual(h.cmp_attack(s),90)
        self.assertEqual(h.charged_damage_attack(s),200)
        blade=h.before_own_charged(s)
        self.assertEqual(blade.form,"blade")
        self.assertEqual(h.on_actual_shield(blade).form,"shield")
        self.assertEqual(h.on_switch_out(blade).form,"shield")

    def test_mimikyu_disguise_only_busts_on_unshielded_noninstant_charge(self):
        h=MimikyuHandler(); s=MimikyuState()
        protected=h.on_incoming_charged(s,actual_shield_used=False,instant=False)
        self.assertTrue(protected.protected)
        self.assertEqual(protected.forced_damage,1)
        self.assertTrue(protected.new_state.busted)
        self.assertEqual(protected.new_state.native_defense_stage,-1)
        shielded=h.on_incoming_charged(s,actual_shield_used=True,instant=False)
        self.assertFalse(shielded.protected); self.assertFalse(shielded.new_state.busted)
        self.assertTrue(h.on_switch_out(protected.new_state).busted)

    def test_cramorant_arms_by_hp_and_retaliates_even_if_fainting(self):
        h=CramorantHandler()
        high=h.after_own_charged(CramorantState(),"SURF",.51)
        low=h.after_own_charged(CramorantState(),"DIVE",.50)
        self.assertEqual(high.form,"gulping"); self.assertEqual(low.form,"gorging")
        state,event=h.on_incoming_charged(high,actual_shield_used=False,incoming_instant=False,attacker_max_hp=101)
        self.assertEqual(state.form,"base")
        self.assertEqual(event.damage,16)  # floor(15.15)+1
        self.assertEqual(event.opponent_defense_delta,-1)
        self.assertTrue(event.ignores_faint and event.instant)
        state2,event2=h.on_incoming_charged(low,actual_shield_used=False,incoming_instant=False,attacker_max_hp=100)
        self.assertEqual(event2.opponent_attack_delta,-2)
        _,none=h.on_incoming_charged(high,actual_shield_used=True,incoming_instant=False,attacker_max_hp=100)
        self.assertIsNone(none)

    def test_morpeko_toggles_after_any_charge_and_resets_on_switch(self):
        h=MorpekoHandler(); s=MorpekoState()
        self.assertEqual(h.aura_wheel_move_id(s),"AURA_WHEEL_ELECTRIC")
        s=h.after_own_charged(s)
        self.assertEqual(h.aura_wheel_move_id(s),"AURA_WHEEL_DARK")
        s=h.after_own_charged(s)
        self.assertEqual(s.form,"full_belly")
        self.assertEqual(h.on_switch_out(MorpekoState("hangry")).form,"full_belly")

    def test_smeargle_pairs_are_source_supported_not_cartesian(self):
        smeargle={"speciesId":"smeargle","fastMoves":["F1","F2"],"chargedMoves":["C1","C2"]}
        pokemon=[
            {"speciesId":"a","released":True,"fastMoves":["F1"],"chargedMoves":["C1"]},
            {"speciesId":"b","released":True,"fastMoves":["F2"],"chargedMoves":["C2"]},
        ]
        pairs=derive_smeargle_copy_pairs(pokemon,smeargle)
        got={(p.fast_move,p.charged_move) for p in pairs}
        self.assertEqual(got,{("F1","C1"),("F2","C2")})
        self.assertNotIn(("F1","C2"),got)


if __name__=="__main__": unittest.main()