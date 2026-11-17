# Outcome-tree shield policy — Phase A, November 16

**Current Phase F contract (November 17):** native shielding is tree-only;
open GL defaults use pinned verified complete-team compositions and the
recommended/viable-niche opponent pool. Own equipment remains a full source
search. The Phase A–D sections below are implementation history; Phase F
supersedes their selectable legacy-shield and caller-defined META statements.
See [policy migration](SHIELD_TREE_POLICY_MIGRATION_2026-11-17.md).

Authority: [owner-approved spec](SHIELD_TREE_SPEC_2026-11-16.md). This is an
opt-in experimental policy, with perfect knowledge of both teams' equipment,
exact HP, energy, stages and form state. It is not a public-information player,
calibrated human model, ladder win-rate predictor or proof of optimal play.
The queued charged button is hidden from its current shield commitment.

`shield_tree_bank` matches `bank_for_coverage_protect` except for the new
`outcome_tree` shield policy. `shield_tree_cheap` similarly matches
`protect_cheap`. They were opt-in in Phase A; Phase D below supersedes those defaults. Capabilities enumerate their names.
Existing policy IDs, battle commitments and the engine fingerprint separate
cache entries. The older `countercurrent/shield_duel.py` is unchanged.

## Algorithm and outcome ordering

`research_engine/shield_tree.py` drives the native `ordinary_team_battle`
resolver through deterministic replays. At a compare prompt it forces each
candidate commitment across **every affordable equipped charged move**, then
plays through all living members until faint, the caller's turn cap or the
existing event cap. Both sides retain their supplied charge, switch,
replacement and shield policies. A nested `outcome_tree` prompt recursively
chooses from its own defender perspective; other shield policies retain their
original behavior. It does not change an opponent's equipped moves or fabricate
an unseen attack. Future charge choices use the supplied deterministic policy;
only compare prompts branch over throw options.

Outcomes are expected vectors: win/loss (ties neutral), centered team battle
rating, and each side's remaining team-HP fraction. Centered rating is
`500 * (own_remaining_HP / own_max_HP - enemy_remaining_HP / enemy_max_HP)`;
adding 500 gives the usual damage-dealt plus HP-retained battle-rating form,
aggregated over the team. The defender maximizes win first, rating second,
then its own HP fraction. Expectations are taken **before** comparing
commitments, so one shield/call/catch choice covers all unknown throws.
A capped child has unknown outcome, represented by neutral outcome utility
plus its HP diagnostics for planning; it is counted as capped, never recorded
as a resolved draw or win. The outer engine preserves its incomplete result.
This approximation can influence decisions when rollouts cap.

Replay prefixes pin prior throws and choices. Replays reconstruct native
public histories, charge/CMP order and cancellation, seeded chance effects,
execution input state, pending Fast Attacks, special form state, move-use
commitments and animation/switch clocks. They do not invoke caller observers.
The current actual move is recorded in the prefix **after** choosing, so past
revealed moves can be reproduced without revealing today's queued button.
Seeded stat effects are sampled by the existing resolver, not analytically
integrated over every buff outcome. Independent live parity remains unverified.

The per-actual-decision bounded memo includes the full immutable sides, turn,
compare depth, catch targets and replay prefix. The latter also pins RNG and
public-history dependencies. This conservative key may give few transpositions;
there is no cross-battle global cache. Exact expected-terminal-vector ties
are deduplicated after evaluation. This saves selection alternatives, not the
work required to establish their equality. No heuristic dominance is claimed.

## Cases and native catch scope

