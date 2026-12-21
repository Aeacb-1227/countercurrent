# Countercurrent

[Rank a box or test a trade](docs/BOX.md) with `python -m countercurrent.box great`.

Agents: read [docs/TODO_FOR_AGENTS.md](docs/TODO_FOR_AGENTS.md) before picking
a task. It is the owner's current to-do list.

Start development from [the current plan](docs/CURRENT_PLAN.md). The
[objective-data handoff](docs/OBJECTIVE_DATA_COMPLETION_HANDOFF.md) defines the
historical coverage, acquisition, evidence and validation assignment; the primary
reasoning track prioritizes complete-team strategy and joint moveset search.

For an optional online refresh, [sync Game Master and PvP snapshots](docs/SYNC.md)
with `python -m countercurrent sync`. The downloaded files stay separate
from the reviewed simulator inputs.

## Check your checkout

Run the local health check from a Python 3.12 checkout.

```bash
python -m countercurrent doctor
python -m countercurrent doctor --json
python -m countercurrent doctor --json --replay-protected
```

The command verifies the bundled Game Master and CP multiplier checksums
against the reviewed promotion record. It also checks the two protected scored
report hashes, starts Serve on an ephemeral loopback port, and renders the
bundled JSON season digest. The smoke checks block outbound Python sockets and
child processes. They must finish within five seconds combined, including
startup. The Pidgeot IV check verifies 1,309 CP using unrounded stamina and
131 battle HP for stat product.

The default run checks the saved protected reports. Add
`--replay-protected` to rerun both documented battle batteries against the
current engine in temporary directories and compare their scored report hashes.
Replay takes longer and is outside the smoke timing budget. The inputs and
expected reports in `examples/doctor/` come from the
[protected performance baseline](docs/PERF_BASELINE.md).

Text is the default. With `--json`, the versioned report has an overall
`ok` flag and individual results with timings, details, or errors. The command
exits 0 when all requested checks pass and 1 when any check fails.

## Offline quickstart

From a local checkout, use Python 3.12 and Git. These commands read bundled
files or the local inputs you name and need no account, API key, or network.
The saved teams are modeled results for the panels in those reports.

| Saved format | Top order in the bundled Box report |
| --- | --- |
| [Great League](examples/box/baselines/great.json) | Melmetal / Azumarill / Talonflame |
| [Ultra League](examples/box/baselines/ultra.json) | Skeledirge / Mandibuzz / Melmetal |
| [Master League](examples/box/baselines/master.json) | Palkia (Origin) / Necrozma (Dusk Mane) / Metagross |
| [Holiday Cup](examples/box/baselines/holiday.json) | Cradily / Talonflame / Mimikyu |

List the snapshots on disk, query ranked orders, and turn saved targets into
a Pokémon GO search string. Add `--mode meta` to query the matching saved
meta screen. Use `box status` for a readable list with regeneration commands.

```sh
python -m countercurrent.box status --json
python -m countercurrent.box query great
python -m countercurrent.box query ultra
python -m countercurrent.box query master
python -m countercurrent.box query holiday
python -m countercurrent.search_strings --report examples/box/baselines/ultra.json --mode hunt
```

Run the full workflow with the bundled battle log and a fictional one-row
Poké Genie export. Replace the fictional CSV with a private export outside the
checkout when you want a trade and power-up list for your own collection.
The trade list uses the saved Great and Master screens, including Mega
Edition. The digest also shows saved Ultra and Holiday Cup teams.

```sh
scratch=$(mktemp -d)
python -m countercurrent.battle_log data/battle_logs/2026-11-06-received.txt \
  --format great-mega --meta-out "$scratch/observed.json" > "$scratch/battles.json"

cat > "$scratch/sample.csv" <<'CSV'
Index,Name,Pokemon,CP,HP,Atk IV,Def IV,Sta IV,Level Min,Level Max
1,Azumarill,184,1490,195,0,15,15,45,45
CSV
python -m countercurrent.trade_list --input "$scratch/sample.csv" \
  --sample --output-dir "$scratch/trades"
python -m countercurrent.report_summary --battle-summary "$scratch/battles.json" \
  --trade-list "$scratch/trades/trade-list.json" --output "$scratch/digest.md"
cat "$scratch/digest.md"
```

