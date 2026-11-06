"""Source-grounded GBL strategy diagnostics for complete, exact three-member teams.

This is a non-ranking layer. It NEVER predicts shield probabilities, awards
novelty points, assumes an opponent's equipped moves, or makes a switch-clock
claim without measured real elapsed time. Mechanical throw windows are
alignment hypotheses pending verified battle traces, not battle-win claims.
"""
from __future__ import annotations

from math import ceil, isfinite

from research_engine.battle_state_core import Move

SCHEMA_VERSION = 1

# Durable research findings, not player-specific observations. Source IDs are
# stable; source URLs and rules-system vintage are kept for future rechecking.
_STRATEGIES = (
    dict(id="energy_counting", family="energy_and_alignment", verdict="reliable_mechanical_skill",
         advice="Track opponent Fast Attack counts, publicly possible energy and remaining Charged Attack costs. Overfarm only while still safe against the next credible attack.",
         counterplay="The opponent can switch, bank energy or choose a different legal move.",
         source="https://pokemongo.com/news/pvp-updates2026",
         rule_basis="2026_official"),
    dict(id="charge_timing", family="energy_and_alignment", verdict="conditional_good",
         advice="Look for charge opportunities that leave the fewest dangerous opponent Fast Attack completion windows. Recompute after each swap or missed turn.",
         counterplay="An immediate KO, shield deadline, opposing Charged Attack or switch may make a nominally imperfect throw preferable.",
         source="https://pvpoke.com/articles/strategy/guide-to-fast-move-registration/",
         rule_basis="pre_2026_guide_with_2026_revalidation_needed"),
    dict(id="bank_energy", family="energy_and_alignment", verdict="conditional_good",
         advice="Retain ready energy across switches when doing so helps the whole team's endgame and does not strand a crucial attack.",
         counterplay="Opponent can change alignment, farm the switch target or force a shield.",
         source="https://pokemongo.com/news/pokemon-go-world-championship-2023-pvp-advanced",
         rule_basis="competitive_practice"),
    dict(id="overfarm", family="energy_and_alignment", verdict="conditional_good",
         advice="Take additional safe Fast Attacks when they improve the next encounter, without crossing a lethal opposing charge or damage threshold.",
         counterplay="Energy cap, opposing Fast damage, CMP and a forced switch can reverse the gain.",
         source="https://www.reddit.com/r/TheSilphArena/comments/1ppahqb/tips_for_all_levels_of_ace_through_expert/",
         rule_basis="community_anecdote"),
    dict(id="shield_piercing_debuff_value", family="shield_game", verdict="conditional_good",
         advice="Evaluate Rock Tomb, Icy Wind and other stat-altering moves for their effects even into shields, damage and follow-up survival, but discount the gain when the affected opponent can switch out.",
         counterplay="Opponent may remove stat changes by switching, or shield the follow-up while preserving a closer.",
         source="https://www.smogon.com/articles/pokemon-go-stay-home",
         rule_basis="secondary_mechanics_with_official_2019_switch_reset"),
    dict(id="self_debuff_and_switch_reset", family="clock_and_switch", verdict="conditional_high_variance",
         advice="A powerful self-debuffing attack may be attractive immediately before a legal switch that clears the stat drop; check actual switch-clock readiness and counterplay.",
         counterplay="Clock lock, CMP, a waiting opponent or a second threat can strand the weakened member.",
         source="https://pokemongo.com/news/combatrebalance-dec2019",
         rule_basis="official_stat_reset_plus_strategic_inference"),
    dict(id="bait_nuke", family="shield_game", verdict="conditional_high_variance",
         advice="A cheaper attack represents a threatening stronger attack only if the stronger move is publicly plausible at the current energy and genuinely matters to the defender.",
         counterplay="A skilled opponent can call the bait and may know the usual equipment.",
         source="https://pogomate.com/en/guides/pvp-mechanics",
         rule_basis="game_theory_plus_secondary_guide"),
    dict(id="automatic_bait", family="shield_game", verdict="common_failure",
         advice="Do not assume the opponent will shield merely because a cheaper attack is ready or an unusual Charged Attack is equipped.",
         counterplay="Show the actual nuke/no-shield/bait-called outcomes before relying on the line.",
         source="https://www.reddit.com/r/TheSilphArena/comments/13802bq",
         rule_basis="community_anecdote_not_population_evidence"),
    dict(id="shield_win_condition", family="shield_game", verdict="conditional_good",
         advice="Shield only when its survival/alignment/energy outcome advances a plausible win condition for the whole remaining team.",
         counterplay="Saving a shield is not automatically better than saving an energy-rich member.",
         source="https://pokemongohub.net/post/pvp/how-to-actually-get-better-at-pokemon-go-pvp/",
         rule_basis="experienced_competitor_guidance"),
    dict(id="switch_catch", family="clock_and_switch", verdict="conditional_high_variance",
         advice="Catch a plausible high-value attack when the clock, opponent energy and incoming Pokémon's utility justify risking new alignment.",
         counterplay="Opponents can recognize the clock, delay, bait or throw another move.",
         source="https://pokemongo.com/news/pvp-updates2026",
         rule_basis="2026_official_mechanics_plus_strategic_inference"),
    dict(id="post_charge_swap", family="clock_and_switch", verdict="conditional_good",
         advice="A legal end-of-Charged-Attack swap costs zero PvP turns, if the real-time switch cooldown has expired. The cooldown must be checked separately from battle turns.",
         counterplay="Opponent may also switch; a pending Fast Attack or unresolved mechanic may invalidate a particular window.",
         source="https://pokemongo.com/news/pvp-updates2026",
         rule_basis="2026_official_partial_parity"),
    dict(id="safe_switch", family="team_construction", verdict="conditional_good",
         advice="A pivot should produce a valuable shield, energy or alignment trade even when the opponent counter-switches, not merely win an isolated lead simulation.",
         counterplay="The counter-switch can trap the pivot and expose the closer.",
         source="https://pvpoke.com/articles/strategy/ultimate-guide-to-team-building/",
         rule_basis="competitive_team_building"),
    dict(id="abb_lure", family="team_construction", verdict="conditional_high_variance",
         advice="A shared backline weakness can be exploited only if one teammate can lure and exhaust the relevant counter and the other can finish reliably.",
         counterplay="Opponent with two answers or a flexible core invalidates a naive ABB plan.",
         source="https://pvpoke.com/articles/strategy/tournament-guide/",
         rule_basis="strategic_archetype"),
    dict(id="core_counterprep", family="team_construction", verdict="conditional_good",
         advice="Prepare for the opponent's common anti-meta core, not just their individually most popular Pokémon. Re-evaluate every moveset and order together.",
         counterplay="Different opponent backlines, alternative movesets and order punish narrow counterteams.",
         source="https://www.pokemon.com/us/features/team-construction-tips-for-pokemon-go-competitive-play",
         rule_basis="official_competitive_analysis"),
    dict(id="adapt_to_meta", family="team_construction", verdict="conditional_good",
         advice="Predict expected opponent structures using dated evidence, analyze their counters and keep unusual options only when they confer a real team-wide advantage.",
         counterplay="Opponent meta shifts and individual usage statistics may not describe full teams.",
         source="https://www.pokemon.com/uk/features/champions-spotlight-learn-more-about-pokemon-go-superstar-p4t0m4n",
         rule_basis="interview_with_elite_competitor"),
    dict(id="blind_novelty", family="team_construction", verdict="common_failure",
         advice="Neither an obscure species nor a surprising move is strong without a demonstrated mechanical, counterplay or tactical advantage.",
         counterplay="The opponent may call the bait, identify the move and exploit its actual energy and coverage.",
         source="https://pvpoke.com/articles/strategy/ultimate-guide-to-team-building/",
         rule_basis="strategic_synthesis"),
    dict(id="blind_default_moveset", family="team_construction", verdict="common_failure",
         advice="Never filter team search to recommended movesets; compare exact legal move pairs against team roles and actual opponent cores.",
         counterplay="A nonstandard move is useful only when the relevant counterfactual beats its alternative.",
         source="https://pvpoke.com/articles/strategy/ultimate-guide-to-team-building/",
         rule_basis="strategic_synthesis"),
    dict(id="premature_switch", family="clock_and_switch", verdict="common_failure",
         advice="A voluntary swap without a credible escape or counterplan can lock the team into a losing matchup for 45 seconds.",
         counterplay="A properly timed sacrifice/pivot can still be the best path out of an unwinnable lead.",
         source="https://pokemongo.com/news/pvp-updates2026",
         rule_basis="mechanics_plus_strategic_inference"),
)