| Spec case | Implementation |
| --- | --- |
| 5 | HP 1: call, including shield-chip faint; no search. |
| 4 | Last living member, HP > 1, shield available and any affordable equipped hit lethal: shield. Intact Disguise reduces the hit to 1. |
| 1 | Call when no affordable charge is lethal, no possible nonzero stage effect or special form applies, and every charge plus one opposing Fast Attack is below current HP. |
| 6 nonlethal | Call if a pending own Fast Attack KOs and all affordable charges are nonlethal, without a possible stage/form change that could stop the KO. |
| 2, 3, 6 lethal, 7–10 | Compare complete continuations; sacrifice is an outcome, not an automatic lethal shield rule. |
| 11 | Compare both living bench targets at the native catch boundary, without HP or resistance filters. Catch takes the hit without shielding and cancels the defender's own queued attack, exactly as the native catch action does. |
| 12 | Special forms enter compare unless cases 4 or 5 apply. Native adapters carry all form state. No Minior timing or Keldeo behavior changes. |
| 13 | No default low-HP shield prohibition. Optional heuristic described below. |

For case 1, **matchup flip** is deliberately defined as a possible stage effect,
a special form interaction, or immediate charge-plus-one-Fast farm-down. It is
a concrete conservative gate relative to these effects, not a proof that a
longer race cannot flip. Multi-cycle tempo beyond this closed-form gate remains
an approximation. Case 6 only closes when the pending KO remains certain.

Catch planning is inserted **before** the engine's existing catch/CMP/fast-start
packet, for the first incoming charge when a stay-policy defender is Fast-idle,
has a ready switch clock and a living bench. It can cancel that defender's own
simultaneous charge. A later CMP shield prompt cannot retroactively switch
before an already-resolved throw. Pending-Fast catches and catch composition
with other voluntary-switch policies remain **BLOCKED**: the existing native
catch route excludes pending Fast Attacks and makes different switch-policy
commitments at that boundary. The tree implements only this representable
scope; it does not teleport a switch into a shield dialog. Its catch planning
is conditional on a native throw boundary, an oracle timing approximation,
not a learned human prediction/reaction policy. A true pre-turn uncertain
throw/wait/catch planner is outside Phase A.

## Configuration and visible assumptions

Python callers pass `shield_tree_config=ShieldTreeConfig(...)` to `run_battle`.
Configuration is shared symmetrically by both outcome-tree sides. Phase A's
normal experiment policies used the defaults. The Phase B/C/D request fields
below supersede that initial configuration boundary.

| Field | Default | Meaning |
| --- | --- | --- |
| `max_depth` | 4 | 0–4 nested compare decisions; beyond the cap use `assess_public_counterplay_shield` with the native public-history view. Closed forms do not consume depth. Each real prompt starts a new bounded lookahead. |
| `thrower_model` | `experienced` | 70% extra probability mass on strongest effective immediate hit, 30% uniform over all affordable equipped attacks. With two moves this is 85%/15%. |
| alternative model | `bait_heavy` | 80% extra on cheapest, 20% uniform: 90%/10% with two moves. |
| alternative model | `nuke_heavy` | 90% extra on strongest, 10% uniform: 95%/5% with two moves. |
| `epsilon` | 0.0 | Expected selected value is `(1-epsilon)*best + epsilon*mean(other options)`, applied on either defender side at compare nodes. Actual battle execution deterministically chooses the best option; this is value sensitivity, not random button mistakes or a measured player-error model. Closed forms stay fixed. |
| `memo` / `memo_limit` | true / 4096 | Enable memo and bound entries per actual decision. |
| `low_hp_prune_fraction` | 0.0 | Disabled by default. A positive fraction prunes the shield option at/below that HP share **only at compare nodes**, retaining call/catches. It can discard rare winning shield lines and is explicitly a heuristic. |

Strongest ranks immediate effective damage, then energy cost and ID. Cheapest
ranks cost, damage and ID. Every affordable equipped move retains nonzero
weight. These style labels/weights are hypothetical and uncalibrated. They do
not represent a meta/off-meta moveset population or measured bait probability.
Moveset-pool/style mixing and defaults belong to later phases.

`BattleRecord.shield_tree` and its saved `shield_tree:` event expose config,
assumptions, actual closed/tree/fallback counts, replay counts, terminal caps,
memo hits, heuristic/tie prunes, and the last decision's expected vectors and
blended selected value. Actual and hypothetical prompt counts are separate.
The record remains ineligible for strategic ranking.

## Validation and cost

