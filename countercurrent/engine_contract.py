"""Versioned public request boundary around existing experimental engines."""
from .experiment_cache import dependencies
from .best_combo import DEFAULT_LEADERBOARD_SIZE, VIABILITY_CUTOFF
from .experiments import POLICIES, obj, DEFAULT_OWN_POLICIES, OPEN_GREAT_OWN_POLICIES, DEFAULT_OPPONENT_POLICIES, DEFAULT_STYLE_WEIGHTS, DEFAULT_SHIELD_ERRORS
from .rulesets import ELIGIBILITY_MODES, RULESET_ID, RULESETS
from research_engine.pinned_pvpoke_scalars import MEGA_BONUS
from .special_adapters import SUPPORTED_ENTRY_FORMS

SCHEMA_VERSION = 1
KINDS = ("experiment", "optimize", "guided")


def normalize_request(value, *, kind=None):
    """Return (kind, native request, version), preserving legacy entry points."""
    if type(value) is not dict:
        raise ValueError("Team-search request must be an object")
    version = None
    if "schema_version" in value:
        obj(value, {"schema_version", "kind", "request"}, {"schema_version", "kind", "request"})
        if type(value["schema_version"]) is not int or value["schema_version"] != SCHEMA_VERSION:
            raise ValueError("Unsupported team-builder request schema_version; supported: 1")
        declared = value["kind"]
        if type(declared) is not str or declared not in KINDS:
            raise ValueError("Search kind must be experiment, optimize or guided")
        if kind is not None and kind != declared:
            raise ValueError("Versioned request kind does not match the selected HTTP route")
        kind, version, value = declared, SCHEMA_VERSION, value["request"]
        if type(value) is not dict:
            raise ValueError("Versioned request body must be an object")
        if "schema_version" in value:
            raise ValueError("Nested versioned request envelopes are unsupported")
    if kind is not None:
        if type(kind) is not str or kind not in KINDS:
            raise ValueError("Search kind must be experiment, optimize or guided")
        return kind, value, version
    if "experiment" not in value:
        return "experiment", value, version
    obj(value, {"experiment", "rounds", "beam_width", "scenario_count", "scenario_seed", "proposal_strategy",
                "initial_teams", "finalist_movesets_per_member", "finalist_pruning"}, {"experiment"})
    experiment = value["experiment"]
    if type(experiment) is not dict:
        raise ValueError("experiment must be an object")
    if "scenarios" not in experiment and experiment.get("opponent_source") not in {"verified", "weighted_evidence"}:
        return "guided", value, version
    if "scenario_count" in value or "scenario_seed" in value:
        raise ValueError("Automatic opponent settings cannot accompany explicit scenarios")
    return "optimize", value, version