def strategy_library():
    """Public, stable strategy taxonomy; not a universal ordering of strategies."""
    return {"schema_version": SCHEMA_VERSION, "status": "research_taxonomy_not_calibrated_policy",
            "strategies": [dict(entry) for entry in _STRATEGIES],
            "uses_private_battles": False, "validated_high_elo_win_rates": False}


def _integer(value, name, minimum=0, maximum=10000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}")
    return value


def charge_timing_windows(fast_turns, fast_energy_gain, charge_cost, opponent_fast_turns,
                          *, initial_energy=0, opponent_phase_turns=None, max_fast_moves=16):
    """Source-only synchronized-start throw options; no hidden opponent reads.

    Reports energy-legal boundaries and the *distance* to the opponent's next
    Fast Attack completion. It does not assume a charged animation or assign
    win probability, 'free-turn' count, or a universal best throw. The phase
    can be explicitly provided from observations, otherwise zero is hypothetical.
    """
    _integer(fast_turns, "fast_turns", 1, 5)
    _integer(fast_energy_gain, "fast_energy_gain", 1, 100)
    _integer(charge_cost, "charge_cost", 1, 100)
    _integer(opponent_fast_turns, "opponent_fast_turns", 1, 5)
    _integer(initial_energy, "initial_energy", 0, 100)
    _integer(max_fast_moves, "max_fast_moves", 1, 200)
    if opponent_phase_turns is not None:
        _integer(opponent_phase_turns, "opponent_phase_turns", 0, opponent_fast_turns-1)
    phase = 0 if opponent_phase_turns is None else opponent_phase_turns
    first = max(0, ceil((charge_cost - initial_energy) / fast_energy_gain))
    start = min(first, max_fast_moves)
    candidates = []
    for n in range(start, max_fast_moves + 1):
        energy = min(100, initial_energy + n * fast_energy_gain)
        if energy < charge_cost:
            continue
        elapsed_turns = n * fast_turns
        opposing_progress = (phase + elapsed_turns) % opponent_fast_turns
        until_completion = (opponent_fast_turns - opposing_progress)
        candidates.append({"completed_own_fast_moves": n,
                           "elapsed_battle_turns": elapsed_turns,
                           "energy_before_throw": energy,
                           "energy_after_charge_if_thrown": energy-charge_cost,
                           "opponent_fast_turns_until_next_completion": until_completion,
                           "same_boundary": opposing_progress == 0})
    if not candidates:
        return {"status": "not_ready_in_window", "first_ready_own_fast_moves": first,
                "opponent_phase_basis": "assumed_synchronized_start" if opponent_phase_turns is None else "explicit_observed_phase",
                "candidates": [], "timing_claim_verified": False}
    best_distance = min(x["opponent_fast_turns_until_next_completion"] for x in candidates)
    favorable = [x for x in candidates if x["opponent_fast_turns_until_next_completion"] == best_distance]
    first_option = candidates[0]
    shortlist = [first_option] + [x for x in favorable if x != first_option][:3]
    return {"status": "mechanical_energy_and_phase_options",
            "first_ready_own_fast_moves": first,
            "opponent_phase_basis": "assumed_synchronized_start" if opponent_phase_turns is None else "explicit_observed_phase",
            "candidates": shortlist,
            "all_candidates_checked": len(candidates),
            "better_phase_does_not_guarantee_best_action": True,
            "timing_claim_verified": False}


