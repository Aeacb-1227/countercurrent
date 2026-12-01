# Countercurrent formula sheet

The Game Master (GM) below is the pinned PvPoke snapshot. It supplies base
stats, types, moves and settings. The adjacent CPM table and damage constants
come from PvPoke's JavaScript. The named tests check the implemented model.
[Game Master][gm] · [November 25 source review][review]

## CP, battle stats and IVs

Let `a`, `d` and `s` be `pokemon[].baseStats.atk`, `.def` and `.hp`, each
plus its corresponding IV. Each IV is an integer from 0 through 15. For
source-reference builds, `pokemon[].defaultIVs.cp<cap>` stores
`[level, attack IV, defense IV, stamina IV]`. [Catalog][catalog] · [Game Master][gm]

| Calculation | Formula and code | Source and regression test |
| --- | --- | --- |
| CP multiplier `m` | `cpms[2 × (level − 1)]` at half-levels 1 through 55. `catalog.cpm_for` reads the 109 entries in the CPM table. | [PvPoke `Pokemon.js` `cpms` and `getCPMByLevel`][pokesrc] · [CPM table][cpms] · `test_every_form_reference_and_fixed_spread_matches_independent_stats` [source tests][source-tests] |
| CP | `max(10, floor(a × sqrt(d) × sqrt(s) × m × m / 10))`. `catalog.battle_stats` and `best_legal_level` share `_scaled_cp`. | Base stats from GM, product from [`Pokemon.js` `calculateCP`][pokesrc]. The CP minimum of 10 is Countercurrent's clamp. `test_every_form_reference_and_fixed_spread_matches_independent_stats` [source tests][source-tests] |
| Attack, Defense, HP | `Attack = a × m`, `Defense = d × m`, `maxHP = max(10, floor(s × m))` in `catalog.battle_stats`. Attack and Defense retain fractional precision. Countercurrent uses the same HP floor for Shedinja, whose HP can exceed 10. | GM `baseStats` and [`Pokemon.js` `initialize`][pokesrc]. `test_every_form_reference_and_fixed_spread_matches_independent_stats` [source tests][source-tests] · `test_shedinja_hp_uses_level_and_stamina_iv_not_constant_ten` [IV tests][iv-tests] |
| Highest legal level | `max(level where CP ≤ cap)` over allowed half-levels, beginning at `pokemon[].levelFloor` (default 1) or a stricter caller floor. `catalog.best_legal_level` returns no profile if even the floor exceeds the cap. | GM `levelFloor`, CPM table and explicit cap/level bounds. `test_cp_only_level_search_matches_complete_stat_scan` and `test_source_level_floor_cannot_be_overridden` [catalog tests][catalog-tests] |
| Stat product and rank | `Attack × Defense × maxHP` in `catalog.BattleStats.stat_product`. `iv_analysis.iv_options` evaluates each allowed IV triple at its highest legal level and sorts by decreasing product, then decreasing Attack, Defense and HP, then ascending IV tuple. `relative_stat_product` is `100 × specimen product / best product` for the same form. | [`Pokemon.js` `generateIVCombinations`][pokesrc] multiplies the same components. Countercurrent uses its battle HP floor and explicit IV/level bounds. `test_every_form_reference_and_fixed_spread_matches_independent_stats` [source tests][source-tests] · `test_all_4096_spreads_considered_without_roster_filter` and `test_stat_product_ratio_only_within_same_species` [IV tests][iv-tests] |

## Ordinary damage, shields and stages

`battle_state_core.ordinary_damage` computes
`floor(power × STAB × (effective Attack / effective Defense) × type effectiveness × charge multiplier × Mega multiplier × 0.5 × PvP bonus) + 1`.
The exhaustive duel's `hit_damage` uses the same ordinary damage math with a
full charge and no Mega+ multiplier. GM `moves[].power` supplies power. The
charge multiplier defaults to `1` and can be provided explicitly for an
undercharge. `test_ordinary_damage_matches_transcribed_formula_for_every_ordinary_move`,
`test_damage_window_is_the_pvpoke_one_half` and
`test_hit_damage_matches_the_engine_formula` cover the formula.
[Battle core][core] · [DamageCalculator.js][dmgsrc] · [Source tests][source-tests] · [Grounding tests][gm-tests] · [Duel tests][duel-tests]