Regression tests live in `research_engine/test_shield_tree.py` and
`tests/test_shield_tree_integration.py`. They include full-game save-vs-spend
reversals, hidden bait/nuke commitment, one-HP catch, memo on/off, deterministic
replay, cap fallback and opt-in catalog-backed 3v3 fuzz. The fixture generator
samples reviewed source-released GL forms/equipment and uses the existing
member adapter; this establishes model legality, not independent live legality.

The heavy test is opt-in; split into batches to keep each process below ten
minutes. `SHIELD_TREE_FUZZ_START`/`COUNT` select the sample interval; use 300 total
for acceptance. Optional benchmarking records matched tree-vs-protect timings
for sample indices 0–49, with both sides using the named bank policy:

```bash
export PATH=/workspace/bin:$PATH
COUNTERCURRENT_SHIELD_TREE_FUZZ=1 COUNTERCURRENT_SHIELD_TREE_BENCHMARK=1 \
SHIELD_TREE_FUZZ_START=0 SHIELD_TREE_FUZZ_COUNT=10 \
timeout 600 python3 -m unittest \
  tests.test_shield_tree_integration.ShieldTreeIntegrationTests.test_catalog_crash_fuzz
```

The authoritative run evidence, timings, suite counts and remaining limitations
are in `/workspace/st/phase_a-final.md`. The spec says “360 turns as now,” but
the actual native default is **900** and callers may supply another cap. This
phase preserves that behavior. Acceptance fuzz explicitly uses 360; it does
not change engine defaults. No exhaustive or broad team search is run.


## Verified acceptance record

Behavioral implementation tested at `1f06bb9c4599402a701d9ff30a986fa1bbbabe60`;
initial native-tree increment is `441b089`. This acceptance addition changes
only documentation. Validation commands used a 600-second timeout. No repository
files were edited during the five required final suite/check runs. No existing
tests were changed or weakened.

| Check | Observed result |
| --- | --- |
| New engine test file on original `4425f6b` | 19 errors: new shield-tree module absent. |
| New integration file on original `4425f6b`, fuzz enabled for one sample | 3 errors: missing named policies / policy validation rejection. |
| Catch input-miss regression before its fix | 1 assertion failure: catch incorrectly executed through a guaranteed missed switch. |
| New targeted tests after implementation | 22 tests, OK; opt-in heavy fuzz skipped in this normal run and separately executed below. |
| `python -m unittest discover -s tests` | 923 tests in 316.366 s; OK, one skip (new opt-in fuzz). |
| Research unittest discovery | 364 tests in 6.758 s; OK. |
| Dashboard | 19 tests; all pass. |
| Offline smoke | 15 workflow invocations; all complete. |
| JavaScript syntax | Exit 0. |
| Catalog-backed crash fuzz | 300 distinct sample indices 0–299, split into 15 processes; all pass, all faint, zero turn/event caps or exceptions. Each process finishes below 600 s. |
| CLI capabilities | Both `shield_tree_bank` and `shield_tree_cheap` listed. |

The core suite emitted SQLite `ResourceWarning` messages; it had zero test
failures. The six rejected sample profiles could not produce valid 1500-CP
stats through the existing member adapter; generation continued until each
battle had six valid, distinct-Dex modeled members. No battle was skipped.

Across those 300 battles, actual prompts were **1,116 closed form**, **1,445
tree**, and **0 actual cap fallback** (actual prompts restart the depth budget).
Hypothetical continuations recorded **153,250 closed form**, **38,028 tree
nodes**, **91,688 cap fallbacks**, **122,664 native replays**, **86,081 terminal
faint rollouts**, and **2,298 identical-expected-vector prunes**. Memo hits were
zero in this battery: the history-preserving key is deliberately conservative.
No runtime benefit from memoization is claimed for these samples.

Two synthetic reversals finish the whole game: protecting the initial lethal
loses the sacrifice fixture in 30 turns, whereas the tree calls and wins in 28;
never shielding loses the second fixture in 14 turns, whereas the tree shields
and wins in 34. At the first prompt in each fixture the two root branches also
have opposite terminal win/loss values under the same continuation policies.
These are correctness fixtures, not population observations.

