"""Reviewed source contracts for supported battle-entry forms.

Battle-only forms remain ineligible as starting builds. A source update that
changes these contracts fails closed rather than silently reusing a handler.
This is code/source conformance, not independent live-game validation.
"""
from research_engine.battle_state_core import SpecialMechanicRequired
from research_engine.special_mechanics_state import CramorantState, MimikyuState, MorpekoState

SUPPORTED_ENTRY_FORMS = frozenset({'mimikyu', 'cramorant', 'morpeko_full_belly'})


def special_state(catalog, species_id):
    if species_id not in SUPPORTED_ENTRY_FORMS:
        return None
    p = catalog.species[species_id]
    if ('mega' in p.get('tags', []) or
            species_id != 'cramorant' and p.get('extraChargedMoves') or
            species_id != 'mimikyu' and p.get('nativeStatBuffs')):
        raise SpecialMechanicRequired('Reviewed special-state source contract changed: ' + species_id)
    change = p.get('formChange', {})
    if species_id == 'mimikyu':
        expected = dict(type='set', trigger='charged_move_damage', effect='protect',
                        moveId='ANY', alternativeFormId='mimikyu_busted', resetOnSwitch=False)
        target = catalog.species.get('mimikyu_busted', {})
        valid = (change == expected and p.get('nativeStatBuffs') == [0, 0]
                 and target.get('nativeStatBuffs') == [0, -1]
                 and target.get('baseStats') == p['baseStats']
                 and target.get('types') == p['types'])
        state = MimikyuState()
    elif species_id == 'cramorant':
        expected = dict(type='set', trigger='charged_move', moveIDs=['DIVE', 'SURF'],
                        alternativeFormId='variable', resetOnSwitch=True)
        valid = change == expected and set(p.get('extraChargedMoves', [])) == {
            'GULP_MISSILE_ARROKUDA', 'GULP_MISSILE_PIKACHU'}
        for mid, buffs in [('GULP_MISSILE_ARROKUDA', [0, -1]),
                           ('GULP_MISSILE_PIKACHU', [-2, 0])]:
            move = catalog.moves.get(mid, {})
            valid = valid and all(move.get(k) == v for k, v in {
                'power': 15, 'energy': 0, 'damageMethod': 'percentMaxHP',
                'buffs': buffs, 'buffTarget': 'opponent', 'buffApplyChance': '1'}.items())
            valid = valid and {'instant', 'ignoresFaint'} <= set(move.get('tags', []))
        for form in ['cramorant_gulping', 'cramorant_gorging']:
            target = catalog.species.get(form, {})
            valid = valid and target.get('baseStats') == p['baseStats'] and target.get('types') == p['types']
        state = CramorantState()
    else:
        expected = dict(type='toggle', trigger='charged_move', moveId='ANY',
                        defaultFormId='morpeko_full_belly', alternativeFormId='morpeko_hangry', resetOnSwitch=True)
        target = catalog.species.get('morpeko_hangry', {})
        electric = catalog.moves.get('AURA_WHEEL_ELECTRIC', {})
        dark = catalog.moves.get('AURA_WHEEL_DARK', {})
        keys = ['power', 'energy', 'energyGain', 'buffs', 'buffTarget', 'buffApplyChance']
        valid = (change == expected and target.get('baseStats') == p['baseStats']
                 and target.get('types') == p['types']
                 and electric.get('type') == 'electric' and dark.get('type') == 'dark'
                 and all(k in electric and electric[k] == dark.get(k) for k in keys)
                 and electric.get('buffs') == [1, 0] and electric.get('buffTarget') == 'self'
                 and electric.get('buffApplyChance') == '1')
        state = MorpekoState()
    if not valid:
        raise SpecialMechanicRequired('Reviewed special-state source contract changed: ' + species_id)
    return state