| Calculation | Formula and code | Source and regression test |
| --- | --- | --- |
| STAB and type effectiveness | STAB is `1.2000000476837158203125` when the attacker's types include the move type, otherwise `1`. `battle_state_core.type_effectiveness` multiplies one factor per defending type. Use `1` for neutral, `1.60000002384185791015625` for super effective, `0.625` for resisted or `0.390625` for the immunity-equivalent case. The placeholder second type `none` contributes `1`. | GM `moves[].type` and `pokemon[].types`, PvPoke [`Pokemon.js` `getStab`][pokesrc] and [`DamageCalculator.js` `getTypeTraits`][dmgsrc]. `test_type_chart_matches_defender_centric_pvpoke_traits` [source tests][source-tests] · [Pinned scalars][scalars] · [Type chart][chart] |
| Effective Attack and Defense | Underlying stat times its stage multiplier times its Shadow multiplier in `battle_state_core.Combatant.damage_attack` and `.damage_defense`. Shadow Attack is `1.2`, Shadow Defense is `0.83333331`. A non-Shadow stat uses `1`. | GM `pokemon[].tags` gates Shadow. [DamageCalculator.js][dmgsrc] and [`Pokemon.js` `getEffectiveStat`][pokesrc]. `test_transcribed_scalars_match_the_modules_that_consume_them` [source tests][source-tests] · `test_shadow_changes_damage_not_cmp_attack` [core tests][core-tests] |
| Damage window, PvP bonus and Mega+ | The window is `0.5` and the PvP bonus is `1.2999999523162841796875`. A Mega+ move uses `MEGA_BONUS[level − 1]`, with `1`, `1.10000002384185791015625`, `1.2000000476837158203125` and `1.2999999523162841796875` for Mega Levels 1 through 4 respectively. Ordinary moves use `1`. | GM `moves[].isMegaMove` gates the bonus. [`DamageCalculator.js` `DamageMultiplier`][dmgsrc] supplies the exact values mirrored in [pinned scalars][scalars]. `test_transcribed_scalars_match_the_modules_that_consume_them` and `test_nominal_mega_ratio_differs_at_a_floor_boundary_and_is_rejected` [source tests][source-tests] |
| Stage multiplier and update | For stage `b` and divisor `D`, `stage_multiplier(b) = (D + b) / D` when `b ≥ 0`, otherwise `D / (D − b)`. After a move effect, each stage is `clamp(old + delta, −cap, cap)`. `_effect_vectors` uses `buffsSelf` and `buffsOpponent` directly for `buffTarget: both` so a duplicate legacy `buffs` entry is counted once. Ordinary switches clear stages and carry HP and energy. | GM `settings.buffDivisor` and `settings.maxBuffStages` supply `D = 4` and `cap = 4` via [`gamemaster_settings.py`][settings]. Move vectors come from GM `buffs`, `buffTarget`, `buffsSelf`, `buffsOpponent`. `test_stage_cap_and_divisor_come_from_settings` [grounding tests][gm-tests] · `test_settings_match_party_size_and_stage_divisor` [source tests][source-tests] · `test_obstruct_applies_one_stage_to_each_target_not_double_self` [core tests][core-tests] · `test_voluntary_swap_preserves_energy_and_resets_stages` [team battle tests][team-tests] |
| Effect chance | `effect_probability` clamps `p = buffApplyChance` to `[0, 1]`. At `p = 1` the effect applies, and at `p = 0` it cannot. For `0 < p < 1` the core takes an explicit branch and `ordinary_team_battle._charge` applies the effect when a seeded uniform draw is below `p`. | GM `moves[].buffApplyChance`. `test_chance_effect_requires_explicit_branch` [core tests][core-tests] · `test_unseen_live_buff_roll_does_not_change_the_opening_decision` [planner tests][planner-tests] |
| Exhaustive duel chance model | `shield_duel._turn` applies `clamp(old + p × delta, −cap, cap)` when a charge resolves and sums simultaneous stage changes before clamping. Later damage uses the signed stage multiplier above with the fractional stage. This deterministic approximation is the planner forecast. Seeded exhaustive trajectories apply the entire stage vector when the execution roll is below the pinned chance. | GM `buffApplyChance`, buff vectors and `settings.maxBuffStages`. [Exhaustive duel][duel] · `test_charge_effect_uses_expected_stage` and `test_simultaneous_expected_effects_apply_after_both_hits` [duel tests][duel-tests] |
| Shield and hit | A shielded Charged Attack deals `1` HP and spends one shield. Unshielded damage uses the formula above. Damage reduces `HP` to `max(0, HP − damage)`. The attack's effects resolve after its damage, including when a shield is used. | [`Battle.js`][battlesrc] shield and damage rules. `test_shield_reduces_damage_to_one_but_effect_still_applies` [core tests][core-tests] |