Matched timing uses sample indices 0–49, both sides using the named bank policy:

| Wall time per battle | `shield_tree_bank` | `bank_for_coverage_protect` |
| --- | --- | --- |
| Mean | 8.824109 s | 0.014222 s |
| Median | 5.670763 s | 0.013635 s |
| Nearest-rank p95 | 27.901214 s | 0.019668 s |
| Maximum | 44.770464 s | 0.022358 s |

Ratio of means: **620.48×**. These were bounded parallel processes on the shared
8-CPU host; wall times include that environment. Both policies use identical
teams, seed and 360-turn cap. This native-runner benchmark does not supply an
optional public-combat/source-bounds map; cap fallback therefore retains the
native unknown-source behavior. Normal experiment integration supplies source
bounds and is covered separately by the cache/integration tests; its broader
performance is unmeasured. No broad or exhaustive discovery was attempted.
The observed cost exceeds the spec's provisional 10–80× estimate; this is not
ready to become an unqualified default for large searches.

For the 50 timed tree battles specifically, actual prompts were 200 closed
form and 224 tree comparisons. Rollouts had 22,856 closed-form decisions,
5,695 tree nodes and 11,857 depth fallbacks. Configuration was the default
depth 4, experienced weighting, epsilon 0, no low-HP prune, memo enabled.

Unverified: population style/error/moveset probabilities, independent live
mechanics/timing parity, pending-Fast and late-CMP catches, composition of
catch with non-stay voluntary-switch policies, and large-search performance.
Raw logs plus the disjoint-batch aggregation are outside Git under
`/workspace/st/evidence/`; the final owner-facing report is
`/workspace/st/phase_a-final.md`.


Process exception: an early targeted engine-test run overlapped an edit to the
separate integration test file. The running engine test did not import that
file, but this still fails the owner's literal prohibition on editing any
files while a suite runs. The subsequent required full suites used frozen
repository files and all passed. This procedural acceptance item remains
**BLOCKED**; later clean runs do not erase the earlier overlap.

## Phase B/C prerequisite: bounded search execution

The closed-form stay answer now fixes only shield versus call when a native
catch is legal. Both living catch targets still compete with that fixed stay
answer. This deliberately adds work and changes decisions relative to Phase A.
At the depth cap the existing public-counterplay fallback remains bounded.

Native rollouts now resume at the prompt's turn-start boundary. The checkpoint
contains immutable sides, loop/event budget position, events, RNG state,
execution controllers, delayed intents, public histories and observed Fast
Attack types. Sibling rollouts clone mutable state; nested drivers restore
their parent's checkpoint pointer. No opponent knowledge is reconstructed from
a partial state. `_shield_tree_resume=False` retains turn-0 replay as an exact
reference path. Thirty catalog GL fixtures at depths 2 and 4 produce identical
complete BattleRecords on both paths (900 turns, seed 0, fresh battle).

Experiment requests accept `shield_tree: {max_depth, thrower_model, epsilon}`.
Search defaults to depth **1**; depth 4 remains available for finalist evaluation
and remains the direct native API default. It explores fewer nested choices,
so policy quality equivalence across depths is not claimed. Measured means for
30 fixtures (both sides tree-bank, 900 turns, seed 0): baseline protect 0.01358,
depths 1/2/3/4: **0.31490 / 0.77324 / 1.60194 / 3.73447 seconds per battle**.
The depth-4 measurement overlapped a short separate integration run; raw timings
are in `/workspace/st/evidence-bcd/timing-resume.txt`. These include the new
closed-form catches and are not a matched comparison with historical Phase A.
The sample-0 cProfile falls from 62.5 million calls / 98k policy views before
this work to 26.9 million / 38.6k views after it, despite the added catch paths.

Uncached experiment cells run in processes, with deterministic input/result
ordering and parent-only cache writes. `workers` or `COUNTERCURRENT_WORKERS`
selects a positive worker count (request wins); default `os.cpu_count()`.
`workers: 1` uses the serial path. Tree configuration is included in cell keys.
Depth 1 targets practical discovery; full search runtime remains a measurement
gate, not a guaranteed SLA. No exhaustive or broad search was used here.

