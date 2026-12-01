"""Reviewed source contracts for supported battle-entry forms.

Battle-only forms remain ineligible as starting builds. A source update that
changes these contracts fails closed rather than silently reusing a handler.
This is code/source conformance, not independent live-game validation.
"""
from research_engine.battle_state_core import Combatant, Move, SpecialMechanicRequired
from math import ceil, floor
from .catalog import battle_stats
from research_engine.special_mechanics_state import (
    AegislashFormStats, AegislashState, CramorantState, MimikyuState,
    MiniorFormStats, MiniorState, MorpekoState,
)

SUPPORTED_ENTRY_FORMS = frozenset({
    'mimikyu', 'cramorant', 'morpeko_full_belly', 'aegislash_shield', 'minior_core',
})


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
    elif species_id == 'morpeko_full_belly':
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
    elif species_id == 'aegislash_shield':
        target = catalog.species.get('aegislash_blade', {})
        valid = (change == dict(type='set', trigger='activate_charged', moveId='ANY',
                                alternativeFormId='aegislash_blade', resetOnSwitch=True)
                 and target.get('formChange') == dict(type='set', trigger='activate_shield',
                                alternativeFormId='aegislash_shield', resetOnSwitch=True)
                 and target.get('types') == p['types']
                 and target.get('baseStats', {}).get('hp') == p['baseStats']['hp']
                 and set(p['fastMoves']) == {'AEGISLASH_CHARGE_AIR_SLASH', 'AEGISLASH_CHARGE_PSYCHO_CUT'}
                 and set(target.get('fastMoves', [])) == {'AIR_SLASH', 'PSYCHO_CUT'}
                 and set(target.get('chargedMoves', [])) == set(p['chargedMoves']))
        for shield_id, blade_id in [('AEGISLASH_CHARGE_AIR_SLASH', 'AIR_SLASH'),
                                    ('AEGISLASH_CHARGE_PSYCHO_CUT', 'PSYCHO_CUT')]:
            shield, blade = catalog.moves.get(shield_id, {}), catalog.moves.get(blade_id, {})
            valid = (valid and shield.get('power') == 0 and shield.get('energyGain') == 6
                     and shield.get('energy') == 0 and blade.get('energyGain') == 9
                     and shield.get('turns') == blade.get('turns')
                     and shield.get('type') == blade.get('type'))
        state = AegislashState()
    else:
        target = catalog.species.get('minior_meteor', {})
        valid = (change == dict(type='set', trigger='battle_start',
                                alternativeFormId='minior_meteor', resetOnSwitch=False)
                 and target.get('formChange') == dict(type='set', trigger='hp', amount=.5,
                    alternativeFormId='minior_core', resetOnSwitch=False, animationTime=5000)
                 and target.get('types') == p['types']
                 and target.get('baseStats', {}).get('hp') == p['baseStats']['hp']
                 and set(target.get('fastMoves', [])) == set(p['fastMoves'])
                 and set(target.get('chargedMoves', [])) == set(p['chargedMoves']))
        state = MiniorState()
    if not valid:
        raise SpecialMechanicRequired('Reviewed special-state source contract changed: ' + species_id)
    return state


def form_configuration(catalog, species_id, stats, cpms, cp_cap):
    """Pinned PvPoke form-stat conversions; not independent Niantic parity.

    Keep the entry specimen's HP/energy and owner level. Only active Attack and
    Defense change, as in the reviewed Pokemon.js getFormStats/changeForm path.
    The capped conversions are explicitly source-model assumptions.
    """
    if species_id not in {'aegislash_shield', 'minior_core'}:
        return {}
    if cp_cap not in (1500, 2500, None):
        raise SpecialMechanicRequired('Dynamic form stat conversion not reviewed at this CP cap')
    level = stats.level
    if species_id == 'aegislash_shield':
        target = 'aegislash_blade'
        level = ceil(level * .5) + 1 if cp_cap == 1500 else ceil(level * .75) if cp_cap == 2500 else level
        step = 1.0
    else:
        target = 'minior_meteor'
        level = (floor((47 * level / 25 + 1) * 2) / 2 if cp_cap == 1500 else
                 floor((73 * level / 50 + 26 / 25) * 2) / 2 if cp_cap == 2500 else level)
        step = .5
    level = min(level, 55.0)
    alternate = None
    while level >= catalog.species[target].get('levelFloor', 1):
        alternate = battle_stats(catalog.species[target], stats.ivs, level, cpms)
        if cp_cap is None or alternate.cp <= cp_cap:
            break
        level -= step
    else:
        raise SpecialMechanicRequired('No valid capped dynamic form stat conversion')
    if species_id == 'aegislash_shield':
        return {'aegislash_stats': AegislashFormStats(stats.attack, stats.defense,
                                                    alternate.attack, alternate.defense)}
    return {'minior_stats': MiniorFormStats(stats.attack, stats.defense,
                                           alternate.attack, alternate.defense)}


def form_specimen(catalog, species_id, stats, cpms, cp_cap):
    pokemon = catalog.species[species_id]
    options = form_configuration(catalog, species_id, stats, cpms, cp_cap)
    minior = options.get("minior_stats")
    fighter = Combatant(
        species_id, tuple(pokemon["types"]),
        minior.meteor_attack if minior is not None else stats.attack,
        minior.meteor_defense if minior is not None else stats.defense,
        stats.hp, stats.hp, shadow="shadow" in pokemon.get("tags", ()))
    return fighter, options


def alternate_form_moves(catalog, species_id, fast_move):
    if species_id == "aegislash_shield":
        return {"blade_fast": Move.from_gm(catalog.moves[fast_move.removeprefix("AEGISLASH_CHARGE_")])}
    if species_id == "morpeko_full_belly":
        return {"aura_wheel_dark": Move.from_gm(catalog.moves["AURA_WHEEL_DARK"])}
    return {}