def bait_credibility(energy, cheap_cost, expensive_cost, *, target_hp=None,
                     expected_nuke_damage=None, opponent_shields=None):
    """Whether a threat can be represented; NOT whether a human will shield."""
    _integer(energy, "energy", 0, 100)
    _integer(cheap_cost, "cheap_cost", 1, 100)
    _integer(expensive_cost, "expensive_cost", 1, 100)
    if expensive_cost <= cheap_cost:
        raise ValueError("Nuke must cost strictly more energy than the candidate bait")
    if opponent_shields is not None:
        _integer(opponent_shields, "opponent_shields", 0, 2)
    if target_hp is not None:
        _integer(target_hp, "target_hp", 1, 100000)
    if expected_nuke_damage is not None:
        _integer(expected_nuke_damage, "expected_nuke_damage", 0, 100000)
    if energy < cheap_cost:
        status = "no_attack_ready"
    elif energy < expensive_cost:
        status = "nuke_not_yet_energy_credible"
    elif opponent_shields == 0:
        status = "no_shields_to_bait"
    elif target_hp is not None and expected_nuke_damage is not None:
        status = ("lethal_nuke_possible" if expected_nuke_damage >= target_hp
                  else "nonlethal_nuke_possible")
    else:
        status = "high_cost_attack_reachable_impact_unverified"
    return {"status": status, "energy": energy, "cheap_cost": cheap_cost,
            "expensive_cost": expensive_cost,
            "nuke_can_be_thrown": energy >= expensive_cost,
            "opponent_shield_probability": None,
            "opponent_may_call_bait": True,
            "defender_move_and_damage_must_be_verified": True}