## Energy and timing

| Calculation | Formula and code | Source and regression test |
| --- | --- | --- |
| Energy gained and spent | A completed Fast Attack sets `energy = min(100, energy + gain)`. A Charged Attack is affordable at `energy ≥ cost` and deducts `cost` when it resolves. `Combatant.with_energy_delta` clamps to `[0, 100]`. | GM `moves[].energyGain` and `.energy`. The 100 ceiling comes from [`Battle.js`][battlesrc]. `test_move_fields_round_trip_and_cooldown_matches_turns` [grounding tests][gm-tests] · `test_simultaneous_fast_moves_both_land_and_gain_energy` [core tests][core-tests] · `test_ordinary_damage_matches_transcribed_formula_for_every_ordinary_move` [source tests][source-tests] |
| First charge and Fast Attack phase | With gain `g`, starting energy `E`, cost `c` and Fast Attack length `f`, `charge_timing_windows` uses `n = max(0, ceil((c − E) / g))` completions, or `n × f` turns. After `k` uninterrupted completions, energy is `min(100, E + k × g)`. Opposing phase is `(initial phase + k × f) mod opponent fast turns`, with `opponent fast turns − phase` until its next completion. `shield_duel.make_fighter` uses zero starting energy and the cheapest equipped cost for its first-charge summary. | GM `energy`, `energyGain` and `turns`. [`Battle.js`][battlesrc] uses the same energy-to-completion calculation. `test_timing_identifies_energy_and_actual_phase_not_blanket_best_move` [strategy tests][strategy-tests] · [Timing diagnostics][strategy] |
| Two-charge energy cadence | With zero starting energy, the [team pressure audit][pressure] displays `ceil(2 × c / g) × f` turns of Fast Attacks to earn energy for two copies of the same charge. The diagnostic omits action turns and assumes energy is spent as needed to avoid overcapping. | GM `energy`, `energyGain` and `turns`. `test_pressure_cadence_and_guaranteed_debuff_annotated` [team pressure tests][pressure-tests] |
| Fast Attack duration | `cooldown = 500 × turns` ms in the GM. A Fast Attack started on turn `t` completes on `t + turns − 1` in ordinary play. Its pending countdown advances once per action turn. | GM `moves[].turns` and `.cooldown`, [`Battle.js` queued action timing][battlesrc]. `test_move_fields_round_trip_and_cooldown_matches_turns` [grounding tests][gm-tests] · `test_mutual_one_turn_lethal_fast_attacks_both_land_and_credit_energy` [turn order tests][turn-tests] |
| Charged Attack action and cooldown | In `ordinary_team_battle.run_battle` and `shield_duel._turn`, a charge resolves in one turn, before Fast Attacks due that turn. The next turn blocks new attacks and allows pending Fast Attacks to finish even when their original countdown had more time. This is independent of the charge's stored `turns`, for example Muddy Water's `2`. | [November 22 timing decision][turns] and [`Battle.js` action gate and cooldown reset][battlesrc]. `test_charged_cooldown_is_the_same_for_one_and_two_turn_move_entries` and `test_four_turn_fast_completes_in_the_post_charge_turn` [team battle tests][team-tests] |
| Charged Move Priority (CMP) | Higher underlying Attack goes first. A first-hit KO cancels the slower charge and its cost. Exact ties in the default native and exhaustive policies resolve both charges from the same pre-CMP stats. `battle_state_core.cmp_order` instead requires an explicit tie order when called directly. | [`Battle.js`][battlesrc] uses `stats.atk`. The exact-tie default follows the PvPoke model and awaits independent live verification. `test_first_cmp_ko_prevents_second_charge` [core tests][core-tests] · `test_mirror_cmp_both_charges_resolve` [duel planner tests][duel-planner-tests] · `test_exact_cmp_tie_is_mirrored` [planner tests][planner-tests] |
| Switch clock | The default proxy starts a voluntary switch lock at `90 = 45,000 / 500` turns. Each elapsed turn sets `remaining = max(0, remaining − 1)`. A normal quick swap uses one turn. An end-of-charge voluntary swap uses zero extra turns. Forced replacement uses zero turns and preserves the countdown. | [Official turn rules][official-turns] · [Switch clock assumptions][elapsed-doc] · `test_voluntary_swap_cost_and_post_charge_exception` [core tests][core-tests] · `test_forced_replacement_does_not_advance_turn` [turn order tests][turn-tests] |
| Opt-in elapsed time | In `elapsed_clock.ElapsedClockModel`, `elapsedMs = 500 + chargesResolved × extraMsPerCharge`; both switch clocks advance with `remainingMs = max(0, remainingMs − elapsedMs)`. A new voluntary lock starts at `45,000` ms. The compatibility display is `ceil(remainingMs / 500)` turns. A canceled CMP charge contributes no extra duration. | [Switch clock assumptions][elapsed-doc] record the official turn basis and the caller-supplied duration hypothesis. `test_clock_core_preserves_milliseconds_and_fails_closed`, `test_both_resolved_charges_advance_both_clocks` and `test_cmp_second_charge_cancelled_does_not_advance_time` [elapsed clock tests][elapsed-tests] |

