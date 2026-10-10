# Countercurrent searchable mechanical traits — taxonomy v1

## Design decision

**A Pokémon species/form is NOT one strategic role.** Separate:

1. **Species/form traits**, invariant to equipped moves: defensive typing,
   source-form flags, and explicitly labeled *reference-IV* stat thresholds.
2. **Exact moveset traits**, evaluated on the exact species/form + one selected
   Fast Attack + one or two Charged Attacks. Changing *any* selected move can
   add/remove tags, without changing the species tags.
3. **Scenario/team/policy traits**, which are NOT automatically assigned until
   an independently validated 2026 full-battle evaluator and human meta
   distribution exist. A Pokémon is not intrinsically a "safe switch",
   "anti-meta", "closer", "counter-lure", or "reliable CMP winner".

Tags are **binary predicates over transparent source facts**, never overall
Pokémon quality, personal ownership, team-win percentages, or PvPoke rank.
The label "helpful" is an affordance and "risk" is a potential failure mode,
**not a statement that the Pokémon wins or loses**. Some are "tradeoff"
rather than unconditionally positive or negative.

Do not suppress candidates because their PvPoke ranking exceeds 100, their
popularity is low, they are not listed in an owner roster, or their source
release flag is false. Source-unreleased/special entries are visible as
**unverified**, not presented as currently legal.

## Trait taxonomy (implemented)

The command below lists the literal definitions, threshold values and
polarity of each supported factual trait:

~~~bash
python -m countercurrent.trait_index --definitions
~~~

| Layer | Examples (all exact predicates) | Interpretation |
|---|---|---|
| **Defensive typing** | weak_to_fire, double_weak_to_grass, resists_ghost, deep_resists_fighting | Generated for every one of 18 attacking types, from mono/dual species typing; source types don't depend on moves |
| **Form/rules** | shadow_form, mega_form, source_unreleased, form_change_route, extra_charged_route, needs_mechanics_review | Source metadata; legality and special mechanics require independent verification |
| **Reference stat structure** | reference_gl_bulk_ge_20000, reference_gl_bulk_below_14000, reference_gl_attack_ge_125, reference_gl_hp_ge_160 | Published 1,500-CP IV/level build only, *never* a universal statement about all actual IVs |
| **Fast-move timing** | fast_one_turn, fast_four_plus_turns, fast_five_turns, fast_ept_ge_4, fast_dpt_below_2 | Selected Fast Attack raw duration, energy and base damage per turn |
| **Charged-move timing** | first_charge_le_8_turns, first_charge_le_10_turns, first_charge_ge_16_turns, charge_cost_le_35, charge_cost_le_45 | First-attack Fast Attack time, not a claim about CMP, actual Charged Attack queues or switch cooldown |
| **Move threat and bait geometry** | charge_power_ge_90, high_power_charge_le_45_energy, bait_nuke_energy_gap_10 | Raw source base power and energy geometry; bait success is unknown |
| **Type offense** | fast_move_stab, charged_move_stab, three_plus_attack_types, two_charged_types, only_one_attack_type | Selected move types, not realistic opponent coverage success |
| **Stat-stage mechanics** | guaranteed_opponent_attack_drop, guaranteed_opponent_defense_drop, guaranteed_self_attack_boost, guaranteed_self_defense_boost, guaranteed_self_attack_drop, guaranteed_self_defense_drop, chance_based_stage_effect | Actual tagged move effect vectors and odds; strategic effect requires a complete sequence |
| **Accessibility / mechanics risks** | elite_source_move, legacy_source_move, nonordinary_move, selected_fast_unusable | Source flags and known nonstandard routes; no assertion Elite TM currently grants a move |
| **Hypothetical type breadth** | neutral_against_90pct_type_profiles, walled_by_25pct_type_profiles | Geometry over all 171 mono/dual type combinations, **not** a claim about actual Great League opponent frequencies |

The "species" and "moveset" categories are intentionally compatible:
species tags can prune a species search by resistances, while a source-
moveset query can then find pressure/move effects *within* those species.

All source-declared 1-charge and 2-charge slots are eligible for querying.
A 1-charge entry is a source-loadout hypothesis, not a recommended finished
GBL build. Special movesets remain **discoverable and flagged** rather than
being silently treated as normal simulator candidates.

### Intentional omissions requiring more evidence

Future scenario tags should include:

- **Roles:** safe switch, lead pressure, reliable closer, pivot, sacrificial
  energy sink, bank-energy finisher, catch absorber, bait-resistant anchor.
- **Team combination:** lure fit, ABB/ABA alignment, double shared weakness,
  backup Fire/Ground/Fairy/Water answers, role compression, shield economy,
  valuable type redundancy, core-breaking across *both* opponent members.
- **Battle execution:** CMP reliability with realistic IVs, fast-move
  desynchronization, switch-clock timing, farm opportunity, stored-energy
  hazard, guaranteed debuff payoff with follow-up damage, lock-in risk.
- **Distribution and human behavior:** dated Elo/format meta prevalence,
  probable unseen third/backline with uncertainty, shield/catch usage,
  undercharge and counter-switch behavior, held-out robustness and
  archetype-conditioned performance.

These are listed under context traits with status
"needs_full_team_or_human_evidence". We should **not** label a Pokémon as a
"safe switch" just because it has many resistances or cheap moves.

## Search now

Write a local JSON file, with exactly the matching source identifiers.

