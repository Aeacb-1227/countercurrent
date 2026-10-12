# Completion and bug-fix checkpoint — October 12, 2026

Repository reviewed from main `e4aedc8cd19cf8bd2498c7b5c30e1000635e5525`.
Changes are tracked by [PR #86](https://github.com/Aeacb-1227/countercurrent/pull/86).
The goal remains a repository-runnable full-3v3 team builder that accounts for
hidden information, human decisions, execution, exact builds and current
opponents. This checkpoint does not declare the entire planned project complete.

## Reproduced and repaired

| Defect or missing behavior | Evidence and resulting behavior |
| --- | --- |
| Format label could contradict actual battle rules (#82) | An `ultra` request returned a scored report from the 1500-CP adapter. Requests now identify `ordinary_great_1500_v1` independently of a research label and reject unsupported league/Mega/named cup rules before scoring. |
| Source-unreleased forms entered ordinary candidate search (#81) | Manaphy and Phione each had 12 modelable source loadouts despite `released: false`. Scored requests now default to a source-release filter, retaining excluded census entries; explicit `source_all` preserves research eligibility. Own/opposing builds and guided anchors use the same boundary. |
| Most evaluated cell evidence disappeared from ordinary exports | The evaluator retained its full cells only in local variables and exported at most two failures per team. Reports now retain every evaluated cell/result and its available events, including uncertainty and cache-reused cells. |
| Static move-use comparisons were disconnected from joint search (#83) | `all_subsets` now jointly selects a static charged-move commitment and named policy for each team over the entire discovery battery. Fixed-equipment policy losses remain visible. Holdout and execution freeze the selected commitment. |
| Exact-build discovery continuation failed during finalist reevaluation | The search-only `candidate_builds` field leaked into the generated review request. Finalist reevaluation now removes that field while retaining the original exact pool in cumulative provenance; the failing regression and existing continuation checks pass. |
| Roster disappeared on refresh; selected teams lacked durable storage | Private revisioned roster/selection storage now serves Python, CLI and authenticated local API/dashboard flows. Tests exercise restart, stale competing edits, export/import/clear, corruption and future-schema preservation. |

The default finite search uses full equipment for lower computation; all-subsets
mode is explicit and budgets every tested strategy. Source release flags and
move pools are not authenticated live legality. Stored selections are historical,
not current recommendations, and ownership never rewrites global results.

## Validation

The unchanged baseline passed all 621 core tests in an isolated checkout. The
first rules/retention checkpoint passed 632 core, 195 research and 13 frontend
checks, seven offline workflows and GitHub CI. The joint strategy checkpoint
passed 643 core, 195 research and 13 frontend checks plus nine offline workflows.
The durable-workspace checkpoint passed 655 core, 195 research and 17 frontend
checks (867 total), JavaScript syntax and eleven bundled offline command
workflows in a fresh Git archive. A final exact-build continuation repair adds
one red/green regression; all seven continuation checks pass after repair.
GitHub CI runs the complete final 656-core/195-research/17-frontend suite and
eleven offline commands before merge. Passing tests establish software fixture
behavior; the independent trust gates below remain open.

## Remaining original core work

These are still completion requirements, not relabeled optional features:

| Gate | Specific unfinished work / reason it remains open |
| --- | --- |
| Independent mechanics parity (#29, #67) | Reviewed real-game intermediate-state/action recordings, independent expected values and dedicated exceptional-form/Mega/third-charge routes. Passing synthetic tests or two simulators agreeing cannot supply the missing observation evidence. Unsupported routes retain uncertainty. |
| Dated live eligibility (#81) | Authenticated release/form/move-access/cup manifests with expiration, promotion and rollback. Source flags alone do not prove obtainable equipment or current TM/event access. Limited cups and Mega rules fail preflight rather than using ordinary rules. |
| Current opponent evidence (#33) | Representative dated complete-team observations, source/reveal/selection-bias review, maintained independent discovery/tuning/test splits and prospective evaluation. Bundled batteries are fictional or explicit sensitivity hypotheses. |
| Information-limited contingent decisions (#33, #79, #83) | Versioned observation history, feasible energy/move/backline beliefs, survival-aware lookahead, adaptive bait/shield/catch/pivot/farm/endgame decisions and opponent countersearch. Static masks and coverage banking do not exhaust these strategies. |
| Human behavior and execution (#33) | Permissioned sufficiently supported real decisions/errors, chronological/source-held-out calibration, sparse-context abstention, counting/wrong-move/forced-replacement/latency/recovery models and execution-aware optimization. Hypothetical rates remain assumptions. |
| Future investment and resources (#33) | Genuine constrained search over upgrades, acquisition/evolution/TM access, resources and cost/performance tradeoffs. Existing ready-specimen search applies no upgrades and cannot invent resources or legal access. |
| Supported release / durable migration | Full nested result/error schemas, cross-version data migration/rollback, broader latency/memory/quality benchmarks, browser/mobile and physical Android checks. Schema 1 workspace versions fail closed; physical-device acceptance cannot be established by this Linux environment. |
| Useful contingent playbooks | Scenario-backed lead/pivot/counter-pivot/endgame and recovery plans. Retained cells expose the available evidence, but existing policy descriptions are not calibrated human coaching. |

Do not enable strategic eligibility or claim predicted ladder win rates from
this checkpoint. Continue independently useful implementation, while obtaining
the external evidence and supported-device checks required to close the trust
and release gates. See [FINISHING_STATUS](FINISHING_STATUS.md) and the detailed
[COMPLETION_PLAN](COMPLETION_PLAN.md).