Review individual losses with
`python -m countercurrent review-log ../my-season-log.txt`. Use
`--json` for modeled builds and scenario results. The
[battle log guide](docs/BATTLE_LOG.md#review-logged-losses) shows the expected
format and how to interpret the findings.

Run `python -m countercurrent.report_summary` for the [bundled digest](examples/report-summary/digest.md)
without creating any files. Use `python -m countercurrent.cli report-summary --json`
for the same [digest as JSON](examples/report-summary/digest.json).
See [digest options](docs/REPORT_SUMMARY.md), [Box](docs/BOX.md), [battle logs](docs/BATTLE_LOG.md),
and [trade lists](docs/TRADE_LIST.md) for input details.

The automated quickstart test checks the saved Box and meta screens in all
seven bundled formats, blocks Python socket activity, and verifies the
files passed from battle log and trade list to digest. On Linux with
`strace`, the second invocation also checks for network syscalls in child
processes. The one-second check includes process startup on these inputs.
Larger inputs and busier machines can take longer.

```sh
COUNTERCURRENT_BENCHMARK_OFFLINE=1 python -m unittest discover -s tests -p test_offline_quickstart.py
COUNTERCURRENT_TRACE_NETWORK=1 python -m unittest discover -s tests -p test_offline_quickstart.py
```

The default simulator now includes a [reviewed historical-equipment supplement](docs/HISTORICAL_BATTLE_COVERAGE_2026-11-05.md):
separate purified forms with Return, Shadow Frustration, retained Incarnate
signature moves, one-charge Smeargle and the reviewed Mega Sableye/Chandelure
update. Automated coverage checks classify every catalog entry and exercise
modelable forms across all eight supported rulesets. These software checks are
separate from complete independent historical obtainability verification.

**An evidence-first competitive intelligence engine for Pokémon GO PvP.**

Countercurrent aims to build consistently effective teams from verified mechanics, observed player decisions, full 3v3 simulations, and the owner's Pokémon collection. Popularity and PvPoke rank are **not** species exclusion rules. Novelty is not a goal in itself: uncommon moves and Pokémon must demonstrate value against realistic counterplay.

**Status:** A runnable local dashboard and full-team experimental search/review workflow are available. **Independent real-game validation, human-behavior calibration, and production-grade strategic optimization remain incomplete.** Nothing in this repository establishes a dependable ladder win-rate prediction or an automatically optimal team.

**November 5:** [Persistent exact-moveset facts and joint-team integration](docs/LOADOUT_ATLAS_2026-11-05.md)
combine stats/typing with move-dependent traits and refresh affected forms when
source moves change. [Mega discovery now covers all four levels](docs/MEGA_PROFILE_COVERAGE_2026-11-05.md),
and [Aegislash/Minior entry adapters](docs/DYNAMIC_ENTRIES_2026-11-05.md) join the
earlier Cramorant/Mimikyu/Morpeko routes. Contextual strategy and independent
game/human validation remain unfinished.

**Current roadmap:** [Practical human-play implementation plan](docs/PRACTICAL_GBL_ENGINE_PLAN_2026-11-04.md),
[Exact-moveset role atlas and team-search plan](docs/MOVESET_ROLE_ATLAS_IMPLEMENTATION_PLAN_2026-11-04.md),
[Completion plan](docs/COMPLETION_PLAN.md), and
[October 11 architecture/code audit](docs/AUDIT_2026-10-11.md). The target is a
repository-runnable team-building engine and eventual app that account for human
decisions, execution difficulty and full-team counterplay. The roadmap defines
priorities and acceptance gates; its tasks are not claims of shipped features.

## Start the application

**Using ChatGPT to run searches:** read the [headless runbook](docs/CHATGPT_RUNBOOK.md).
`python -m countercurrent.run_search --anchor talonflame --output-dir /tmp/countercurrent-run-001`
runs the existing engine without a web server and saves the exact request,
complete report and concise summary. Automatic opponents are hypothetical;
the runbook also covers explicit batteries, team review and frozen holdouts.
Repository-capable assistants should start with [AGENTS.md](AGENTS.md): use
broader discovery and saved-report continuation to cover overlooked modelable
forms while keeping strong earlier teams. Reports measure evaluated coverage;
catalog size and popularity do not establish search completeness or strength.

Use `--season daydream-destinations` to select the December 1 battle-data
overlay in the headless CLI. [Overlay sources and supported commands](docs/DAYDREAM_DESTINATIONS_DATA_2026-12-01.md) ·
[Open Great League comparison](docs/DAYDREAM_OPEN_GREAT_LEAGUE_2026-12-01.md) ·
[Season 29 release and candidate checker](docs/SEASON29_MOVE_UPDATE.md)

**On Android:** follow the [phone setup guide](docs/ANDROID.md). It includes a
launcher that opens the dashboard in your browser; no computer is required.

With Python 3.12+, from this repository:

```bash
python -m countercurrent
```

Open **http://127.0.0.1:8765** on the same device. No package installation,
API key or external service is required. The dashboard connects team review,
open/anchored discovery, mechanical pressure audits, trait searches, moveset
tradeoffs, hindsight-free replay, reviewed human-evidence evaluation and a
private battle journal. Nothing is inferred about the owner's collection.

The Team Lab runs actual full 3v3 experimental trajectories across exact
opponents, diverse named policies and chance seeds. It resolves exact Attack
ties with the simultaneous PvPoke model.
It retains the submitted team, compares edits using the same battery, records
unsupported/incomplete trajectories as uncertainty, and provides a resumable,
dependency-hashed cell cache. Large searches explicitly disclose their budget;
small declared modelable pools can be exhausted. The ordered results describe
**performance only inside the declared experimental battery**, not verified
GBL strength, optimality or human win probabilities.

See [application guide and reproducible CLI examples](docs/RUNNING_COUNTERCURRENT.md)
and [delivery status and outstanding evidence gates](docs/DELIVERY_STATUS.md).

The dashboard is loopback-only; it is not a deployed site or native mobile app.
Data remain outside the repository. Browser rendering has not been visually
verified in the development environment; HTTP integration and static JavaScript
checks cover the connected software workflow.

The Team Lab also offers two optional [visible-information policies](docs/OBSERVABLE_POLICIES.md)
that adapt charged-move and forced-replacement choices to visible typing and
public shields. These are simple declared heuristics, not learned human policies
or a production optimizer. Optional IV fields are available on each team member.

The [ruleset preflight](docs/RULESET_PREFLIGHT.md) selects Little Cup, Great, Ultra
and uncapped Master League battle builds, plus explicit Mega Great, Ultra, Master and Mega Halloween builds; contradictory league/Mega/cup labels still fail. Scored
requests default to source-released forms; explicit `source_all` research
retains source-wide eligibility. Source flags do not certify live move or form
access.

## October 13 implementation

[Special-state and multi-league support](docs/SPECIAL_AND_MULTILEAGUE_2026-10-13.md) connects Mimikyu, Cramorant and Morpeko to full-team search, including public Disguise counterplay hypotheses. Little Cup, Great, Ultra and uncapped Master scopes use separate statistics, eligibility and battle cache keys. Master discovery includes level 51 with one boosted buddy per team. Public training intake preserves source update dates, unknown ratings and stale-sample exclusions. Independent real-game/human calibration and Mega+ third-slot mechanics remain incomplete. Ordinary Mega forms are supported in explicit Mega rulesets (including Mega Halloween) with one Mega per team; see [Mega format support](docs/MEGA_FORMAT_SUPPORT.md).

## October 27 Mega support

Ordinary Mega Evolution is now modeled from pinned form stats, typing, CP/IV
levels and normal one/two Charged Attack equipment. New explicit Mega Great,
Ultra, Master, and Mega Halloween rulesets impose at most one Mega per team;
Mega Halloween additionally enforces Bug, Poison, Ghost, Dark or Fairy typing.
See [implementation boundaries and example request](docs/MEGA_FORMAT_SUPPORT.md).
**Source-declared Mega+ extra Charged Attacks are now connected** through the
experimental adapter, strategy search and frozen replay; see the
[October 30 integration](docs/MEGA_INTEGRATION_2026-10-30.md). All research
results remain bounded hypothetical comparisons, not certified ladder win rates.

The [public-history catch guard](docs/CATCH_GUARD_2026-10-30.md) is an optional
policy in the shared full-team scorer. It uses observed reveals/HP bars and
inferred ranges to test a bounded delay against a low-HP sacrifice. Existing
baselines remain available; learned human likelihoods and full game-tree
planning remain unfinished.

The optional [public-energy endgame comparison](docs/PUBLIC_ENERGY_ENDGAME_2026-10-30.md)
checks whether an opposing charge could become affordable during a catch delay.
It can throw a ready alternative instead of banking through a possible charge
race. Public energy, source uncertainty and negative counterexamples remain
explicit. The [survival-aware decision path](docs/SURVIVAL_CHOICES_2026-11-01.md)
now compares ready throws, complete coverage waits and fast finishes using
public damage/stat bounds. It is conditional on the visible opponent staying;
adaptive countersearch, optimal play and human/game validation remain open.

## What works today

- [Multi-round full-team optimization](docs/ADAPTIVE_SEARCH.md) in the dashboard:
  use discovery results to refine moves, species and team order while preserving
  locks; mix in fresh source candidates, reuse battle cells and freeze policies
  before later evaluation. Bounded experimental search, not certified strategy.

- The pinned November 24 PvPoke snapshot contains 1,753 Pokémon/form records
  and 357 moves, including unreleased previews. See [the November 25 source
  review](docs/SOURCE_REVIEW_2026-11-25.md).
- Fast, fail-closed source validation, provenance audit, signed-off review boundary for updates, versioned diff reports. The scheduled checker also detects changes to PvPoke's `Pokemon.js` implementation supplying the separately pinned CPM table; this is a **review signal only**, not a confirmed CPM or live Niantic change.
- Move-pool enumeration preserving source Elite, legacy, form-change, and special-extra-move distinctions.
- Exact-IV stat/CP arithmetic using pinned CP multipliers and level bounds; scan every allowed IV spread, *without assuming the owner's IVs*.
- JSONL battle-evidence model preserving unknown opponents and separating format, rating band, dates and source kinds.
- Migrated research battle simulator plus CI tests. Code parity for every special mechanic and empirical policy accuracy remains unproven.
- Configured GitHub CI and scheduled Game Master checks that generate audit artifacts and review issues.

## Experimental team-coaching contracts (not optimization yet)

A source-only API now accepts **open discovery**, building around an explicitly
locked Pokémon/core (including exact moves), or a complete submitted 3v3
team for review. It enumerates alternative fast moves, charged moves,
single-slot species replacements and lead/team orders. It never silently
fills unknown equipped moves, changes a locked slot, or treats source pool
access as live legality. Edits are **unranked hypotheses**, not suggestions
shown as improvements.

The [team coaching and feedback design](docs/TEAM_COACHING_AND_LEARNING.md)
explains how a future independently validated evaluator must compare changes
using identical opponent scenarios, seeds and counterstrategies, report
uncertainty, and distinguish observational outcome feedback from causal proof.
The [source precomputation inventory](countercurrent/precomputation_contracts.py)
audits every source form, all 4,096 IV spreads/form and source-declared ordinary
move-slot possibilities. **This is an exhaustive work plan, not completed
precomputation or simulated rankings.** Full contingent 3v3 human battle trees
cannot be promised as exhaustively precomputed. No team submission or private
result is stored or transmitted by these pure APIs; model training still
requires explicit consent and independent evidence validation.

See [comparative audit and objective validation targets](docs/COMPETITOR_REVIEW_2026_10_09.md) for a feature-level review of established PvP team builders and outstanding superiority benchmarks.

## Published official GBL rotation gate (partial date coverage)

The independent source-discovery and battle-study pipeline should not assume
that the current live cup is the same as an old PvPoke cup or yesterday's
rotation. The **published-schedule gate** covers the 12 reviewed Twilight
Trails GBL rotations with timezone-aware boundaries.

~~~bash
python -m countercurrent.official_formats --at 2026-11-25T12:00:00-05:00
~~~

This returns **Master League** and **Mega Catch Cup: Great League Edition**.
The gate handles published format availability. Catch dates and other
specimen eligibility need separate verification. Reviewed coverage runs
from September 8 at 20:00 UTC up to December 1 at 21:00 UTC, exclusive.

See [source provenance, timezone and integration gates](docs/OFFICIAL_FORMAT_GATE.md).

For supplied dated opponent observations, the saved runner also supports
`--opponent-evidence <file>`: preserve complete team structures, generate
explicit hypotheses for unknown moves/IVs/order, and optionally evaluate a
frozen later source-family-separated holdout. See
[opponent ensembles](docs/OPPONENT_ENSEMBLES.md). The bundled example is a
fictional fixture; the software does not supply representative live meta.

See [seasonal opponent intake](docs/SEASON_OPPONENTS.md) for authorized local
battle logs, community sightings, published teams and pick rates, including
optional reweighting of an explicit search request.

For a declared Mega-league opponent battery, the saved runner can also apply
[opponent frequency weights](docs/META_FREQUENCY_WEIGHTS.md) with
`--meta-weights examples/mega-great-meta-weights.json`. The opt-in weights
blend scoped complete owner teams, separately normalized public appearance
tables, and the original scenario weights. The effective request and a source
audit record the data windows, exclusions and weights for each scenario.

Saved teams can also be checked with
[paired execution sensitivity](docs/EXECUTION_SENSITIVITY.md): fixed policies under
ideal inputs versus hypothetical missed throws/shields/switches and delayed throws.
The comparison preserves every team and complete paired traces. Rates remain
explicit assumptions; personal skill and human error rates are not inferred.

[Coverage-banking hypotheses](docs/COVERAGE_BANKING.md) can wait for a better
reachable attack using own energy/equipment and public opponent typing/shields.
They remain comparison baselines alongside the completed bounded
[survival-aware throw/bank/farm path](docs/SURVIVAL_CHOICES_2026-11-01.md).
Full-team contingent optimization remains unfinished.

For an explicitly supplied ready collection, [current-specimen search](docs/READY_COLLECTION.md)
evaluates actual equipped moves, IVs, CP and effective levels directly. It
preserves missing-input diagnostics and supports frozen holdout evaluation.
Global discovery remains independent; future investment/resource planning is
still unfinished.

The [October 12 source review](docs/SOURCE_REVIEW_2026-10-12.md) records the
Zoroark/Sucker Punch update, exact snapshot hashes, event-specific access
provenance and rollback. Current move possession and TM access remain separate
from source-declared options.

For equipment comparisons, [charged-move strategy analysis](docs/CHARGE_STRATEGIES.md)
tests all nonempty per-member move-use subsets under the declared policies.
It preserves the option of ignoring an added move and reports fixed-policy
regressions separately. [Joint team search](docs/JOINT_CHARGE_SEARCH.md) can now
select every static move-use subset alongside policies, members, moves and
positions; holdout and execution comparisons freeze the chosen commitment.
This is finite experimental strategy search.

The [durable local workspace](docs/DURABLE_WORKSPACE.md) now restores explicitly
saved rosters and selected teams across refresh/restart, supports import/export
and explicit removal, and rejects stale competing edits. Saved selections remain
historical; global discovery stays independent of ownership.

Local API runs now have [durable job history](docs/DURABLE_JOBS.md): completed
results survive restart, interrupted attempts can resume under matching
versions, and history can be read/exported through Python/CLI without a browser.
See [current issue triage](docs/ISSUE_STATUS_2026-10-12.md) for open acceptance work.

## How cup teams are ranked

`python -m countercurrent.exhaustive_search` uses solo duel averages to
select the `strong_pool_size` species. For every legal trio in that pool,
all retained movesets can compete together in all six orders. The highest
team score for each trio enters the ranking before the `top_teams` cutoff.
The report keeps the exact moves and order that earned that score.
The separate surprise list still checks single substitutions within the
configured solo score gap. Its limits apply only to that list.

The search skips combinations when even taking the best available answer
to each opponent, assigning the highest solo averages to the most valuable
roles and allowing perfect timing cannot beat the current trio score.
`counts.trios_scored` counts legal species trios. `counts.teams_scored`
counts exact moveset combinations scored across those trios, including
surprise checks, before multiplying by six orders.

The model combines independent shield duels. Its result depends on the
species cutoff, retained moves, opponent panel and cup weights. Large pools
can require substantial additional time, memory and SQLite space for
matchup details. Use a fresh output directory after upgrading the engine.
Subsequent runs with the same fingerprint reuse the saved matchup panels.

## Search Pokémon by objective traits, not rank cutoffs

Countercurrent now offers a **roster-blind, source-only trait facet index**
covering all pinned Pokémon/forms. It distinguishes **species/form traits**
(defensive weaknesses, resistances and explicitly labeled reference-IV bulk)
from **exact-moveset traits** (Fast Attack energy pacing, Charged Attack
timing/power, coverage, stage effects, self-debuffs and source Elite flags).

A Pokémon can have different trait tags with different Fast/Charged Attack
combinations. Queries can require/exclude traits or allow a limited number
of explicitly reported **near-misses** to find related alternatives. Searches
are paginated over source-declared one/two Charged Attack loadouts, including
unreleased source forms and uncommon choices; **no usage/top-100 rank cutoff**.

~~~bash
python -m countercurrent.trait_index --definitions
python -m countercurrent.trait_index --request /your/private/trait-query.json
~~~

See [the taxonomy and exact query recipes](docs/TRAIT_TAXONOMY.md). This does
**not** assign team-context tags such as safe switch, closer, anti-meta or
counter-lure without independently validated full 3v3 and human-play evidence.
It neither supplies live legality nor produces strategic rankings or build
recommendations.

For unusual typing or move combinations, run
`python -m countercurrent.source_distinctiveness --species ledian` or omit
`--species` for the complete typing census. It counts distinct Pokédex species
separately from forms, and reports full-source and source-released non-Mega
comparison scopes. See [source distinctiveness](docs/SOURCE_DISTINCTIVENESS.md)
for exact-loadout queries and a runnable anchored-team example. These source
overlap counts do not replace team tests or observed usage evidence.

## Team pressure audit (mechanical, no win-rate claim)

Countercurrent now has a runnable **roster-blind source-only team pressure audit**.
Supply three explicit Pokémon/movesets, optional IVs and named threat IDs in a
local JSON request. It reports Charged Attack energy milestones, selected
source move effects, reference damage, CMP, typed threat coverage, and whether
losing one member leaves the trio without any super-effective charged option.
No source list is treated as the entire live game; no ownership, usage prior,
unseen opposing moves, 3v3 win probability, or best-team rating is invented.

```bash
python -m countercurrent.team_pressure_audit --request /your/private/team-review.json
```

See [the request format, example and limitations](docs/TEAM_PRESSURE_AUDIT.md).
This is **not** a substitute for the independent full-2026-game mechanics
parity and human-policy calibration required before ranking recommendations.

## Full 3v3 playback from explicitly recorded actions (experimental)

The existing video-observation comparator can now use traces generated from
a **reviewed turn-by-turn action schedule**, rather than a synthetic
always-cheap-charge/always-shield opponent policy. A strict parser accepts
Fast Attack starts/continuations, exact Charged Attack moves, shield choices,
selected normal and zero-turn post-charge swaps, forced replacement targets,
and observed CMP tie priority. Unknown or illegal decisions fail rather than
being silently guessed.

See [recorded-action replay schema and integration test](docs/RECORDED_ACTION_REPLAY.md).
The module is an **experimental mechanics reproduction tool**, not a validated
2026 live game model or a prediction of how humans will play. Missing initial
IV/energy constraints, unverified undercharges and absent real recordings
remain explicit blockers for full independent parity.

**Move-use integrity gate:** source-equipped moves are not automatically
counted as actions observed in footage. The existing replay scheduler now
emits checkpoint-bound *actual selected Fast Attack starts and resolved
Charged Attacks*, excluding CMP attacks canceled before execution.
The video checker requires these events before accepting
`revealed_fast_move` or `revealed_charged_move` observations; missing
action evidence is a mismatch. Local `--action-events` accepts a strict
JSON companion file without replacing the existing video annotation schema.
No caller-declared event is treated as authenticated footage.

## Manual video adjudication and leakage-resistant heldout splits (research)

`research_engine/reviewer_adjudication.py` checks a human-declared
third-reviewer resolution log against **unchanged, SHA256-bound** independent
annotation files and every previously reported disagreement. It never
automatically creates a fake consensus manifest or treats a cited video
frame as independently authenticated.

`research_engine/heldout_evidence_audit.py` detects declared transitive
recording/creator/reupload/derivative overlaps between training, validation
and strictly later holdout cases, rejects same-day split leakage and
holdout evidence already used in mechanics tuning, and reports limitations
of undeclared copies and unauthenticated source claims.

See [adjudication and heldout integrity](docs/ADJUDICATION_AND_HOLDOUT_GATES.md).
These are **integrity controls only**, not live-game parity validation,
behavior calibration, human-consent authentication or team recommendations.

## Paired reviewer video evidence reconciliation (research only)

The local `research_engine/reviewer_reconciliation.py` CLI checks whether
**two separately prepared reviewer observation manifests** agree on the
same recording, frame alignment, visible actions and HP/energy ranges.
It reports conflicting, missing and only partially compatible evidence
without silently generating a consensus or hiding mismatches. Optionally,
it checks both original reviewers independently against a single experimental
trace with recorded executed-action events. The private video and annotations
remain outside GitHub.

Matching a claimed second review still does **not** authenticate reviewers,
independence, source consent, or Niantic live-game parity. The engine cannot
rank strategies until those separate acceptance gates are met. See
[paired reviewer workflow](docs/PAIRED_REVIEWER_VALIDATION.md).

## Recorded-action replay with explicit initial-state uncertainty

The video-observation workflow can now test **multiple correlated starting
states** for a particular opponent Pokémon instead of quietly selecting a
single published reference-IV build. A bounded research API compares each
explicit IV/level/HP/energy hypothesis using the SAME recorded decisions
and the SAME visible evidence. Invalid/illegal action branches remain
explicit errors, not cherry-picked losses; all matching branches are
**observationally consistent hypotheses**, not proven hidden IVs.

See [initial-state ensemble usage and limitations](docs/REPLAY_INITIAL_STATE_ENSEMBLE.md).
No live 2026 game mechanics parity, player roster ownership, estimated win
probability or recommended best team is inferred.

## Hindsight-free replay snapshots for decision coaching

The new local-only replay foundation stores **what was actually known at a
decision**, not the completed opponent team reconstructed afterward. If an
opponent's third Pokémon was revealed after you shielded or switched, that
later knowledge is **never backfilled** into the earlier choice. Opposing
energy ranges are explicitly labeled *player estimates*, not in-game public
energy data, and unknown backlines stay unknown.

~~~bash
python -m countercurrent.decision_timeline --input /your/private/replay.json
~~~

See [the fictional replay example and "What did I know?" app concept](docs/HINDSIGHT_FREE_COACH.md).
This is an audited information-set organizer, **not** a validated full 3v3
counterfactual, gameplay regret estimator, or mobile app.

## Compare two exact movesets without assuming either is better

The source-only **Loadout Tradeoff Explorer** compares *one Pokémon/form
with two explicitly selected Fast + Charged Attack sets*. It shows the
gained, lost and unchanged tags and the numeric timing/coverage differences,
while keeping defensive species traits fixed. Wild Charge's self-Defense
debuff, Rock Tomb's opponent Attack debuff, and Bite-vs-Rollout charge
cadence are examples of changeable properties.

~~~bash
python -m countercurrent.loadout_tradeoffs --request /your/local/tradeoff.json
~~~

See [the request and example](docs/LOADOUT_TRADEOFFS.md). These are
mechanical differences, not validated matchup outcomes or build priorities.

## Play today: locally record battles without overfitting

A **basic local-only battle tracker** is now available even though
Countercurrent does not yet have a calibrated, validated 3v3 team optimizer.
Keep the lead-first current team unchanged as a reference, and record only
opponents actually seen (one to three), with W/L/T. For example:

```bash
python -m countercurrent.today_log --file "$HOME/.countercurrent/battles.jsonl" add \
  --format great-mega --team "cramorant,melmetal,altaria" \
  --opponents "stunfisk,quagsire" --result L --rating 2050 \
  --moves "Peck|Surf|Fly;Thunder Shock|Rock Slide|Super Power;Dragon Breath|Sky Attack|Dragon Pulse"
python -m countercurrent.today_log --file "$HOME/.countercurrent/battles.jsonl" report \
  --format great-mega --team "cramorant,melmetal,altaria"
```

These names are *user text*, not independently resolved canonical species or
confirmed owned Pokémon. The reporter never silently invents unseen thirds or
moves, and never infers that two Stunfisk sightings among two battles imply a
100% meta frequency. With fewer than 20 battles it displays **raw counts
only**, not estimated percentages. With 20+ it may display personal observed
shares, but it **never converts them directly to GBL-population meta weights**,
automatically changes a team, trains on battle records, or declares strategy
improvements. Date, opponent and team data stay in the explicitly selected
local path outside the Git repository. A note that should be kept with the project is a different file: save it in `data/battle_logs/` and do not paste this journal into Git, because the journal treats the first teammate as the lead. Reported human matchup outcomes are
still observational, and two teams with different opponents cannot support
an uncontaminated causal conclusion.

With `--moves`, a battle stores all three exact fast/charged movesets,
as **player-reported information** rather than automatically confirmed
in-game move access. Reports now distinguish changes in either members
or movesets: they cannot assign a pooled single-team win share to a
mixture of builds. The `report` command also accepts the same `--moves`
snapshot as an optional exact filter. Existing older local JSONL records
without a move snapshot are still readable and marked as unspecified.

On a phone without Python, note the same structure in chat:
`My lead / swap / closer | Opp lead / seen 2nd / seen 3rd | W or L`.
Unknown opponents are omitted, not invented. This chat note is not
automatically synchronized into the local file or a trained project model.

## Reusable 4,096-IV stat precomputation (actual cache)

Countercurrent now has a **resumable SQLite-backed stat precomputer**.
For each pinned source species/form and a specified CP cap, it computes
every one of the 16×16×16 IV triples, retaining a record even for an
ineligible spread. It uses a source-form / CPM / algorithm checksum,
verifies 4,096 distinct cells and payload integrity on cache reuse, and
invalidates data when the formula's relevant dependencies change.

```bash
# Compute one complete 4,096-IV partition as a first trial:
python -m countercurrent.stat_precompute --species cramorant --cap 1500

# Compute the full pinned source catalog, resumably (offline batch):
python -m countercurrent.stat_precompute --cap 1500

# Audit which forms are ready versus missing/stale (no computation):
python -m countercurrent.stat_precompute --cap 1500 --audit-only
```

Default cache: `~/.cache/countercurrent/source_stats.sqlite3`.
Choose another path using `--db`. Changing the CP cap (e.g. to
2500) or maximum level creates a **separate verified partition**.
If interrupted, rerunning reuses completed partitions.

The existing IV discovery and static breakpoint/CMP tools can now
**reuse the same verified partitions** instead of redoing every binary level
search when repeatedly comparing the same species:

```bash
python -m countercurrent.cli ivs cramorant --top 10 \
  --stats-cache "$HOME/.cache/countercurrent/source_stats.sqlite3"
python -m countercurrent.cli compare-ivs cramorant --opponent melmetal \
  --stats-cache "$HOME/.cache/countercurrent/source_stats.sqlite3"
```

If a requested form/CP cap/level combination is not cached yet, it computes
the exhaustive partition once; subsequent calls re-read its verified data.
Source-version changes invalidate the affected species' partition. Both the
cached and uncached paths are checked for identical IV and matchup output.
This is speedup of a **static numerical comparison**, not a 3v3 win-rate
calculation.

This is **actual exhaustive precomputation of CP/Attack/Defense/HP
level-optimized IV input cells, not all possible 3v3 battles**.
Completeness can only be claimed after the audit finds every source
form's partition, not after computing a demonstration species.
The numerical formula depends on a version-pinned third-party CP
source and still needs independent parity verification. Stat product
cannot certify competitive performance, and no generated cells assert
live-format legality or actual owned Pokémon. No personal collection,
movesets, or battle results are sent or stored by the stat precomputer.

## Evidence-grounded video observation parity (issue #29)

The experimental full-team simulator can now be checked against **partially
observable, independently annotated real-game footage** without inventing
an opponent's hidden bench, energy, IVs, unseen moves or exact bar HP.
\`research_engine/observational_parity.py\` accepts separately declared
source/media digest, use rights, reviewer identities, time/phase-aligned
observations, visible species, shields, labeled HP/energy ranges and
revealed moves; it checks only those annotated dimensions against the
complete simulated phase trace.

~~~bash
cd research_engine
python -m observational_parity --evidence /private/local-review.json --trace /private/local-trace.json
~~~

A separate 15-mechanic coverage ledger distinguishes missing cases,
synthetic-only checks, and human-**labeled but still unauthenticated**
video evidence. It cannot certify real-game parity from data a caller merely
claims was reviewed. Every result keeps strategic ranking **disabled**.

See [video observability, schema, positive/negative controls and the
remaining actual footage/action-replay validation steps](docs/VIDEO_OBSERVATION_PARITY.md).
No real owner footage or private team data is imported.

## Experimental phase-by-phase full-team trace comparison

The research 3v3 engine now emits non-invasive per-phase state snapshots of
all six Pokémon, stored energy, shields, move stages, swap clocks and Fast
Attack clocks. A strict comparator can locate mismatched fields/turns against
an independently reviewed reference trace. **Synthetic self-consistency tests
are not independent Pokémon GO replay parity.** No results from this engine
are currently eligible for strategic rankings.

See [phase trace comparator and evidence requirements](docs/PHASE_TRACE_PARITY.md)
and the open [2026 mechanics parity blocker](https://github.com/Aeacb-1227/countercurrent/issues/29).

## Run locally

Requirements: Python 3.12+; the core tools use the Python standard library.

```bash
python -m unittest discover -s tests -v
(cd research_engine && python -m unittest discover -p 'test_*.py' -v)
```

### Local PvP workspace

```bash
python -m countercurrent serve
python -m countercurrent serve --port 8766
```

Open `http://127.0.0.1:8765` in your browser, or use the port printed by the
command. The workspace runs offline with Python's standard library and bundled
HTML, CSS and JavaScript. It binds to loopback. Stop it with Ctrl+C.

- **Team recommendations** accepts a Poké Genie CSV and an optional shorthand
  battle log. Choose a league or bundled cup with a saved baseline and opponent
  panel. Great, Ultra and Master shortcuts follow the dropdown in all tools.
  Recommendation shortcuts also show every locally available cup, including
  Little Cup. These reflect bundled data, independent of the live GBL schedule.
  The recommender screens up to five owned forms and returns up to three
  distinct teams with modeled losing-lead recoveries. Uploaded inputs are held
  in temporary files while evaluating and removed when the request finishes.
- **IV check** ranks two IV spreads side by side against all 4,096 combinations
  for one Pokémon and league or custom CP cap. The optional level applies to
  both specimens. The ceiling rows use each spread’s best legal level. It
  supports a specimen level, an optional L51 Best Buddy ceiling, Mega base-form
  CP warnings, and Elite TM flags from the pinned catalog. CP uses unrounded
  stamina. Stat product uses floored battle HP with the 10 HP minimum.
- **3v3 matchup** simulates two lead-first teams in the selected engine league
  ruleset. Pick exact moves and optionally supply IVs and level, or load the
  example. The result shows the modeled winner, terminal HP and battle timeline.
  The fixed policies and seed describe one modeled battle, and unsupported or
  incomplete encounters remain unscored.

Download any recommended team or either side of a resolved matchup with the
**Markdown** or **Text** link on its card. Files include team order, moves and
available specimen details. The browser creates them locally without uploading
the CSV again or including scan identifiers.

The local API uses a session token from the page in the
`X-Countercurrent-Token` header. `GET /api/options` returns catalog choices.
The JSON `POST` routes are `/api/recommend` (`format`, `csv`, optional
`battle_log`), `/api/iv-check` (`species_id`, `ivs`, optional `league` or `cap`,
`best_buddy`, `level`, `fast_move`, `charged_moves`), and `/api/matchup`
(`format`, `team`, `opponent`). Each matchup team has three objects with
`species_id`, `fast_move`, and `charged_moves`, plus optional specimen `ivs`,
`level`, or `mega_level`. Requests stay on the local server.

`POST /api/iv-compare` takes the same settings as `/api/iv-check`, replacing
`ivs` with `"spreads": [[7,15,15],[15,15,15]]`. Its `reports` array keeps input
order and adds `unfloored_hp` to each available stat line. The single-spread
route keeps its CLI-compatible response.

For an optional end-to-end browser check with Playwright and Chromium installed,
run `python -m unittest discover -s tests -p serve_browser.py`.

### Research CLI

Inspect explicit IVs and your level-bound options:

```bash
python -m countercurrent.cli stats quagsire --ivs 6/14/13
python -m countercurrent.cli ivs cramorant --top 5
python -m countercurrent.cli ivs cramorant --min-ivs 10/10/10 --top 5
```

Check an individual Pokémon's PvP IV rank, best level, exact stats, and move access:

```bash
python -m countercurrent iv-check lickitung --ivs 7/15/15 --league great --best-buddy
python -m countercurrent iv-check sableye_mega --ivs 15/15/15 --cap 1500 --level 50 --charged-move FOUL_PLAY
python -m countercurrent iv-check pidgeot --ivs 0/15/15 --league ultra --fast-move GUST
```

Use an exact pinned catalog species or form ID. Great League (1,500 CP) is the
default. Choose `little` (500 CP), `ultra` (2,500 CP), `master` (uncapped), or
supply your own `--cap`. The JSON report compares all 4,096 IV spreads for the
same form, with each spread evaluated at its highest legal half-level up to
L50. `--best-buddy` adds a separate ranking up to L51. Spreads that cannot fit
under the cap at the form's minimum catalog level have no rank. Stat product
ties are ordered by attack, defense, HP, then IVs. CP uses unrounded stamina.
Stat product uses floored battle HP, subject to the game's 10 HP minimum.

Use `--level` to inspect a specimen at its current level, even if its CP is over
the cap. Mega and Primal results also show base-form CP at the same IVs and
level and warn when that CP exceeds the cap. `source_elite_moves` lists
catalog-tagged Elite TM moves by slot. Use `--fast-move` and repeat
`--charged-move` to check a specific moveset. A `null` Elite TM flag indicates a
special or legacy move without an explicit Elite TM tag. Move flags reflect the
pinned catalog and do not verify current in-game obtainability.

Audit the **entire unranked source candidate universe**, including source-unreleased
species/forms and both one- and two-charge-slot sets, without consulting any
personal collection, live usage ranks or assumed game release:

```bash
python -m countercurrent.cli candidate-universe --summary-only
python -m countercurrent.cli candidate-universe --species beedrill_mega --list-sets
```

This is a *source-declared* census, not a current-format legal candidate set
or a competitive team search. Form changes, dynamic moves, third-party release
flags, Elite/legacy access and active cup rules remain separate review gates.
No strategic rankings or personal build priorities are emitted.

Inspect pinned PvPoke **source cup filter hypotheses** (not verified active
league rules). This applies declared include/exclude filters but explicitly
leaves obtainability, CP/level constraints, source overrides, and current
format status unverified:

```bash
python -m countercurrent.cli source-cup-filters --cup colormega --cap 1500 --summary-only
python -m countercurrent.cli source-cup-filters --cup colormega --cap 1500 --species typhlosion
```

No third-party cup entry independently proves that a format is active today.

Inspect **all source-declared** two-charge-slot move combinations and access flags,
without meta rank filtering:

```bash
python -m countercurrent.cli moves melmetal
python -m countercurrent.cli moves cramorant --list-sets
```

Analyze observational lead data without inventing unobserved backline moves (requires a separately collected evidence file):

```bash
python -m countercurrent.cli meta --input observations.jsonl --format-id great-league-mega --league great --source-kind firsthand --as-of 2026-10-09 --rating-min 1900 --rating-max 2300
```

Fetch a new public source snapshot and produce a comparison against the pinned version (internet required):

```bash
python -m countercurrent.source_monitor --output build/source-monitor
python -m countercurrent.alert_report --diff build/source-monitor/diff.json --manifest build/source-monitor/current-manifest.json
```

## Design and evidence safeguards

- [Engine research specification](docs/ENGINE_DESIGN.md)
- [Source provenance and limitations](docs/DATA_PROVENANCE.md)
- [Pinned PvPoke MIT license](third_party/PVPOKE_LICENSE.txt)
- [Original owner GBL mechanical research](research_engine/)
- [2026 turn-resolution evidence and unresolved 3v3 parity](docs/2026_TURN_MECHANICS_PARITY.md)
- [Open mechanics-validation blocker](https://github.com/Aeacb-1227/countercurrent/issues/29)

The owner has an **optional, initially empty, positive ownership overlay**: every
species/form remains unknown until freshly confirmed; prior collection notes are
not project inputs. Items not listed are unknown, not unowned. Individual IV/specimen data and resource constraints must not bias initial candidate discovery. A third-party `released` flag never independently establishes game availability. Source-detected mechanics changes require review, not blind promotion.

## Experimental observed-decision prediction

The first predictive research layer is implemented in the current repository,
but **not calibrated against independent real-world human battle outcomes**:

- `countercurrent/decision_evidence.py` tracks **observed** opponent shield decisions and preserves the conditions visible at the time.
- `countercurrent/shield_model.py` estimates cautious shield probabilities, backs off when contexts are sparse, and refuses to guess if evidence is insufficient.
- It uses a **chronological, battle-group-separated test split** and reports Brier score and log loss against a source baseline.
- `countercurrent/owner_log_adapter.py` imports reviewed historical CSV as **self-reported** observations, without fabricating hidden Pokémon, moves, or frame-level decisions.

### Import owner battle history

Reviewed notes that should stay with the project live in `data/battle_logs/`. See that folder's README for the shorthand, the session record, and what must be left unknown. The converted JSONL below is a working copy; write it outside the repository.

```bash
python -m countercurrent.cli import-owner-log --input data/battle_logs/2026-11-06-received.csv --cup "Mega Edition" --format-id great-mega --output /tmp/owner-great-mega.jsonl
```

Individual battle CSVs now accept optional `my_lead`, `my_shields_used`,
`opp_shields_used`, `shield_events`, `switches`, `turning_point`,
`problem_category`, and `opponent_moves_seen` columns. Existing logs still work.
`opp_lead`, `opp_second`, `opp_third` retain the opponent's team **as seen**;
`result` stays `W`/`L`/`T` or unknown. Blank shield usage means unknown, while
`0` explicitly records no shields used. Session leads are never backfilled.
See [the full format, JSON event examples and CSV writer example](data/battle_logs/README.md#optional-details-for-individual-battles).

```bash
python -m countercurrent.cli analyze-battle-logs
python -m countercurrent.cli analyze-battle-logs --league great --cup "Mega Edition"
python -m countercurrent.cli analyze-battle-logs --my-lead Nidoqueen --min-sample 10
```

This reads all battle CSVs recursively in `data/battle_logs` (or `--log-dir`)
and prints JSON, separated by league/cup: lead-pair win rates, outcomes versus
each observed opponent Pokémon/type, Marowak/Ground, Water+Grass and **observed
Bite** Dunsparce flags, shield totals/timing in wins versus losses, and common
loss turning points. It excludes session/aggregate tables, counts exact
duplicate battles once, and rejects conflicting duplicates.

Each rate includes wins, losses, ties, unknown outcomes and a Wilson sample
interval; win rate is `W/(W+L)`. Samples below 10 decided battles are flagged
`too_small` by default. Larger samples remain descriptive. Matchup, decision
and mixed loss categories require explicit annotations and an explanatory note;
unlabelled losses stay unknown. Correlation alone cannot diagnose a team or
mistake. Partial event notes never establish full shield timing, and unseen
teammates/moves stay unknown. The current historical logs cannot support a
per-battle lead or shield/decision diagnosis. Full caveats and missing-data
counts are included in every report.

### Evaluate observed shield decisions

```bash
python -m countercurrent.cli evaluate-shields --input evidence/shields.jsonl --format-id great-mega --league great --source-kind firsthand --role opponent --as-of 2026-10-09
```

**No held-out results from real human shield decisions are established yet.** The model is currently supported by unit fixtures, and must not claim live win rates or calibrated opponent responses until real data and validation are available. See [prediction validation criteria](docs/PREDICTION_VALIDATION.md).

## Experimental opponent action and hidden-team evidence

Countercurrent also accepts manually reviewed *legal decision opportunities* for charge timing (`throw`/`hold`), switching (`switch`/`stay`), and individual **observed** charged attack casts. Each requires a traceable evidence reference and is scoped by date, rating, league, format, and source type.

```bash
python -m countercurrent.cli evaluate-actions --input evidence/opportunities.jsonl --kind charge_timing --format-id great-mega --league great --source-kind firsthand --role opponent --as-of 2026-10-09
python -m countercurrent.cli evaluate-casts --input evidence/casts.jsonl --species cramorant --format-id great-mega --league great --source-kind firsthand --role opponent --as-of 2026-10-09
python -m countercurrent.cli observed-backlines --input evidence/teams.jsonl --format-id great-mega --league great --source-kind firsthand --lead morpeko --as-of 2026-10-09
```

All three commands **abstain or return explicitly observational evidence** when source data is inadequate. Missing backliners are censored, not guessed. Cast attack frequencies do not establish which two moves a player equipped; `hold` and `stay` require proof of a legal alternative. Predictions here remain **unvalidated on actual human opponent decisions**.

See [action and hidden-team evidence](docs/ACTION_AND_BACKLINE_EVIDENCE.md) for event formats, confidence gates, and validation limits.

## Privacy-controlled recordings and unbiased roster priorities

Countercurrent now includes **local-only, owner-controlled** modules. Neither
module pushes private data to GitHub, connects to a cloud training service,
or pretends a live-data feed exists.

### Private evidence vault

```bash
# Choose a local path OUTSIDE the repository.
python -m countercurrent.private_cli vault-add \
  --vault ~/countercurrent-private/evidence \
  --input ~/Videos/my-match.mp4 \
  --kind personal_video --provenance human_gbl

python -m countercurrent.private_cli vault-list \
  --vault ~/countercurrent-private/evidence
```

Raw videos start unreviewed with **training and export disabled**. Retention
defaults to 30 days for videos and 90 days for annotations/references;
review, consent, expiry and cascading purge are controlled through
`vault-set`, `vault-expire` and `vault-purge`. Local files are **not
automatically encrypted or securely wiped from backups**. Read
[private evidence policy](docs/PRIVATE_EVIDENCE_POLICY.md) for details and
external-source rights limitations.

### Private roster starts completely blank

No historical collection, favorite Pokémon, build, Elite TM count, or
specimen is loaded by default. Every Pokémon/form starts with ownership
**unknown**. Initialize an empty local roster:

```bash
python -m countercurrent.private_cli roster-init \
  --output ~/countercurrent-private/roster.private.json
python -m countercurrent.private_cli roster-audit \
  --roster ~/countercurrent-private/roster.private.json
```

The previous ownership CSV is **not imported automatically**. Owners may
explicitly verify and enter individual specimens later, without changing
independent strategic candidate discovery or rankings.

Moves are verified against the pinned reference learnset, with Elite and
legacy flags and explicit evidence status. User-verified equipped moves
are separate from Elite TM inventory. No IV, CP or form is invented.

### Unranked moveset readiness (no strategic ranks yet)

Countercurrent's strategic optimizer **has not been completed or validated**.
Therefore it does **not** assign Pokémon a strategic rank, give numerical
strategy scores, or publish priority builds. Those would be premature.

You can still verify owned builds against movesets you're researching. Write
unranked candidate movesets as JSONL, e.g.:

```json
{"species_id":"cramorant","fast_move":"PECK","charged_moves":["FLY","DIVE"],"format_id":"great-mega"}
```

```bash
python -m countercurrent.private_cli inspect-movesets \
  --roster ~/countercurrent-private/roster.private.json \
  --candidates ~/countercurrent-private/unranked-movesets.jsonl \
  --format-id great-mega
```

The result is alphabetical and **not ordered by strength, ownership, or
purchase priority**. It reports equipped-move evidence, incomplete builds,
unresolved forms and unknown ownership. Ranked input fields are rejected.
When a *future* independently validated strategic optimizer exists, its
rankings can be annotated afterward without changing its competitive results.

See [roster and move verification](docs/ROSTER_AND_BUILD_PRIORITIES.md) and
[local evidence/roster policy](docs/LOCAL_EVIDENCE_AND_ROSTER.md).

## Planned progression

Use the [canonical completion roadmap](docs/COMPLETION_PLAN.md) for current
milestones, dependencies and checklists: repair reproduced integration defects;
stabilize the shared Python/CLI/API contract; verify mechanics and eligibility;
connect complete-team evidence; model human decisions and execution; benchmark
joint team/strategy search; finish collection search, playbooks and release
workflows. Keep global strategic evaluation separate from ownership feasibility.

GitHub scheduled workflows must be merged to the default branch before automatic schedules run. They can run late or be skipped. This is a maintained software project, not continuous processing inside a ChatGPT conversation.

Source data and reference material from [PvPoke](https://github.com/pvpoke/pvpoke), copyright its contributors under the MIT license. See `third_party/PVPOKE_LICENSE.txt`.



The phone dashboard now offers a guided **Build around a Pokémon** flow with
optional JSON: automatic opponent teams are explicit source-sampled hypotheses,
not a live meta estimate. [Guided use and assumptions](docs/RUNNING_COUNTERCURRENT.md#build-around-a-pokémon-without-json).


### Owner team versus top-30 Great Mega usage (hypothetical 1v1 screen)

From a repository checkout, run:

```bash
python scripts/owner_team_top30_screen.py
# Or supply a JSON array of three exact build objects (species_id, fast_move,
# charged_moves, ivs; optional level):
python scripts/owner_team_top30_screen.py --team-json /path/to/team.json

# Compare explicit opponent variants with the same shield and CMP grid.
python scripts/owner_team_top30_screen.py \
  --opponent-kits data/research/great_mega_2026_11_06_opponent_kits.json
```

This reads `data/meta/2026-11-06-public-usage-snapshot.csv` and selects the
30 highest-count species in the **GO Battle Log / Great Mega / 2000+ / meta**
slice (not the separate lead, all-rating or BattleFlow slices). Each team
member faces each opposing species at **0-0, 1-1 and 2-2 shields**, using the
native battle engine with one living member on each side, both CMP tie orders,
a fixed seed, and identical `typed_pressure_protect` policies. The table
shows per-member W/L/D/? pairs and aggregate outcomes; the bottom lists the
five most difficult **fully resolved** opponents by 1v1 wins.

Without an opponent kit file, the command uses the first source-listed
Fast Attack and first two source-listed Charged Attacks at reference CP-capped
IVs and levels. The usage CSV records appearances and leaves equipment unknown.

The version 1 opponent kit file maps each selected species ID to an array
of exact builds under `opponents`. Each object has `fast_move` and
`charged_moves` and can specify `ivs`, `level`, or `mega_level`.
The November example uses source-valid kit hypotheses informed by
[community move reports](https://pokemongo-get.com/pvpranking/) and
[reference movesets](https://pvpoke.com/rankings/mega/1500/overall/).
It includes Rollout, Bite and Astonish Dunsparce, both ordinary Stunfisk
fast moves, and varied Mega Sableye builds and Mega levels. Each variant
gets its own results and each form's hardest and easiest variant remain
visible. These are deterministic 1v1 trajectories with no modeled alignment.