**Species/form trait search**: identify every source form that resists Ghost
and has reference-GL bulk above the stated threshold:

~~~json
{
  "mode": "species",
  "require_species_traits": ["resists_ghost", "reference_gl_bulk_ge_20000"],
  "limit": 30
}
~~~

**Moveset trait search**: identify exact source movesets that reach their
first charge in 10 or fewer PvP turns, inflict a guaranteed opposing Attack
debuff, and avoid a guaranteed self-Defense drop:

~~~json
{
  "mode": "loadout",
  "charged_slots": 2,
  "require_loadout_traits": [
    "first_charge_le_10_turns",
    "guaranteed_opponent_attack_drop"
  ],
  "exclude_loadout_traits": ["guaranteed_self_defense_drop"],
  "limit": 30
}
~~~

**Search one Pokémon's alternative movesets**:

~~~json
{
  "mode": "loadout",
  "species_id": "electrode_hisuian",
  "charged_slots": 2,
  "require_loadout_traits": ["first_charge_le_10_turns"],
  "limit": 50
}
~~~

Run:

~~~bash
python -m countercurrent.trait_index --request /your/private/trait-query.json
~~~

Every moveset hit includes the selected Fast Attack and selected one/two
Charged Attacks, plus **its own traits**, **its species traits**, and
selected numeric metrics. Thus the species can have different classifications
for different loadouts, such as:

- Hisuian Electrode with **Wild Charge** carries
  "guaranteed_self_defense_drop"; another two-Charged-Attack configuration
  without Wild Charge does not.
- Cradily with **Rock Tomb** carries "guaranteed_opponent_attack_drop";
  the same Cradily replacing that move with Rock Slide does not.
- Dunsparce with **Bite** reaches Drill Run earlier in raw turns than with
  Rollout, despite identical charged slots and defensive typing.
- A Feraligatr configuration containing **Hydro Cannon** receives
  "elite_source_move", while a configuration without it does not.
  This is *not* an assertion about a specific owned Feraligatr's move.

### Finding close mechanical alternatives, not just exact matches

You can explicitly allow a small number of **missing requested traits**, so
an imperfect but mechanically related moveset is still discoverable. For
example, find Dunsparce loadouts with >=4 Fast Attack energy/turn **and**
a one-turn Fast Attack, but also include loadouts that miss one of those
two requirements:

~~~json
{
  "mode": "loadout",
  "species_id": "dunsparce",
  "charged_slots": 2,
  "require_loadout_traits": ["fast_ept_ge_4", "fast_one_turn"],
  "max_missing_loadout_traits": 1,
  "limit": 30
}
~~~

The output explicitly states "matched_requested_loadout_traits" and
"missing_requested_loadout_traits" **for each exact moveset**. Species
near-matches work analogously with "max_missing_species_traits". Exclusions
are never relaxed. The query always remains lexical, not a new strategic
ranking; these are **trait-similar alternatives**, not evidence of equivalent
battle performance.

### Pagination and coverage

Search results are ordered **lexically** by source species ID, fast move ID
and the selected charged move IDs—not by rating, usage or strength.

At most 200 results per page are emitted. If more hits exist, the response
gives "has_more_matching_results" and "next_cursor". Copy the exact
"canonical_source_sha256" into "expected_source_sha256" **and**
"query_sha256" into "expected_query_sha256" before paging. The cursor is
bound to the **normalized complete filter query** (page size may change).
A changed source or changed query is rejected rather than silently omitting
previous results. These SHA fingerprints protect against accidental changes;
they are not authentication signatures.
No apparent page is called complete when further results remain.
The full source species/form count is always reported as an audit anchor.

Very broad searches can include **hundreds of thousands of source loadouts**
(Smeargle is a notable example). To prevent one app/CLI search from silently
running without a predictable compute budget, each page evaluates at most
10,000 loadouts by default. You can set "max_evaluated_loadouts" from 1 to
100,000. When this budget is hit:

- "scan_budget_exhausted" is true;
- "has_more_matching_results" is **null/unknown**, never falsely "false";
- "next_cursor" advances past the last actually inspected source loadout
  **even when this page yielded zero matches**;
- "query_exhausted_on_this_page" is false.

Copy both original source/query fingerprints and the continuation cursor
to resume. You may change the budget or page size without changing the
logical query fingerprint. No popularity-based candidate exclusions occur.
A computationally bounded partial search must never be described as a
complete empty search or a strategic ranking.

Queries use the *full* pinned source inventory, including Smeargle's enormous
move pool; they are **lazy** so a narrow search does not materialize a million
records. Queries with no filter can be paged. No arbitrary top-100 cutoff.

### Limits that matter

- The current pinned PvPoke snapshot is not a complete independently
  verified Niantic live roster/move database. Missing upstream content remains
  a source-coverage gap; our system cannot invent it.
- Reference-IV stat predicates are reference-build specific.
- Base power and unweighted typing do not establish actual KO breakpoints,
  matchup viability, shields, debuff payoff or a team role.
- Source Elite/legacy/released flags are not evidence of current TM
  availability or legal cup access.
- Third Mega Charged Attack slots and dynamic exceptions are not silently
  treated as ordinary, validated gameplay options.
- Trait faceting **narrows discovery**. It does not replace later ranking by
  independently validated complete 3v3 outcomes or hidden-meta sensitivity.
  Strong off-meta Pokémon can remain viable even without a requested trait.