## Form-specific extensions

| Calculation | Formula and code | Source and regression test |
| --- | --- | --- |
| Gulp Missile | `floor(0.15 × target maxHP) + 1` in `special_mechanics_state.CramorantHandler`. After Surf or Dive, Cramorant loads Arrokuda above half HP and Pikachu at or below half HP. Their retaliation applies `−1` Defense or `−2` Attack respectively. | GM `formChange` and `GULP_MISSILE_*` `power: 15`, `damageMethod: percentMaxHP`, and `buffs`. [`DamageCalculator.js` `percentMaxHP`][dmgsrc] · `test_cramorant_arms_by_hp_and_retaliates_even_if_fainting` [special mechanics tests][special-tests] |
| Disguise and Shield-form Fast Attacks | `MimikyuHandler` sets the first unshielded, non-instant incoming charge to `1` damage and replaces intact Disguise with a persistent native `−1` Defense stage. `AegislashHandler` returns `1` damage and `6` energy for Shield-form Fast Attacks. | GM Mimikyu `formChange.effect` and Busted `nativeStatBuffs`, GM Shield-form moves `power: 0` and `energyGain: 6`. `test_mimikyu_disguise_only_busts_on_unshielded_noninstant_charge` and `test_aegislash_shield_fast_and_transitions` [special mechanics tests][special-tests] |
| Aegislash and Minior form stats | `special_adapters.form_configuration` uses Blade level `ceil(L × 0.5) + 1` at 1,500 CP, or `ceil(L × 0.75)` at 2,500. Meteor uses `floor(2 × (47L / 25 + 1)) / 2` at 1,500, or `floor(2 × (73L / 50 + 26/25)) / 2` at 2,500. The uncapped conversion starts at `L`. Alternate levels are limited to 55 and step down to the cap in increments of 1 (Blade) or 0.5 (Meteor). The selected form supplies Attack and Defense and the entry build keeps its HP and energy. Meteor becomes Core after damage when `0 < 2 × HP < maxHP`. | GM `baseStats`, `levelFloor` and Minior `formChange.amount: 0.5`. [`Pokemon.js` `getFormStats`][pokesrc] supplies the conversion model. `test_aegislash_enters_in_shield_and_uses_form_specific_stats_and_fast` and `test_minior_starts_meteor_changes_strictly_below_half_and_stays_core_on_switch` cover the 1,500 CP paths and break threshold [dynamic entry tests][dynamic-tests] |
| Temporary Mega CP scaling | `experiments.modeled_stats` adds two effective levels for a supplied Super Max Mega in an allowed capped format, and zero in Master League. If a supplied Mega specimen exceeds an allowed cap it uses the highest legal half-level up to that effective level, preserving the specimen's original level and IVs. The capped conversion is a model. | [`rulesets.py`][rulesets] and [November 25 source review][review]. `test_high_level_mega_is_temporarily_scaled_without_raising_owner_level` [Mega ruleset tests][mega-tests] · `test_master_super_max_keeps_mega_plus_boost_without_bonus_battle_levels` [Mega profile tests][mega-profile-tests] |

