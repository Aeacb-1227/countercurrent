"""Single-matchup screen shared with the owner team report."""
from dataclasses import replace

from research_engine.battle_state_core import SpecialMechanicRequired
from research_engine.ordinary_team_battle import SideState, run_battle
from .experiments import POLICIES, modeled_member


def solo_side(member, shields: int) -> SideState:
    """Keep only one living member in the native 3v3 state machine."""
    fainted = replace(member, combatant=replace(member.combatant, hp=0))
    return SideState((member, fainted, fainted), shields=shields)


def duel(catalog, own, enemy, cpms, ruleset, shields: int) -> str:
    """W/L/D/? for both deterministic CMP-tie branches."""
    try:
        a = solo_side(modeled_member(catalog, own, cpms, ruleset=ruleset), shields)
        b = solo_side(modeled_member(catalog, enemy, cpms, ruleset=ruleset), shields)
        outcomes = []
        # PvPoke's bait-off simulator throws the higher-damage ready Charged
        # Attack. Cheap-while-shielded throws made Clodsire prefer Stone Edge
        # over Earthquake and overrated Skeledirge and Tinkaton in 1v1 screens.
        duel_policy = replace(POLICIES["typed_pressure_protect"], charge="highest_damage")
        for cmp_tie in ("a", "b"):
            record = run_battle(
                a, b, replace(duel_policy, cmp_tie=cmp_tie),
                duel_policy, chance_seed=0,
                max_turns=900, fresh_battle=True,
            )
            if record.reason == "faint":
                outcomes.append({"a": "W", "b": "L", None: "D"}[record.winner])
            else:
                outcomes.append("?")
        return "".join(outcomes)
    except SpecialMechanicRequired:
        return "??"
