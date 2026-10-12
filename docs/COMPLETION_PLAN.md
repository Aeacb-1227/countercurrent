# Countercurrent completion plan

**Stat-cache numeric integrity increment:** [cbbbe92](https://github.com/Aeacb-1227/countercurrent/commit/cbbbe92bebeaad558255c8c88c66de576fd7349c) rejects nonfinite cached Attack/Defense, off-grid or out-of-bound levels, values below the source level floor when consuming partitions, boolean IV components and invalid eligible-count metadata. These checks run on computation, save, lookup and spread consumption; valid numeric caches retain their existing keys and formulas. Tests deliberately use matching payload checksums to establish that numeric validity is checked separately from byte integrity. All 524 core, 175 research and 13 frontend tests passed (712 total), including three new numeric/cache regressions; whitespace passed. No private data or existing caches are deleted. Continue the broader source/store/evidence/mechanics review; independent live-game and human validation remains open.

**Stat/trait input integrity increment:** [25fab19](https://github.com/Aeacb-1227/countercurrent/commit/25fab1973991b4d6d02f12da47d5f40192599a3d) validates trait-selector arrays before counting missing traits, rejects malformed IV containers and nonfinite/invalid level or CP-cap inputs with clear ValueErrors, and stores supplied list IVs as an immutable tuple in frozen BattleStats. The prior list alias allowed caller mutation to change recorded IVs while leaving calculated stats unchanged. Valid finite calculations and source eligibility remain unchanged. All 521 core, 175 research and 13 frontend tests passed (709 total), including five new boundary/immutability checks; whitespace passed. Source-overlap query and unusual-loadout example remain available. Continue the broader review; reproduced stat-cache shape validation accepts nonfinite Attack/Defense and off-grid levels and is queued next.

Updated October 11, 2026. Planning baseline: main c25a07a7f776f61c3726555daf1ea508c638bc26.

This is the current implementation roadmap. Read the [architecture and code audit](AUDIT_2026-10-11.md) for evidence, the [design contract](ENGINE_DESIGN.md) for principles, and [delivery status](DELIVERY_STATUS.md) for shipped capabilities. Older dated handoffs are history, not a substitute for inspecting current code.

The original checkpoint authorized review and durable planning updates only. The owner subsequently authorized implementation, initially prioritizing small high-impact fixes, then explicitly requested continued work. The current priority is easy repository execution by everyday ChatGPT and broader measured species/form discovery, including overlooked off-meta candidates. The owner explicitly asked to keep working through useful implementation and a thorough whole-project bug review until usage ends; evaluated results may be ordered, but untested combinations must remain unknown and eligible. Interface redesign is secondary. Preserve useful checkpoints rather than leaving work only in a conversation.

## Repair checkpoint — October 11, 2026

**Unusual typing/loadout discovery increment:** [88862f7](https://github.com/Aeacb-1227/countercurrent/commit/88862f774ccc921c7f270be92be2324fc4aa707a) adds no-battle CLI/Python typing and exact-loadout overlap queries across every pinned source form. Distinct Pokédex counts are separate from form counts; full-source and source-marked released/non-Mega scopes are both explicit. Source access/special mechanics are disclosed, oversized loadout spaces fail rather than silently truncate, and global optimizer eligibility is unchanged. See [source distinctiveness](SOURCE_DISTINCTIVENESS.md) for commands and the locked Ledian example. All 516 core, 175 research and 13 frontend tests passed (704 total), including five catalog-overlap checks; JavaScript syntax and whitespace passed. Actual CLI checks covered all 1,751 forms across 162 typing groups. A broad anchored example evaluated 200 teams with 329/1,669 constrained modelable forms represented and all final cells resolved. Its leading Pachirisu–Ledian–Crocalor team had robust lower bound 2/3 and aggregate 5/6 under the existing six hypothetical/adversarial opponents, not a current observed meta or validated ladder probability. Exact source sharing counts found only Ledian ordinary/Shadow forms with Rollout/Acrobatics/Dynamic Punch; this is a factual discovery aid, not proof of viability. Next: repair reproduced trait-selector validation order and nonfinite stat-input errors, then continue the broader review.

**Search-helper repair increment:** [803dc64](https://github.com/Aeacb-1227/countercurrent/commit/803dc64cae99edb0294174e7e9a5330e3d517390) materializes alternative moves once, preventing iterator inputs from truncating the second charged-slot neighborhood; checks exact three-member multiplicities when reordering; and validates/honors zero team/result limits before consuming input or evaluating battles. Negative, boolean and noninteger limits now fail explicitly. All 511 core, 175 research and 13 frontend tests passed (699 total), including five new boundary checks; whitespace passed. These preserve composition and computation contracts, without changing species eligibility or establishing game mechanics accuracy. Next: continue the wider bug review and improve assistant-accessible comparisons of unusual typings/loadouts.

**Input/cache boundary repair increment:** [4eb6386](https://github.com/Aeacb-1227/countercurrent/commit/4eb6386ff3102f763693c781ab7058a8b3721fca) rejects malformed mode/scenario-basis types with domain ValueErrors before battles; rejects JSON/JSONL charged-move dictionaries/strings instead of silently converting their keys/characters into recorded slots; validates roster enum/source-reference/IV shapes; and handles SQLite failures in both saved CLIs and asynchronous HTTP jobs. Prepared inputs and completed artifacts remain available; no cache/roster data are deleted or silently repaired. Previously accepted malformed roster shapes must be corrected to arrays using actual supplied facts. All 506 core, 175 research and 13 frontend tests passed (694 total), including seven new boundary checks and existing roster roundtrips. JavaScript syntax and whitespace passed. The [continued bug review](BUG_REVIEW_2026-10-12.md) records exact reproductions and scope. Subsequently repaired helper defects: move alternatives iterators truncate second-slot mutations, order validation ignores member multiplicities, and a zero-team limit yields one team. Software boundaries improved; independent real-game accuracy remains unverified.

**Saved-finalist refinement increment:** [80f8a2a](https://github.com/Aeacb-1227/countercurrent/commit/80f8a2ad5adffa991162cda249b33f2543367f1c) adds CLI `--refine-report`, exact initial-team validation, mixed explicit fast/charge/joint-loadout/order neighborhoods, composition-diverse parent priorities and evaluated-member recombination. Fresh starts remain source-wide within the declared pool; all evaluated candidates remain retained and the complete parent report is saved. Scores never exclude species or untested combinations. The established random proposal default remains: unseeded mixed development trials had both gains and regressions, including a broad-score regression, so the prototype was not substituted into global defaults. Refinement checks matched dependencies, anchors, pool, IVs and the full battery; preserves its leading seed IDs; and verifies the best parent objective cannot decrease under the same battery. All 499 core, 175 research and 13 frontend tests passed (687 total), including seven proposal and six refinement checks plus explicit-strategy Python/CLI/authenticated-HTTP conformance. A real paired broad CLI check evaluated 200 teams per run, retained all six seeded finalists, added 129 distinct teams, preserved the complete 200-team parent on disk and resolved all final cells. The best robust/aggregate lower bounds stayed 5/6 and 5/6; no improvement is claimed for that case. Refinement visited 38,496 cells including reuse and represented 382 forms versus the parent's 438: local coverage does not erase prior results. Source moves, policies and mechanics remain hypothetical/unvalidated as before. Next: repair malformed-enum and cache-failure CLI handling, continue the project-wide boundary review, and broaden measured partner/order cases.

**Exhaustive small-pool quality increment:** [126375c](https://github.com/Aeacb-1227/countercurrent/commit/126375c2669257b962da833ccd77c4e805772255) fixes open/core optimization that divided a fully affordable small space into partial rounds and could reject its exact affordable battery. A six-order case needed 12 cells but previously demanded 36; it now exhausts the declared space once, reports exhaustion and checks the exact workload. Larger search behavior remains bounded. The new [search-quality benchmark](SEARCH_QUALITY.md) saves an exhaustive reference and matched budget/seed trials, objective recovery/recall, robust and conditional aggregate lower-bound regret, resolved-state flags, full requests/reports and bounded workload. Spaces over 200 ordered loadouts and changed/mixed scoring assumptions are rejected. All 486 core, 175 research and 13 frontend checks passed (674 total), including one affordable-space regression and six benchmark tests; JavaScript syntax and whitespace passed. A real 48-loadout two-anchor benchmark against the six hypothetical/adversarial teams resolved all 4,608 reference cells and ran 12 budget/seed trials (41,760 visits including reuse). Best lower-bound objective recovery across seeds 0/1/2 was 0/3 at budgets 4 and 12, 2/3 at 24 and 3/3 at exhaustive budget 48. Some four-team trials lost 1/6 robustness; all twelve-team trials matched robustness but lost 1/12 aggregate utility. These are declared-battery solver gaps, not ladder probabilities. Full-budget cases now recover the complete space rather than depend on proposals. Next: diversify tractable partner/move/order fixtures and improve bounded proposals against these measurements; independent mechanics/meta/human validation remains open.

**Matched discovery continuation increment:** [3287b06](https://github.com/Aeacb-1227/countercurrent/commit/3287b0687a5bf9adb8308dde4ebf2772a32e7aa7) adds `--continue-report`, cumulative form coverage, preservation of parent/new-batch reports and up to 200 cumulative finalists reevaluated under the unchanged complete discovery battery. Dependencies, format, pool, anchors, scenarios, policies and chance seeds must match; search budget/seed controls may change. Cell caps include finalist reevaluation and failures preserve completed batches. All 479 core, 175 research and 13 frontend tests passed (667 total), including six continuation regressions; JavaScript syntax and whitespace checks passed. A real five-batch broad sweep under the six declared hypothetical/adversarial teams evaluated 1,000 distinct teams containing all **1,670/1,670 modelable forms**, with cumulative progression 438 → 875 → 1,310 → 1,597 → 1,670. It retained 200 cumulative finalists and resolved all 19,200 final cells; completed batch/finalist evaluation totaled 269,280 cell visits. The cumulative frozen report passed validation. A cache-write interruption during the initial third attempt was recovered from the second completed report with a fresh cache; the replacement cache passed SQLite integrity checks. A separate guided continuation smoke preserved its generated battery and rejected a changed opponent seed. Caller-supplied history is consistency-checked, not independently authenticated. This establishes complete modelable-form representation in this declared sweep, **not** all-source support, exhaustive partners/moves/order/IVs/policies, independent mechanics parity or live-meta competitive accuracy. Next: exhaustive tractable-pool search-quality benchmarks and better exploration around overlooked forms.

**Broader evaluated coverage increment:** [02f25d7](https://github.com/Aeacb-1227/countercurrent/commit/02f25d7cf5709fa97c032c33a3c776303bff0908) adds least-represented-form sampling, exposure-aware adaptive restarts, explicit 12/64/200-team budget presets, form coverage/absence/core-exclusion ledgers, an open-search example and root [AGENTS.md](../AGENTS.md) execution instructions. All 473 core, 175 research and 13 frontend tests passed (661 total), including seven coverage regressions. A real broad run under the six declared hypothetical/adversarial opponents evaluated 200 teams, represented 438/1,670 modelable forms and resolved all 19,200 final battle cells; 1,232 forms remained unrepresented. On this workspace under concurrent test load it took 62.483 seconds and about 102 MiB peak process memory; this is a single smoke measurement, not a device/product latency guarantee. Broader coverage is not empirical accuracy or exhaustive partner/move/IV/strategy search. Next: continuation aware of previously evaluated forms, followed by genuinely complete species sweeps and held-out search-quality benchmarks.

**Versioned interface increment:** [addc2b1](https://github.com/Aeacb-1227/countercurrent/commit/addc2b1448e31d879444627354797eea2bd2e633) adds strict version-1 request envelopes, a generic authenticated `/api/team-builder` route, and no-battle CLI/Python/HTTP capabilities. Legacy native requests remain compatible. Quick anchors and the agent-core example save versioned inputs, including owned-form transformations. Six contract tests plus actual legacy/versioned cross-adapter conformance pass; all 466 core, 175 research and 13 frontend tests passed (654 total). A real versioned six-scenario collection CLI run completed. Read [ENGINE_API](ENGINE_API.md). Full nested result/error schemas, broad eligibility preflight and persistent HTTP jobs remain open. The owner now prioritizes everyday-ChatGPT usability and genuinely broader evaluated species coverage for rare/off-meta candidates; species coverage must be measured, not inferred from catalog size.

**Shared adapter increment:** [91aa85f](https://github.com/Aeacb-1227/countercurrent/commit/91aa85f9fd67372d969ec81667f8df781675d922) routes Python, saved-run CLI and existing HTTP search kinds through `run_request`. Two real conformance tests cover experiment, optimizer and guided requests over authenticated HTTP, CLI and Python; results, requests, coverage and dependency hashes agree. Wrong-route requests remain rejected. All 460 core tests passed. Versioned requests, capability queries, persistent HTTP jobs and a release-wide supported-feature contract remain unfinished.

**Later collection increment:** [9a254c5](https://github.com/Aeacb-1227/countercurrent/commit/9a254c533da3419fa71a1958a3f5e9c0546839b9) completes the remaining M0 roster diagnostics and adds `--roster` plus `--owned-forms-only` to saved searches. Validation: 458 core, 175 research and 13 frontend tests passed (646 total), including nine new regressions; a real six-scenario owned-form CLI search completed. Unknown specimen forms, incompatible moves and a fast attack accidentally recorded in a charged slot now have actionable source diagnostics. Roster overlays retain independent scores/order. Restricted search generates combinations from confirmed-owned exact forms, preserves original/effective requests and discloses its scope. It is initial collection functionality: exact specimen/loadout/build-cost constraints and current eligibility are still open. No historical private collection was imported; smoke runs used fictional rosters.

**Later usability increment:** [672310a](https://github.com/Aeacb-1227/countercurrent/commit/672310a032d92d142e4f82d057bca138d99bc4f5) adds `python -m countercurrent.run_search`, an existing-engine Python adapter, exact saved requests/reports, compact summaries, versioned partial/completed manifests and optional frozen holdout evaluation. Read [CHATGPT_RUNBOOK](CHATGPT_RUNBOOK.md) for repeatable agent execution and the explicit six-scenario Talonflame example. Eight real-engine runner regressions pass; 449 core tests pass. Actual standalone request/holdout, default anchored and explicit anchored-battery runs completed. M1's unified versioned request contract, API integration and capability gates remain open. Saved run artifacts improve durability but do not implement resumable search generations or persistent HTTP jobs. The owner asked to continue useful work rather than stop to conserve usage.

Implementation commit: [6ec02e2](https://github.com/Aeacb-1227/countercurrent/commit/6ec02e2e75b85aedce172ba75ae690ec0f3ff29f), based on the exact tree at b8a6304. Audit B1–B5 are repaired; the rest of the roadmap remains open.

- Journal insertion rejects repeated opponent tokens before writing, including cosmetic casing/whitespace variants. Existing duplicate-opponent records remain readable and deletable; meta skips them with diagnostics. Malformed stored journal/meta rows and conflicting stored IDs are isolated for meta reads without rewriting files. Strict reads/imports/writes still require corrupt files to be repaired first.
- The competitive pipeline accepts the native OpponentScenario and PolicyResult. The policy receives its submitted own team and public information, with hidden-backline invariance tested. This repairs composition; it does not create a validated battle evaluator.
- Meta counts use case-folded, whitespace-normalized tokens while records retain their original spelling. Aliases, exact source IDs and different forms remain separate unresolved identities.
- Replacement and scenario iterables are materialized once at their reuse boundaries, so generators and lists produce equivalent multi-slot/multi-generation searches.
- Meta records and summary share one exact format/league scope. A single observed league may be inferred; multiple leagues require an explicit query. Empty automatic queries retain the Great League starting default. Journal league is now an optional saved field; omitted/legacy values stay unknown. The dashboard records the selected league and provides a meta league selector; the journal CLI accepts `--league`.

Validation: **441 core Python tests, 175 research tests and 13 frontend tests passed (629 total)**; JavaScript syntax and `git diff --check` passed. Fourteen new regressions cover the actual module/HTTP boundaries, preservation and conflict cases. The initial 11 regressions failed before repairs. No real-browser, physical-Android or independent live-battle validation was performed in this batch.

Compatibility/repair: old journals remain personal evidence, but complete teams without an explicit league are excluded from meta with a visible diagnostic. Export/back up records before correction. For duplicate sightings, use Personal journal to delete the incorrect entry and save a corrected one. For missing league or malformed JSON, stop the server, back up the private JSONL file, correct only the indicated record/line using verified facts, then restart. An explicitly verified opponent-only import is also supported. Never guess a league or delete data merely to make a report load. Diagnostic `store: opponent_meta` identifies the imported meta file; other row diagnostics refer to the journal. No historical personal data were read or migrated by this batch.

Next small task: improve source-conflict diagnostics in roster imports (remaining M0 item). Then start M1 with the shared request/capability contract, keeping larger human-model, mechanics-validation and optimization work separate. Further small checks should cover dashboard league selection and error rendering in a real browser. This checkpoint establishes software repairs, not empirical competitive validity.

## The product to finish

Build a complete, reusable GBL team-building system that accounts for mechanics, opposing teams, hidden information, human decisions, and human execution. It must run from a repository checkout through a documented programmatic/command-line interface and support an eventual app using the same engine. The owner should not need ChatGPT to invent a different analysis procedure on every run.

A useful answer contains an exact three-Pokémon team and moves, a defensible lead/pivot/closer plan, responses to adverse leads and counter-switches, shield and energy priorities, important failure paths, execution requirements, and evidence/uncertainty. When requested, compare the submitted team with changes and show teams the user can actually build.

"Complete" means the material factors below are implemented and checked for the explicitly supported rulesets. It does not mean perfect knowledge of a player's thoughts, exhaustive enumeration of every possible battle, guaranteed wins, or automatic coverage of future game changes. Great League is the current starting scope; generalize format/CP contracts so other leagues can be added with their own verified data and tests. A native app is a later delivery surface, not a prerequisite for a complete repository-runnable engine.

### Factors the system must represent

| Factor | Required treatment |
| --- | --- |
| Rules and availability | Versioned legal formats, species/forms, moves/access, CP/level rules, exceptional mechanics and source freshness. |
| Full-team interaction | Lead and backline order, recovery options, pivot/counter-pivot, alignment, sacrifices, shield sharing, stored energy, move timing and endgame plans. |
| Opponent uncertainty | Unrevealed backlines/moves, feasible energy intervals, possible intentions and changing beliefs. Preserve the information available at the decision. |
| Human decisions | Shield/bait calls, bait credibility, charge selection, overfarming, catching, switching, waiting, undercharging, opponent adaptation and repeated information reveals. |
| Human execution | Counting/timing accuracy, reaction delay, missed inputs, decision complexity, familiarity and the cost of repeatedly making narrow reads. Unknown skill remains unknown. |
| Game conditions | Relevant timer/timeout rules and observed latency/interruption conditions. Separate the nominal rules engine from an explicitly configured execution/disturbance model. |
| Meta and evidence | Dated, format-specific complete opposing teams, explicit sample bias, move uncertainty, recency, off-meta tail and adversarial counterteams. |
| Personal feasibility | Explicit ownership, equipped moves, specimens/IVs, CP/build readiness and resources after independent strategic evaluation. |
| Useful output | Alternatives and tradeoffs, practical playbook, failure explanations, execution sensitivity, provenance and a reproducible run manifest. |

Preserve these existing requirements:

- Canonical discovery is roster-blind and species discovery is IV-blind; reference stats are explicit assumptions. Rarity, popularity and PvPoke rank cannot exclude legal candidates. Prioritize computation transparently without deleting the unconventional tail.
- Add a separate, explicit collection-constrained query for "teams I can build". It uses the same evaluator and reports its restricted search coverage; ownership does not change the global strategic score. This must search feasible combinations, not only filter a tiny global shortlist.
- Meta evidence contains only complete observed opposing triples. Keep the owner's lineup, W/L, win rate and Elo personal-only. Partial observations can remain in private replay/evidence tools but cannot enter complete-team meta counts.
- Preserve unknown moves, forms and ownership. Scenario assumptions and inferred beliefs must never be relabeled as observations. Do not automatically import historical personal records.
- Human skill and execution affect a separately disclosed practical result; ownership/cost affects feasibility. Do not collapse those quantities into an unexplained "objective" score.

## Current architectural starting point

The existing code is worth extending. It already has a usable Python/stdlib foundation, JSON interfaces, immutable battle states, deterministic seeds, paired comparisons, dependency-bound SQLite caching, explicit unknown-result bounds and evidence/privacy boundaries. There is no need to replace the repository wholesale.

The active path is the local dashboard/API to guided search, multi-round candidate search, exact full-3v3 experiments and the research simulator. Human-evidence tools and ownership checks are adjacent tools; learned human behavior and execution costs do not currently drive those battles. The older generic optimizer modules are a separate interface family with reproduced integration defects. See the audit before choosing what to reuse.

### Target component boundaries

| Component | Owns | Boundary to preserve |
| --- | --- | --- |
| Versioned rules/catalog service | Sources, legal builds, format rules, derived combat facts, capability coverage | Source presence is not verified live legality. |
| Battle transition engine | Legal actions and deterministic/seeded state transitions, terminal results, traces | No opponent policy, ownership or population assumptions inside mechanics. |
| Information and belief layer | Own/public observations, revealed history, hidden-state hypotheses and updates | No access to future reveals, hidden chosen actions or an oracle's state. |
| Policy and execution layer | Action selection, calibrated/fallback opponent behavior, optional user execution profiles and modeled mistakes | Learned evidence, hypothetical behavior and perfect execution remain distinguishable. |
| Scenario/evidence service | Complete-team samples, scenario uncertainty, deduplication, dates and held-out partitions | Observation, hypothetical stress case and population estimate have separate identities. |
| Team evaluator/search | Members, moves, positions, contingent plans, paired simulations, search budget and frontier | Same scenarios and declared assumptions for fair comparisons; no holdout-driven selection. |
| Feasibility/explanation service | Owned/buildable teams, specimen checks, costs, playbooks, failure chains | Do not rewrite independent competitive evidence to match ownership/preferences. |
| Runners and storage adapters | Python API, CLI, local web API, future app, job/run persistence | Same versioned requests/results and engine; private data stay outside Git. |

## Milestones and dependencies

All unchecked work below is planned. Finish small reviewable changes with a reproducer and an acceptance result; do not treat new module names or passing synthetic fixtures as completion evidence.

| Milestone | Priority / dependencies | Deliverable | Exit gate |
| --- | --- | --- | --- |
| M0: repair integration and data defects | First; no evidence dependency | Fix audit B1–B5; retain regression cases against real module boundaries | Reproductions fail before and pass after; existing suites pass; corrupted input cannot disable unrelated records/views. |
| M1: one reusable engine contract | First, after initial M0 repairs | Stable request/result schemas, one application service and CLI/API adapters, supported-capabilities query | A fresh checkout runs the same saved request through Python, CLI and HTTP with equivalent results and dependencies. |
| M2: verified rules and mechanics | Critical trust gate; can progress with M1 | Reviewed legality/source manifests and independent state-by-state parity fixtures | All advertised mechanics/format cells have evidence-backed pass results; unknown/unsupported cells are explicitly unavailable. |
| M3: useful opponent scenarios and evidence | Critical usefulness gate; depends on rules/schema | Complete-team evidence to dated scenario ensembles, uncertainty and frozen splits | Imported complete teams affect the declared scenario battery; incomplete teams and private result fields do not enter meta; no invented unseen moves. |
| M4: human behavior and execution | Central product requirement; M1–M3 foundations | Information-limited contingent policies, empirical models, execution profiles and sensitivity reports | Hidden-state invariance passes; held-out behavior scores and execution sensitivity are measured; sparse contexts abstain or use labeled hypotheses. |
| M5: production team search | M2–M4 for trusted results; algorithms can develop earlier | Joint members/moves/order/plan search with adaptive counterplay and explicit budgets | Exhaustive small-pool benchmarks and frozen evaluations establish recall, regret, robustness and speed/quality tradeoffs. |
| M6: practical recommendations and collection | M1 and M5; product shell can proceed earlier | Open/core/team-review/collection modes, exact specimen checks, practical playbooks and safe local persistence | Every mode completes through the same engine; feasible-team search finds collection teams absent from the global sample. |
| M7: release and maintenance | M0–M6 acceptance | Reproducible checkout/install, cross-platform checks, responsive app adapter, operating docs and update policy | End-to-end release checklist below passes; supported scope and evidence status are explicit. |

M2–M4 are the main trust dependencies. UI and interface improvements need not wait for every research gate, but they must preserve experimental labeling until their underlying evidence is ready.

### M0 — close reproduced defects first

- [x] B1: validate duplicate opponent identities before journal save; handle existing malformed records with a visible diagnostic and a repair path without blocking unrelated formats. Do not delete user data to make the view succeed.
- [x] B2: reconcile the older competitive pipeline with the actual OpponentScenario contract, or explicitly retire it behind a documented compatibility path. Test the native classes rather than only synthetic substitutes.
- [x] B3: resolve/canonicalize meta identities for aggregation while preserving raw tokens and unresolved forms. Test casing, whitespace and aliases without merging distinct forms.
- [x] B4: materialize reusable iterable inputs once in legacy replacement/generation loops; ensure list and iterator inputs produce equivalent searches.
- [x] B5: apply one format/league scope to both meta record listing and summary, and stop inferring every private journal's league as Great without an explicit contract.
- [x] Improve roster import diagnostics for unknown specimen IDs and source-incompatible moves. A schema-valid import must make source conflicts visible (9a254c5: API, saved overlays and summaries).

### M1 — make repository execution a supported product

- [x] Add a headless saved-run adapter and agent runbook using the existing engine, retaining exact inputs, full outputs, concise summaries, dependency hashes and frozen evaluation (672310a). This is an initial usability increment, not completion of the gates below.
- [x] Share search dispatch across Python, CLI and existing HTTP adapters, with actual cross-adapter conformance checks (91aa85f). Existing route-specific schemas remain strict; frozen evaluation remains separate.
- [x] Version the public request envelope and expose supported capabilities through Python, CLI and HTTP, preserving legacy inputs (addc2b1). Full nested result/error schemas and eligibility preflight below remain open.

- [ ] Define a versioned team-builder request, run manifest, result and error schema. Include format/ruleset, task mode, exact locks, reference-IV policy, opponent scenario/evidence version, policy/execution assumptions, budget, seeds and dependencies.
- [ ] Choose the existing experiments/adaptive-search path as the starting implementation; connect or retire duplicate wrappers deliberately. Keep source-only fact tools available as distinct services.
- [ ] Publish one documented Python service and CLI entry point; make the local API and eventual app call it. Preserve supported existing commands with adapters where practical.
- [ ] Return capability/eligibility failures before a long search starts, including exceptional forms and unsupported CP limits. Free-text format labels must not masquerade as eligibility checks.
- [ ] Persist job manifests/results, cancellation and restart state outside the repository. Existing cached battle cells are useful, but browser refresh/server restart must not lose access to the run.
- [ ] Run portable smoke checks from a fresh checkout, without an AI session, personal files, a browser or credentials for the bundled offline examples. Document required Python/runtime versions and storage locations.

### M2 — establish trustworthy mechanics and legality

- [ ] Inventory the complete source-to-derived-stat-to-cache-to-battle dependency chain. Extend existing audit/monitor tools instead of rebuilding ingestion.
- [ ] Review outstanding source deltas and maintain a dated release/move-access/cup manifest with provenance, exceptions, rollback and expiration. Keep hypothetical source exploration available separately.
- [ ] Check CP/HP rounding, levels/IV boundaries, typing/STAB/Shadow, stages, chance effects, energy, CMP, normal/forced/post-charge switches and clock behavior using independent expected values.
- [ ] Build full-state replay fixtures for fast/charge ordering, simultaneous KO, swaps/queued damage, shields, effects, terminal conditions and timers. Bind fixtures to game/rules dates and distinguish footage-derived observations from simulator-derived expectations.
- [ ] Integrate and validate exceptional state routes already partially present in research modules. Establish explicit coverage for dynamic forms and Mega/extra-charge mechanics before advertising them as supported.
- [ ] Separate stochastic mechanics from execution disturbances; reproduce each with a recorded seed and trace.
- [ ] Close issues #29/#67 only against their remaining acceptance evidence. The post-charge switch function already exists; the old issue description is not proof that it is still missing.

### M3 — connect evidence to realistic evaluation scenarios

- [ ] Define a canonical complete-opponent-team import/projection with exact identities, provenance, observation dates, format, source family and deduplication. Preserve the existing opponent-only/private-result boundary.
- [ ] Turn complete-team evidence into scenario ensembles. Where moves or IVs are unknown, enumerate/sample explicit plausible hypotheses with sensitivity analysis instead of filling in the first source move.
- [ ] Maintain three distinguishable batteries: evidence-supported opponent structures, broad discovery/off-meta probes, and adversarial stress teams. The broad random sample must not be the sole default basis for practical recommendations.
- [ ] Track source/reveal/selection bias, stale data, missing coverage and sample support. Preserve the requirement that incomplete teams do not contribute to meta counts.
- [ ] Freeze discovery, tuning and test partitions before selecting teams or policies. Keep whole battles and related recording/source families together; do not repeatedly tune on the same held-out result.
- [ ] Use the existing creator/source queue only as leads. Collect authorized material and reviewed events without inventing observations, reviewer identity or permissions. Store private media outside Git.

### M4 — model the player, the opponent and execution

- [ ] Expand the current PolicyView into a versioned observation/history contract: own state, public HP information with its precision, shields, observed move identity/counts, switch history/timer information and uncertainty about opposing energy and backline.
- [ ] Implement belief updates and action lookahead over legal decisions. Hide the simulator's true opponent moves, energy, bench and selected actions from the policy. Adversarial oracle tests remain separately labeled.
- [ ] Model context-dependent shield/bait/charge/switch/catch/farm decisions, adaptations after reveals, sacrifices and endgames. Avoid replacing one fixed script with another unvalidated script called "human".
- [ ] Connect existing shield/action/cast evidence models through the policy interface; add chronological and source-family-held-out evaluation against simple declared baselines. Report Brier/log loss, calibration, support and out-of-distribution behavior.
- [ ] Add an independent own-player execution model: timing/counting errors, reaction delay, missed switches/throws, move-choice errors and decision complexity. Use configurable hypothetical profiles first; learn personal settings only from explicit, sufficient evidence.
- [ ] Compare ideal versus practical execution under paired scenarios. Return how much a plan depends on precise catches, narrow timing, correct shield reads or repeated difficult decisions. Do not invent measured error rates or a precise difficulty score from arbitrary weights.
- [ ] Include nominal versus disturbed/timer-sensitive trajectories where supported. An execution model changes actions/timing under a stated assumption; it must not silently change the canonical game rules.
- [ ] Demonstrate a controlled case where a less fragile team/plan becomes preferable under a declared execution profile, and where hidden information changes policy behavior without leaking the true state.

### M5 — optimize complete teams and contingent plans

- [x] Initial measured form diversification, coverage ledgers and saved-run continuation (02f25d7, 3287b06). A declared five-batch sweep represented all 1,670 currently modelable forms without popularity filtering. Unsupported source forms, exhaustive small-pool solver benchmarks and complete partner/move/policy coverage remain open.

- [x] Initial saved-finalist refinement with explicit move/order and interacting move/member proposals (80f8a2a). Policies still come from a fixed named battery; broader joint contingent-policy optimization and measured search-quality improvement remain open.
- [ ] Replace reliance on a handful of random starts with measured coverage, diverse candidate retention, restarts and uncertainty-aware allocation of battle budget. Preserve off-meta eligibility.
- [ ] Add adaptive opponent countersearch and branch analysis. Test bad lead to pivot to counter-pivot to endgame, not just aggregate terminal wins.
- [ ] Return a frontier of expected utility under declared scenarios, downside robustness, policy sensitivity and execution fragility. Expose tradeoffs before offering a user-selected practical ordering.
- [x] Initial matched exhaustive small-pool benchmark with objective recovery, team recall and regret (126375c), including affordable-space correction and a real 48-loadout twelve-trial check. Broader partner/order/policy fixtures and comparisons with strong/external baselines remain open.
- [ ] Benchmark uncached/cached runtime and memory on declared hardware at several budgets. Set a product latency target from those measurements; do not invent completion-time promises.
- [ ] Reevaluate finalists on frozen later scenarios and independent evidence. Separate solver uncertainty, finite-sample uncertainty, source uncertainty and human-model uncertainty; current utility bounds are not confidence intervals.

### M6 — finish usable team-building workflows

- [x] Initial explicit confirmed-owned-form search and headless roster overlays (9a254c5). This searches restricted combinations rather than filtering a global shortlist; remaining specimen/move/resource/eligibility gates below still apply.

- [ ] Deliver clear Open discovery, Build around a Pokémon/core, Review my team, and Find teams I can build flows.
- [ ] Implement genuine collection-constrained generation/evaluation alongside global discovery. Report feasible alternatives and the cost/performance tradeoff of missing global candidates without modifying global scores.
- [ ] Recheck finalist specimens, exact moves/IVs/CP/build state and relevant resources. Keep reference builds and real specimens distinct.
- [ ] Produce an executable playbook: lead responses, safe/panic pivots, sacrifice rules, shields/energy, likely counterplay, closer setup and recovery after common errors. Attach each important claim to supporting scenarios/traces.
- [ ] Make the output usable without JSON knowledge: names/forms/moves, why each member is present, weaknesses, difficulty, meaningful alternatives and a clear evidence state. Keep detailed research controls available under Advanced.
- [ ] Save roster, run history and selected teams locally with explicit import/export/delete flows. Preserve personal/meta separation and eliminate refresh loss.
- [ ] When evidence is insufficient, return useful facts and labeled hypotheses plus the specific missing evidence; never fabricate confidence to fill the screen.

### M7 — release, check and maintain

- [ ] Clean-checkout engine/API/CLI examples pass on supported Python/platform combinations. Package metadata and installation instructions match the supported launch route.
- [ ] Exercise full workflows in a real browser at mobile and desktop sizes, including species selection, anchored search, collection import, report selection, cancellation, refresh/restart, errors and export/import.
- [ ] Verify the actual Android launch/usage path separately from emulation. A future native or hosted app is an adapter/delivery decision; it does not replace engine validation.
- [ ] Ensure source promotion invalidates affected runs/caches and can roll back. Expired rules/data cannot silently appear current.
- [ ] Freeze a release benchmark/evidence manifest, supported-feature matrix and known limitations. Review independent evidence and prospective results before promoting competitive claims.
- [ ] Update this roadmap and delivery status on each shipped milestone with commit, validation result and unresolved acceptance work.

## Acceptance: when to call it complete

| Gate | Must be demonstrated |
| --- | --- |
| Functional | All four user workflows return full-team results and useful plans through the shared engine, without manually constructing opponent JSON for ordinary use. |
| Portable | A documented fresh checkout can reproduce a saved analysis without an app or ChatGPT; app/API/CLI agree. |
| Mechanical | Every advertised ruleset/mechanic is covered by reviewed independent evidence and boundary tests; unsupported scope is explicit. |
| Human | Decisions use only available information; behavior and execution assumptions visibly affect outputs; measured models pass held-out checks or abstain. |
| Strategic | Search quality is measured against small-pool exhaustive results and declared baselines; counterplay and later holdouts are included. |
| Practical | Recommendations include build feasibility when requested, failure/recovery plans, execution requirements and clear alternatives. |
| Durable | Jobs, rosters, reports and data versions survive ordinary restarts; updates, migration and rollback are tested. |
| Honest | No unvalidated trajectory is sold as an actual win probability, no guaranteed ladder win rate, and no global completion claim when an advertised gate is still open. |

Software completeness and empirical competitive validity have separate evidence. Coding can finish the missing implementation; current real-game observations and human data are needed to establish accuracy. Synthetic tests cannot manufacture that evidence. Progress on independently useful software should continue while those datasets are assembled.

## Existing issue mapping

| Issue | Roadmap home | What remains |
| --- | --- | --- |
| [#29](https://github.com/Aeacb-1227/countercurrent/issues/29) | M2 | Independent mechanics/replay parity and exceptional routes; some original scheduler implementation gaps have since been fixed. |
| [#67](https://github.com/Aeacb-1227/countercurrent/issues/67) | M2 | Complete source-to-simulation dependency audit and independent boundary evidence. |
| [#41](https://github.com/Aeacb-1227/countercurrent/issues/41) | M2 | Review/promote the outstanding source change with provenance and relevant regressions. |
| [#33](https://github.com/Aeacb-1227/countercurrent/issues/33) | M3–M6 | Joint strategy/moves/team optimization, real evidence, human calibration and measured advantage over baselines. |

Do not close these issues from documentation changes, test counts alone or simply enabling the strategic-ranking flag.

## Next implementation batch

B1–B5, M0's roster import diagnostics and M1's shared versioned request adapter/capability query shipped in the checkpoints above. Headless open/core/review, initial owned-form search and coverage continuation are available, with remaining specimen/build-cost constraints explicit. For the owner's current priority, continue reviewing the wider project, improve unusual typing/loadout comparisons, and expand the exhaustive-reference benchmarks to diverse partner/move/order cases. In parallel with implementation planning, M2/M3 still require independent mechanics and representative dated scenario evidence; M4 still needs information/decision/execution models. More fixed policy names or full form representation alone will not complete M4/M5.

At the end of each batch, record: exact commit, changed behavior, acceptance checks run, remaining defects, evidence still missing, and the next unchecked task. Save reproducible manifests rather than relying on a chat's memory. Keep each batch small enough to review and resume after a usage limit.