## Phase B: opponent styles and imperfect shielding

`experienced`, `bait_heavy`, and `nuke_heavy` are selectable full-team policies.
All use outcome-tree shielding. Experienced banks for the strongest public-typed
power while shields remain, then uses coverage banking; this values a damaging
shield-strip even if called. It is a deterministic heuristic, not a proof of a
profitable throw. Bait-heavy throws the cheapest ready attack; nuke-heavy banks
for the highest-cost equipped attack. The tree's hidden-button distribution is
respectively experienced/bait-heavy/nuke-heavy for that opponent side, with
nonzero mass on every affordable equipped attack. Charge heuristics and the
lookahead distribution are explicitly different assumptions.

`opponent_policy_weights` must name exactly the declared opponent policies,
with strictly positive finite numeric weights; these are normalized. Omit a
policy to exclude it. Without explicit weights, named styles use 0.70/0.15/0.15;
legacy policy names use equal weights. The default policy lists change in
Phase D. Weighted battery utility (win 1, draw 0.5, loss 0; unresolved 0..1) is
the selection headline throughout candidate, strategy and continuation sorting.
Maximin remains diagnostic. Reports also give literal weighted win-rate bounds
(draws count zero wins), per-style win-rate bounds, and all negative outcomes.
These are synthetic tested-battery scores, not ladder win probabilities.

`shield_error_rates` accepts `own` and opponent policy names as fraction keys.
Defaults: own 0.05, experienced 0.05, bait-heavy 0.15, nuke-heavy 0.10;
other opponent policies 0. Each can be set to 0. Rates are hypothetical,
uncalibrated sensitivity inputs. Both actual decisions and future continuations
use a reproducible draw keyed by chance seed, side, turn and prompt index,
independent of the hidden incoming button. An error flips shield/call; an
erroneous catch becomes a call. HP1/no-shield physical gates remain fixed.
Errors can spend on pure chip. This is actual sampled imperfect play, separate
from `epsilon` (which still blends continuation values). Configuration, weights
and rates enter the battle-cell cache key and reports.

Matched sample-0 timing with the catch correction on BOTH paths, depths 1–4,
turn-0 replay versus resume (seconds): 0.7571→0.4236, 1.6527→0.6739,
4.1973→1.7286, 10.1071→3.4129. The depth-4 speedup is 2.96×.

## Phase C: optional opponent moveset pool

`opponent_moveset_pool` accepts `enabled` (default false), `meta_weight`
(default 0.75, strictly above 0.5 and below 1), `niche_cutoff` (default 0.10,
above 0 and at most 1), and `max_per_member` (default 1, range 1–10).
The pinned ordinary Great League overall rankings were downloaded November 16
from https://pvpoke.com/data/rankings/all/overall/rankings-1500.json into
`data/pvpoke/rankings-great-overall-2026-11-16.json`; adjacent provenance records
SHA-256 `d750d8fc08ccb74cb4a6bdee12f6bc97df4cc2d8077a8c8259f9633c66d6fe24`.
The existing MIT attribution is retained at `third_party/PVPOKE_LICENSE.txt`
(the checkout has no `third_party/data` directory).

META means the caller's declared exact loadout, regardless of PvPoke's preferred
moveset. NICHE requires every move's rankings `uses` to be at least the cutoff
times the highest-use **legal** move in the same species/slot (Fast or Charged).
Exact form IDs must match; no base/purified substitution is inferred. Candidate
loadouts retain the declared charged-slot count and exact specimen stats.
Products of relative uses order alternatives; move IDs break ties. All moves
are checked against the pinned catalog, including retained battle equipment.
JUNK here means failing this declared proxy or source legality; it is excluded,
not proven competitively worthless. Move-use combinations need not themselves
have been tested together by PvPoke. Simulation uses do not establish observed
usage, independent acquisition legality, calibrated viability or population
frequency, and a fresh download does not date the underlying sample.

