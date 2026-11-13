# Agents

Read [docs/TODO_FOR_AGENTS.md](docs/TODO_FOR_AGENTS.md) before choosing a task.

# Save the owner's battle logs in the repository

When the owner sends a battle log, commit it in `data/battle_logs/` using
[that folder's README](data/battle_logs/README.md). Keep the raw note verbatim.
Do not invent a missing battle date, a per-battle lead, or Pokémon he did not
name. A post-set rating is not the rating before each battle. Session leads
stay on the session record. Opponent-only summaries go in `data/meta/` without
his wins, rating, or team. Do not commit videos, other players' names, consent
records, exact private rosters, or raw battle data from other sites unless
those sites' terms allow it. Team search does not open this folder on its own.

# November 6: contextual timed banking beyond one Fast Attack

[Timed banking checkpoint](docs/TIMED_BANKING_2026-11-06.md) extends the opt-in
`public_counterplay` comparison to earned equipped charge thresholds needing
several Fast Attacks. The entire wait must survive the public-source race
bound without spending a shield. At arrival, every ready equipped throw keeps
separate opponent shield/call continuations and public CMP branches. The plan
commits only the next Fast Attack and replans after new public information.
Selection is restricted to the publicly known final opposing survivor;
longer midgame switch/alignment trees, stat effects during the wait, equal-time
regret and measured human shield likelihood remain unresolved. The owner's
contextual strategic requirement is recorded; no universal owner banking rule
is pending. A native resumed-endgame fixture changes a loss into a win, with
unsafe waits and immediate cheaper KOs retained as negative controls.

# November 6: revealed opposing backline counter-switches, no hidden roster

[Publicly seen counter-switch checkpoint](docs/REVEALED_COUNTER_SWITCH_2026-11-06.md):
`public_counterplay` now considers each source-validated, previously
observed living opposing Pokémon as a possible *reactive answer to our
voluntary switch* when every survivor is known and the public cooldown
might allow switching. It evaluates the new observed species' own
typing, moves, HP and energy, not the old active's surrogate.
Previously dealt damage and banked energy persist when the previous
active is benched. Still unknown or source-missing backlines prohibit
optimistic proactive-pivot selection; real input reaction, CMP queue and
independent 2026 video timing parity remain to be validated. This is
a synthetic teamwide adversarial policy increment, not human win-rate
calibration.

# November 6: CMP counterplay, charge cancellation and future earned-energy threats

[New source-only CMP continuation checkpoint](docs/PUBLIC_CMP_COUNTERPLAY_2026-11-06.md)
extends the `public_counterplay` policy with both possible priority orders
when enemy Attack is source-uncertain; same-turn charged threats and
cancellation without spending the slower fainted Pokémon's energy; source
stage effects before a second charge; and optional post-charge opponent
Fast completion. It fixes a serious prior oversight: the possible opposing
Charged Attack list is **not frozen to the first window's energy**, so a
newly earned nuke is considered later. Internal three-Pokémon native
resolution tests pass separately from still-unverified 2026 real-game
animation, CMP trigger and switch/catch timing. Never promote hypothetical
128-cell battery utility into ladder win probability.

# November 6: source-only two-window counterplay and full-team opportunity cost

[The next strategy checkpoint](docs/PUBLIC_COUNTERPLAY_2026-11-06.md)
implements `public_counterplay` as an opt-in, bounded maximin two-decision
policy. It enumerates own charged/fast/voluntary-switch actions and public
opponent charged/fast/shield/call responses, with uncertain stage effects
and fast-interruption branches. All three own HP/energy/shields influence
choices. It does not read actual hidden attacks or opponent bench; possible
unknown counter-switch is flagged and excludes proactive switch from the
selected action. The saved 128-cell hypothetical full-team adversarial
comparison is a sensitivity study, NOT a live calibrated win rate or a
2026 scheduler-parity result. Next: tested CMP/catch timing, known revealed
counter-switch trees, regret and empirical play-reaction calibration.

# November 6: teamwide reserve shielding can save BOTH opening shields

[The new conditional reserve handoff](docs/TEAMWIDE_SHIELD_RESERVE_2026-11-06.md)
adds `team_reserve_pressure` and `team_reserve_bank` to full 3v3 tests.
When the active lacks a ready charge, a demonstrably stronger healthy teammate
may justify **calling an already credible lethal attack even with both shields
unused**. This requires observed opponent Fast Attack, source-wide upper-bound
bench survival and no affordable charged stat-stage effects; otherwise the
older conservative shield rule stays. Run the saved 36-cell hypothetical
sensitivity battery against `public_threat` and always-shield/preserve
baselines. This is not a full opponent-adaptive planner or calibrated PvP policy.
Next: contingent 3v3 best responses, actual 2026 timing and human evidence.

# November 6: public-only lethal-nuke shielding (conditional research)

[First credible-threat counterplay increment](docs/PUBLIC_NUKE_SHIELD_2026-11-06.md)
adds opponent shield decisions using *observed completed moves*, public
energy ranges and the full legal source-possible Charged Attack envelope.
It does not inspect the actual hidden thrown move: early cheap moves can be
called before any meaningful nuke is affordable, while possible lethal moves
can provoke shields even when the actual throw is a bait. Source uncertainty
conservatively protects. Two named policies are available in complete-team
comparisons, including frozen holdouts. No human calibration, strategic
optimality or universal nuke timing inference is claimed. Next: teamwide
shield opportunity costs and adaptive attacker/defender best responses.

# November 6: optional elapsed real-time switch clock (research only)

[First conditional clock implementation](docs/ELAPSED_SWITCH_CLOCK_2026-11-06.md):
a distinct millisecond countdown can now be passed explicitly to the 3v3
simulator and full-team experiment requests. Declared animation time advances
the 45-second lock without inventing extra PvP turns. It is **not** automatic,
live-measured, calibrated, or suitable for timing-based ladder win claims.
Independent footage and public-history decision modeling remain the next
critical #119 step. The default legacy turn-clock proxy is still labeled
unverified.

# Active work order — reviewed November 5

Read [CURRENT_PLAN](docs/CURRENT_PLAN.md) for current implementation status,
strategy priorities, objective-data delegation, plan supersession and acceptance.
The data agent's executable assignment is
[OBJECTIVE_DATA_COMPLETION_HANDOFF](docs/OBJECTIVE_DATA_COMPLETION_HANDOFF.md).
Older checkpoint counts and “next” directions below are historical. Refresh live
main/PR/CI/source state before resuming; pending PRs are not shipped features.

# November 5: historically retained equipment coverage

The default battle catalog now supplements the intact upstream pin with Return,
Frustration, 535 separate purified identities (including Mega/Primal routes),
retained Incarnate signature moves and the reviewed Sableye/Chandelure update.
Spewpa, Cosmog and Cosmoem receive independently cited release overrides.
Smeargle enters with one Charged Attack; fictional two-charge combinations are
excluded. See [implementation and remaining evidence](docs/HISTORICAL_BATTLE_COVERAGE_2026-11-05.md).
The new `Battle form coverage` workflow enumerates/classifies every actual
equipment profile and exercises every modelable entry in all eight rulesets.
Historical acquisition constraints remain explicitly unverified. Preserve the
new complete battle catalog and raw `source_only=True` audit distinction.

# November 5: exact moveset facts feed joint complete-team search

Read [the implementation checkpoint](docs/LOADOUT_ATLAS_2026-11-05.md). The persistent
index combines stats/typing and every source-declared exact ordinary equipment
choice, with a separate Smeargle acquisition disposition. Source changes refresh
affected partitions. Native search can consume this pool with `--loadout-atlas`;
it selects complete ordered triples and their actual moves/policies together.
Do not choose species first and replace the selected equipment with recommended
sets. `team_characteristics` records exact stats, effects and backup routes;
trait totals never become a team score. Contextual role evaluation/search recall
improvements remain the next #115 work, alongside independent validation.

[PR #116](https://github.com/Aeacb-1227/countercurrent/pull/116) repairs missing
generated Mega Levels 1/2. [PR #117](https://github.com/Aeacb-1227/countercurrent/pull/117)
connects Aegislash and Minior; see their source-model and forecast boundaries.

# November 4: opt-in wrong charged-button sensitivity, reconciled for modern main

The paired execution workflow accepts `wrong_charge_probability`. The error controller receives only affordable **own** equipped charged buttons and the intended command; it cannot inspect hidden opposing state. It can select a button outside the frozen policy's intended move-use commitment, but never an unequipped or unaffordable move. Zero-rate trajectories preserve previous input-controller semantics. PR #114 integrated it onto current main after synthetic, cached/uncached, API/CLI and full CI checks passed; see [execution sensitivity](docs/EXECUTION_SENSITIVITY.md). This does **not** calibrate real human mistakes.

# November 1: survival-aware throw/bank/farm path completed

The shared scorer exposes `survival_protect` / `survival_preserve`, using public
source stat/damage envelopes and incoming action sequences to compare ready
throws, the whole coverage wait, fast finishes and a bounded catch delay. All
earlier policies remain; a separate open-search preset adds both new policies.

Read [completed scope, runnable example and acceptance](docs/SURVIVAL_CHOICES_2026-11-01.md).
The visible-opponent-stays bound includes unknown fast phases, energy costs,
shields, stage effects, Disguise and possible losing CMP. Missing facts or
computational exhaustion remain unknown. Controlled full-team cases show both
a repaired lethal bank and a conservative wrong read that still loses. Morpeko
public history now records actual Dark Aura Wheel when it resolves.

This completes the bounded survival decision software path, not adaptive
countersearch, optimal human play or independent game/human validation. PR #101
records the reconciled survival implementation and final checks; #114 has since
merged the reconciled #110 wrong-button work, while #107's belief work remains
separate. Changed batteries need a new history.

# Shield-phase charged-move commitments

`charge_strategy_mode: shield_phases` ranks a build by one battery-wide pair of
move subsets: moves usable while public shields, intact Disguise, or no living
target remain, and moves usable otherwise. Static subsets stay inside that
space, so the selected lower bound cannot fall below them merely because a
fixed policy throws an added move. `full_equipment` remains the default and can
still show that loss. Bait counts, per-opponent plans, catches, farms, endgames,
damage forecasts, and optimal human play are not searched. See
[joint charge search](docs/JOINT_CHARGE_SEARCH.md).

# October 30 public-history and catch-policy checkpoint

The Mega integration was merged through [PR #96](https://github.com/Aeacb-1227/countercurrent/pull/96), including all four Mega formats, capped effective-level hypotheses, automatic attacks and consistent strategy replay. Main CI passed on merge `70a82502484613d62586353497efb062769db2fa`.

The next increment adds immutable version-1 public battle history and optional `catch_guard_protect` / `catch_guard_preserve` policies through the shared scorer. It tracks first sightings, public HP-bar ranges, remaining counts, seen attacks and conservative energy/cooldown ranges. The guard considers one fast-move delay against a known low-HP sacrifice, with locked/unknown cooldown, low own HP and energy-cap controls. Earlier policies remain available; normal agent examples include the guard alongside their baselines.

Read [the exact policy scope and next work](docs/CATCH_GUARD_2026-10-30.md). Synthetic full-team fixtures show both a catch avoided and a wrong read that loses a charge race. This is a bounded conditional hypothesis, not a calibrated “most likely” prediction. Next: feasible-energy and lethal-race branches, richer throw/wait/farm comparison, opponent counterplay and held-out human evidence. Source review #99 and independent game/device acceptance remain open.

Earlier checkpoints follow.

# October 30 integrated Mega checkpoint — current resume priority

The reconciled Mega implementation in [PR #96](https://github.com/Aeacb-1227/countercurrent/pull/96)
retains all four Mega formats and main's disclosed capped effective-level model,
and adds source-declared automatic extra attacks, correct complete move-use
commitments and frozen replay. Master discovery keeps the level-50/51 ×
ordinary/Super-Max profile product. Read [the integration checkpoint](docs/MEGA_INTEGRATION_2026-10-30.md).
The integrated tree passed 706 core, 196 research and 19 frontend checks,
syntax and offline workflows locally. Live parity and source review #99 remain
separate open gates.

Current code priority: continue the existing public-information/history boundary
and bounded legal catch/endgame policies, connecting their actual decisions to
full-team search and frozen replay. Preserve the earlier policy baselines;
do not describe an uncalibrated tactical hypothesis as a learned human probability.

## Earlier October 30 resume audit

Audit and finish existing work before adding a new opponent policy. Main was verified at `8ee10f3c62eace176be1f239b5cb9efb355999f1` (303 exact Git blobs; 691 core, 196 research and 19 frontend checks passed locally, plus syntax/offline workflows).

**Resume open [PR #96](https://github.com/Aeacb-1227/countercurrent/pull/96) first.** Commit [8c38709](https://github.com/Aeacb-1227/countercurrent/commit/8c38709076b024ec549016ff20b0a9cc10606b38) fixes automatic Mega extra attacks being omitted from move-use commitments, workload counts and frozen/execution replay. Its final local checks passed 696 core, 196 research and 19 frontend tests (911 total), syntax and offline workflows. The code remains on the feature branch. Reconcile main's existing multiple-Mega-format interfaces and capped-Mega scaling hypotheses before merging; do not overwrite these with older branch files. Review source update [#99](https://github.com/Aeacb-1227/countercurrent/issues/99) separately.

Read the [October 30 audit and implementation sequence](https://github.com/Aeacb-1227/countercurrent/blob/8c38709076b024ec549016ff20b0a9cc10606b38/docs/RESUME_AUDIT_2026-10-30.md). It records 50 newly retrieved public opponent reports with missing actual battle dates/identities, the October 31 forecast boundary, the preliminary Mega Chandelure screen, the reproduced repair and concrete catch/endgame acceptance fixtures.

The existing public-information timeline and throw/hold, switch/stay, shield/cast/backline evidence components are not yet connected to the 3v3 scorer. Resume that foundation: observed HP/faint/re-entry history, switch availability and energy beliefs, then bounded legal throw/wait/farm/catch-response evaluation and full-team integration. The oracle catch stress policy is not a human predictor. Calibrated “most likely” claims require independent decision evidence; conditional tactical hypotheses can be developed while that evidence is gathered.

Earlier dated checkpoints below describe their historical priorities and acceptance evidence.

# October 13 checkpoint

User priority: Little Cup first, broad public data beyond a personal log, no ownership/familiar-species bias in global discovery, and progression beyond Ace. Mimikyu/Cramorant/Morpeko are connected to team search and tactical hypotheses. Little/Great/Ultra/Master scopes share the runner with separate stats and cache keys. Master discovery includes level 51 and legal one-buddy team allocations. See [implementation](docs/SPECIAL_AND_MULTILEAGUE_2026-10-13.md) and [Little Cup research](docs/LITTLE_CUP_RESEARCH_2026-10-13.md). Broader mechanics/human calibration, actual timeout results and Mega third-slot rules remain open. Historical checkpoints follow.

# START HERE — Countercurrent project handoff

**October 12 completion/bug-fix continuation:** [PR #86](https://github.com/Aeacb-1227/countercurrent/pull/86) fixes format/rules contradictions and source-release scope, retains every scored cell, connects static move-use commitments to joint search and frozen holdout/execution, and persists explicit rosters/selected teams with revision-safe local storage. See [completion checkpoint](docs/COMPLETION_CHECKPOINT_2026-10-12.md), [ruleset preflight](docs/RULESET_PREFLIGHT.md), [joint charge search](docs/JOINT_CHARGE_SEARCH.md) and [durable workspace](docs/DURABLE_WORKSPACE.md). Original contingent-strategy, future investment, independent mechanics/human/current-opponent evidence and supported-device acceptance work remain open.

Fresh-checkout follow-up: a Git archive passed the five offline capability/source/scenario/saved-review-holdout/execution workflows on Python 3.12/Linux. Reproduce with `python scripts/offline_smoke.py`. Outputs are temporary fictional fixtures; no browser, credentials, external network or personal files are needed. Cross-platform and physical Android delivery remain open.

## Latest verified checkpoint: cache and run-input integrity

**Verified cache/source/input integrity checkpoint:** [PR #85](https://github.com/Aeacb-1227/countercurrent/pull/85) merged as [e46cd5e](https://github.com/Aeacb-1227/countercurrent/commit/e46cd5e6544e0aa6d58faca4cea75125a7e67bd4). Matching-checksum cells can no longer inject utility 9 or contradictory terminal states into team scores: cached and fresh cell protocols are validated before reuse/write/scoring, with invalid rows retained. Each scoring workflow captures source/input snapshots; multiround/guided/benchmark/continuation contexts, ready profiles, frozen parents and execution profiles remain isolated from caller callbacks/edits. Direct execution rejects loaded-engine/disk drift before battles. The source-callback/restore regression now matches initial/cached/fresh results at [0.5, 0.5] with two resolved cells and two cache hits. CI confirmed 621 core, 195 research and 13 frontend tests (829 total), syntax and seven bundled offline workflows. The local environment disconnected during saving; tested pending changes were recovered through GitHub, then the recovered exact version passed PR CI before merge. See [BATTLE_RESULT_INTEGRITY](docs/BATTLE_RESULT_INTEGRITY.md). Source authenticity, independent game/human parity, live eligibility and broader planned engine work remain open.

**Coverage-banking checkpoint:** [b9fe177](https://github.com/Aeacb-1227/countercurrent/commit/b9fe177e614203cd8195e6c0e1189baf772d2278) adds optional protect/preserve policies that consider reachable unaffordable attacks using own equipment/energy and public typing/shields. Old policies remain; ordinary agent examples add the banker to the declared battery. All 814 tests, main CI and seven fresh-archive offline workflows passed. Positive and negative race fixtures prove the policy can help or lose through waiting. A nine-strategy, 72-cell fictional source fixture resolved all cells: full-equipment typed-ready had robustness 0/aggregate 0.5, while the banker and older overfarm policy both scored 1/1. This is no universal/live advantage claim. See [COVERAGE_BANKING](docs/COVERAGE_BANKING.md). Survival/opponent-state/endgame lookahead and full contingent optimization remain open; #79/#83 retain progress notes and stay open.

## Earlier functional completion: actual ready-specimen search

**Actual supplied ready-specimen search:** [9ddd2df](https://github.com/Aeacb-1227/countercurrent/commit/9ddd2dfc9de584e0ba161572c1ee2f26b8c3a305) adds a separate zero-investment generator/evaluator over supplied confirmed-ready equipment, IVs, current CP and explicit/uniquely derived effective levels. It preserves raw roster facts and every missing/conflicting/ambiguous diagnostic, attaches all matching specimen IDs, and applies no power-up/TM/move/evolution/buddy changes. The fingerprinted exact build pool replays through shared Python, saved CLI and authenticated experiment API; exact anchors cannot fabricate reference-stat profiles. Frozen holdout preserves current stats/order/policies. Public Specimen IV lists and Roster record lists are now defensively immutable. All 603 core, 187 research and 13 frontend tests passed (803 total), including 17 new profile/pool/immutability/workflow checks; main CI, syntax/whitespace and seven offline workflows passed, also from a fresh Git archive. A saved fictional four-profile query exhausted 24 ordered teams with all 192 discovery and 192 holdout cells resolved; the normal saved CLI replay matched every scoring result with 192 cache hits and zero misses. See [READY_COLLECTION](docs/READY_COLLECTION.md). Future build/resource constraints, live eligibility, contingent strategies and independent human/game validation remain open.

## Earlier functional completion: equipment and move-use strategy

**Equipped moves versus finite move-use strategies:** [6630819](https://github.com/Aeacb-1227/countercurrent/commit/663081935780292cab7f070159a903c4782788db) adds a separate saved CLI/Python comparison that exhausts nonempty charged-move subsets across all three equipped members (up to 27 masks) under declared named policies. Equipment/stats remain intact; charge choices, farm thresholds and own observable options honor the mask. Every strategy/cell is retained, and one commitment is selected across the complete battery rather than per opponent outcome. Raw fixed-policy losses remain visible; the expanded best lower-bound objective retains every restricted strategy. All 583 core, 187 research and 13 frontend tests passed (783 total), including eight analysis/workflow and five scheduler checks; main CI, JavaScript syntax and whitespace passed. Six bundled offline workflows also passed from a fresh Git archive on Python 3.12/Linux. The nine-strategy, 72-cell source fixture resolved all cells and exposed −0.25/−0.5 fixed-policy utility changes after adding Acid Spray to Earthquake Quagsire; the restricted/expanded best objectives both remained (1.0, 1.0). This is a fictional battery, not measured ladder performance. See [CHARGE_STRATEGIES](docs/CHARGE_STRATEGIES.md). Normal team-search integration, contingent lookahead and optimal human strategy remain open, so #83 is not closed.

## Earlier functional completion: durable jobs and Shadow IV defaults

**Durable jobs and Shadow IV defaults:** [fa62051](https://github.com/Aeacb-1227/countercurrent/commit/fa62051d9a93afe5bda738e70c07d44fd2ff50fd) saves private HTTP job requests/results, cancellation and interrupted restart state in an integrity-checked SQLite history outside Git. Explicit resume creates a linked attempt under identical source/engine dependencies, reusing completed cache cells; old results remain readable/exportable after restart or memory eviction. Loaded-code/dependency checks, input snapshots, queued cancellation and shutdown repairs prevent stale or orphaned runs. IV matchup analysis now infers Shadow damage factors independently from each exact source form, with disclosed boolean overrides (GitHub #80); CP/stats/CMP formulas are unchanged. All 575 core, 182 research and 13 frontend tests passed (770 total), including 24 new lifecycle/storage/Shadow checks; JavaScript syntax, whitespace and the five bundled offline workflows passed. See [DURABLE_JOBS](docs/DURABLE_JOBS.md) and [issue triage](docs/ISSUE_STATUS_2026-10-12.md). Collection migration, live eligibility, practical strategy and independent game/human validation remain open.

## Earlier functional completion: own-input execution sensitivity

[a4f2edc](https://github.com/Aeacb-1227/countercurrent/commit/a4f2edc883c6368ec98d080a5f5fd41535f53e82) adds isolated own-input profiles for missed throws/shields/voluntary and post-charge switches and a fixed charge-intent delay. The controller receives own commands and the turn clock only, with its own seed stream; existing game timing, damage, energy and chance rules remain unchanged. A zero profile reproduces the complete baseline trace/states; a controlled full-team regression changes winner when all own throws are missed. The paired analysis freezes every parent team/policy/order, varies only own execution, preserves all cells/trace-linked losses, reports paired utility bounds and counts, and never assigns calibrated skill/difficulty or reselects policies on disturbed outcomes. Saved CLI/Python/asynchronous API use the same battle-cell path, cache profile/seed dependencies and enforce the complete budget. All 551 core, 182 research and 13 frontend tests passed (746 total), including six analysis/workflow and seven scheduler/controller tests; JavaScript syntax and whitespace passed. A real two-team saved CLI check completed 28 cell visits with all 24 disturbed cells resolved. A one-turn throw-delay hypothesis changed both teams from ideal utility 0.5 to 0.0; the low-rate missed-input example stayed 0.5. These are synthetic sensitivity outcomes, not ladder rates or measured human error frequencies. See [EXECUTION_SENSITIVITY](docs/EXECUTION_SENSITIVITY.md). Counting/wrong-move/forced-replacement/latency/complexity models, recovery, observation/history/beliefs, lookahead and practical strategy optimization remain open.

## Earlier functional completion: opponent evidence ensembles

[6dd9432](https://github.com/Aeacb-1227/countercurrent/commit/6dd94326f82e25770e082411ff8c8adb19b091f6) ships version-1 complete-opponent-only evidence preparation, exact form/move/IV validation, existing meta-record projection with explicit alias/provenance mappings, reproducible unseen-move/IV/backline-order hypotheses and separate broad/adversarial battery sections. It scopes actual dates/format/league/recency, deduplicates declared copies, groups transitive creator/recording/source-family links, quarantines later crossing-family rows and prepares frozen later scenarios before candidate selection. CLI `--opponent-evidence`, Python and authenticated HTTP preparation use the existing scoring path; raw/effective inputs, exclusions, assumptions and optional frozen holdout are saved. All 545 core, 175 research and 13 frontend tests passed (733 total), including 17 preparation and four real-engine/CLI/authenticated-HTTP workflow checks; JavaScript syntax and whitespace passed. A real broad CLI workflow evaluated 200 teams with 311/1,669 constrained forms represented: all 6,400 discovery and 3,200 holdout cells resolved, with 12,832 discovery visits. The leading team scored 1.0 on discovery and 0.0 on the later fictional fixture under its frozen policy, demonstrating why discovery performance alone cannot establish general strength. The bundled evidence is explicitly fictional, not representative current meta or authenticated game observations. See [OPPONENT_ENSEMBLES](docs/OPPONENT_ENSEMBLES.md). M3 software connection improved; independent evidence, human decision/execution models, exceptional mechanics, contingent plans, exact collection costs and durability remain unfinished.

The owner asks to finish the original engine before treating remaining work as bugs, future features or interfaces. Read [FINISHING_STATUS](docs/FINISHING_STATUS.md) for substantive remaining gates and [COMPLETION_PLAN](docs/COMPLETION_PLAN.md) for acceptance criteria.

## Earlier stat-cache numeric integrity repair

[cbbbe92](https://github.com/Aeacb-1227/countercurrent/commit/cbbbe92bebeaad558255c8c88c66de576fd7349c) rejects nonfinite cached Attack/Defense, off-grid or out-of-bound levels, values below the source level floor when consuming partitions, boolean IV components and invalid eligible-count metadata. These checks run on computation, save, lookup and spread consumption; valid numeric caches retain their existing keys and formulas. Tests deliberately use matching payload checksums to establish that numeric validity is checked separately from byte integrity. All 524 core, 175 research and 13 frontend tests passed (712 total), including three new numeric/cache regressions; whitespace passed. No private data or existing caches are deleted. Continue the broader source/store/evidence/mechanics review; independent live-game and human validation remains open.

## Earlier stat/trait input integrity repair

[25fab19](https://github.com/Aeacb-1227/countercurrent/commit/25fab1973991b4d6d02f12da47d5f40192599a3d) validates trait-selector arrays before counting missing traits, rejects malformed IV containers and nonfinite/invalid level or CP-cap inputs with clear ValueErrors, and stores supplied list IVs as an immutable tuple in frozen BattleStats. The prior list alias allowed caller mutation to change recorded IVs while leaving calculated stats unchanged. Valid finite calculations and source eligibility remain unchanged. All 521 core, 175 research and 13 frontend tests passed (709 total), including five new boundary/immutability checks; whitespace passed. Source-overlap query and unusual-loadout example remain available. Continue the broader review; reproduced stat-cache shape validation accepts nonfinite Attack/Defense and off-grid levels and is queued next.

## Earlier unusual typing/loadout query

[88862f7](https://github.com/Aeacb-1227/countercurrent/commit/88862f774ccc921c7f270be92be2324fc4aa707a) adds no-battle CLI/Python typing and exact-loadout overlap queries across every pinned source form. Distinct Pokédex counts are separate from form counts; full-source and source-marked released/non-Mega scopes are both explicit. Source access/special mechanics are disclosed, oversized loadout spaces fail rather than silently truncate, and global optimizer eligibility is unchanged. See [source distinctiveness](docs/SOURCE_DISTINCTIVENESS.md) for commands and the locked Ledian example. All 516 core, 175 research and 13 frontend tests passed (704 total), including five catalog-overlap checks; JavaScript syntax and whitespace passed. Actual CLI checks covered all 1,751 forms across 162 typing groups. A broad anchored example evaluated 200 teams with 329/1,669 constrained modelable forms represented and all final cells resolved. Its leading Pachirisu–Ledian–Crocalor team had robust lower bound 2/3 and aggregate 5/6 under the existing six hypothetical/adversarial opponents, not a current observed meta or validated ladder probability. Exact source sharing counts found only Ledian ordinary/Shadow forms with Rollout/Acrobatics/Dynamic Punch; this is a factual discovery aid, not proof of viability. Next: repair reproduced trait-selector validation order and nonfinite stat-input errors, then continue the broader review.

## Earlier search-helper repair

[803dc64](https://github.com/Aeacb-1227/countercurrent/commit/803dc64cae99edb0294174e7e9a5330e3d517390) repairs iterator truncation in moveset mutations, preserves exact member counts when reordering, and honors zero search/result limits without consuming inputs. Invalid negative, boolean or noninteger limits now fail explicitly. All 699 tests passed. Follow [continued bug review](docs/BUG_REVIEW_2026-10-12.md). Next: further project-wide review and usable source comparisons for unusual typings/loadouts.

## Earlier input/cache boundary repair

[4eb6386](https://github.com/Aeacb-1227/countercurrent/commit/4eb6386ff3102f763693c781ab7058a8b3721fca) fixes malformed enums, roster slot-type coercion and uncaught SQLite cache failures. All 694 tests passed. JSON/JSONL roster imports now require actual move/IV arrays; valid unknown states and roundtrips remain unchanged. Saved runners preserve prepared inputs and return recovery guidance; failed HTTP jobs report cache errors directly. Follow [continued bug review](docs/BUG_REVIEW_2026-10-12.md). The reproduced helper defects were repaired in the latest checkpoint.

## Earlier refinement checkpoint

[80f8a2a](https://github.com/Aeacb-1227/countercurrent/commit/80f8a2ad5adffa991162cda249b33f2543367f1c) adds `--refine-report`: preserve leading tested finalists and explore bounded move/order neighborhoods, joint loadout changes and member recombination under the same full battery. All 687 tests passed. A real broad pair preserved all six seeded finalists, kept the best objective unchanged, added 129 teams and saved the complete 200-team parent. All species/untested combinations remain eligible; computation priority is not exclusion, and every evaluated result remains saved. The established broad proposal default remains because the unseeded mixed prototype had regressions. See [CHATGPT_RUNBOOK](docs/CHATGPT_RUNBOOK.md). Latest owner directive: continue useful implementation and thorough whole-project bug review until usage ends. Next reproduced defects: malformed enum types raise internal TypeErrors and SQLite errors escape the CLI.

## Earlier measured search-quality checkpoint

[126375c](https://github.com/Aeacb-1227/countercurrent/commit/126375c2669257b962da833ccd77c4e805772255) fixes affordable small-pool optimization: evaluate the whole declared ordered-loadout space once when it fits the total candidate allowance. A six-team case now needs its actual 12 cells rather than a 36-cell multiround estimate. The new [SEARCH_QUALITY](docs/SEARCH_QUALITY.md) CLI compares bounded trials against exhaustive results with full saved requests and lower-bound recall/regret. All 674 tests passed. In a real 48-loadout six-scenario benchmark, budgets 4/12/24/48 recovered the best objective in 0/3, 0/3, 2/3 and 3/3 seeds respectively; all 4,608 reference cells resolved. This measures discovery-battery search quality, not live-game accuracy. Next: more diverse tractable fixtures and improved partner/move/order proposals, plus independent mechanics/meta/human evidence.

## Earlier continuation and full modelable-form sweep

[3287b06](https://github.com/Aeacb-1227/countercurrent/commit/3287b0687a5bf9adb8308dde4ebf2772a32e7aa7) adds saved-report continuation: prioritize missing forms, retain strong earlier finalists, and reevaluate a cumulative shortlist under the identical full battery. All 667 tests passed. An actual five-batch six-scenario sweep evaluated 1,000 distinct teams containing all 1,670 modelable forms, retained 200 finalists and resolved their 19,200 final cells. Completed parents survive interrupted cache storage and can continue with a fresh cache. Follow [AGENTS.md](AGENTS.md) and [CHATGPT_RUNBOOK](docs/CHATGPT_RUNBOOK.md); full form representation is separate from exhaustive partners/moves/order/IVs/policies and empirical accuracy. Next: small-pool search-quality benchmarks and stronger overlooked-form exploration. Earlier checkpoints below describe their historical scope.

## Earlier coverage checkpoint

[02f25d7](https://github.com/Aeacb-1227/countercurrent/commit/02f25d7cf5709fa97c032c33a3c776303bff0908) adds balanced form sampling, prior-generation exposure in restarts, quick/standard/broad budgets, and evaluated form/absence ledgers. Start routine agent work with [AGENTS.md](AGENTS.md), then capabilities and the saved summary. All 661 tests passed. A real broad six-scenario search evaluated 200 teams and represented 438/1,670 modelable forms with all 19,200 final cells resolved. Next: coverage-aware continuation across saved runs, then complete species sweeps and stronger search/evidence validation. Do not claim the remaining 1,232 forms were evaluated or that one represented loadout exhausts a species.

## Latest request/capability checkpoint

[addc2b1](https://github.com/Aeacb-1227/countercurrent/commit/addc2b1448e31d879444627354797eea2bd2e633) adds strict version-1 request envelopes, `/api/team-builder` and `python -m countercurrent.run_search --capabilities`. Legacy requests work, and versioned Python/CLI/HTTP requests agree. All 654 tests passed; a versioned collection CLI run completed. Read [ENGINE_API](docs/ENGINE_API.md) and [CHATGPT_RUNBOOK](docs/CHATGPT_RUNBOOK.md). Current owner priority: make everyday ChatGPT runs simple while increasing actual evaluated species/form coverage so off-meta candidates are not overlooked. Measure and disclose uncovered species; source presence does not count as battle evaluation.

## Latest engine adapter checkpoint

[91aa85f](https://github.com/Aeacb-1227/countercurrent/commit/91aa85f9fd67372d969ec81667f8df781675d922) shares `run_request` across Python, saved-run CLI and existing HTTP search routes. All 460 core tests passed; two conformance tests exercise all three search kinds through real Python/CLI/authenticated HTTP calls. Results, requests, coverage and dependency hashes match. Next M1 work: a versioned request wrapper and capability query, followed by remaining durability/eligibility gates. Use [CHATGPT_RUNBOOK](docs/CHATGPT_RUNBOOK.md) for execution.

## Latest collection checkpoint

[9a254c5](https://github.com/Aeacb-1227/countercurrent/commit/9a254c533da3419fa71a1958a3f5e9c0546839b9) adds saved-run `--roster` overlays and `--owned-forms-only` restricted generation/evaluation. Roster source conflicts are actionable in API/overlay/summary output; unknown data stay unknown. All 646 tests passed, and a real fictional-roster CLI search completed. Read [CHATGPT_RUNBOOK](docs/CHATGPT_RUNBOOK.md). M0's listed repairs are shipped; M1's unified request/API contract is next. Complete specimen/build-cost search, current eligibility, human execution and empirical validation remain open.

## Latest usability checkpoint — saved headless searches

[672310a](https://github.com/Aeacb-1227/countercurrent/commit/672310a032d92d142e4f82d057bca138d99bc4f5) adds `python -m countercurrent.run_search`. Read [CHATGPT_RUNBOOK](docs/CHATGPT_RUNBOOK.md) before running team searches through an assistant. It supports existing request files, quick anchors, optional frozen holdouts and private saved reports/summaries/manifests. Eight real-engine regressions and all 449 core tests passed; three actual CLI workflows completed. The shared request/API contract and larger validation/search milestones remain open. Next small work remains roster-import source-conflict diagnostics and collection feasibility integration.

## Latest software checkpoint — October 11 repair batch

[6ec02e2](https://github.com/Aeacb-1227/countercurrent/commit/6ec02e2e75b85aedce172ba75ae690ec0f3ff29f) repairs audit B1–B5: journal/meta isolation, native optimizer compatibility, cosmetic meta aggregation, reusable iterators and consistent league scope. All 629 tests passed. Read the [repair checkpoint](docs/COMPLETION_PLAN.md#repair-checkpoint--october-11-2026) for details and old-journal compatibility. Next: roster import source-conflict diagnostics, then M1's shared engine contract. Larger research/validation milestones remain open. The planning checkpoint below is historical.

## Current planning checkpoint — October 11, 2026

Read [COMPLETION_PLAN](docs/COMPLETION_PLAN.md) first for the current goal,
implementation order and acceptance gates, then the
[current architecture/code audit](docs/AUDIT_2026-10-11.md). The reviewed main
baseline is c25a07a (PR #78), with 427 core Python, 175 research and 13 frontend
tests passing. Five reproduced defects remain open in the audit; this checkpoint
changes documentation only.

The owner clarified that completion means a reusable repository-runnable team
builder and eventual app accounting for human decisions, execution and material
GBL conditions. It must include practical playbooks and genuine collection-team
search alongside independent global discovery. Older "current"/"latest" blocks
below are historical snapshots. Do not rebuild already working features or
claim that synthetic test success establishes real-game/human validation.

## New software checkpoint: connected local research application

Read [delivery status](docs/DELIVERY_STATUS.md) and [application guide](docs/RUNNING_COUNTERCURRENT.md) first.
Run `python -m countercurrent` to start the dependency-free local dashboard.
A runnable full-3v3 experiment engine now supports source-based open/anchored
search, exact submitted-team edit comparisons, diverse non-oracle policies,
explicit finite budgets/coverage, reusable dependency-hashed cache cells,
and frozen-policy new-scenario evaluation without reselecting policies on tests.
The dashboard also connects source traits/loadout tradeoffs, decision replay,
scoped human-evidence heldout baselines and a private personal battle journal.

This is a **research software implementation**, not a certified strategic
optimizer or proof of the project's complete competitive-intelligence mission.
The ranking eligibility guard remains false. Source/CPM truth, current legality,
2026 live-game parity, human calibration, exceptional routes, investment
priorities and native mobile deployment retain their separate acceptance gates.
No user roster or account history is imported. Browser access remained blocked by a saved permission setting;
visual UI validation remains unchecked. Core HTTP integration and static JS
checks are available in CI. Existing unresolved issues must not be closed merely
because this implementation ships.

Historical engineering checkpoints below are retained; refresh live main and CI.

**Updated: October 10, 2026.** This is the durable cross-chat project memory.
Repository: https://github.com/Aeacb-1227/countercurrent (private; owner Aeacb-1227).
Read this, README.md, docs/ENGINE_DESIGN.md, docs/AUDIT_2026-10-09.md,
docs/PREDICTION_VALIDATION.md and latest PR/CI state **before making changes**.

## Objective fact-chain correctness follow-up — Oct 10, 2026 (most recent)

Merged [PR #63](https://github.com/Aeacb-1227/countercurrent/pull/63),
[PR #64](https://github.com/Aeacb-1227/countercurrent/pull/64),
[PR #65](https://github.com/Aeacb-1227/countercurrent/pull/65),
and [PR #66](https://github.com/Aeacb-1227/countercurrent/pull/66).
Latest checked `main` commit:
`dc62d753eeb05a872dc464ffcb7f2dde8e81b6dd`.
Actual merged-main [CI run 38083139419]
(https://github.com/Aeacb-1227/countercurrent/actions/runs/38083139419)
passed **337 core + 153 research tests = 490 passing**, with zero
failures. This checkpoint precedes this documentation-only update;
verify its merged-main CI separately.

**Fixed, with failing-before/passing-after GitHub Actions proof:**

- Source-only type relation counted immunity-style resistance as one
  step, incorrectly asserting neutral dual-type coverage. It now counts
  two resisted steps and cross-checks all 18×171 type matchups.
- Secondary `LiveBattleDataAdapter` CP/CPM arithmetic accepted
  invalid IV triples and rounded fractional or coerced levels instead
  of rejecting them.
- Symbolic type coverage silently considered unrecognized, empty,
  duplicated or malformed defender types neutral instead of invalid.
- The stat catalog hardcoded Shedinja to 10 HP at *every* level;
  verified 15 Stamina IV at level 50 is **13 HP**. Restored the
  ordinary minimum-10 HP formula and invalidated **only Shedinja's**
  stale 4,096-IV cache partitions, leaving other forms' caches valid.
- Low-level Charged/Fast/CMP transition primitives accepted a
  combatant that was **already fainted before starting a new attack**;
  they now reject these impossible initial states while retaining
  simultaneous KO resolution from initially alive actors.

**Evidence and exact red/green cases:** read
[docs/AUDIT_OBJECTIVE_CHAIN_FOLLOWUP_2026-10-10.md]
(docs/AUDIT_OBJECTIVE_CHAIN_FOLLOWUP_2026-10-10.md).
The previous unmerged `audit/objective-fact-chain-pass` finding
that `bool(isMegaMove)` is a **confirmed** parser bug was too strong;
present nonboolean values are validated/rejected *before* conversion.
Do not change code or report a confirmed bug based solely on that claim.

**This is a PARTIAL mechanical correctness audit**, not full independent
Niantic live 2026 simulator parity. Follow open [issue #67]
(https://github.com/Aeacb-1227/countercurrent/issues/67) for remaining
source→simulation audit obligations and [issue #29]
(https://github.com/Aeacb-1227/countercurrent/issues/29) for gameplay
phase-trace parity. Pinned third-party source is not automatically
current legal game data; upstream [issue #41]
(https://github.com/Aeacb-1227/countercurrent/issues/41) remains open.
The optional personal roster remains EMPTY, no battle history or
ownership is to be imported, and the experimental `BattleRecord`
continues to prohibit strategic-ranking eligibility. Do not advance
into meta recommendations or claim a calibrated win rate.

## Manual dispute adjudication and heldout-source leakage guards — Oct 10, 2026 (latest)

Merged [PR #61](https://github.com/Aeacb-1227/countercurrent/pull/61),
main commit `1862af0371354a54586c5380161a3aaa31becedc`.
PR-head GitHub CI passed **335 core + 147 research = 482 tests**.
Verify latest main CI before saying the merged-main result has passed.

**Implemented (local/private research tools, not real-game parity):**

- [ADJUDICATION_AND_HOLDOUT_GATES]
  (docs/ADJUDICATION_AND_HOLDOUT_GATES.md) describes the workflow.
- `research_engine/reviewer_adjudication.py`: accepts a third reviewer's
  explicit disposition for **every** exact observation disagreement,
  overlapping but different interval and unpaired annotation; binds
  source files to both original canonical JSON SHA256 digests and a
  fixed time-alignment tolerance. Rejects stale/duplicated/omitted
  findings, selecting an observation from a reviewer who never made
  it, selecting without a cited frame/explanation, and claimed
  adjudicators matching the original reviewers. Never auto-generates
  a supposedly resolved consensus annotation or authenticates reviewer
  identity. Its optional local template prints **unresolved-only**
  checklist entries without implying verification.
- `research_engine/heldout_evidence_audit.py`: checks explicit
  training/optional-validation/holdout case declarations for transitive
  shared original IDs, source/parent media hashes, creators, uploaders
  and references; refuses cross-partition source families, duplicate
  case IDs, contradictory claimed original hashes, same-day or reversed
  chronological partitions, and holdout cases previously used for
  mechanics tuning. Reports that unlinked re-encodes and unverified
  identity/consent can still escape this static audit.
- Both CLIs read private local files outside Git checkout only.
  Test fixtures are synthetic; no prior personal roster, battle history
  or real user footage was imported. No strategic ranking gate changed.

**Current blockers:** independent permissioned actual 2026 gameplay
recordings and authenticated reviewer identity/source provenance,
externally validated frame-turn alignment and mechanic parity
(issue #29); separate representative human behavior data and robust
full-team optimizer (issue #33). These remain OPEN, and the validator
does not claim a calibrated win rate or the best team.

## Two-reviewer video annotation reconciliation — October 10, 2026 (latest)

Merged [PR #59](https://github.com/Aeacb-1227/countercurrent/pull/59),
main commit `f5cfc5412dc1ab89b9640e433291e3524eb4b42c`.
PR-head CI passed **335 core + 129 research = 464 tests**. Verify
merged-main CI before stating its latest check result.

**New implemented local workflow:**
[PAIRED_REVIEWER_VALIDATION](docs/PAIRED_REVIEWER_VALIDATION.md) with
`research_engine/reviewer_reconciliation.py` and its regression tests.
Two separately prepared, claimed-human recording annotation manifests
on the SAME video are compared without creating a false consensus.
- Both manifests require matching case/date/format, declared recording
  hash/reference/permission and reviewer name set, with two distinct
  named declared reviewers. Matching strings cannot authenticate humans.
- Report exact matches, explicitly tolerated frame offsets, compatible
  but non-identical HP/energy ranges, direct conflicts, disjoint bounds,
  conflicting frame alignments and unpaired observations.
- Never select the more favorable reviewer claim, silently narrow
  overlapping intervals, or pretend unpaired observations were negative
  evidence. Full disagreement counts survive bounded output.
- Optional local phase trace and actually executed action-event companion
  are tested against EACH original reviewer manifest. Both must match
  with no unresolved differences to receive only the narrow
  `both_claimed_reviews_consistent_with_experimental_trace_only` flag.
- Local CLI can verify original video bytes SHA256 and requires regular
  paths outside checkout. Recording, owner roster and personal logs were
  NOT copied to GitHub.
- No independent identity, reviewer independence, license/consent,
  video provenance or live Niantic 2026 turn mechanics has been verified.
  All strategy-ranking and certified real-game parity fields remain false.

**Still blocked:** real permissioned reviewed footage and true independent
game-mechanics parity (issue #29), and calibrated representative human
policy + complete 3v3 team optimization (issue #33). Next sensible work:
introduce documented adjudication and strict held-out evidence leakage
protections, then test on externally authenticated real 2026 clips.

## Actual executed-move observation validation — October 10, 2026

Merged [PR #57](https://github.com/Aeacb-1227/countercurrent/pull/57),
main commit `4c804b909a2fc9c2bb742304b9521ad2dd5045a0`.
Postmerge main CI run `38042376711` PASSED: **335 core + 117 research
= 452 tests**.

Confirmed bug: the existing `observational_parity` comparator accepted
a video-observed Charged Attack or Fast Attack when it was merely
**equipped**, even if not executed during that phase. This could falsely
validate a never-thrown CMP charge after a knockout.

- The recorded-action runner emits actual executed Charged Attack moves
  at `after_charged` and Fast Attack starts at `after_fast_resolution`,
  attached to concrete emitted phase-checkpoint indices.
- The existing observation comparator now requires matching executed
  action evidence; absent cast/start evidence is an explicit failure,
  and forged/malformed checkpoint bindings fail closed.
- The correlated starting-state replay carries separate actual action
  events into the SAME existing video schema/comparator, not a second
  competing evidence model.
- A companion local, strict `--action-events` CLI manifest now allows
  reviewed replay action events to accompany local video annotations and
  phase traces without uploading footage or importing owner rosters.
- Source labels, claimed human review and the event list alone remain
  **unauthenticated**. No independent Niantic live rules parity was
  established; full team ranking still INELIGIBLE.

**Still open:** independent permissioned real-game action/frame parity
(issue #29) and representative human-policy / optimized team evaluation
(issue #33). The scenario ensemble is non-exhaustive and never a win rate.

## Initial-state uncertainty replay milestone — October 10, 2026 (latest)

Merged [PR #55](https://github.com/Aeacb-1227/countercurrent/pull/55),
main commit 7c31bd3d02eac374ffe085440f86ffe56bed75ef.
Pull-request and branch CI passed 335 core tests + 113 research tests
= **448 total tests**; check latest main CI before asserting the
postmerge result has passed.

**New feature:** [Replay initial-state ensemble]
(docs/REPLAY_INITIAL_STATE_ENSEMBLE.md) — the recorded-action engine can
now evaluate **explicitly supplied alternative starting IV, level,
Defense, Attack, HP and stored-energy assumptions** instead of selecting
a single arbitrary PvPoke reference build for an unseen opponent.
- Complete correlated Pokémon candidate states preserve identity, typing,
  form and equipped moves; the exact IV+level builder computes CP/Attack/
  Defense/HP together from the pinned source, not impossible independent
  min/max combinations.
- Up to six explicitly specified member axes (16 choices each, at most
  128 total Cartesian-product branches) replay the **same** exact player
  action script and compare **the same** annotated video evidence.
- Each hypothesis is marked consistent with only the supplied visible
  observations, contradictory, or unable to execute the action script.
  Replay execution errors are **never cherry-picked away** as evidence
  contradictions; each complete initial six-member state is fingerprinted.
- No import of an old personal roster, no claims that source or video
  authenticity is automatically independently certified, no assumption
  that candidate hypotheses exhaust all real IV/energy possibilities.
- The fraction of matching hypotheses is NOT a real-player win rate,
  species usage prevalence, simulator accuracy or Elo prediction.

**Still blocked:** no genuine licensed/independently authenticated game
footage or independent 2026 complete 3v3 turn/action parity (issue #29).
Representative IV/opponent behavior inference and the validated
full-team optimizer (issue #33) are also incomplete. Synthetic
integration tests do not elevate these gates. Strategic ranking stays
ineligible. The earlier recorded-action bridge entry below remains
historical and complementary.

## Explicit real-action replay bridge — October 10, 2026 (latest)

Merged [PR #53](https://github.com/Aeacb-1227/countercurrent/pull/53),
main commit `c62c4e7c5c100e3fc633029d4da3d50f8a79f564`.
PR-head CI passed **335 core + 105 migrated research = 440 tests**;
verify the latest merged-main CI before claiming post-merge green.

**What changed:** the existing [video observation replay checker]
(docs/VIDEO_OBSERVATION_PARITY.md) no longer needs traces generated solely
from fixed synthetic cheap-charge/shield/swap policy choices.
[Recorded-action replay](docs/RECORDED_ACTION_REPLAY.md) adds
`research_engine/recorded_action_replay.py`, an **explicit per-turn full
3v3 action scheduler** with:
- Exact selected Fast Attack start/continuation or exact equipped Charged
  Attack; no inferred Fast Attack, hidden move or shield decision
- Required visible shield/no-shield decisions when shield is available;
  explicit normal switch and selected zero-turn post-charge destination
- Explicit forced replacement choice, rather than arbitrary first survivor
- Explicit tie winner if equal-Attack CMP; never an invented deterministic tie
- Rejection of unsupported recorded undercharge strength instead of using
  the ordinary experimental engine's generic half-power approximation
- Out-of-order/missing action frames and illegal moves/shields fail closed;
  incomplete schedules end `recorded_actions_exhausted`, not fake wins
- End-to-end regression feeding scripted phase states into the **existing**
  video comparator and its negative-control mechanic coverage ledger

**Research gate unchanged:** no real licensed battle video was uploaded or
automatically annotated; no initial opponent IV/energy uncertainty has yet
been reconstructed; Niantic 2026 full turn/switch mechanics remain
independently **UNVERIFIED**. All scripted BattleRecords still have
`eligible_for_strategic_ranking=False`. Complete real-game replay parity
(issue #29), human policy and team optimizer (issue #33) remain open.

The earlier video-observation bridge below is retained as historical
progress. Its capability should be **reused**, not duplicated with a
competing second public evidence schema.

## Video-observation parity milestone — October 10, 2026 (latest)

Merged [PR #51](https://github.com/Aeacb-1227/countercurrent/pull/51),
main commit `129e7406aa5d69c415de95de243695854edf38b0`.
CI on PR head passed **335 core and 89 research tests = 424**.
Check actual latest main run before asserting post-merge CI status.

**Implemented `research_engine/observational_parity.py` and
[VIDEO_OBSERVATION_PARITY](docs/VIDEO_OBSERVATION_PARITY.md):**
- Separately annotates *video-visible* active Pokémon, public shields,
  displayed HP **ranges**, own displayed or counted energy **ranges**
  and revealed moves; hidden opposing energy is labeled as derived
  from counted attacks, never falsely "directly displayed".
- References the exact dated/format-scoped case, a local or licensed
  footage source, explicit rights declaration, source SHA256 and
  declared review identities. Optional local `--media-file` hashes
  actual video bytes **without upload**, ensuring annotations point
  to that file; this does NOT certify consent/reviewer independence.
- Compares manual video observation points to an existing *experimental*
  six-Pokémon phase trace. Reports wrong turn/phase/checkpoint/species,
  shield, move, HP range and energy range with frame offsets.
- Mechanic coverage ledger covers 15 required timing/state families.
  Distinguishes absent cases, synthetic-only examples, and
  **human-labeled but still unauthenticated** evidence. Synthetic and
  fake "human" matching cases remain **INELIGIBLE** for strategic
  ranking. Matching public video dimensions is not full internal
  state parity.
- Strict source, chronology, privacy and uncertainty handling,
  regression negative controls, zero personal roster imports.

**Critical incomplete requirements on issue #29:** No real, permissioned
footage or authenticated independent annotations have been ingested.
We still need source-backed actual 3v3 action schedules, verified
initial-state constraints including hidden-state uncertainty, true
video-to-phase alignment, and repeated diverse cases before claiming
Niantic live parity. All `BattleRecord` strategic ranking gates remain
FALSE. Issue #33 full 3v3 policy/model/optimizer remains blocked.

The earlier audited checkpoint below is preserved as historical progress.

## Pre-optimizer post-audit checkpoint — October 10, 2026 (latest)

Merged [PR #49](https://github.com/Aeacb-1227/countercurrent/pull/49),
main commit `f2fd8fbdcb6090992ca1dee7437562d7672b6f3a`.
Branch CI passed **335 core + 75 research = 410 tests**; check latest
main CI before asserting the final postmerge run is green.

The source-wide [correctness audit](docs/AUDIT_2026-10-10.md) found and
fixed **confirmed** logic faults in already completed features:

- A bait/nuke source trait could label a stronger **cheaper** move
  paired with a weaker costlier move as a classic bait+nuke; the detector
  now requires costlier Charged Attack to actually have higher power.
  The pinned source contained 630 reversed power/energy pair
  occurrences potentially subject to the false tag.
- Obstruct `buffTarget="both"` legacy plus explicit vectors had made
  the ordinary engine apply **+2** own Defense instead of **+1** and
  omitted the opponent Defense drop in the mechanical feature adapter.
  Source traits, adapter and simulator now agree on +1 own Defense and
  -1 opponent Defense. The larger 2026 engine remains experimental.
- Invalid type names and negative/nonfinite damage parameters previously
  allowed false neutral multipliers, mathematically impossible damage
  or healing. Shield/queued-swap truthy strings and manually overridden
  guaranteed stage effects could also corrupt transitions. Input
  validation and explicit regression tests now reject these cases.
- Source move parser no longer silently coerces fractional move turns,
  energy or stat vectors, nor string Mega booleans, into plausible rules.
- Added source-wide tests for **all 352 move records** and all **18
  attacking types against 1,751 form defensive profiles**.

No account roster, previously mentioned inventory, personal battle log,
current human usage distribution or empirical 3v3 win claim was added.

**Do not declare this an independently validated complete game simulator.**
Mechanics real-footage parity issue #29, human-policy/full-team optimizer
issue #33 and unverified upstream source change #41 remain open.
No valid strategic rank or "best team" may be generated from the
experimental solver yet.

The earlier October 10 integrated-feature checkpoint below is retained as
history; this post-audit checkpoint supersedes its main SHA/test counts.

## Latest verified engineering checkpoint — October 10, 2026

Main commit 4125016450acf4a522fd9e1f006d2f5200634bf4 from merged
[PR #47](https://github.com/Aeacb-1227/countercurrent/pull/47).
The main GitHub Actions run 38025119123 succeeded, including 333 core and
68 migrated research-engine unit tests (401 passing). Implementation PRs
#42–#46 were superseded and closed; no open pull requests at this checkpoint.
Always refresh main, CI and open issues before more work.

**Implemented source-only features (NOT verified strategic rankings):**

- [Team pressure audit](docs/TEAM_PRESSURE_AUDIT.md): exact chosen fast/charge
  timings, source-reference CMP and single-point type coverage risks
- [Phase trace comparator](docs/PHASE_TRACE_PARITY.md): capture all six simulated
  Pokémon/energy/shield/switch states and report deviations from reference
  trajectories, but no independent game-footage parity yet
- [Trait Explorer](docs/TRAIT_TAXONOMY.md): all 1,752 pinned source forms,
  separate move-independent species traits from exact-moveset energy/debuff/
  coverage traits, near misses, revision- and query-bound paging and
  honest bounded partial searches rather than arbitrary rank cutoffs
- [Moveset Tradeoff Explorer](docs/LOADOUT_TRADEOFFS.md): gained/lost traits,
  reference move cadence and coverage without assuming a better moveset
- [Official published format gate](docs/OFFICIAL_FORMAT_GATE.md): reviewed
  September 8–October 27 weekly schedule, including Oct 6–13 Great League:
  Mega Edition and Oct 13–20 ordinary Great League. Not live-app confirmation
- [Hindsight-free replay](docs/HINDSIGHT_FREE_COACH.md): an opponent revealed
  after a player's decision is not backfilled into what was knowable then;
  older own-state and estimated-energy reports retain timestamps
- [Future app concept](docs/APP_PRODUCT_CONCEPT.md): private offline-first
  Android/iOS/Linux replay timeline and mechanical loadout comparison.
  This is a proposal, not an available app.

**Remaining blockers:** issue #29 independent 2026 real game full-state replay
parity; issue #33 validated full 3v3 optimizer, human-opponent distributions
and held-out calibration. The experimental engine winner is ineligible for
strategic ranking. Issue #41 notes an October 10 PvPoke Zoroark source diff
requiring independent review. The pinned source is not the exhaustive
Niantic live species/learnset truth.

The optional personal roster overlay remains EMPTY: no older account
ownership, IVs, inventory, personal recordings or personal battle logs
are imported by default. Unlisted always means unknown, not unowned.
The older October 9 checkpoint below is retained for history only.

## Verified development checkpoint — October 9, 2026

Most recent verified pre-handoff `main` commit:
`c27d5b67f1a4d7925da5d302f438542e526e22fb`.
GitHub Actions main run **#389** passed both existing CI commands.
There were no open pull requests at that checkpoint. Always refresh the
live GitHub state before implementing more changes.

Since the initial handoff, the following **merged** work is established:
- PR #13–#16: shield deduplication and support-gate integrity, action/cast
  threshold validation, slot-aware backline censoring, strict-date heldouts.
- PR #17: local evidence byte/ancestor SHA-256 integrity audits and usage gates.
- PR #18: IV-floor consistency for published and explicit opponent scenarios.
- PR #19: candidate-specific logical upper bounds for censored backlines.
- PR #20: strictly typed evidence arrays; no string-to-Pokémon/move coercion.
- PR #21: `candidate-universe` all-1,751-source-form census (including source
  unreleased) with separate one/two-charged-slot combinations; **no rankings**.
- PR #22: `source-cup-filters` review-only PvPoke filter audit of all forms.
  The results are **source hypotheses**, not certified active game rules.
- PR #23: annotation provenance inherits parent source; mixed-bot or unknown
  recordings cannot become human GBL through relabeling a derivative; both
  authorization and integrity gates reject mismatches.
- PR #24: updated durable project handoff and zero-verified-owned discipline.
- PR #25: strict simulator-policy and state validation: malformed booleans,
  numeric bounds, scenario weights, and unsupported third Charged Attack
  slots fail closed rather than producing plausible but corrupted outcomes.
- PR #26: observed cast histories across one ordinarily equipped specimen
  and battle cannot declare three different Charged Attacks.
- PR #27: explicitly opt-in and label clairvoyant shield/catch oracle
  strategies; correct Aegislash overfarm gain to the active form's fast move.
- PR #28: add selected post-June-2026 action-priority regression invariants
  and an explicit `BattleRecord.eligible_for_strategic_ranking == False`
  acceptance boundary. First CI attempt caught an inaccurate fixture
  assumption about stat-stage resets, fixed before successful merge.
- Issue #29: tracks the unresolved free post-charge switching mechanics,
  complete 3v3 replay validation, and associated acceptance checklist.

Read [2026 mechanics parity ledger](docs/2026_TURN_MECHANICS_PARITY.md)
and [mechanics blocker #29](https://github.com/Aeacb-1227/countercurrent/issues/29)
before trusting any battle trajectory. Two external touchstones are the
[official 2026 Trainer Battle changes](https://pokemongo.com/news/pvp-updates2026)
and [footage-linked third-party 2026 turn-order validation](https://github.com/mglerner/gopvpsim/blob/main/docs/validations/2026-09-03_new_turn_system_ground_truth.md).

These checks are **software regression gates, not independent game or player
calibration**. The experimental battle simulator still lacks comprehensive
independent mechanics parity; human behavior lacks representative reviewed
training/evaluation evidence; no verified active cup/obtainability gate, robust
3v3 optimizer, calibrated win probabilities or objective strategic rankings
exist. Avoid recomputing or superseding these merged features accidentally.
The user's collection remains a blank slate: **every Pokémon is ownership
unknown until deliberately verified afresh**.


## New product requirements — exhaustive source coverage and learning coach

- Python-first **precompute all finite independently verified input spaces**:
  no silently excluded forms/movesets/IVs, a source-versioned complete
  inventory, cache invalidation by dependency, and explicit unsupported
  mechanics/legality exceptions. Full stochastic 3v3 decision trees are
  combinatorially unbounded in practice; use adaptive cached search there.
- Support **unconstrained team discovery**, **build around an individual
  Pokémon or a 2–3 member core**, optionally **lock exact moves and positions**,
  and **review a pasted/imported complete team**. Review one-move substitutions,
  lead/order changes, full Pokémon replacements and role/strategy advice.
- Do not silently alter submitted teams. Generate defensible proposals with
  paired, independently validated 3v3 evaluations, broad opponent evidence,
  uncertainty, and transparent trade-offs. User can accept, decline or modify
  any suggestion; the original remains playable.
- Collect opt-in subsequent outcomes for **both accepted and rejected advice**,
  separately track actual played team and potential confounders. Different
  subsequent opponents cannot establish the unplayed counterfactual. Only
  gated, audited training and real future holdouts can justify evolving
  recommendations.
- Initial **contract foundation**: see
  `countercurrent/team_coaching_contracts.py`,
  `countercurrent/precomputation_contracts.py`,
  `countercurrent/recommendation_feedback.py`, and
  `docs/TEAM_COACHING_AND_LEARNING.md`. These are pure APIs and source
  enumeration/plans, **NOT operational recommendations or a trained
  learner**. Separately, `countercurrent/stat_precompute.py` computes and
  verifies real per-form/per-cap 4,096-IV max-eligible-level stat partitions
  in a resumable SQLite cache, only claiming complete source coverage after
  every form has been processed. It does NOT yet precompute every intermediate
  half-level cell, all moveset/battle states, or strategic rankings. Preserve
  privacy and zero verified owner roster.

## Mission

Build a lasting, independently verifiable Pokémon GO PvP competitive-intelligence
system: discover ALL potentially viable Pokémon, forms and movesets (including
sleeper/off-meta options), track current legal formats and mechanical changes,
simulate full 3v3 games and meaningful human counterplay, learn from battle
evidence, then recommend robust teams and **priority investments** with honest
confidence and an executable matchup playbook. Accuracy and reproducibility
take precedence over speed, novelty, or outputting a confident "best" team.

User is an experienced GBL player who wants technical initiative from the
assistant and input only when genuinely useful. The user prefers substantial
implementation, clean commits/PRs, and evidence rather than unsupported claims.
Do not require Megas; verify current season, rotation, league caps, releases,
moves and mechanics each time. Do not overfocus the top 20 PvPoke rankings,
or claim that a roster subset is the user's whole collection.

## Non-negotiable architecture

1. **Independent strategic discovery FIRST.** Search current-format legal
   species/forms/fast+charge moves, alternate role moves and sleeper picks
   without access to the user's roster, item supply, rarity or favorite picks.
   Evaluate teams as *full 3v3 structures*, including lead, swaps, shields,
   energy, turn timing, bait/charge/switch policies, severe alignment/failure
   chains, realistic uncertainty, and adversarial counterplay. Rank by
   defensible, robust repeatable team outcomes under a date/Elo/format-scoped
   opponent distribution, not PvPoke solo rankings or novelty.
2. **Bias controls.** No team/Pokémon can get a higher *strategic* rank
   because the owner already owns it, has Elite TMs, or prefers it. Don't
   penalize off-meta candidates for being rare/unseen alone; quantify weak
   sampling separately. Handle measurement/source bias, model uncertainty,
   and varying human strategies. Run controlled baselines, held-out battles,
   sensitivity and stress tests, and withhold quantitative probabilities
   when unvalidated. No predeclared "optimal" team.
3. **Roster overlay SECOND.** Owner-provided positive roster (confirmed
   ownership means owned, unlisted means UNKNOWN, not unowned). Specific
   specimens, exact moves, IVs, CP, buddy status, resources and TM access
   are separately verified. Use overlays to identify immediately playable,
   upgradeable, needs acquisition, form-unresolved, and unknown status.
   After the independent competitive evaluation, present high-value
   **priority builds** and their marginal *team-level* payoff, costs,
   resource opportunities and confidence. Do not tell user to build
   something solely because it's unowned/unlisted.
4. **Evidence privacy.** User explicitly chose BOTH privately retained
   personal recordings AND permitted external human battle evidence, with
   user control over retention and deletion. Keep personal video/roster
   content outside Git. Source kind, date, Elo (if known), cup/format,
   evidence reference, reveal censoring and clip/action provenance must
   travel with annotations. Do not mix human with bot training telemetry;
   respect source rights and do not silently upload to providers. User
   controls training/export permission, TTL and purge. Local purge cannot
   remove originals/backups/copied exports; don't overpromise.
5. **Prediction layer.** Shield/no-shield, throw/hold, switch/stay,
   cast-move mixtures, hidden team candidate evidence, eventual
   bait/moveset-belief/energy forecasts. Never count a forced action as a
   choice, reveal an incoming charged move to the shield predictor,
   infer unseen third members or conflate source learnset with equipped
   moves. Train/test by **complete battle** chronologically, eventually
   cross-uploader deduplicate. Compare to simple baselines with
   calibration/Brier/log loss. Abstain when data are thin.
6. **Autonomy and verification.** GitHub code, reviewed branches/PRs,
   CI, scheduled Game Master change checks and attribution/version hashes.
   Do not promote upstream changes as certified live Niantic state;
   separately verify legal active league, special moves, obtainability,
   CPM updates, new releases and game mechanics. Scheduled GitHub Actions
   are best effort, not instantaneous.

## What exists, as of this handoff

- Pinned PvPoke Game Master timestamped 2026-11-12 03:17:57:
  **1,753 Pokémon/form records, 357 moves**. The October 29 pin remains in Git.
  The October 12 Zoroark pin is the recorded predecessor. Versioned CPM table, source integrity audit,
  source/rules diff reporting, scheduled GitHub review issues.
  The separate pinned CPM-source JavaScript blob is also monitored for
  review-only provenance changes, not automatic multiplier promotion.
  Upstream presence does NOT prove release/cup eligibility.
- Exact IV/CP stat calculations and enumerated source-declared movesets;
  Elite/legacy/special-move classification, not universal obtainable legality.
- Imported experimental 3v3 mechanical research, special-mechanics modules
  and **44** regression tests; NOT independently certified real-battle parity.
- Observed battle-log schema, owner history converter, meta lead
  reports with source/Elo/date/censoring.
- Experimental empirical action baselines for shielding, charge timing,
  switching, actual cast frequencies and positively observed backline
  co-occurrences, with backoff/abstention, temporal held-out scoring.
  NOT validated on extensive real human event evidence; no calibrated
  universal bait probability or trustworthy ladder win rate yet.
- Local-only private evidence vault, consent/rights/retention and
  cascading purge; positive roster and exact equipped Elite/legacy
  move audit. See PR #5, README and associated docs.
- **Important current safeguard:** `countercurrent/build_priorities.py`
  intentionally provides **UNRANKED moveset readiness checks only**.
  It rejects imported numerical strategy ranks. No validated strategic
  optimizer yet exists, so do not pretend strategic ranking/build priority
  values are implemented. This was explicitly chosen to avoid fabricated
  evidence and ownership bias.
- Audit PR #4 corrected three issues: rules/settings changes were
  missed by source monitor; species level floor could be overridden
  in IV calculations; shield quality metrics overweighted multi-prompt
  battles. Tests were added and passed.
- Previous foundation testing numbers are historical; latest checked combined
  CI was main run #367 at the checkpoint above. Verify fresh checks every time.

## What is NOT done

- Complete mechanic replay/parity (all fast-move timing, CMP, shielding,
  simultaneous events, form/special effects, move availability).
- Fully autonomous official format/current-release/CPM source verification,
  proven end-to-end scheduled alert behavior and deployment.
- Representative real-human battle collection/clip-to-event extraction,
  skill-conditioned/calibrated opponent behavior and hidden-team posterior.
- Objective full-team search, adversarial team ranking, build-marginal-value
  computation, trustworthy *priority builds* or playbooks.
- Complete item/Elite TM and specimen user interface; rich dashboard.
- No automatic background ChatGPT work; GitHub scheduled jobs are separate.

## Owner collection directive — blank slate (latest, October 9)

- **Start with zero confirmed owned Pokémon.** Do NOT preload or automatically
  reuse prior collection CSVs, chat assertions, familiar teams, IVs, Elite TMs,
  resources, favorite species, or historic roster starter files.
- Every species/form is `ownership_unknown` by default. This does **not**
  mean it is absent. The optional private roster remains empty until the owner
  deliberately adds and verifies fresh information.
- Historic account descriptions and earlier ownership claims in previous
  conversations are **not active project inputs** and must not seed strategic
  discovery, build readiness, or team selection. An older CSV is optional
  *only on explicit owner request* after checking its provenance.
- Independent candidate discovery must use versioned and independently
  corroborated mechanics, legal formats, and observable evidence. Distinguish
  unvalidated models, sampling biases, and source uncertainty from facts.
- This directive supersedes earlier handoff references to specific owner
  Pokémon and the historical collection while retaining the architecture:
  objective strategy first, optional private feasibility overlay second.

## Current priority & next implementation

Follow [COMPLETION_PLAN](docs/COMPLETION_PLAN.md) and the latest checkpoints at
the top of this handoff. Audit fixes, roster diagnostics, the shared versioned
headless contract and measured coverage discovery are now shipped. The owner
prioritizes everyday-ChatGPT execution and broad species/form consideration,
including off-meta candidates; interface redesign is secondary. Next expand the exhaustive tractable-pool benchmarks and improve
partner/move/order exploration. Verified rules/scenarios, human decisions and execution, complete
specimen constraints, playbooks and durable HTTP delivery remain open. Preserve
privacy and evidence gates while implementing those features.

## Answers to recurring question: "What determines strategic rank? Will it be biased?"

**There is not an operational strategic-ranking algorithm today.**
Currently `build_priorities.py` provides **unranked** roster/move checks
so it won't manufacture rankings. The intended future rank is **independent
expected robustness of a complete team or a Pokémon's marginal contribution
to viable teams under date/Elo/format-specific meta, legal mechanics,
diverse human policies, counterplay, and uncertainty**, with holdout tests
and confidence. User-owned/Elite-ready items do **not** enter that score.
Only afterward do build readiness and costs affect *investment priority*.
Every empirical model can still carry source selection, skill-stratum,
recency and simulator bias: audit and disclose rather than claim zero bias.

## New chat handoff prompt

> Continue Countercurrent at https://github.com/Aeacb-1227/countercurrent.
> First read `docs/COMPLETION_PLAN.md`, `docs/AUDIT_2026-10-11.md`,
> `START_HERE_COUNTERCURRENT.md`, `README.md`, `docs/ENGINE_DESIGN.md`,
> and current PR/CI state. Do not assume
> unfinished features exist. Verify current GO mechanics and cup first.
> Preserve the independent optimizer → positive roster overlay separation;
> unknown ownership is not unowned. Prioritize accurate code, regression
> tests, traceable empirical data, privacy and reviewable pull requests.
> Continue the earliest unfinished high-value milestone; report test results
> and limits without inventing competitive accuracy.

