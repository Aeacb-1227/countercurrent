# Countercurrent: instructions for repository-capable assistants

Read [docs/TODO_FOR_AGENTS.md](docs/TODO_FOR_AGENTS.md) first. It is the owner's
live to-do list. Then read [the current work order](docs/CURRENT_PLAN.md) before
choosing a development task. The primary reasoning track prioritizes advanced complete-team strategy
and joint moveset search. If assigned objective data collection, execute
[the objective-data work packet](docs/OBJECTIVE_DATA_COMPLETION_HANDOFF.md),
including historical acquisition, joint equipment constraints, independent
reconciliation and its explicit acceptance gates. Do not substitute an inventory
count for legal coverage or start another competing roadmap. Dated audits and
old “next task” paragraphs are historical when superseded by the current plan.

## Every data update re-verifies everything that depends on it

Changing the pinned Game Master, a review record, the CPM table, the reviewed
supplement, the damage constants or type chart, or a cup file is a data
update. So is any GBL addition or move change in the game, even before the pin
changes: a Pokémon or form newly released or newly eligible at any league's CP
cap or in any cup, a new move, a learnset change (including elite, Community
Day or event moves), or any change to a move's numbers or effects. When one of
those ships, start the checklist; do not wait for a routine pin update. Follow the full checklist in
[docs/TODO_FOR_AGENTS.md](docs/TODO_FOR_AGENTS.md#standing-rule-every-data-update-re-verifies-what-depends-on-it)
every time: diff first, update the promotion record, run every suite, re-run
PvPoke parity, run the coverage ledger for every ruleset, rebuild caches in new
locations, and regenerate or mark superseded every committed result that
quotes game data. A data update is not done until each step passes or its
failure is reported to the owner.

## Owner battle logs belong in Git

When the owner sends a battle log, commit it under `data/battle_logs/` in the
format described in [data/battle_logs/README.md](data/battle_logs/README.md).
Keep his raw note verbatim beside the converted file. Opponent-only summaries
go in `data/meta/` with wins, rating, and his team removed. Read that folder's
README before adding a file.

Do not invent a battle date, a per-battle lead, a league, or teammates he did
not name. A rating written after a set is not the rating before each battle.
Session-level leads stay on the session record. Never commit videos, other
players' trainer names, consent records, or exact private rosters. Do not
commit raw battle dumps from other sites unless their terms allow it. Team
search does not open this folder by itself.

## Historical equipment coverage requirement

Read [the historical battle coverage checkpoint](docs/HISTORICAL_BATTLE_COVERAGE_2026-11-05.md).
The owner requires every battle-relevant obtainable or retained historical option.
Default `Catalog.pinned()` includes the reviewed battle supplement: purified
identities, Return/Frustration, retained Incarnate signature moves, released-form
overrides and one-charge Smeargle. The raw upstream reference is available only
through `source_only=True`; do not accidentally use it as the complete battle pool.
Run the executable per-ruleset coverage checks after changing forms/equipment.
All source entries being classified, all entries entering a synthetic battle,
and an independently complete historical acquisition ledger are separate gates.
Do not claim the last from either of the first two. Exact final specimen stats
must not receive a second purification IV bonus.

## When asked to build or recommend teams

Use the runnable engine. Do not infer numeric team scores or a supposedly optimal team from this README, source ranks, popularity, or an earlier chat. The default conversational model should need this file, the capability output, and the saved summary; inspecting the whole source tree is unnecessary for routine runs.

**Joint equipment contract:** species, all three exact movesets, order and policy
are selected as complete-team candidates. Do not select species and then attach
PvPoke-recommended moves, or replace a finalist's tested equipment after scoring.
An unfamiliar attack must remain eligible; no recommendation is established by
an individual trait score. Normal source pools enumerate all source moves. The
[persistent atlas](docs/LOADOUT_ATLAS_2026-11-05.md) can supply the same complete
pool with `--loadout-atlas <db>` for explicit search batteries. Build/resume it for
the matching source/mechanics/ruleset; partial indexes cannot silently restrict
global searches. Facts combine typing/stats and equipment, while contextual roles
require complete-team scenarios. Every new source move is included on refresh.

### New conditional elapsed switch-clock model (November 6)

[The elapsed-clock checkpoint](docs/ELAPSED_SWITCH_CLOCK_2026-11-06.md)
documents the opt-in `ElapsedClockModel` and
`experiment_request.elapsed_clock_model` input. This adds a **real elapsed
millisecond** countdown to complete-team trajectories when a caller supplies
an explicitly hypothetical extra duration for each resolved Charged Attack.
It does not know the real duration automatically; it is not a verified
opponent shield or switch-timing policy. Do not put a guessed duration into
the default open discovery and do not call a team "best timed" from this
synthetic sensitivity model. Initial tests check post-charge readiness,
two-sided CMP, cancellation, one-turn quick swaps, and cache isolation.
Issue #119 remains open until independently measured 2026 footage, interval
reasoning, and public-history tactical planning pass.

### Public credible-lethal shielding (first counterplay increment)

The [November 6 conditional shield checkpoint](docs/PUBLIC_NUKE_SHIELD_2026-11-06.md)
adds two explicitly hypothetical full-team policies,
`public_threat_pressure` and `public_threat_bank`. These shield only for
a **publicly affordable source-possible lethal hit**, not because the hidden
queued attack is a nuke. When energy counting shows that no source-consistent
move could KO, the policy calls the throw. Source conflicts/unknown options
conservatively shield; this is **not** an expert-human shield probability,
teamwide must-shield planner or unconditional competitive advantage. Compare
both against protect/preserve and other policies under identical complete-team
batteries, preserve negative outcomes and freeze holdout. The future
best-response search must incorporate non-KO debuffs, partner energy/HP,
switch-clock availability and opponent bait choices.

### Conditional teamwide reserve calls, including BOTH shields

[The November 6 reserve-shield checkpoint](docs/TEAMWIDE_SHIELD_RESERVE_2026-11-06.md)
introduces `team_reserve_pressure` and `team_reserve_bank`. Unlike a last-shield
heuristic, these can **call a credible possible KO with two shields still
available** if a strictly healthier reserve has demonstrably better currently
visible matchup pressure/resistance and survives the public source's upper
charge-plus-fast bound. The active must have no ready charge, the opposing
Fast Attack must have been observed, and possible charged stage effects keep
the conservative shield. Both options are hypothesis-only complete-team policy
alternatives. A saved two-shield call is not a proven optimal endgame;
the unseen backline, counter-switch, continuation and human behavior remain
unmodeled. Do not silently replace the original `public_threat` baseline or
report synthetic results as ladder percentages.

### Two-decision public counterplay experiment (November 6)

[The two-window counterplay checkpoint](docs/PUBLIC_COUNTERPLAY_2026-11-06.md)
introduces the `public_counterplay` policy across charge, shield, and
voluntary-switch decisions in the native full three-member evaluator.
It compares fast/charged/own-switch candidates against publicly affordable
opposing charges, shield/call, completed Fast Attack and uncertain stat
effects, including a conservative charge-before-fast-completion branch.
All three **own** members, energy and shields enter the bounded synthetic
resource utility; the opponent's unrevealed bench and actual queued move
never do. Unknown counter-switches **are not scored**; the policy abstains
from selecting a proactive voluntary swap while an unknown counter-switch
could legally occur. Two abstract decision windows are not true full-tree
2026 CMP/switch-timing parity; no calibrated human probabilities or strategic
ranking eligibility have been conferred. Compare against existing policies
under matched complete-team adversarial batteries and preserve losses.

### Public CMP and earned-energy source correction (November 6)

[The CMP and charge-energy checkpoint](docs/PUBLIC_CMP_COUNTERPLAY_2026-11-06.md)
corrects the two-window `public_counterplay` lookahead: when **both sides
charge on one turn**, consider both source-possible CMP orders unless our
actual unmodified Attack is strictly outside the opposing public Attack
envelope. First-throw KOs cancel the slower throw **without spending its
energy**; stage effects resolve in order; one shield/call commitment must be
used across unknown opposing moves. Preserve *all* source Charged Attacks
for **future** decision windows, even when they are unaffordable now; check
affordability at each projected energy state. Non-charging opponents may
have a source-possible Fast Attack complete **after** our Charged Attack,
but never after their faint. These bounds are tested against native
ordinary battle resolution, not proven independent 2026 live timing parity.
Do not silently award Fast energy or read hidden queued actions.

### Publicly seen enemy counter-switch research (November 6)

[The revealed counter-switch checkpoint](docs/REVEALED_COUNTER_SWITCH_2026-11-06.md)
adds adversarial two-window responses to our own voluntary switch from
**previously observed living enemy members only**. Their identity, typing,
last public HP and energy envelope, possible source moves and observed
moves are first-sighting-indexed in the immutable public snapshot; the
actual hidden third species and private slot/build do not enter the view.
Continue to *decline optimistic new pivots* if an unseen living enemy
or an unavailable previously seen source could be a counter-switch.
Preserve **all known opponent team** HP and banked energy while swapping
active identities, including resources altered in an earlier hypothetical
window. The model branches switch-stays and known counter-switches;
it does not invent real 2026 reaction latency or prove timing parity.
Compare with original fixed policies and independent real observations
before describing it as a skillful GBL strategic advantage.

### Permanent competitive strategy contract

**Owner clarification, November 6:** banking, nuking and baiting are contextual
decisions, not a missing owner preference or a request for one universal rule.
Use both equipped Fast Attack timings, plausible opposing energy/charges,
remaining HP/shields, alignment and progress. A bait must reach a meaningful
nuke's actual energy first, have evidence for a likely shield if claiming an
expected advantage, and retain a viable continuation if called. Otherwise keep
shield/call outcomes separate and compare robust alternatives. Do not ask the
owner to solve this planning problem. The bounded
[timed banking increment](docs/TIMED_BANKING_2026-11-06.md) extends the opt-in
counterplay policy past its two-decision horizon only against the publicly
known last opposing survivor; general long-wait alignment remains unresolved.

Read [the sourced strategy library](docs/STRATEGY_INTELLIGENCE_2026-11-05.md) before proposing a competitive lineup, even when a chat has no prior strategy context. It distinguishes mechanics established by Niantic, elite-competitor analysis, dated community anecdotes, and not-yet-calibrated hypotheses. The corresponding `countercurrent/strategy_intelligence.py` code is connected to each complete team through `team_characteristics.strategic_playbook`. These facts are a **diagnostic foundation, never a fabricated win-rate bonus**.

A team must be optimized for **what skilled opponents actually do**: count energy, infer plausible moves, deliberately shield/call cheap baits, overfarm safely, counter-switch pivots, bank charges, catch, use CMP and exploit the 45-second switch clock. Evaluate genuine nuke-or-bait dilemmas only when the expensive move could already be reached *and* deals meaningful damage; compare outcomes if the opponent shields, calls the bait, or switches. Do not presume a percent chance of shielding from popularity, unfamiliarity, a faster charged move, or an anecdotal rank bracket. A nuke that cannot yet be reached is not a credible bluff to a counting opponent.

**Timing is team construction, not an afterthought.** A Fast/Charged moveset changes first-charge counts, opponent attack-phase windows, energy overfarm, CMP exposure, and post-charge swap options. Compare partner moves, role, lead/order and switch timing together. The 45-second **real-time** switch clock continues through Charged Attack animations; it is not equivalent to 90 simulated half-second turns when the engine credits a Charged Attack sequence only a single turn. Without validated real-time animation durations and verified battle traces, **do not claim accurate throw-then-switch deadlines**; report unknowns and track [critical issue #119](https://github.com/Aeacb-1227/countercurrent/issues/119).

Common non-strategies to challenge: automatically throwing cheapest/bait whenever ready; shielding every hit; saving both shields despite no win condition; overfarming into lethal charge; auto-switching bad leads with no counterplan; a triple of low-pressure energy generators; picking default PvPoke equipment after scoring a team; rewarding obscure species/moves by rarity. ABB lures, deliberate sacrifices, banked energy and nonstandard moves can be strong **conditionally**, but must survive full-team counterplay checks, not be dismissed or promoted unconditionally.

When building a recommendation, supply an actual plan for early shield/energy threats, fast-move alignment, pivot counter-switch, remaining team win condition, and failure/alternative line. Source-declared timing diagnostics are not substitutes for measured complete 3v3 outcomes. Preserve strategies and limitations as source-controlled knowledge so new assistants do not ask users to restate them.

1. From the checkout root, run `python -m countercurrent.run_search --capabilities`. This is a cheap query with no battles. Supported battle scopes are Little Cup (500 CP with evolution checks), ordinary Great League (1500 CP), Ultra League (2500 CP), uncapped Master League, and explicit Mega Great/Ultra/Master/Mega Halloween rulesets. Select an explicit ruleset; contradictory league/Mega/cup labels fail preflight. Mega Halloween permits one Mega per team and only Bug/Poison/Ghost/Dark/Fairy types. Source-declared Mega extra attacks and Mega Levels 1–4 use the experimental battle adapter and complete move-use commitments; independent game parity remains unverified. Master discovery includes level-50 and level-51 profiles with at most one boosted buddy per team. Super Max boosts its Mega+ attack in Master League without adding battle levels. Source-wide agent examples explicitly use `eligibility_mode: source_all`; other scored requests default to source-released forms. Neither mode certifies live legality. If execution tools are unavailable, say that no engine run was performed and provide the exact runnable request/command. Never invent a run.
2. Establish the requested format/date, supplied anchor/core/team, and any exact move/IV constraints. Verify time-sensitive live rules and source assumptions when relevant. Use exact source form/move IDs. Treat unknown equipment, IVs and ownership as unknown; do not silently reuse historical personal details.
3. For open discovery, start from `examples/agent-open.json`; for a core example, see `examples/agent-core.json`. These reuse six explicitly hypothetical/adversarial opponent teams from a dated research example. Review or replace the battery for the actual question; these files are not today's observed meta. Never infer exact opponent moves from species-only sightings.
4. For a substantive discovery request, use the broad preset rather than a tiny demonstration budget:

```bash
python -m countercurrent.run_search --request examples/agent-open.json --budget broad --output-dir /tmp/countercurrent-open-001 --top 5
```

The broad preset uses up to 200 candidate teams, a 100,000-cell workload ceiling and least-represented-form sampling. It preserves the full declared opponent/policy/seed battery. If that battery exceeds the budget, the engine fails explicitly; do not silently shorten it. Use a new output directory for every run.

5. Keep global discovery roster-blind. Do not bias recommendations toward familiar pieces of an earlier team. Check ownership only after global discovery or in a separately requested restricted run. For current-meta requests, gather dated public/community evidence beyond the owner log; do not equate a recent crawl with a recent sample or training/bot data with ladder observations. Ace is one relevant rating slice, not a permanent scope boundary: the objective is improvement across rating bands. Follow the latest owner priority and START_HERE checkpoint; ultimate Master League comparisons must include level 51, without convenience filters. If the user explicitly supplies a collection, attach `--roster` to check finalists, or run a separate `--owned-forms-only` search. Do not insert a handpicked popular-species pool, ownership or rarity filters into global discovery. An explicit user-requested pool is supported but must be disclosed. Off-meta means scarce observed usage in the relevant format; missing usage evidence does not establish weakness or strong counter-meta value.
6. Read `summary.md` first. Report exact teams/moves/order, weakest tested scenarios, unresolved results and **evaluated form coverage**. Read selected details from `report.json` when needed. Catalog inventory is not evaluated coverage. The full list of unrepresented modelable forms is saved in the coverage ledger.
7. Continue broad discovery against the same battery with the previous completed report:

```bash
python -m countercurrent.run_search --request /tmp/countercurrent-open-001/request.json --budget broad --continue-report /tmp/countercurrent-open-001/report.json --output-dir /tmp/countercurrent-open-002 --top 5
```

Use each new run's request/report for the next batch and reuse the same cache. This prioritizes unrepresented forms and retains up to 200 strong cumulative finalists under the unchanged complete battery. For source-wide discovery, continue until `coverage.form_coverage.all_eligible_forms_represented_cumulatively` is true, or disclose the remaining gaps if execution is interrupted. Changed dependencies, pools, anchors or battle assumptions require a separate history. Read the cumulative coverage count, not only the latest batch count. After form coverage, investigate promising/overlooked forms with targeted partner/move/core searches. One tested loadout with poor partners cannot disprove a species' value; representation does not mean exhaustion.
8. Evaluate finalists with a genuinely separate frozen holdout when a suitable battery is available. Do not select policies or rerank on holdout outcomes. Preserve the submitted original in review comparisons.

For a tractable user-declared pool/core, the optimizer evaluates the full ordered modelable space once if it fits the candidate allowance. This is useful for focused partner/move checks after broad discovery. For solver development, [docs/SEARCH_QUALITY.md](docs/SEARCH_QUALITY.md) provides matched exhaustive benchmarks; full species representation alone does not prove good team-search recall.

After broad discovery, use `--refine-report <completed report.json>` with its saved request and a new output directory to seed targeted move/order/member-combination exploration. The best tested parent remains evaluated under the identical full battery, and the complete parent report is preserved. This changes computation priorities, never species/combination eligibility. Untested combinations remain unknown, and every newly evaluated candidate remains saved. Broad discovery retains its established proposal default because an unseeded mixed prototype had regressions. Refinement is optional development/discovery work; no improvement or global optimality is guaranteed.

The artifact directory contains the effective request, full report, concise summary and dependency/completion manifest. Budget/collection transformations preserve `input-request.json`. Outputs and caches remain outside Git. Do not commit recordings, consent records, exact private rosters, or private `today_log` journals. Owner battle logs are the exception: save them in `data/battle_logs/` as described above. Saved requests are the reproducibility source, not conversation memory.

For a question about rare/unique typings or movesets, use the cheap
`python -m countercurrent.source_distinctiveness` typing census or add
`--species <exact form ID>` for all that form's declared loadouts. Select exact
attacks with `--fast` and repeated `--charged`; add `--include-peer-ids` when
needed. Counts use distinct Pokédex numbers separately from forms. They measure
source overlap, not observed usage, viability or current eligibility, and do
not change global discovery. Then run anchored partner/move/order tests;
`examples/agent-unusual-loadout.json` is a hypothetical locked-loadout example.
See [docs/SOURCE_DISTINCTIVENESS.md](docs/SOURCE_DISTINCTIVENESS.md).

When actual dated complete opponent observations are explicitly supplied, use
`--opponent-evidence <file>` instead of manually assigning unseen moves.
[docs/OPPONENT_ENSEMBLES.md](docs/OPPONENT_ENSEMBLES.md) documents canonical
opponent-only records, exact form resolution, uncertain loadouts/IV/order,
separate broad/adversarial probes and a frozen later family-separated split.
Keep missing facts unknown and distinguish fixtures from caller-declared
observations. Never relabel sampled moves as observed or self-selected weights
as population priors. No historical private records are loaded automatically.

For practical execution sensitivity after discovery, run
`python -m countercurrent.execution_sensitivity --discovery <current report> --request examples/execution-hypothesis.json --output-dir <new private directory>`.
This pairs frozen policies/teams against missed throw/shield/switch inputs and
throw delays, including optional `wrong_charge_probability`: a synthetic
wrong-button press among *currently affordable equipped* charged moves (not
limited to the frozen intended move-use subset). Profile rates are hypothetical;
do not infer personal skill or measured difficulty. Every parent candidate
remains saved, and no policy is reselected on disturbed results. Read
[docs/EXECUTION_SENSITIVITY.md](docs/EXECUTION_SENSITIVITY.md).

For move/energy comparisons, include `bank_for_coverage_protect` or
`bank_for_coverage_preserve` alongside existing policies in the declared battery.
[docs/COVERAGE_BANKING.md](docs/COVERAGE_BANKING.md) explains reachable-target
waiting using own energy/equipment and public typing/shields. Retain all policy
results and compare the same complete battery; this proxy does not forecast
survival, hidden energy, farm-down or optimal human decisions.

For an explicitly supplied collection that should be used as currently ready,
run `python -m countercurrent.ready_collection --request <file> --roster <supplied file> --output-dir <new private directory>`.
[docs/READY_COLLECTION.md](docs/READY_COLLECTION.md) documents exact CP/IV/move
profiles, optional effective levels, unique CP/IV level derivation and missing
fact diagnostics. This searches feasible profiles directly and preserves all
raw inputs; it does not apply upgrades or change global discovery. Add an
independent `--holdout` when available. Unknown equipment/stats/readiness are
not filled from source defaults or historical conversations.

When comparing one-charge and two-charge equipment, use the separate saved
`python -m countercurrent.charge_strategy --request <file> --output-dir <new private directory>`
analysis. [docs/CHARGE_STRATEGIES.md](docs/CHARGE_STRATEGIES.md) documents the
full equipped team, restricted move-use comparator, exhaustive nonempty masks
and fixed-policy paired changes. Every strategy is retained; one commitment
is selected across the complete battery. A fixed-policy loss after adding a
move does not prove weaker optimal equipment. Native searches can set `charge_strategy_mode: all_subsets` to jointly select
static move-use masks and named policies with team candidates. `shield_phases`
adds one shielded subset and one open subset per member; it still selects one
commitment for the whole battery and does not search bait counts or optimal
human play. The default `full_equipment` score can still fall when a second
charged move is added. Budgets include all strategies, and holdout/execution
freeze the selected commitment. See
[docs/JOINT_CHARGE_SEARCH.md](docs/JOINT_CHARGE_SEARCH.md). Finite-policy exactness
is not optimal human play.

Saved API jobs survive restart. Read/list/export them with
`python -m countercurrent.job_history --data-dir <private directory>`; see
[docs/DURABLE_JOBS.md](docs/DURABLE_JOBS.md). Explicit resume creates a linked
attempt and rejects changed source/engine dependencies. A saved historical
report is not a current analysis merely because it remains accessible.

## Interpretation

The current output is a bounded experimental shortlist. It is not a validated ladder win rate, proof of global optimality, current cup eligibility or a calibrated model of human execution. Coverage of forms is separate from coverage of partners, moves, positions, IVs and strategies. The system must preserve off-meta eligibility while exposing those gaps.

Read [docs/CHATGPT_RUNBOOK.md](docs/CHATGPT_RUNBOOK.md) for normal execution and [docs/ENGINE_API.md](docs/ENGINE_API.md) for the request contract. For development, read the [practical GBL engine plan](docs/PRACTICAL_GBL_ENGINE_PLAN_2026-11-04.md), [docs/COMPLETION_PLAN.md](docs/COMPLETION_PLAN.md) and current checkpoints in [START_HERE_COUNTERCURRENT.md](START_HERE_COUNTERCURRENT.md), preserve already-working features, and run tests appropriate to changes. Full core tests use `python -m unittest discover -s tests`; research and frontend commands are in `.github/workflows/ci.yml`.

If a run rejects an invalid battle cache, preserve it and choose a fresh private `--db` and output directory; do not delete or regrade rows silently. [docs/BATTLE_RESULT_INTEGRITY.md](docs/BATTLE_RESULT_INTEGRITY.md) explains semantic checks and private source/input snapshots. Caller changes need a new run; disk-code changes need restarting Python.

Roster and selected-team persistence use `python -m countercurrent.workspace_state`
and authenticated workspace API operations; see [docs/DURABLE_WORKSPACE.md](docs/DURABLE_WORKSPACE.md).
Only load a supplied/explicitly requested collection. Saved selections remain
historical and require current reevaluation; storage is not proof of ownership
or live legality beyond the supplied facts.

For catch/endgame work, read [the public-history guard scope](docs/CATCH_GUARD_2026-10-30.md). Optional `catch_guard_protect` / `catch_guard_preserve` can be compared alongside prior policies; current agent examples retain the baselines and include the guard. Keep the whole declared battery and selected policy frozen downstream. The guard uses public observation history and inferred ranges, not hidden throw intentions or a calibrated human likelihood. A changed example policy battery requires a new search history.

Optional `public_endgame_protect` / `public_endgame_preserve` retain source-wide charge-feasibility comparisons. The completed bounded survival path adds `survival_protect` / `survival_preserve`; read [its scope and acceptance](docs/SURVIVAL_CHOICES_2026-11-01.md) and reproduce `examples/survival-review.json`. Source-wide IV/level/damage bounds, energy, shields, stages, Disguise and possible losing CMP govern whole-bank waits and fast finishes. No hidden opposing build or intent enters the chooser. Forecasts assume the visible opponent stays; missing facts or state/horizon limits remain unknown. Use `examples/agent-survival-open.json` for a single-pass open search adding both alongside every earlier policy and opponent; quick/standard/broad budgets fit without dropping cells. Established three-round agent examples retain their original batteries. Changed batteries need a new search history. Preserve frozen commitments and negative controls; no human probabilities or full-team optimality claim.