The original gets 0.75 of its scenario mass. Up to N alternatives per member
share the remaining 0.25 across the whole scenario, with **one** member changed
per variant. With no eligible alternative the original keeps all its weight.
Missing ranking entries are reported and never filled. Expanded IDs, exact
alternative builds, parent IDs, weights, cutoff and source digest are saved.
This pin supports ordinary GL only; other enabled formats fail explicitly.
Both optimizer preflight and actual max_battles validation count the expanded
battery. Reports include separate meta/niche win-rate bounds. Niche outcomes
contribute minority weight to the headline, never an implicit maximin filter.
Pool configuration/variants and the ranking-file dependency enter cache keys.

## Phase D: defaults and reproducible downstream evaluation

Omitting own/opponent policy lists now selects tree-bank/tree-cheap and the
experienced/bait-heavy/nuke-heavy mix respectively. Explicit legacy lists retain
their policies and equal opponent weights unless weights are supplied. All IDs
remain in `run_search --capabilities`, alongside depth, worker and pool settings.
Open/core agent examples explicitly select the new lists and enable the pool.
They request one discovery round: the prior three rounds would require 74,304
visits at 64 candidates, exceeding the standard 50,000 guard. One round retains
every battery axis and caps this workload at 36,864 cells; it gives up adaptive
rounds in this preset. Multi-round requests remain supported when budgeted.
`examples/agent-open-legacy.json` preserves the prior complete explicit battery;
the established survival preset remains paired with that historical baseline.

Frozen holdout preserves the own tree configuration and shield-error rate.
Execution sensitivity preserves tree settings, errors, style weights, expanded
movesets and ordering, so its zero-input-error profile reproduces the discovery
commitment. Tree button errors remain present in both paired arms. All settings
enter experiment/execution cell identities; the rankings bytes enter the engine
dependency digest without changing durable jobs' three-hash schema. The older
1v1 duel and its cache version remain unchanged.

The usual standard allowance (64 candidates) can contain up to 36,864 cells
with these six scenarios, two own policies, three styles, two seeds, two CMP
orders and four moveset variants per scenario. At the 0.315 s/battle catalog
mean, ideal eight-worker battle time is about 24 minutes, before source-pool,
process/serialization and source-bound overhead. This is a projection, not a
measured 64-candidate run or guaranteed deadline. Depth 4 is about 12 times
slower on that catalog sample and is reserved for small finalist batteries.
Expanded broad (200-candidate) example batteries can exceed the fixed 100,000
cell guard and then fail explicitly. Use a smaller declared candidate allowance
or an explicitly reviewed smaller battery; no axis is silently truncated.

Two existing test fixtures were migrated without changing their assertions:
`test_battle_result_integrity.key` now includes effective experiment/execution
configuration (the separate charge-strategy fixture retains its own identity);
`test_survival_workflows` compares the fixed legacy survival preset to the saved
legacy open preset, because the current open preset is required to change.

An additional five-fixture / three-style ordinary experiment-cell measurement
(including public source bounds, default shield errors and depth 1) resolved all
15 battles at mean **0.37996 s/battle**. Ideal eight-worker battle time for
36,864 cells is about **29.2 minutes**, before parallel overhead. The 64-candidate
run itself has not been executed. Raw rows are in
`/workspace/st/evidence-bcd/experiment-cell-timing.txt`.

Parallel evaluation preserves every per-cell progress notification and cache
validation. A regression initially observed only `(2,2)` instead of `(1,2),
(2,2)`; notifications now retain the established ordered contract. Dashboard
policy labels include both new own policies and the three styles. Existing
dashboard assertions remain intact; one label regression was added.

## Phase F dependency integration

The Phase C durable-job regression was a schema mismatch: adding
`opponent_rankings_sha256` and `battle_cell_protocol` as top-level dependencies
violated the saved-job contract of exactly catalog/CPM/engine hashes. The
rankings bytes now contribute to `engine_sha256`, preserving that schema while
invalidating results and preventing resume after a pin changes. The dependency
regression tests fail on `4176fac` (one assertion, one saved-job error) and pass
on the integrated branch. Experiment and paired-execution integrity fixtures
include the moveset-pool identity; charge-strategy keeps its separate identity.

