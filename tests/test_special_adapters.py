import copy
from dataclasses import fields, replace
import unittest

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import Build, POLICIES, experiment_request, make_side, modeled_member, parse_team, source_pool
from research_engine.battle_state_core import SpecialMechanicRequired
from research_engine.ordinary_team_battle import _charge, _policy_view, _fast_completions, run_battle
from research_engine.observable_policy import choose_charge, choose_banked_charge, choose_disguise_pressure
from research_engine.special_mechanics_state import MimikyuState, MorpekoState, CramorantState


def build(sid, fast, *charged):
    return dict(species_id=sid, fast_move=fast, charged_moves=list(charged))


MIMI = build('mimikyu', 'SHADOW_CLAW', 'SHADOW_SNEAK', 'PLAY_ROUGH')
CRAM = build('cramorant', 'PECK', 'DIVE', 'FLY')
MORP = build('morpeko_full_belly', 'THUNDER_SHOCK', 'AURA_WHEEL_ELECTRIC', 'PSYCHIC_FANGS')
MEL = build('melmetal', 'THUNDER_SHOCK', 'DOUBLE_IRON_BASH', 'DYNAMIC_PUNCH')
CLOD = build('clodsire', 'POISON_STING', 'EARTHQUAKE', 'STONE_EDGE')
ALT = build('altaria', 'DRAGON_BREATH', 'MOONBLAST', 'FLAMETHROWER')


class SpecialAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()

    def side(self, first):
        return make_side(self.catalog, parse_team(self.catalog, [first, CLOD, ALT]), self.cpms)

    def charged(self, first, defender, move_index=0, defender_policy='shield_tree_expensive'):
        a = self.side(first)
        a = a.replace_current(replace(a.current.combatant, energy=100))
        return _charge(a, defender, a.current.charged[move_index], POLICIES['shield_tree_cheap'],
                       POLICIES[defender_policy], None, forced_shield=defender_policy == 'shield_tree_cheap')

    def test_base_forms_are_in_search_pool_but_battle_only_forms_are_not(self):
        groups, census = source_pool(self.catalog, ['mimikyu', 'cramorant', 'morpeko_full_belly',
                                                  'mimikyu_busted', 'morpeko_hangry', 'cramorant_gulping'])
        counts = {r['species_id']: r['modelable_loadouts'] for r in census}
        self.assertEqual([counts[k] for k in ['mimikyu', 'cramorant', 'morpeko_full_belly']], [12, 20, 30])
        self.assertEqual([counts[k] for k in ['mimikyu_busted', 'morpeko_hangry', 'cramorant_gulping']], [0, 0, 0])

    def test_source_drift_does_not_enable_stale_handler(self):
        raw = copy.deepcopy(self.catalog.raw)
        next(p for p in raw['pokemon'] if p['speciesId']=='mimikyu')['formChange']['resetOnSwitch']=True
        drift = Catalog(raw)
        with self.assertRaisesRegex(SpecialMechanicRequired, 'contract changed'):
            self.side_using(drift, MIMI)

    def side_using(self, catalog, first):
        return make_side(catalog, parse_team(catalog, [first, CLOD, ALT]), self.cpms)

    def test_disguise_blocks_once_and_persists_with_native_debuff_on_switch(self):
        target = self.side(MIMI)
        _, busted, event = self.charged(MEL, target)
        self.assertEqual(target.current.combatant.hp-busted.current.combatant.hp, 1)
        self.assertTrue(busted.current.special_state.busted)
        self.assertEqual(busted.current.combatant.defense_stage, -1)
        self.assertIn('disguise_busted=1', event)
        busted = busted.replace_current(replace(busted.current.combatant, defense_stage=-3))
        returned = busted.swap(1).swap(0, forced=True)
        self.assertEqual(returned.current.combatant.defense_stage, -1)
        self.assertTrue(returned.current.special_state.busted)
        _, twice, event = self.charged(MEL, returned)
        self.assertGreater(returned.current.combatant.hp-twice.current.combatant.hp, 1)
        self.assertNotIn('disguise_busted=1', event)

    def test_shield_preserves_disguise_and_disguise_first_keeps_real_shields(self):
        target = self.side(MIMI)
        _, shielded, _ = self.charged(MEL, target, defender_policy='shield_tree_cheap')
        self.assertFalse(shielded.current.special_state.busted)
        self.assertEqual(shielded.shields, 1)
        _, busted, _ = self.charged(MEL, target, defender_policy='shield_tree_matchup')
        self.assertTrue(busted.current.special_state.busted)
        self.assertEqual(busted.shields, 2)

    def test_fast_damage_does_not_break_disguise(self):
        a, b = replace(self.side(MEL), pending_fast=1), self.side(MIMI)
        _, b2 = _fast_completions(a, b)
        self.assertLess(b2.current.combatant.hp, b.current.combatant.hp)
        self.assertFalse(b2.current.special_state.busted)

    def test_public_intact_disguise_selects_cheap_pop_at_zero_shields(self):
        a = self.side(CRAM).replace_current(replace(self.side(CRAM).current.combatant, energy=100))
        b = replace(self.side(MIMI), shields=0)
        view = _policy_view(a,b)
        self.assertTrue(view.opponent_disguise_intact)
        self.assertEqual(choose_charge(view).move_id, 'DIVE')
        self.assertEqual(choose_banked_charge(view).move_id, 'DIVE')
        self.assertNotIn('opponent_energy', {f.name for f in fields(view)})

    def test_morpeko_policy_sees_active_wheel_and_equipment_masks_survive_toggle(self):
        a = self.side(MORP)
        a = a.replace_member(replace(a.current, special_state=MorpekoState('hangry'),
                                    combatant=replace(a.current.combatant, energy=100)))
        mask = (('AURA_WHEEL_ELECTRIC',), ('EARTHQUAKE',), ('MOONBLAST',))
        view = _policy_view(a,self.side(MEL),charge_allowlists=mask)
        self.assertEqual(view.own[0].charged[0].move_id, 'AURA_WHEEL_DARK')
        a2, _, event = _charge(a,self.side(MEL),choose_charge(view),POLICIES['shield_tree_cheap'],
                              POLICIES['shield_tree_expensive'],None, forced_shield=False)
        self.assertIn('AURA_WHEEL_DARK',event)
        self.assertEqual(a2.current.special_state.form,'full_belly')
        r = run_battle(a,self.side(MEL),POLICIES['shield_tree_matchup'],POLICIES['shield_tree_cheap'],
                       chance_seed=0,charge_allowlists_a=mask)
        self.assertEqual(r.reason,'faint')

    def test_cramorant_missile_triggers_after_faint_and_cannot_pop_disguise(self):
        cr = self.side(CRAM)
        cr = cr.replace_member(replace(cr.current,special_state=CramorantState('gulping'),
                                      combatant=replace(cr.current.combatant,hp=1)))
        a = self.side(MIMI).replace_current(replace(self.side(MIMI).current.combatant,energy=100))
        a2, cr2, event = _charge(a,cr,a.current.charged[0],POLICIES['shield_tree_cheap'],
                               POLICIES['shield_tree_expensive'],None, forced_shield=False)
        self.assertEqual(cr2.current.combatant.hp,0)
        self.assertLess(a2.current.combatant.hp,a.current.combatant.hp)
        self.assertFalse(a2.current.special_state.busted)
        self.assertIn('missile_move=GULP_MISSILE_ARROKUDA',event)
        self.assertEqual(cr2.current.special_state.form,'base')

    def test_all_three_forms_resolve_in_real_experiment_with_observable_policies(self):
        team=[MIMI,CRAM,MORP]
        r=experiment_request(self.catalog,dict(mode='review',format_id='great-hypothesis',
            team=team,alternatives=[],max_candidates=1,
            scenarios=[dict(id='declared_special_battery',basis='hypothesis',team=[MEL,CLOD,ALT])],
            own_policies=['shield_tree_cheap','shield_tree_matchup','shield_tree_matchup_overfarm','shield_tree_disguise_pressure'],
            opponent_policies=['shield_tree_cheap','shield_tree_matchup'],seeds=[0,1],max_battles=100))
        result=r['results'][0]
        self.assertEqual(result['resolved_cells'],result['total_cells'])
        self.assertEqual(result['unresolved_reasons'],{})
        self.assertFalse(r['eligible_for_strategic_ranking'])

    def test_strong_fast_policy_bypasses_disguise_but_spends_before_energy_cap(self):
        a=self.side(MEL).replace_current(replace(self.side(MEL).current.combatant,energy=80))
        # A declared strong ghost Fast Attack against the public Ghost/Fairy target.
        a=a.replace_member(replace(a.current,fast=replace(a.current.fast,move_type='ghost',power=10)))
        view=_policy_view(a,self.side(MIMI))
        self.assertIsNone(choose_disguise_pressure(view))
        view=replace(view,own=(replace(view.own[0],energy=100),*view.own[1:]))
        self.assertIsNotNone(choose_disguise_pressure(view))
