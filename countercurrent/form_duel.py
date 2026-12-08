"""Single-active matchups using the native form transitions and duel policies."""
from dataclasses import replace

from research_engine.battle_state_core import Combatant, SpecialMechanicRequired
from research_engine.ordinary_team_battle import DEFAULT_OPPONENT, DEFAULT_PLAYER, Member, SideState, run_battle

from .shield_duel import DuelResult, Fighter, TURN_CAP, battle_rating
from .special_adapters import alternate_form_moves, form_specimen, special_state


def form_member(catalog, species_id, stats, cpms, cp_cap, fast, charged):
    state = special_state(catalog, species_id)
    if state is None:
        raise SpecialMechanicRequired("No reviewed starting state for " + species_id)
    combatant, options = form_specimen(catalog, species_id, stats, cpms, cp_cap)
    options.update(alternate_form_moves(catalog, species_id, fast.move_id))
    return Member(combatant, fast, charged, special_state=state, **options)


def _side(fighter: Fighter, shields: int) -> SideState:
    member = fighter.form_member
    if member is None:
        if not fighter.source_moves:
            raise SpecialMechanicRequired("The native duel route needs the original source moves")
        fast, *charged = fighter.source_moves
        combatant = Combatant(fighter.species_id, fighter.types, fighter.attack, fighter.defense,
                              fighter.hp, fighter.hp, shadow=fighter.shadow)
        member = Member(combatant, fast, tuple(charged))
    fainted = replace(member, combatant=replace(member.combatant, hp=0))
    return SideState((member, fainted, fainted), shields=shields)


def form_duel(a: Fighter, b: Fighter, shields_a: int, shields_b: int, *,
              chance_seed: int | None = None, fixed: bool = False) -> DuelResult:
    # Storage compares fixed policies. Other callers retain the planner.
    policy = DEFAULT_OPPONENT if fixed else DEFAULT_PLAYER
    record = run_battle(_side(a, shields_a), _side(b, shields_b), policy_a=policy,
                        chance_seed=chance_seed, max_turns=TURN_CAP, _exhaustive_duel=not fixed)
    active_a, active_b = record.a.current.combatant, record.b.current.combatant
    rating = battle_rating(active_a.hp, a.hp, active_b.hp, b.hp, record.winner)
    return DuelResult(record.winner, rating, record.turns, active_a.hp, active_b.hp, record.reason,
                      False, active_a.energy, active_b.energy, record.a.shields, record.b.shields)