## Phase F verified opponents (supersedes Phase C's declared META definition)

`opponent_source: "verified"` materializes only complete, format-matched teams
from the repository's opponent-only owner reports and the pinned GO Battle Log
snapshot. Open GL means **exactly `great`**. There are six open GL compositions
(six observations) in `data/meta/2026-10-13-reported-opponents.csv`. The public
November 6 snapshot is Mega-labelled and contributes **zero** open GL teams.
Two-member public cores contribute usage evidence only, never a third member.
Owner CSVs already project the corresponding `data/battle_logs` without wins,
ratings or owner teams, so those observations are not counted twice.

Every scenario saves file path, SHA-256, CSV row, source/battle ID, original
names, resolved exact form IDs and known dates. Named order remains the
reported order; it is not independent verification of the lead. Counts weight
the sample, not a population prior. Unknown moves/IVs remain unobserved.
`report.json` includes `verified_meta` and `opponent_sources`; summary prints
counts and citations. No source-free padding is permitted. A format without
complete observations fails clearly; one without matching pinned rankings
also fails. Historical observations are not advertised as today's meta.

For the enabled **opponent-only** pool, META is now the exact form's `moveset`
from `data/pvpoke/rankings-great-overall-2026-11-16.json`, never a caller's junk
loadout. The adjacent provenance file records download date November 16 and
SHA-256 `d750d8fc08ccb74cb4a6bdee12f6bc97df4cc2d8077a8c8259f9633c66d6fe24`.
Default META mass is 0.75. NICHE shares 0.25 and requires every move to have
at least 10% of the highest-use legal move in that slot, plus pinned-catalog
legality. Missing exact-form recommendations fail instead of retaining
unverified equipment. One member changes per variant; no alternative receives
majority mass. Reports preserve cutoff, pin, date, digest and weights. These
simulation uses are a transparent proxy, not observed ladder move frequencies.

`examples/agent-open.json` and `agent-open-verified.json` use this battery.
Guided requests also draw only from verified complete observations, with an
explicit count/seed selecting a deterministic subset before simulation; they
never fabricate source-sampled compositions. Explicit caller-provided
hypothesis scenarios remain available and labelled. Own-team generation is
independent of opponent recommendations and continues to enumerate source
moves and complete-team candidates.

## Phase F tree-only native policies

Phase D's promise of selectable legacy shield policies is superseded:
`outcome_tree` is now the only native shield mode. Charge, farm and switch
variety is retained under clear names, with the exact migration and test
rationale in [the policy migration](SHIELD_TREE_POLICY_MIGRATION_2026-11-17.md).
Public counterplay and its dependencies remain the bounded tree fallback.
The older 1v1 LAIC/exhaustive duel remains explicitly legacy and unchanged,
required by the owner's hard prohibition on changing its R6 behavior. Its
scores must not be described as new 3v3 tree results.

## Phase F own equipment and separate off-meta results

Own equipment is never selected from the opponent recommendation pool. Audit:

| Path | Own equipment source / decision |
| --- | --- |
| experiments.search_candidates | source_pool enumerates every source Fast Attack and one/two-charge combination; exact builds/locks are explicit caller constraints |
| adaptive_search | initial source pool, full legal mutations, neighborhood/recombination and source restarts; complete-team simulation selects commitments |
| guided_search | same own source pool; verified opponent preparation does not constrain it |
| optimization_runner | evaluates caller-supplied complete candidates with their equipment using the injected evaluator; no rankings/default-kit lookup |
| refinement (coverage_history/search_proposals) | retains parent exact builds; source neighborhoods and fresh starts remain eligible |
| loadout_atlas | lossless persisted source pool; incomplete requested partitions fail, no recommended-set truncation |
| moveset_search | generic explicit alternative mutation primitive; no PvPoke lookup or default kit; callers validate legal builds |

