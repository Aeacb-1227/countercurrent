"""Describe exact equipment/stat interactions across an ordered complete team.

These are factual affordances, not individual rankings or automatic role scores.
Only the complete battle battery supplies the team's tested performance.
"""
from dataclasses import asdict

from .catalog import load_reference_cpm
from .trait_index import TYPES
from .strategy_intelligence import analyze_complete_team_strategy
from research_engine.battle_state_core import SpecialMechanicRequired, type_effectiveness


def describe_team(catalog, team, ruleset):
    from .experiments import modeled_member
    from .loadout_atlas import _move_fact

    cpms, members = load_reference_cpm(), []
    for slot, build in enumerate(team):
        p = catalog.species[build.species_id]
        equipped = (build.fast_move, *build.charged_moves)
        facts = {m:_move_fact(catalog.moves[m]) for m in equipped}
        automatic = {m:_move_fact(catalog.moves[m]) for m in p.get('extraChargedMoves', [])}
        modeled, unknown = None, None
        try:
            modeled = modeled_member(catalog,build,cpms,ruleset=ruleset)
        except SpecialMechanicRequired as exc:
            unknown = str(exc)
        c = modeled.combatant if modeled is not None else None
        members.append(dict(slot=slot, species_id=build.species_id, equipment=build.json(),
            types=list(p['types']),
            initial_modeled_stats=dict(attack=c.attack,defense=c.defense,hp=c.max_hp,shadow=c.shadow) if c else None,
            stat_basis='explicit_build' if build.ivs is not None else 'pinned_source_reference',
            initial_form=asdict(modeled.special_state) if modeled is not None and modeled.special_state else None,
            unsupported_reason=unknown, move_facts=facts, conditional_extra_move_facts=automatic,
            defensive_multipliers={t:type_effectiveness(t,p['types']) for t in TYPES}))
    shared, unbacked, backups = {}, {}, {}
    for attacking in TYPES:
        weak = [m['slot'] for m in members if m['defensive_multipliers'][attacking]>1]
        resist = [m['slot'] for m in members if m['defensive_multipliers'][attacking]<1]
        if len(weak)>=2:
            shared[attacking] = weak
        if weak and not resist:
            unbacked[attacking] = weak
        if weak:
            backups[attacking] = dict(weak_slots=weak,resistant_backup_slots=resist)
    effects = [dict(slot=m['slot'],move_id=mid,self_stages=move['self_stages'],
                    opponent_stages=move['opponent_stages'],probability=move['effect_probability'])
               for m in members for mid,move in m['move_facts'].items()
               if any((*move['self_stages'],*move['opponent_stages']))]
    attack_types = sorted({move['type'] for m in members for move in m['move_facts'].values()})
    return dict(status='complete_team_equipment_and_stat_affordances',members=members,
                shared_defensive_weaknesses=shared,weaknesses_without_resistant_backup=unbacked,
                resistance_backup_routes=backups,equipped_attack_types=attack_types,
                equipped_stage_effect_options=effects,
                contextual_roles='require_full_team_scenarios_not_assigned_from_tags',
                trait_totals_used_as_team_score=False,
                strategic_playbook=analyze_complete_team_strategy(catalog, team))
