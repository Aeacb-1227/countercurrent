# Practical GBL Team Intelligence: implementation and validation plan

**November 5 review:** [CURRENT_PLAN](CURRENT_PLAN.md) controls active work order
and [the data handoff](OBJECTIVE_DATA_COMPLETION_HANDOFF.md) controls objective
collection. Strategic software can advance alongside evidence collection, while
accuracy/ranking claims remain gated. Preserve the detailed acceptance below.
The factual atlas, dynamic entry routes and Mega Levels 1–4 are implemented in
#118/#117/#116 respectively; do not rebuild those foundations.

**Status:** adopted work plan, not a claim that these capabilities are implemented.
**Audit date:** 2026-11-04. **Main baseline:** `a15760fd2e4dae6db0aa2f2c4d380b31156c8e7d`.
**Implementation checkpoint (2026-11-04):** [#113](https://github.com/Aeacb-1227/countercurrent/pull/113) merges the equal-efficiency bank tie-break, and [#114](https://github.com/Aeacb-1227/countercurrent/pull/114) merges the opt-in wrong-charged-button sensitivity. Both passed fresh full integration CI on the relevant current-main tree. [#107](https://github.com/Aeacb-1227/countercurrent/pull/107) still needs conflict-aware integration. Independent game/human acceptance remains outstanding.

**Complementary moveset-first roadmap (November 4):** [Exact-moveset Role Atlas](MOVESET_ROLE_ATLAS_IMPLEMENTATION_PLAN_2026-11-04.md), tracked as [issue #115](https://github.com/Aeacb-1227/countercurrent/issues/115), details how every source-declared loadout is indexed and profiled by contextual value before role-driven 3v3 team search. Static factual traits already exist; contextual role evaluation and integration remain unfinished.

**Owner objective:** find robust full three-Pokémon teams with exact moves and order that win against plausible *human* decisions, not only stylized PvPoke reference matchups or fixed-policy simulations. Keep discovery roster-blind, then overlay exact owned builds and execution cost. Support all requested formats and future Elo bands.

## Non-negotiable principles

1. **Source facts are not recommendations.** Continue pinning/verifying mechanics; independently validate current rules, move access, form state and cup legality. PvPoke data are an input, not the rank oracle.
2. **No omniscient opponents.** Candidate decisions may use only the observation available at that moment: seen forms/moves, HP bars, shield counts, switching, own equipment/energy, and *estimated* opposing energy ranges. Hidden bench, exact unknown IV/energy, opponent chosen input and post-decision information cannot leak into decisions.
3. **Opponents are not identical bots.** Represent strong strategic responses as *adversarial tests*; use separate, evidence-calibrated behavioral mixtures for expected-ladder estimates. Do not present arbitrary mixture weights as human population frequencies.
4. **Every result is reproducible.** Freeze catalog/mechanics fingerprints, eligibility, scenario provenance, candidate identities/moves/IVs/order, own/opposing policies, seeds, chance/CMP branches and explicit computational budgets. Save exact requests, each cell and failure trace outside Git.
5. **No optimization on holdout.** Fit policies and team choices on development evidence; reserve later dates and separate source/creator/battle identities for frozen evaluation. Retire/rebuild the holdout after it has influenced decisions.
6. **Make uncertainty visible.** Missing opponent teams, incomplete recorded decisions, unmodeled mechanics, partial candidate coverage and unsupported action paths stay unknown—never fabricated wins or losses.
7. **Do not sacrifice working features.** Run existing Python core/research, frontend, offline, cached/uncached and saved-API workflows before accepting changes; use targeted red/green regressions for each defect.

## P0: restore trustworthy development baseline — immediate

**P0a: triage active work before merging.**

- **Merged [#113](https://github.com/Aeacb-1227/countercurrent/pull/113) (supersedes #102):** charged-bank tie-break and regression tests reconciled with the survival path; full current-main CI passed.
- PR [#107](https://github.com/Aeacb-1227/countercurrent/pull/107): public-history belief/opt-in action scorer. Conflicts with newer survival-history and battle scheduler. Reconcile rather than overwrite `public_survival`, `public_endgame`, phase changes or public-state contracts. Require hidden-information invariance and current-head CI.
- **Merged [#114](https://github.com/Aeacb-1227/countercurrent/pull/114) (supersedes #110):** wrong charged-button sensitivity ported onto current survival scheduler; zero-rate, charge masks, Mega third attacks and execution RNG covered by regression tests and current-head CI.
- Current upstream source review [#111](https://github.com/Aeacb-1227/countercurrent/issues/111): check Night Shade+ and Mega form changes and independent release/CPM evidence; never promote unreviewed changes as verified live mechanics.

**P0b: correctness and coverage.**

- **Repaired in #116:** [#112](https://github.com/Aeacb-1227/countercurrent/issues/112)'s generated Mega Levels 1/2 omission. Preserve enumeration of all four levels and its regressions.
- **Critical remaining #119:** separate real elapsed time from PvP turns before claiming accurate switch-clock deadlines through charged sequences. Reuse existing timing diagnostics; obtain independent timing evidence and preserve unknown durations.
- Finish objective dependency/turn parity [#67](https://github.com/Aeacb-1227/countercurrent/issues/67) and [#29](https://github.com/Aeacb-1227/countercurrent/issues/29) before granting strategic ranking status.
- Make default practical requests fail clearly if they use fictional dated fixtures, stale/unknown cup restrictions, or source-all/unreleased candidates without warning. Keep explicit research modes available.
- Validate CI on *the merge commit*, not only on stale PR branches. Record the test run URL, failing scenarios, and exact commit hash.

**P0 acceptance:** every currently supported mechanics fixture and saved workflow passes on merged main; release/format uncertainty remains labeled; no previously passing seed/battery is silently dropped; no claim of validated ladder strength.

## P1: independently validate live 2026 mechanics — prerequisite for strategic ranking

1. Compile permissioned, date/build-matched **recorded full 3v3 turn traces** including 1–5-turn attacks, charge turns, CMP, fast damage, shields, catches, forced switches, zero-turn post-charge swaps, stage changes, unusual forms and Mega automatic attacks. Maintain two independent annotation passes and an adjudication trail.
2. Compare intermediate states *after each resolution phase*, not merely winners. Cross-check CP/IV/level/damage/stage/energy arithmetic against independent reference calculations and published rules, not copied production code.
3. Add matched negative cases: simultaneous faint, fast-vs-charge KO, switch before damage, hidden action unavailability, charge cancellation, zero-turn vs normal switch cooldown, undercharge, special-state transitions.
4. Reject unverified special cases; quarantine source updates and invalidate only dependent caches.

**P1 exit:** published coverage ledger by mechanic/form/format with zero unexplained mismatches in the reviewed acceptance corpus and explicit unsupported routes. A unit-test count alone is insufficient.

## P2: build a real opponent evidence and meta pipeline

- Import user-authorized complete teams from battle logs or reviewed recordings; retain **unknown** third slots/moves/IVs and distinguish observed date from post date.
- Add external public observations with provenance, rating band, game version, region/platform if available, creator/source-family/recording duplication controls, and consent/licensing review. Public PvPoke Training simulations are *bot evidence*, never GBL population counts.
- Make separate stratified sets: discovery, validation, *strictly later* frozen human holdout, plus adversarial counterteams. Do not treat self-selected samples as a representative population.
- Infer uncertain opposing loadouts with explicit hypotheses and sensitivity ranges; periodically compare estimated usage/behavior against later independent records.
- Track **drift:** compare recent vs earlier team/lead/move prevalence and widen uncertainty when evidence is thin. Escalate unknown rather than invent trends.

**P2 exit:** source/date/rating coverage, missingness, and holdout independence in every report; an empty human evidence gate cannot produce a claimed ladder win percentage.

## P3: information-set decision planner (first strategic leap)

**November 6 timed-bank checkpoint:**
[TIMED_BANKING_2026-11-06.md](TIMED_BANKING_2026-11-06.md) extends the opt-in
public planner to a complete multi-fast no-shield wait bound and separate
earned-threshold shield/call continuations against the known last opponent.
This implements a bounded part of the owner's contextual race/bait requirement;
longer midgame alignment, equal-time regret and human response likelihood remain
open. The owner is not required to select a universal banking rule.

**November 8 forced replacement checkpoint.** The opt-in two-window planner
continues against each supported, previously revealed opposing reserve after
a knockout. It compares our reserve choices using current banked energy and
the surviving matchup when the opposing lineup has been revealed.
Simultaneous and unrevealed opponent
replacements remain explicit unknowns. See the
[current plan](CURRENT_PLAN.md#newly-reproduced-strategy-defects) for terminal
outcome scoring at a matched horizon and the confirmed charged-slot gap.

Keep the existing named policies as transparent baselines. Add an opt-in, bounded, reproducible planner with three layers:

1. **Belief state:** probability/interval hypotheses for revealed moves, energy, shields, cooldown, remaining unrevealed Pokémon and likely opposing strategy. Never let a hidden scenario truth cross the information boundary.
2. **Legal-action generator:** throw each ready move, overfarm, farm down, undercharge when supported, shield/no shield, stay, swap to either reserve, post-charge free swap, preserve/catch-sacrifice, and forced replacement. Exclude actions that violate phase/cooldown/energy rules.
3. **Lookahead and counterplay:** examine bounded future decision branches with opponent best-response and sampled plausible human responses; include switch-lock and delayed alignment consequences across **all three** members. Use transposition/state caches, action pruning that preserves alternatives, progressive widening and explicit truncation/unknown bounds.

Choose actions by a configurable risk/utility objective (win probability or uncertainty bounds once validated; otherwise named research utility). Do **not** present search-leaf heuristic as a proven win probability.

**First targeted fixtures:**
- Bad lead: staying to bank energy beats an unhelpful immediate pivot, and vice versa for a lethal bad lead.
- Safe switch is punished by one reserve but saved by another; plan around trapped alignment.
- Shield bait/call and nuke paths both win under different opponents, with no hindsight peeking.
- Catch, farm-down, sacrifice, endgame CMP and one-swap-too-early all change the winner.
- An extra charged attack cannot make *best attainable* equipment strategy worse just because a fixed bot chooses poorly.
- A fixed policy and the planner agree on trivial forced wins, with no regression in mechanics.

**P3 exit:** planner returns a traceable legal plan, limited information set, searched branches, confidence/unknown frontier and a playable human-oriented explanation. Exhaustive small-state oracle tests bound planner regret.

## P4: opponents that behave like humans, without pretending to know intent

- Define behavioral archetypes: shield preservation, bait/call, bank/farm, aggression, switch-control, sacrificial alignment, counter-lure, cautious endgame and a flexible strong player.
- Measure policy errors and action-choice frequencies from *independent reviewed decisions* by matchup/date/rating/context; use hierarchical smoothing and uncertainty. Never hard-code “Ace players shield X%” without evidence.
- Continue worst-response/adversarial policies separately; do not mix hidden-info oracle policies into a claimed realistic population prior.
- Train/fit on pre-holdout data only; score heldout action log-loss/calibration and decision regret against strong counterplay. Do not self-label simulated bot actions as human training data.
- Add a customizable “pilot style” overlay and separate observed personal input-error model **only with permission**.

**P4 exit:** human decision model beats explicit simple baselines on a later independent decision holdout without widening overconfidence, or it is retained as a research hypothesis only.

## P5: discover practical teams rather than only theoretical compositions

- Broad open, **roster-blind** discovery of species/forms, exact fast and charged moves, team order, viable safe swaps and tactical plans. Include unpopular source forms without a popularity/PvPoke rank cutoff; do not equate one sampled loadout with species-level rejection.
- Search multiple seeds with diversity/novelty by *roles, coverage and counters*, plus beam/recombination and local refinement around strong finalists.
- Use exhaustive tiny-pool comparisons to quantify objective recovery, regret, move/partner/order recall and budget curves. Add mutation/property-based tests for all anchors and resource constraints.
- Evaluate each frozen team in three deliberately separate ways: evidence-supported expected field, worst plausible counter-response, and own execution sensitivity. Preserve all three instead of collapsing them into one unexplained score.
- Stress-test losing lead, losing switch, alignment traps, shield deficits, reduced move availability, Mega Level 1/2/3/4, exact IVs, unknown backlines and patch/source changes.
- A practical finalist output must contain **lead, safe swap (conditional), closer, full equipment, ordinary first-three-turn plan, shield priorities, worst matchup families, switch-lock traps, weak assumptions and status of sample coverage**.
- Compare roster feasibility, candy/TM/mega energy/current equipped attacks **after** independent discovery. Do not let ownership make off-meta discovery disappear.

**P5 exit:** demonstrate repeatable advantage over static policy/naive top-ranked/core recombination on untouched synthetic and reviewed-human holdouts; disclose effect size, sample size, uncertainty and where it fails.

## P6: real ladder prospective calibration — final trust gate

- Register *before play*: format/date/rating range, exact recommended lineup, expected strengths/weaknesses, model and data fingerprint, comparison baseline.
- Collect opt-in real GBL outcomes and, separately, decision traces when legitimately available. Keep the owner log outside Git and never infer unknown opponent backlines.
- Score forecast calibration, playability/countertrap frequency and matched comparisons (with confidence intervals), separating team quality from player skill, practice, rating shifts and changing opponents.
- Use pre-committed stopping/selection rules, larger samples and fresh evidence. Do not advertise reliable ladder win rate/“best team” from 5–25 opportunistic games.
- Revalidate whenever mechanics, cup, form access, meta, or engine dependencies change.

**P6 exit:** report independent 2026 mechanics parity and later human-outcome validation; only then allow any `eligible_for_strategic_ranking` gate to change after review.

## Required automated checks for every strategic PR

1. Red/green targeted regression proving the prior failure or previously missing acceptance branch.
2. Full `python -m unittest discover -s tests`; research `test_*.py`; dashboard JavaScript syntax and tests; `python scripts/offline_smoke.py`; source-monitor and all GitHub CI workflows.
3. Paired fixed-seed baseline vs candidate, cached vs fresh, Python vs saved CLI vs API, and failed-resume/no-leak checks.
4. All eight advertised rulesets, current source fingerprint, level-51 buddy rules, one-Mega constraint, level-based scaling assumptions, automatic Mega attack and special-state dispatch.
5. Information-boundary properties: intentionally vary hidden opponent bench, exact unknown IV, energy and planned actions while keeping visible public history fixed; decision must remain unchanged.
6. Frozen holdout, no result-based reranking, no incomplete trace scored as win or loss, no unreviewed source reclassification.
7. Merge only with compatible current-main checks green. Report regressions and defer any uncertain work; never imply CI on an older branch tests a new combined tree.

## Operational sequence

- **First merges:** reconcile tiny verified bug fixes individually; publish status and rerun exact-head CI.
- **Next:** implement P1 parity and P2 evidence ingestion before fitting any human win-rate claim.
- **Then:** implement P3/P4 incremental tactical decisions and use P5 search-quality benchmarks.
- **Finally:** run P6 prospective pilot. No date or schedule commitment follows from this plan.

**Relevant existing issues:** [#29](https://github.com/Aeacb-1227/countercurrent/issues/29), [#33](https://github.com/Aeacb-1227/countercurrent/issues/33), [#67](https://github.com/Aeacb-1227/countercurrent/issues/67), [#79](https://github.com/Aeacb-1227/countercurrent/issues/79), [#81](https://github.com/Aeacb-1227/countercurrent/issues/81), [#83](https://github.com/Aeacb-1227/countercurrent/issues/83), [#111](https://github.com/Aeacb-1227/countercurrent/issues/111). **Newly identified coverage issue:** [#112](https://github.com/Aeacb-1227/countercurrent/issues/112).

**Interpretation:** full-team simulation is already implemented; current output is a bounded finite-policy research shortlist, not a certified human-play ladder forecast. Improving player decision quality and independent game/data validation takes precedence over simply increasing battle-cell counts.