`tests/test_own_moveset_audit.py` uses deliberately synthetic scalars on exact
source IDs: the pinned recommended Quagsire kit loses (0), a legal Water Gun
alternative wins (1), and all six constrained kits are simulated. Ordinary,
adaptive, guided, atlas-backed and seeded-refinement paths retain the
alternative; the generic runner ranks those actual native results. This proves
search plumbing, not a real recommendation to use the synthetic equipment.

Every finalist in `report.json` has `member_moveset_evidence`: each member
species' evaluated exact builds, best/worst **complete-team** utility bounds,
and all team-ID/slot/policy contexts. Summary prints these alternatives and
bounds. These are not individual move scores, causal attribution or an
assertion that untested kits lose. Own species/move eligibility and the main
leaderboard do not change.

`off_meta_viable_teams` and the separate summary section list best tested teams
with a member **outside the pinned ordinary-GL rankings top 100 (or absent)**
and with **zero matching verified usage signals** in exact `great` owner/GO
Battle Log rows. Viability here requires battery-utility lower bound >= 0.5.
Public aggregate rows contribute presence only; overlapping windows/sections
are not summed into invented battle counts. The exact threshold, pin digest,
download date, usage sources/digests and unmatched tokens are recorded. Other
rulesets abstain because this pin is GL-only. Absence from these small dated
samples is not proof of rare population usage.

For each off-meta member the section records tested equipment/typing, the
complete-team winning scenarios and super-effective move coverage against
battery species. It explicitly says that the member's contribution is not
isolated; a weak bench carried by its partner is not promoted as individually
strong. These sections do not rerank discovery, select on holdout or grant
strategic-ranking eligibility.

Source-pool enumeration now reuses published reference specimen calculations
within one call, keyed by exact source stats/reference spread and CP cap. Every
legal equipment combination is still adapted/validated. The cache is local and
never survives a catalog call. Regression: 56 Quagsire kits previously repeated
the same reference calculation 56 times; now it runs once with identical pool
and census. A changed catalog starts a fresh calculation. This is computation
reuse, not an equipment/ranking filter; no wall-time speedup is assumed.

Paired execution sensitivity now uses the frozen discovery worker count.
Uncached ideal/disturbed cells run concurrently, with deterministic declared
result order and parent-only validation/cache writes. Every cached or evaluated
cell still reports progress once. No policies, equipment, game seeds, profile
seeds or battery axes change. Serial/parallel complete result arrays match;
the existing asynchronous API comparison retains its ten-second deadline.
The earlier serial path exceeded that deadline after old shield policies were
replaced with tree decisions. Hypothetical profile rates remain uncalibrated.

Rankings loading verifies the actual bytes against the adjacent pinned
provenance SHA-256, not merely a hash computed for the report. Even a valid JSON
whitespace change fails that pin check. Explicit injected rankings in Python
test fixtures are not marked provenance-verified. Verified report weights are
labelled `verified_observed_sample_counts_not_population_priors`, and the saved
summary prints the row citations, rankings hash/download date and niche cutoff.

Candidate evaluation now submits one ordered work queue across the complete
candidate battery, rather than waiting after each candidate's two CMP cells.
This keeps configured workers occupied for small per-team batteries. Parent-only
cache integrity checks, every progress notification, the full candidate/policy/
seed/mask/scenario space and deterministic scoring order are unchanged. Source
and request inputs are detached before worker initialization, so callbacks cannot
retarget future worker inputs. A regression saw two queues `[2,2]`; green uses
one queue `[4]` with identical results and all four progress notifications. The
existing ready-collection asynchronous replay passes its unchanged ten-second
completion assertion.

Zero-error execution profiles reuse the identical nominal trajectory, while
retaining every profile/seed cell, original cache key, weight, result and progress
notification. Results are copied so returned profiles do not share mutable
payloads. The regression retains eight records and all six disturbed cells,
with two simulations instead of eight. Nonzero-error profiles still simulate
independently. Corrupt cached zero-profile rows remain subject to validation.
Malformed source reference spreads are classified by the existing validator,
including nested invalid values, rather than causing an unhashable cache key.
The native mirror fixture now explicitly matches both sides' zero shield-error
rate; its original 0.5 assertion is retained.