[gm]: ../data/pvpoke/gamemaster.json
[review]: SOURCE_REVIEW_2026-11-25.md
[cpms]: ../data/reference/cpms_pvpoke.json
[catalog]: ../countercurrent/catalog.py
[core]: ../research_engine/battle_state_core.py
[duel]: ../countercurrent/shield_duel.py
[settings]: ../research_engine/gamemaster_settings.py
[scalars]: ../research_engine/pinned_pvpoke_scalars.py
[chart]: ../research_engine/type_chart.py
[strategy]: ../countercurrent/strategy_intelligence.py
[pressure]: ../countercurrent/team_pressure_audit.py
[rulesets]: ../countercurrent/rulesets.py
[pokesrc]: https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/pokemon/Pokemon.js
[dmgsrc]: https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/battle/DamageCalculator.js
[battlesrc]: https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/battle/Battle.js
[official-turns]: https://pokemongo.com/news/pvp-updates2026
[turns]: 2026_TURN_MECHANICS_PARITY.md
[elapsed-doc]: ELAPSED_SWITCH_CLOCK_2026-11-06.md
[source-tests]: ../research_engine/test_source_fact_chain.py
[catalog-tests]: ../tests/test_catalog.py
[iv-tests]: ../tests/test_iv_analysis.py
[gm-tests]: ../tests/test_gamemaster_grounding.py
[core-tests]: ../research_engine/test_battle_state_core.py
[duel-tests]: ../tests/test_shield_duel.py
[duel-planner-tests]: ../tests/test_charge_planner.py
[strategy-tests]: ../tests/test_strategy_intelligence.py
[pressure-tests]: ../tests/test_team_pressure_audit.py
[turn-tests]: ../research_engine/test_2026_turn_order_evidence.py
[team-tests]: ../research_engine/test_ordinary_team_battle.py
[planner-tests]: ../research_engine/test_whole_battle_charge_planner.py
[elapsed-tests]: ../research_engine/test_elapsed_clock.py
[special-tests]: ../research_engine/test_special_mechanics_state.py
[dynamic-tests]: ../tests/test_dynamic_form_entries.py
[mega-tests]: ../tests/test_mega_rulesets.py
[mega-profile-tests]: ../tests/test_mega_profile_coverage.py
