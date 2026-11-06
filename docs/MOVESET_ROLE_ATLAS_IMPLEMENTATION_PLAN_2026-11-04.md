# Exact-Moveset Role Atlas — Countercurrent implementation plan

**November 5 plan review:** use [CURRENT_PLAN](CURRENT_PLAN.md) for sequencing.
The proposed module split below is architectural, not a request to create a
second atlas. Factual storage is implemented in `countercurrent/loadout_atlas.py`
using `catalog.py`/`trait_index.py`; `experiments.py` and the saved runner consume
its complete pool. Contextual roles and stronger joint search remain unfinished.
Respect per-form charged-slot/acquisition constraints; one/two-slot enumeration
does not authorize two attacks on Smeargle. Historical access is assigned through
[the objective-data packet](OBJECTIVE_DATA_COMPLETION_HANDOFF.md). Cradily is a
regression example, not a mandatory species to start with.

**Status (November 5):** persistent factual indexing and native joint-team pool
integration implemented; contextual role evaluation and improved role-directed
search remain unfinished. See [implementation checkpoint](LOADOUT_ATLAS_2026-11-05.md).
**Plan date:** November 4, 2026.
**Tracked by:** [#115](https://github.com/Aeacb-1227/countercurrent/issues/115), under strategic milestone [#33](https://github.com/Aeacb-1227/countercurrent/issues/33). Coordinate with [Practical GBL Engine Plan](PRACTICAL_GBL_ENGINE_PLAN_2026-11-04.md) and mechanics parity [#29](https://github.com/Aeacb-1227/countercurrent/issues/29).

## User objective and definition of done

Build teams **from exact Pokémon moveset capabilities and required tactical roles**, not by copying recommended PvPoke equipment or inserting unusual species for novelty. An underused species/moveset is valuable only if, for the user's predicted opponents and practical execution, it produces an independently testable gain (more robust matchups, opponent-counterplay constraints, improved shield/energy economy, safer alignment, useful surprise *backed by measurable consequence*).

Enumerate every **source-declared** species/form × eligible Fast Attack × one/two ordinary Charged Attack combinations, with all genuine equipment choices kept separate from selectable charged-attack *usage strategies* and additional dynamic/Mega Charged Attacks. Every known source combination gets a stable identity and a disposition even when it cannot be fully simulated. Do not confuse source enumeration with certified current availability, collection ownership, or exhaustive full-team search. Preserve separate visibility of one-charge unfinished builds; prefer two-charge builds for full-equipment competitive discovery. Special acquisition cases (e.g. Smeargle), form changes (e.g. Mimikyu/Morpeko), and one-Mega-per-team or Mega-specific extra attacks require their own explicit source/mechanics contracts.

For a known finite source form with F unique Fast Attacks and C unique ordinary Charged Attacks, count F × (C + C(C−1)/2) source slot combinations (both one- and two-charge), deduplicating reversed charged pairs. Zero-slot cases remain in the census. Additional state-derived abilities are documented and simulated separately, not appended as an invented third selectable equipment slot.

**Cradily/Rock Tomb vs Rock Slide is the canonical failure test:** neither a lower energy cost nor a non-meta move is a sufficient recommendation. The atlas must quantify the conditional payoff of an opponent Attack reduction, possible switch-outs, remaining HP, access to a follow-up charge, energy timing and shield response using identical comparison scenarios. The model should be able to find cases favoring Rock Tomb, cases favoring Rock Slide, and cases where the difference is uncertain or strategically irrelevant, without looking up PvPoke's recommended set.

## Primary product contract: team-first, with S6P3 as a future extension

**The product is a full-team optimizer, not an individual-Pokémon or standalone moveset recommender.** The all-moveset database is internal infrastructure that makes team search comprehensive and efficient.

**Current GBL/bring-three scope:** Given a league/cup, mechanics/ruleset version, date, rating band, recorded public opposing full teams and recurring two-Pokémon cores (including eligible archives from the same mechanics era), and optional separately labeled private battle logs, **jointly select all three species/forms, each Fast and both Charged Attacks, their order, and the game-plan/policy**. A changed move on one Pokémon can change the optimal other two Pokémon, their movesets, and their order; do not lock a species in place unless the user requests it. Rank complete triples by modeled performance across *opposing teams and core combinations*, uncertainty-aware frequency weighting, realistic human responses and adversarial counterplay, with a separate held-out evaluation. The output must give the actual three equipped builds/order and reasons why the entire team works better than its tested alternatives; a claim that “Cradily's best moveset is X” alone is not a valid answer.

**Future S6P3 (Show 6, Pick 3) scope:** When this format is added, jointly optimize the **six-member roster and all six exact movesets**, *plus a three-member selection/order strategy* conditional on the opponent's six revealed Pokémon. Evaluate **roster-versus-roster** play: predicted opponent selection choices, counter-pick and bluff incentives, flexibility across multiple opposing compositions, the value of optional picks, and worst-case three-versus-three subsets. The winner is not necessarily the roster with the six individually best builds, or six copies of one strong three-member core. An S6P3 candidate comprises (six distinct legal members and equipment, a show-six-to-pick-three policy, and playable battle strategies for resulting triples); scored outcomes are complete selected-three battles under uncertain opponent selection, not six-on-six simultaneous battles. Format-specific rules determine whether a member's equipment can change between rounds; do not assume it can.

**Architecture boundary:** Preserve reusable per-loadout factual traits and contextual full-team evaluation; make roster size, bring size, reveal information, team-selection timing, opponent selection behavior, and legal formats explicit ruleset inputs. The current three-member engine must remain intact when S6P3 is implemented. Build/validate joint three-member optimization *first*; add S6P3 as a separately benchmarked subsequent milestone, not an impediment to the current goal.

**Off-meta preference:** A rarely used species or move receives no performance points merely for unfamiliarity. A nonstandard combination deserves recommendation only if it improves the **whole team's** measured prospects, flexibility or robustness against credible opposing lines, including strong opponents who do not panic.

## Advanced play requirement: credible threats plus switch-clock synchronization

Tracked as critical mechanics/strategy work in [#119](https://github.com/Aeacb-1227/countercurrent/issues/119), dependent on validation with [turn mechanics #29](https://github.com/Aeacb-1227/countercurrent/issues/29). **Not yet a verified capability.**

At competitive rating bands, opponents often read common move pools, energy and obvious baits. Optimize for *consequential* decisions, not raw energy-per-second or a fictitious willingness to shield. A setup needs at least one of: a genuinely threatening reachable nuke with a cheaper move whose no-shield outcome is still useful; direct immediate damage; guaranteed/probabilistic stat pressure that matters under likely switches; or a **battle-clock alignment line** that realizes a throw-and-switch/catch/energy-bank window even against strong defense. A rare move is not a bluff multiplier by itself. Explicitly compare opponents who shield, call, hold, swap and counter-swap.

The **45-second switch clock is real elapsed time** and continues through Charged Attack minigames and animations. It is **not** the same as the 90 ordinary PvP turns that `research_engine/ordinary_team_battle.py` decrements, one per simulated turn. The simulator currently advances only one 0.5-second turn for a Charged Attack sequence; until a separately validated time model is in place, derived switch-clock expiration windows and post-throw escape opportunities cannot be ranked as accurate. The 2026 engine also has next-turn charge initiation, swap-before-damage ordering, one-turn quick swaps and zero-turn end-of-charge swaps; keep these distinct, with provenance and exact patch rules. Verify exact animation durations and clock behavior via independent trace/footage before assigning tactical outcome utility.

Joint team evaluation must search **turn-aware throw timing × opponent Fast Attack duration × both switch clocks × revealed/possible moves × shield/energy state × partner order and moves**. Evaluate the option to throw at a useful fast-move boundary, let the clock reach readiness through charge animation, and swap immediately after the Charged Attack; also the option of banking, delaying, calling a bait or catching an opponent nuke. Treat losing CMP, being locked into the wrong bench member, missing a 1-turn window, and bait failure as first-class outcomes. Penalize tight execution reliance and claims based on unvalidated opponent shield probabilities. Compare complete teams under common real-time and observable-state benchmarks, with independent human decision evidence and adversarial counters.

## Existing work to extend (not duplicate)

| Existing module/document | Works today | What's still missing |
|---|---|---|
| `countercurrent/candidate_universe.py`, `catalog.py`, `precomputation_contracts.py` | Complete **counts** and source-declared move combinations; explicit plans for IV/level work | Persisted, versioned all-loadout dataset with computation/coverage manifests and legal/modelable dispositions |
| `trait_index.py`, `docs/TRAIT_TAXONOMY.md` | Paged exact-loadout factual source traits, stage-effect tags, typing, cost, fast cadence; complete source scans with fingerprinted pagination | Durable index, typed magnitudes and contextual matchup/role evaluations. Static attack-debuff tag does not say how helpful it is |
| `loadout_tradeoffs.py` | Mechanical factual comparison of two exact loadouts | **Paired tactical outcomes** and context-conditional move-set opportunity cost |
| `source_distinctiveness.py` | Source typing/loadout overlap | Actual public team frequency and causal performance of a niche role |
| `strategy_space.py` | Move-use subsets/shield-phase commitments, separate from equipment; Mega extra moves | Decision-conditional, state-aware move selection (not a fixed one-move-for-all-opponents answer) |
| `experiments.py`, `adaptive_search.py`, `search_proposals.py` | Full-3v3 battle runs, finite review/scenario policies, bounded mutations/order search | Role-directed retrieval and quota-based exploration of **all** exact source move families; meaningful move-specific counterfactual selection, opponent-aware role composition, and quantitative recall |
| `evidence_vault.py`, `observations.py`, `public_meta_intake.py` and current evidence workflow | Distinguishes some public/private battle observations and provenance | Versioned same-format/time/patch cohort rollups and confidence-aware role context; no tuning on final holdout |

The source catalog can supply mechanics facts; **PvPoke rank and recommended equipment are never a candidate filter, objective, or tactical truth**. A pinned third-party source is still not independent live-game mechanics validation.

## Architecture: five linked layers

### 1. Exhaustive versioned move inventory (`loadout_atlas/source.py`)

- Generate canonical `loadout_id = hash(source SHA, species/form ID, selected fast ID, sorted unique one/two charged IDs, equipment access route)`. Keep form-specific typing, shadow status, source release flag, level floor and CP/cup constraints distinct. Do not merge regular and Shadow builds.
- Record `source_declared`, `ruleset_admitted`, `live_legal_verified`, `current_move_obtainability_verified`, `mechanics_modelable`, and error/review reasons **independently**. Unknown never becomes zero, false, forbidden, or a model win by default.
- Include explicit status for Mega Levels 1, 2, 3 and 4 and the ruleset's one-Mega restriction where relevant; source extra Charged Attacks are resolved by `modeled_member` rather than counted as ordinary selection. Regression-test all supported Mega Levels 1–4, no implicit default-3 omission.
- Enumerate all ordinary one/two-charge variants (including low-popularity, unreleased source rows for research) with deterministic stable sort and restartable cursors. Smeargle/copied-move acquisition must be separately marked: only claim complete coverage relative to defined acquisition data.
- Produce a **coverage manifest**: by species/form, enumerated, computed, unsupported, ineligible, failed, not-yet-profiled; exact total source census parity. Never call a truncated page exhaustive.

### 2. Mechanical feature warehouse (`loadout_atlas/features.py`)

For each exact loadout, compute inexpensive deterministic facts *once* per pinned source/mechanics/ruleset hash, reusing `trait_index` and `battle_state_core`:
- Defenses: all 18 incoming attack types, double-weakness, resistances, shadow/Mega/form-specific multipliers, reference and chosen IV/CP/HP bulk.
- Fast attack: exact duration, power, STAB, energy per completed fast, turns to each individual charge and two/three consecutive throws, 100-energy cap/waste, whether the 2026 next-turn resolution introduces exposure.
- Charged attacks: type, cost, effective power and resisted targets, guaranteed/probabilistic stage vectors, target, chance, self-debuffs, extra attacks and legality/access. For stage changes, store magnitude/chance/target; do not reduce Rock Tomb and Rock Slide to base power per energy.
- Geometry: move-type threat against every mono/dual type profile, cost/cadence tradeoff, breadth, neutral/resisted coverage and shared weaknesses. Label uniform type profiles **synthetic**, not population frequency.
- Source access: Elite/legacy/event routes and confidence; do not recommend spending scarce TMs without separately checking obtainability.

Factual output should be structured (SQLite or Parquet for bulk, portable JSON/JSONL export for UI/tests) with a versioned schema and incremental delta updater. Expose mechanical facts even for an unmodelable special form, but mark its contextual strategy as unknown.

### 3. Contextual role profiles (`loadout_atlas/roles.py`)

Roles are **scored against a named scenario, not assigned universally to a species**. Store reasoned intervals and provenance per exact loadout across scenario slices:
- **Lead:** opening pressure, losing-lead escape options, two-shield and first-charge timeline, safe-banking opportunities.
- **Pivot/safe switch:** switch-lock survival, forced shield expenditure, poor counter-switch resilience, coverage on likely incoming counters.
- **Closer:** performance at 0/1 shields, stored energy, late switch-clock state and realistic fast-move finishing.
- **Anti-core / breaker:** can solve both members of a specified *opposing core* without needing impossible alignment or unavailable hidden knowledge.
- **Defensive glue / lure:** protected teammates' weaknesses, double shared vulnerabilities, backup Fire/Ground/Ghost/Fairy/Water/Grass routes, whether inducing a switch actually improves the team's subsequent alignment.
- **Move-specific strategic leverage:** expected pressure before dying, charged debuff value **when the target stays**, damage avoided in follow-up turns, boost/debuff randomness, energy and shield swing, cost of a bait, self-debuff risk and overfarm hazards.
- **Volatility/execution:** dependence on CMP, risky fast-move timing, bait/shield guesses, opponent counterplay and weak / strong player policy choices.

These are *functions* `role_profile(loadout, context, own_policy, opponent_policy, initial_state)`. Some can use cheap one-member probes as an accelerator; **final role claims require complete three-member context**, with all unrevealed opponent information excluded from player action decisions. Carry separate status values `mechanical_fact`, `model_hypothesis`, `externally_calibrated`, `unsupported`, never an unlabeled confidence score.

Run **paired counterfactuals** where only the target move differs: same species, IV, partners, order, opponent identities/hidden-state generator, observable decision policy, shields/energy and RNG/CMP branches. Detect a real gain/loss in full-3v3 utility and in tempo/stage/shield consequences. Include decisions where an opponent may switch to clear debuffs, where shielding still interacts with stage changes, and where Rock Slide's five-energy saving crosses a critical charge deadline. Those outcomes must be generated by the engine, not asserted.

### 4. Role-driven composition and search (`loadout_atlas/team_search.py`)

User queries specify needs, e.g. **“strong pressure lead + Ground answer + Ghost/Fairy coverage + debuff lever, low hard-loss risk; optional off-meta emphasis.”**

1. Retrieve **complete source-declared loadouts** satisfying useful affordances; no PvPoke default or popularity limit. Search by species/form and *exact* moves, preserving alternate fast attacks and charged pairs.
2. Maintain a diverse, non-dominated shortlist **per intended role, typing, move-effect family, and species**; retain nonstandard builds that offer a meaningful axis such as guaranteed attack reduction. A cheap proxy may *prioritize evaluation* but cannot permanently prune untested builds or call them inferior. Log coverage limits and restoration path.
3. Compose lead/pivot/closer as exact loadouts, checking team-wide vulnerabilities, coverage redundancy, role compression, switching and opponent cores. Allow varied order, partners, charge-use strategies and relevant IV/Mega profiles rather than freezing two teammates.
4. Run common-policy, common-opponent, common-seed full-3v3 comparison across diverse opponent styles and both CMP branches. Explore opponent-counterstrategy and switch/reveal uncertainty; preserve poor and unknown scenarios rather than manufacturing a universal win rate.
5. For each finalist, rerun single-change ablations: *remove niche species*, *switch fast move*, *replace charged move*, *reorder*, *change role/partner*. Record whether the unusual choice **improves actual modeled opportunity**, and what opponents punish it.
6. Keep a coverage ledger: every loadout cheap-screened, number of full-team candidates selected by strata, skipped/unsupported combinations, attempted searches, best objective, measured small-pool regret. Do not pretend the full Cartesian product of all three-Pokémon moveset teams has been exhausted.

**Ranking gate:** first satisfy feasibility and minimum robustness, then improve measured matchup performance under multiple opponent styles with variance/counterplay penalties. Novelty is at most a preference among otherwise strategically credible options; it is never itself added as a positive win-rate proxy. An underused species must have a *reason* beyond being surprising. Limit personal possession/cost to a separate final overlay, not a global discovery filter.

### 5. Observed opponents and explanations (`loadout_atlas/evidence.py` + UI)

- Build **two separately identified** cohorts: public externally reported opponents (BattleFlow, PokeSHIORI and dated source archives when legally accessible), and permissioned personal battle logs. Do not treat the owner's losses as an opponent win-rate sample or scrape unpermitted data.
- Include exact cup, format, season/ruleset and move-balance fingerprint, date/range, source, rating band if known, sample count, unknown teams and forms, lead/backline observation, confidence and repeated reporter adjustment. Keep earlier *same mechanics/same cup* evidence relevant; downweight by age if justified, and cut/reset on real patch/cup mechanic changes rather than arbitrary midnight windows. Distinguish a shift from sample variance.
- Fit or stress-test plausible human shield, bank, bait, counter-switch and overfarm behavior only to available observable data, not imaginary strategy labels. Simulated max-response opponents and evidence-calibrated likelihoods are separate outputs.
- Explanations answer: **“why exact move A over B for this team and opponent distribution?”** Provide counterfactual gains/losses, affected opponents, strongest counterplay, cheapest win-condition plan, unavailable data and forecast reliability. Include mobile-friendly query/compare panels and a reproducible report.

## Storage / retrieval contract (illustrative, no fabricated results)

```json
{
  "schema_version": 1,
  "source_sha256": "<pinned GM fingerprint>",
  "mechanics_sha256": "<engine fingerprint>",
  "ruleset_id": "mega_great_1500_v1",
  "loadout": {
    "species_id": "cradily",
    "fast_move": "ACID",
    "charged_moves": ["GRASS_KNOT", "ROCK_TOMB"]
  },
  "source_coverage": {
    "enumerated": true,
    "ruleset_admitted": null,
    "move_obtainability_verified": false,
    "mechanics_modelable": null,
    "unsupported_reasons": []
  },
  "factual_traits": {
    "guaranteed_opponent_attack_drop": true
  },
  "role_profiles": [
    {
      "context_id": "<dated opponent cohort, policies and game-state family>",
      "role": "debuff_pivot",
      "status": "not_yet_evaluated",
      "utility_bounds": null,
      "counterfactual_baseline_id": "<exact alternate loadout ID>"
    }
  ]
}
```

Actual code should use canonical references and one-to-many tables rather than duplicating all row-level source facts for every contextual probe. No example figure above asserts measured effectiveness.

## Phased delivery (each phase independently testable)

**P0 — Source and regression audit.** Freeze current main; inspect `trait_index`, `candidate_universe`, `strategy_space`, supported dynamic mechanics and optimizer candidate counts. Add *red tests* for the exact Rock Tomb/Rock Slide counterfactual and every source declared combo. Investigate source/model mismatches before writing a role scorer. Publish source inventory, unsupported roster and boundaries.

**P1 — Persist the complete move atlas.** Materialize all current source loadouts, deterministic IDs and factual traits; per-form work ledger, source-change invalidation, resumable incremental build, query by moves/effects/typing and byte-stable outputs. Verify `enumerated + unsupported/unavailable` coverage equals source census. Separate one-charge and two-charge and Mega extra attacks correctly. No team rankings in this phase.

**P2 — Prove move-specific value.** Implement scenario role vectors, 0/1/2 shield and initial-energy slices, staged attack debuff value, source-model precision and paired outcomes for same-Pokémon alternative fast/charged attacks. Make Rock Tomb vs Rock Slide a mechanistic regression, including beneficial/harmful/neutral branches. Label all estimates hypothetical until independent parity.

**P3 — Joint full-team optimization.** Use the atlas as a search index, not as a separately ranked list of individual Pokémon. Connect it to `adaptive_search` / `search_proposals` to **co-optimize three species, all three exact movesets, their order and tactical policies** against recorded opposing full teams and recurring cores. Changing a member must reopen the other two movesets/roles and vice versa. Include team-wide type/role complementarities, diverse source coverage, explicit budgets, adversarial scenarios, and paired moveset/partner/order ablations. Benchmark exhaustive small-pool best **full team** recall and score regret; do not present rarity as a win.

**P4 — Actual same-cup evidence and prospective evaluation.** Import de-duplicated dated global/public data plus private logs separately. Define stable patch windows and age/rating weighting. Freeze finalists and opponent mixtures before temporally held-out evaluation; include real ladder feedback, with uncertainty and human action-coding limitations.

**P5 — Full-team answer and phone UI.** Default to recommending **ranked complete three-Pokémon teams** with exact species, equipment, order, a playable plan, and contrasts against alternative entire teams and movesets. Display relevant opposing cores and confidence, actual versus hypothetical evidence, legality and resource overlay. Individual-moveset queries are optional diagnostics, not the recommendation workflow.

**P6 (future) — Show 6, Pick 3.** Add a ruleset-aware joint six-member roster search, selection-strategy model, opposing-six observation/belief model, and complete three-member battle evaluator for every proposed selection. Test both strong/adversarial opposing selection and statistically supported human selection hypotheses. Require small-roster exhaustive benchmarks, non-omniscient selection, no opponent-secret-information leakage, source legality and move-access checks, opponent six-to-three uncertainty, explicit search coverage, and paired ablations of a roster slot or the selection policy. S6P3 is **not implemented by this plan alone** and is sequenced after P0–P5 establish trustworthy three-member optimization.

## Acceptance criteria (mandatory)

1. A full source census reports no unexplained missing form or selected moveset. Pagination/restart yields the exact same set as an independent combinatorial count; one-charge variants never displace two-charge variants; charged-move permutation does not duplicate a build.
2. Data freshness is keyed to source + battle-mechanics + ruleset versions. Exact changed moves are invalidated and recomputed; incomplete work stays visible.
3. 100% of modelable source-loadout rows have factual profiles; special mechanics and unverified current legality have explicit non-modelable or uncertain status, not a silent exclusion.
4. For Cradily, **both** Rock Tomb and Rock Slide are separately evaluated, including an adversarial switch that negates sustained debuff value and a timing case benefiting Rock Slide. Test identifies cases where Rock Tomb provides future damage avoided; no proof-free universal winner. Analogous tests for self-debuff, shield baiting, stat boosts, Mega third attacks and special forms.
5. No source can substitute an external ranking/default kit. Tests inject a nondefault move that improves a specified scenario; it must be retrievable and eligible for team search regardless of popularity or owner roster.
6. Baselines and holdouts are honest: matched seeds/teams/opponents, no leak of hidden team/energy or future moves, no on-holdout retuning, no opponent-date mixup, unknown treated as unknown. Public vs private counts never conflated.
7. Every recommended **three-member team** includes complete exact movesets/order, source access/legality caveats, full-team synergy and opponent-core rationale, and at least one *tested* alternative team's or moveset's differential. Individual species/loadout scoring cannot substitute for joint-team comparison. “Rare” alone must never appear as the reason a team outranks another.
8. All current core, research, dashboard syntax/JS, saved-workspace and offline tests pass on the merged current-main tree. New regression/benchmark suites demonstrate no material degraded search recall or new failure from workload/memory limits.
9. No full-source or full-league `perfect` claim without independent mechanics validation and live behavior calibration. Unknown mechanics or data gaps keep strategic certainty gated.

## Implementation operating rules

- Keep this feature behind an opt-in experimental entry point until verified; preserve existing CLI/API and private Library log isolation.
- Use bounded processing with resumable work and persistence, not huge single-run Cartesian products; explain exact source, workload, memory, cache hit and scenario budgets.
- Preserve existing `trait_index` and `catalog` API contracts. New materialized tables are *consumers* of those facts, not a second source of truth.
- Make source legality, personal ownership and human-policy priors explicit toggles, never conflated with build strength.
- Every phase gets its own PR and green exact-head CI before merge. Keep an evidence report tracking factual coverage, model coverage and practical team success separately.

**Outcome expected:** Countercurrent should be able to discover a strange-looking but genuinely superior move or Pokémon *because it fixes a concrete opponent/team problem*, and explain the counterfactual reason. It should equally be comfortable rejecting a rare set as strategically worse.