def capabilities(catalog):
    """Cheap supported-interface disclosure; not live game/cup certification."""
    return {"schema_version": SCHEMA_VERSION, "request_schema_versions": [SCHEMA_VERSION],
            "default_own_policies": DEFAULT_OWN_POLICIES,
            "default_open_great_own_policies": OPEN_GREAT_OWN_POLICIES,
            "default_opponent_policies": DEFAULT_OPPONENT_POLICIES,
            "opponent_policy_weights": DEFAULT_STYLE_WEIGHTS,
            "shield_error_rates": DEFAULT_SHIELD_ERRORS,
            "shield_modes": ["outcome_tree"],
            "legacy_duel_shielding": "public-affordable-lethal R6; LAIC/exhaustive paths; not outcome_tree",
            "shield_tree": {"search_max_depth": 1, "native_max_depth": 4,
                            "max_depth_range": [0, 4], "thrower_model": "experienced", "epsilon": 0,
                            "charge_lookahead_turns": 8, "charge_lookahead_turns_range": [1, 40],
                            "resume_native_state": True, "perfect_information_equipment": True,
                            "queued_throw_hidden": True, "independent_game_parity": False},
            "opponent_moveset_pool": {"enabled_by_default": False, "enabled_in_agent_examples": True,
                                      "meta_weight": .75, "niche_cutoff": .10, "max_per_member": 1,
                                      "source": "pinned_GL_overall_simulation_uses_not_ladder_observations"},
            "battle_cell_parallelism": {"request_field": "workers", "env": "COUNTERCURRENT_WORKERS",
                                        "default": "os.cpu_count()", "deterministic_result_order": True},
            "request_kinds": list(KINDS), "search_modes": ["search", "review"],
            "search_sampling": ["random", "balanced"], "saved_cli_budget_profiles": ["quick", "standard", "broad"],
            "best_combo_search": {"request_field": "best_combo", "default_scope": "weighted_open_great",
                                  "own_move_viability_cutoff": VIABILITY_CUTOFF,
                                  "leaderboard_size": DEFAULT_LEADERBOARD_SIZE,
                                  "automatic_full_combination_cell_budget": True},
            "matched_discovery_coverage_continuation_cli": True,
            "persistent_exact_loadout_atlas": {
                "schema_version": 2, "incremental_source_refresh": True,
                "resumable_by_form": True, "joint_team_search_input": True,
                "individual_viability_rankings": False,
                "smeargle_single_charge_facts_profiled": True,
                "smeargle_joint_acquisition_verified": False},
            "complete_team_equipment_stat_characteristics": True,
            "exhaustive_small_pool_search_quality_benchmark_cli": True,
            "source_typing_and_loadout_overlap_cli": True,
            "declared_opponent_evidence_ensembles": True,
            "supported_special_entry_forms": sorted(SUPPORTED_ENTRY_FORMS),
            "special_mechanics_validation": "reviewed_source_conformance_not_independent_game_parity",
            "uncertain_opponent_loadouts_and_backline_order": True,
            "family_separated_later_evidence_preparation": True,
            "paired_hypothetical_own_execution_sensitivity": True,
            "finite_equipped_charge_strategy_comparison_cli": True,
            "joint_team_charge_subset_search": True,
            "charge_strategy_modes": ["full_equipment", "all_subsets", "shield_phases"],
            "default_charge_strategy_mode": "full_equipment",
            "shield_phase_scope": "one shielded subset and one open subset per member, selected once across the battery; not bait counts or optimal human play",
            "frozen_charge_subset_holdout_and_execution": True,
            "supplied_ready_specimen_search_cli": True,
            "explicit_level_with_ivs": True,
            "battle_catalog_supplement": catalog.raw.get('battle_catalog'),
            "purified_and_retaining_frustration_builds": True,
            "smeargle_single_charge_battle_path": True,
            "optional_elapsed_switch_clock_sensitivity": {
                "available": True, "request_field": "elapsed_clock_model",
                "charged_duration_input": "explicit_extra_ms_per_resolved_charge_beyond_500ms_turn",
                "real_time_switch_cooldown_ms": 45000,
                "legacy_default": "pvp_turn_proxy_unverified",
                "real_animation_duration_measured": False,
                "independent_2026_game_parity": False},
            "outcome_tree_depth_cap_fallback": {
                "function": "assess_public_counterplay_shield",
                "public_information_only": True,
                "team_reserve_and_public_threat_helpers_internal_only": True},
            "optional_public_two_window_counterplay": {
                "policy_ids": ["shield_tree_counterplay"],
                "decision_windows": 2,
                "legal_own_actions": ["charged", "fast", "voluntary_switch"],
                "public_opponent_responses": ["call", "shield", "fast",
                                              "source_affordable_charge"],
                "public_charge_energy_upper_bound": True,
                "stat_effect_uncertainty_branches": True,
                "same_turn_cmp_attack_priority": "public_source_attack_range_branches",
                "charged_cancelled_by_cmp_ko_spends_energy": False,
                "newly_affordable_future_source_charges_checked": True,
                "possible_fast_completion_after_charge_branched": True,
                "internal_native_cmp_and_fast_parity_tests": True,
                "unearned_fast_gains_credited": False,
                "unknown_opponent_counter_switch_scored": False,
                "publicly_revealed_bench_counter_switch_branched": True,
                "public_revealed_source_only": True,
                "unseen_survivor_switch_decision_abstains": True,
                "known_bench_hp_energy_conserved": True,
                "multi_fast_charge_threshold_comparison": {
                    "maximum_fast_attacks": 8,
                    "selectable_scope": "publicly_known_last_opponent",
                    "complete_wait_survival_bound": True,
                    "shields_spent_during_wait": False,
                    "earned_nuke_energy_before_bait_comparison": True,
                    "shield_and_call_utilities_separate": True,
                    "plan_rechecked_each_decision": True,
                    "equal_elapsed_horizon_regret_verified": False},
                "simultaneous_CMP_lookahead_validated": False,
                "resource_utility_calibrated": False,
                "independent_2026_game_parity": False,
                "human_probabilities_used": False},
            "optional_public_information_coverage_banking_policies": True,
            "public_survival_forecast": {
                "available": True,
                "stat_basis": "source_envelope_all_IVs_and_legal_half_levels",
                "uses_hidden_opponent_build_or_intent": False,
                "actions": ["ready_throw", "coverage_bank", "fast_finish", "bounded_catch_delay"],
                "scope": "visible_opponent_stays; source/equipment supersets; no human probabilities",
                "computational_exhaustion": "unknown_not_safe",
                "independent_game_validation": False},
            "public_battle_history_schema_version": 1,
            "optional_public_information_catch_guard_policies": True,
            "catch_guard_scope": "one-fast conditional delay hypothesis; not a learned catch probability or optimal lookahead",
            "optional_public_energy_endgame_policies": True,
            "public_charge_window_schema_version": 1,
            "public_energy_initial_knowledge": "known zero for explicit fresh battles; unknown [0,100] for arbitrary-state observations",
            "public_energy_endgame_scope": "source-wide charge feasibility during one-fast delay; conservative ready-throw response, no damage/survival forecast or human probabilities",
            "exact_candidate_build_pool_kinds": ["experiment"],
            "adaptive_proposal_strategies": ["random", "mixed"], "default_adaptive_proposal_strategy": "random",
            "saved_finalist_refinement_cli": True,
            "supported_cp_caps": [500, 1500, 2500, None], "maximum_reference_level": 51,
            "mega_ruleset_support": {"ordinary_mega_forms": True, "maximum_per_team": 1,
                                     "halloween_types": ["bug", "poison", "ghost", "dark", "fairy"],
                                     "mega_plus_third_move": True,
                                     "mega_level_multipliers": list(MEGA_BONUS),
                                     "mega_level_multiplier_source": (
                                         "pvpoke DamageCalculator.js c15fb6f7 float32; "
                                         "not live-game certified"),
                                     "independent_game_parity_verified": False},
            'uncapped_master_reference': '15/15/15 at levels 50 and 51; at most one active boosted buddy',
            "supported_ruleset_ids": list(RULESETS), "eligibility_modes": list(ELIGIBILITY_MODES),
            "experimental_mega_halloween": {
                "ruleset_id": "mega_halloween_1500_v1",
                "eligible_types": ["bug", "poison", "ghost", "dark", "fairy"],
                "maximum_mega_per_team": 1,
                "super_max_extra_attacks": "source-confirmed automatic extra attack at Mega Levels 1–4",
                "automatic_cp_downscaling_verified": False,
                "real_game_eligibility_verified": False},
            "default_eligibility_mode": "source_released", "format_ruleset_preflight": True,
            "policy_ids": sorted(POLICIES), "dependencies": dependencies(catalog),
            "catalog": {"species_forms": len(catalog.species), "moves": len(catalog.moves),
                        "presence_proves_model_support_or_live_legality": False},
            "delivery": {"python": True, "saved_cli": True, "http": True,
                         "saved_run_manifest_version": 1, "persistent_http_jobs": True, "explicit_interrupted_job_resume": True,
                         "private_job_history_export": True},
            "private_workspace": {"durable_roster": True, "durable_selected_teams": True,
                                  "optimistic_revision_conflict_checks": True, "cli_import_export_clear": True,
                                  "schema_version": 1, "cross_version_migration": False},
            "collection": {"post_discovery_overlay": True, "confirmed_owned_form_search": True,
                           "supplied_ready_stat_equipment_search": True,
                           "complete_specimen_move_cost_search": False},
            "evidence_gates": {"live_format_legality_verified": False,
                               "independent_game_parity_verified": False,
                               "human_population_calibration_verified": False,
                               "human_execution_model_verified": False,
                               "eligible_for_strategic_ranking": False},
            "notes": ["Mega forms require explicit Mega rulesets; ordinary leagues reject them, and special cups except Mega Halloween remain unsupported.",
                      "Default eligibility excludes forms whose pinned PvPoke released flag is not true. The ruleset manifest cites that snapshot. source_all is explicit research. The flag does not prove live legality.",
                      "Automatic opponent teams are hypothetical source samples, not live meta.",
                      "Utility bounds are not confidence intervals or ladder win probabilities.",
                      "Legacy native request files remain accepted; version 1 wraps their strict engine schemas."]}