def post_charge_switch_window(switch_remaining_seconds, *, charge_sequence_elapsed_seconds=None):
    """Real-time switch-clock readiness only; animation duration never invented."""
    for name,value in (("switch_remaining_seconds", switch_remaining_seconds),
                       ("charge_sequence_elapsed_seconds", charge_sequence_elapsed_seconds)):
        if value is not None and (type(value) not in (int,float) or not isfinite(value) or value < 0):
            raise ValueError(name + " must be a nonnegative finite number or None")
    if switch_remaining_seconds is None or charge_sequence_elapsed_seconds is None:
        status = "unknown_without_real_elapsed_time"
        after = None
    else:
        after = max(0.0,float(switch_remaining_seconds)-float(charge_sequence_elapsed_seconds))
        status = "clock_ready" if after == 0.0 else "clock_not_ready"
    return {"status":status,"remaining_seconds_after_sequence":after,
            "normal_voluntary_swap_turn_cost":1,
            "post_charged_sequence_swap_turn_cost":0,
            "requires_no_pending_fast_and_legal_target":True,
            "not_a_full_mechanics_parity_claim":True}


def analyze_complete_team_strategy(catalog, team):
    """Attach source-based strategy questions to ONE complete ordered 3v3 team.

    Inputs are exact Build-like objects; cannot extrapolate from species
    popularity or infer a human opponent's shield behavior. This metadata is
    diagnostic only and must never be substituted for full 3v3 evaluation.
    """
    if len(team) != 3:
        raise ValueError("Strategy analysis requires exactly three ordered builds")
    members = []
    for slot, build in enumerate(team):
        sid = build.species_id
        if sid not in catalog.species:
            raise ValueError("Unknown source species: " + sid)
        species = catalog.species[sid]
        if build.fast_move not in species.get("fastMoves", ()):
            raise ValueError("Fast attack not in exact source form: " + build.fast_move)
        if not 1 <= len(build.charged_moves) <= 2 or len(set(build.charged_moves)) != len(build.charged_moves):
            raise ValueError("Exact source build must equip 1-2 distinct charged moves")
        if any(m not in species.get("chargedMoves", ()) for m in build.charged_moves):
            raise ValueError("Charged attack not in exact source form")
        fast = Move.from_gm(catalog.moves[build.fast_move])
        charges = [Move.from_gm(catalog.moves[mid]) for mid in build.charged_moves]
        if not fast.is_fast or not all(c.is_charged for c in charges):
            # Some valid source-declared/experimental slots have no ordinary
            # energy route. Never delete the candidate or invent turn counts.
            members.append({"slot":slot, "species_id":sid, "fast_move":fast.move_id,
                            "status":"unsupported_ordinary_energy_route",
                            "fast_turns":fast.turns, "fast_energy_gain":fast.energy_gain,
                            "charged_moves":[{"move_id":c.move_id, "energy_cost":c.energy_cost,
                                              "timing_windows_by_opposing_fast_duration":None}
                                             for c in charges],
                            "potential_bait_pairs":[],
                            "unsupported_reason":"no ordinary positive Fast energy and Charged cost route",
                            "special_form_or_extra_attack":bool(species.get("formChange") or species.get("extraChargedMoves") or species.get("nativeStatBuffs")),
                            "conditional_damage_requires_opponent_types_stats":True})
            continue
        moves = []
        for c in charges:
            windows = {str(d): charge_timing_windows(fast.turns, fast.energy_gain, c.energy_cost, d)
                       for d in range(1,6)}
            moves.append({"move_id":c.move_id,"energy_cost":c.energy_cost,
                          "source_power":c.power,"move_type":c.move_type,
                          "first_ready_own_fast_moves":max(0,ceil(c.energy_cost/fast.energy_gain)),
                          "first_ready_elapsed_turns":max(0,ceil(c.energy_cost/fast.energy_gain))*fast.turns,
                          "timing_windows_by_opposing_fast_duration":windows,
                          "opponent_stage_effect":list(c.buffs_opponent),
                          "self_stage_effect":list(c.buffs_self),
                          "effect_chance":c.buff_apply_chance})
        affordable_pairs = []
        for cheap in charges:
            for heavy in charges:
                if cheap.energy_cost < heavy.energy_cost:
                    affordable_pairs.append({"lower_cost_move":cheap.move_id,
                                             "higher_cost_move":heavy.move_id,
                                             "minimum_energy_to_represent_higher_cost_move":heavy.energy_cost,
                                             "shield_probability":"unknown_not_inferred",
                                             "damage_credibility":"requires_target_specific_damage_and_public_energy"})
        members.append({"slot":slot,"species_id":sid,"fast_move":fast.move_id,
                        "fast_turns":fast.turns,"fast_damage_power":fast.power,
                        "fast_energy_gain":fast.energy_gain,
                        "charged_moves":moves,"potential_bait_pairs":affordable_pairs,
                        "special_form_or_extra_attack":bool(species.get("formChange") or species.get("extraChargedMoves") or species.get("nativeStatBuffs")),
                        "conditional_damage_requires_opponent_types_stats":True})
    return {"schema_version":SCHEMA_VERSION,
            "status":("whole_team_source_strategy_diagnostics_partial_unknown"
                      if any(m.get("status") == "unsupported_ordinary_energy_route" for m in members)
                      else "whole_team_source_strategy_diagnostics_unranked"),
            "members":members,
            "team_order":[m["species_id"] for m in members],
            "whole_team_stress_cases":[
                "opponent_calls_all_obvious_baits",
                "opponent_shields_only_when_a_publicly_possible_nuke_is_dangerous",
                "opponent_counter_switches_the_pivot",
                "opponent_banks_energy_and_staggers_fast_move_timing",
                "both_switch_clocks_near_expiry",
                "losing_cmp_and_bait_failure_with_no_shields",
                "opponent_double_answer_to_lured_core"],
            "real_time_switch_clock_model":"not_calibrated_do_not_rank_throw_then_switch_from_turn_clock",
            "opponent_shield_probabilities":None,
            "recommendation_or_win_probability":None,
            "teamwide_strategy_objective":"requires_full_3v3_policy_and_timeline_comparison",
            "knowledge_base_ids":[s["id"] for s in _STRATEGIES],
            "privacy":"no_player_logs_embedded"}
