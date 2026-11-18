# Run team searches through ChatGPT or another repository-capable system

Countercurrent can now run a saved search without a browser, HTTP server, or ChatGPT-specific analysis procedure. Python 3.12+ and the bundled repository are sufficient. Run commands from the checkout root. The assistant executes them in its environment; a phone user does not need to launch a server just to receive a report.

## Give the assistant this direction

> Use current Countercurrent main and docs/CHATGPT_RUNBOOK.md. Run the existing engine to find a useful experimental shortlist for [format and date], [anchor/core or submitted team]. Preserve my exact moves/IVs only where I explicitly specify them. Use a declared opponent battery and save the request, complete results and concise summary outside Git. Show the strongest tested alternatives, their weakest tested matchups, unresolved results and the assumptions that matter. If I supply my collection, apply its feasibility separately without changing global scores. Do not infer my ownership or equipped moves from old conversations. Do not present synthetic sample performance as validated ladder strength.

This is an instruction template, not a promise that the current engine finds the global optimum. For ordinary runs, the assistant should use the commands below rather than write a new optimizer or manually simulate battles.

## Owner battle logs

When the owner gives you a battle log, save it in `data/battle_logs/` in the format described in [data/battle_logs/README.md](../data/battle_logs/README.md). Keep his raw wording verbatim. Do not invent a battle date, a per-battle lead, or teammates he did not name. Do not commit videos or other players' trainer names. Opponent-only summaries belong in `data/meta/`.

## Find unusual source typings/loadouts

Use `python -m countercurrent.source_distinctiveness --species ledian` for
all that form's declared loadouts, or omit `--species` for the complete typing
census. Counts compare distinct Pokédex species separately from forms and do
not measure usage or viability. See [the source-overlap workflow](SOURCE_DISTINCTIVENESS.md).
`examples/agent-unusual-loadout.json` locks an unusual Ledian loadout with free
partners/order under the six existing hypothetical research opponents; review
the battery before practical interpretation.

## One-command anchored search

Before choosing controls, the assistant can run `python -m countercurrent.run_search --capabilities` to inspect supported CP scope, policies and evidence gates without running battles. The [version-1 engine API](ENGINE_API.md) documents saved requests and the generic authenticated HTTP endpoint.

```bash
python -m countercurrent.run_search --anchor talonflame --output-dir /tmp/countercurrent-talonflame-001
```

Repeat `--anchor` to retain a two- or three-member core. These are exact pinned source form IDs. Moves and order remain free; no equipped moves or IVs are inferred. The default is 12 candidates, three rounds, beam width three, four automatic opponents, search seed zero and opponent seed 1701. The format label defaults to `great-hypothesis`; `--format-id` changes that label only. Select `--ruleset-id ordinary_little_500_v1`, `ordinary_ultra_2500_v1` or `ordinary_master_uncapped_v1` to change battle scope. Labels alone do not select rules or prove live legality. The default eligibility mode is `source_released`: the pinned PvPoke `released` boolean, cited on the saved ruleset manifest. See [source-declared release filter](RELEASE_LEGALITY.md). The default remains ordinary Great League. Master source discovery includes both level 50 and 51, with at most one active boosted buddy.

Automatic opponents are reproducible hypothetical source samples and can be poor competitive choices. For useful competitive interpretation, prefer an explicitly reviewed, dated opponent battery with complete teams and exact moves. Broader current source/eligibility and human-model validation are still roadmap work.

## Use supplied dated opponent observations

Use `--opponent-evidence /your/private/opponent-evidence.json` with an anchor
or saved request. The engine prepares complete-team structures, uncertain
moves/IV/order hypotheses and an optional later family-separated holdout before
candidate selection. It preserves raw/effective inputs, provenance, exclusions
and all generated scenarios. See [the evidence workflow](OPPONENT_ENSEMBLES.md).
`examples/opponent-evidence-hypothesis.json` is a fictional offline fixture,
not observed meta. Use actual reviewed observations for practical interpretation.

## Run a prepared, explicit battery

For a broad roster-blind search without a fixed core:

```bash
python -m countercurrent.run_search --request examples/agent-open.json --budget broad --output-dir /tmp/countercurrent-open-001
```

```bash
python -m countercurrent.run_search --request examples/agent-core.json --output-dir /tmp/countercurrent-explicit-001
```

`agent-core.json` is a Talonflame example with Incinerate/Brave Bird/Fly locked, free position, global source candidate discovery and six dated hypothetical/adversarial opponents reused from the October 10 research example. It is software input, not a current meta recommendation, a personal roster or a validated legal cup. Candidate count is a bounded search budget, not exhaustive coverage. The assistant should review/change the opponent assumptions for the actual question rather than silently call these teams today's meta.

It uses the version-1 wrapper: `{"schema_version": 1, "kind": "optimize", "request": ...}`. Edit the native experiment under `request.experiment`. Quick anchors save a versioned `guided` request. Existing unwrapped request files still work. Unsupported versions, unknown kinds and nested wrappers are rejected explicitly.

`--budget quick`, `standard`, or `broad` explicitly sets 12/64/200 candidate teams and 5,000/50,000/100,000 maximum cell visits. These discovery presets use `sampling: balanced`, prioritizing least-represented forms and carrying previous form exposure into later-round restarts. They keep scenarios, policies, seeds, anchors, source pool and rounds intact. The original input and effective request are both saved. Profiles apply to search mode, not submitted-team review; oversized batteries fail rather than silently lose scenarios/policies.

The weighted open-Great example draws 1/3/5 distinct form and stat trios. Each trio is ranked by its best viable equipment and order on the pinned battery. The cell plan covers every viable configuration before safe screening. Set `max_battles` directly in a request to impose a limit without a CLI preset. See [the request contract](ENGINE_API.md).

The coverage ledger counts forms actually represented in the evaluated teams and lists eligible modelable forms still absent. Alternate forms that cannot coexist with an anchored Pokédex species and forms excluded by a full three-member core are reported separately. More forms covered does not prove more accurate real-game predictions, and representing a form does not exhaust its moves, partners, IVs, order or strategies. Do not equate the 1,752-form source catalog with evaluation of all those forms.

## Continue discovery without losing earlier teams

When an open/core run leaves forms unrepresented, use its saved request and report:

```bash
python -m countercurrent.run_search --request /tmp/countercurrent-open-001/request.json --budget broad --continue-report /tmp/countercurrent-open-001/report.json --output-dir /tmp/countercurrent-open-002 --top 5
```

Repeat using the newest request/report and a new directory until `coverage.form_coverage.all_eligible_forms_represented_cumulatively` is true, or clearly report the remaining gaps. The engine prioritizes previously unrepresented forms and carries up to 200 strong cumulative finalists forward, reevaluating them under the same full battle matrix. It never uses holdout results to select them. Keep the same cache (`--db` if explicitly chosen) to reuse completed cells.

Continuation requires matching source/engine dependencies, format, pool, anchors, opponent scenarios, policies, chance seeds and turn cap. Search seed, batch size, rounds and beam width can change; changed battle assumptions require a separate search history. The workload cap includes cumulative-finalist reevaluation, even for cached cells. An oversized run fails explicitly and preserves its completed new batch. Caller-supplied history passes consistency checks but is not independently authenticated.

`report.json` becomes the cumulative shortlist. `batch-report.json` preserves the complete newest discovery batch, and `prior-report.json` preserves the supplied parent. Its coverage ledger distinguishes latest-batch representation from cumulative representation across all completed batches, including candidates no longer retained among the finalists. A full form sweep is a starting point for targeted partner/move/order/policy searches, not proof of global optimality or that weak sampled teams disprove a form's value.

Requests support the existing formats without conversion:

The Python entry point is `countercurrent.run_search.run_request(catalog, request)`. Existing HTTP experiment/optimizer/guided routes also use this adapter and retain their explicit request kinds. Real conformance tests compare its results with saved-run CLI and authenticated HTTP execution; this is one scoring path, not a separate ChatGPT evaluator.

| Input shape | Engine path |
| --- | --- |
| Plain `mode`, `format_id`, `scenarios`, etc. | Single existing experiment; useful for `examples/review.json` and direct comparison batteries. |
| `experiment` plus `rounds`/`beam_width`, with explicit `experiment.scenarios` | Existing multi-round optimizer; see `examples/optimize.json`. |
| `experiment` plus automatic `scenario_count`/`scenario_seed`, without `experiment.scenarios` | Existing guided search; automatic opponents are synthetic. |

Use `mode: search` without anchors for open discovery. Add `anchors` to build around a core. Use `mode: review` with an exact three-member `team` to preserve and compare a submitted lineup. `lock_moves: true` on an anchor locks its specified attacks; `slot: 0/1/2` locks position. Reference IVs remain declared assumptions. An anchor such as `{"species_id": "torchic_shadow", "ivs": [15,15,15]}` preserves that spread while searching its source moves and position; omitted level means its highest legal level under the selected cap. Providing both exact fast and charged moves with IVs retains the existing exact equipment lock. A supplied `candidate_species` list restricts search and must be disclosed; do not insert favorites or ownership into global discovery.

To change budgets, seeds, locks or policies, edit a saved request and retain it with the output. Never silently simplify the battle battery merely to make a favored team win. Scenario weights are declared sensitivity weights; observed sightings without exact moves are not ready-made exact battle scenarios.

## Refine tested teams without excluding untested combinations

After broad discovery/coverage, explore the leading saved teams with:

```bash
python -m countercurrent.run_search --request /tmp/countercurrent-open-001/request.json --budget broad --refine-report /tmp/countercurrent-open-001/report.json --output-dir /tmp/countercurrent-refined-001 --top 5
```

This seeds the search with up to the beam width of previously tested finalists,
including the best, and uses bounded explicit fast/charged/joint-loadout/order
neighbors and member recombination. It also keeps fresh starts from the entire
declared source pool. Every seed and newly evaluated candidate is retained in
the report, and the complete parent report is saved as `prior-report.json`.
Scores never exclude a species or an untested combination from eligibility.
Parent selection is a computation priority, not a rejection of other teams.

Best-combo mode retains the exact seed configurations for side-by-side
comparison, optimizes their full viable spaces, and fills the remaining
candidate slots with fresh trios. Move or order edits within a trio require
no extra candidate slot.

Dependencies, format, candidate pool, anchors and complete battle assumptions
must match the parent. Explicit seeds are checked against source, pool, anchors
and IV assumptions; they consume the ordinary candidate/cell budget. The best
parent remains evaluated, so the best matched discovery lower-bound objective
cannot decrease. This is a retention guarantee, not a guarantee of improvement
or a validated real-world score. Review mode remains a separate submitted-team
comparison; use open/core discovery for refinement.

`--continue-report` serves coverage accumulation; `--refine-report` serves local
exploration and accepts either a normal or cumulative completed discovery
report. Choose one flag per run. Coverage of a refinement batch is measured
separately and can be narrower; a smaller count does not revoke prior evidence.
Use the matching saved request/report to continue either workflow. Frozen
holdouts and supplied-roster overlays can be attached as usual.

Advanced optimizer/guided bodies accept `proposal_strategy: random` (established
default) or `mixed` (neighborhood/recombination with fresh starts), plus
`initial_teams` containing 1–20 exact distinct search teams within the declared
candidate budget. Direct seed input is an explicit caller assertion. Guided
opponents remain generated independently of seeds or proposal strategy. Single
experiments do not accept these outer optimizer controls. The CLI constructs
and saves the effective request so ordinary ChatGPT runs need no custom search
code. Benchmark the strategies before assuming one universally wins: initial
mixed runs had both gains and regressions, so broad defaults were preserved.

## Save discovery and frozen evaluation together

For development checks on a tractable declared pool/core, use the
[search-quality benchmark](SEARCH_QUALITY.md). It measures missed teams and
lower-bound score regret against exhaustive evaluation under the same complete
battery. Ordinary team runs need no custom analysis code. When the whole
declared modelable team space fits their candidate allowance, optimizer runs
now evaluate it once with the exact cell cost; larger searches stay bounded.

The existing fictional examples demonstrate the complete workflow:

```bash
python -m countercurrent.run_search --request examples/optimize.json --holdout examples/holdout.json --output-dir /tmp/countercurrent-with-holdout-001 --top 3
```

The holdout must have the same format label, different scenario identities and different exact opponent teams. Existing evidence/date/identity checks still apply. Policies stay frozen and the summary preserves discovery ordering; holdout outcomes cannot choose a new policy or reorder finalists. If holdout validation fails, completed discovery files remain usable.

## Check a supplied collection or search its confirmed-owned forms

Add `--roster /path/to/roster.json` to any run to check every finalist against your explicitly supplied collection. It saves `roster.json` and `roster-overlay.json` privately, prints ownership/move/IV checks beside the shortlist, and reports unknown exact forms or source-incompatible moves. It does not alter experimental scores or search scope. Unknown ownership is never treated as absence.

For a separate search restricted to forms you confirm owning, add **both** flags:

```bash
python -m countercurrent.run_search --request examples/agent-core.json --roster /path/to/roster.json --owned-forms-only --output-dir /tmp/countercurrent-owned-001
```

This genuinely generates/evaluates combinations from the restricted pool; it does not merely filter a global shortlist. Use search mode, not submitted-team review. Anchors must have confirmed exact-form ownership. If the request already declares a candidate pool, the search uses its intersection with confirmed-owned forms. Exact recorded specimens count as ownership even when their equipped moves need correction; those conflicts remain visible and never confirm readiness.

The global query remains independent. Run it separately without `--owned-forms-only` to compare coverage and alternatives. Automatic opponents remain sampled independently of ownership. The restricted run retains `input-request.json` as submitted, `request.json` as actually evaluated, and an explicit `collection_scope` in the report/manifest. A small roster may not contain three distinct modelable species; this yields an explicit engine error rather than a fabricated team.

The roster JSON format is `{"flags": [...], "specimens": [...]}`. Flags have `species_id` and `ownership_state` (`owned_confirmed`, `not_owned_confirmed`, `ownership_unknown`, or `owned_form_unresolved`). Specimens require `specimen_id` and exact `species_id`; include moves/IVs/CP/readiness only if actually known. Existing roster exports can be reused. Never fill missing details from source recommendations or old conversation memory.

Owning a form does not prove the selected moves, IVs, CP, resources or current cup eligibility. This query is a usable initial collection mode, **not** completion of specimen/build-cost-constrained optimization. Check the separate feasibility output before treating a finalist as ready to play.

## What to read and retain

| File | Purpose |
| --- | --- |
| `request.json` | Exact effective request; rerun this rather than recreating choices from chat memory. For continued discovery, also retain and supply its parent report. |
| `report.json` | Complete existing engine output: every finalist, exact moves/order, policies, coverage, scenarios, dependency hashes, failures and limitations. |
| `summary.md` | Compact shortlist for ChatGPT to read: named moves, IDs, utility bounds, weakest tested scenarios and the original submitted team. Defaults to five candidates; full results remain in `report.json`. |
| `manifest.json` | Versioned artifact index, completion state, run ID and dependencies. `prepared` means discovery has not finished; `discovery_complete` means a subsequent step did not finish; `complete` means all requested steps finished. |
| `holdout-request.json`, `holdout.json` | Optional exact frozen-evaluation input and full result. |
| `roster.json`, `roster-overlay.json` | Optional explicit collection and separate source/ownership/readiness checks. |
| `input-request.json` | Original input when budget profiles, owned-form restriction or continuation construct a different effective request. |
| `prior-report.json`, `batch-report.json` | Optional continuation parent and complete newest discovery batch; `report.json` holds the cumulative finalists after successful combination. |

An output directory must be new and outside Git. Existing runs are never overwritten. Files use private permissions and atomic replacement. The default dependency-bound SQLite battle cache is reused across runs; select a separate `--db` if needed. To rerun after interruption, use the saved request with a new output directory and the same healthy cache. This restarts orchestration and reuses valid completed battle cells; it does not resume a half-finished search generation. If cache integrity or storage writes fail, preserve the reports and rerun with a fresh `--db` and new output directory. A completed parent report can still provide continuation history; a new cache recomputes its finalists instead of reusing its battle cells.

The assistant should report exact source/engine dependencies, declared search scope and evidence limitations with the shortlist. Utility bounds are logical bounds for unresolved simulations, not confidence intervals or predicted ladder win rates. The summary identifies the selected fixed policy and observed failure cases; it does not invent a complete contingent human playbook. Reference builds are not owned specimens. Complete specimen/build-cost-constrained search remains unfinished.

## Check declared execution fragility

Use [paired execution sensitivity](EXECUTION_SENSITIVITY.md) on a current saved
discovery report. Teams/policies stay frozen; missed throw/shield/switch inputs
and a fixed throw delay alter actions through the existing scheduler. Hypothetical
rates remain assumptions. Read the compact summary, paired bounds, actual error
event counts and loss examples; do not invent a measured difficulty/skill score.
Saved CLI/Python/asynchronous API share the same battle-cell implementation.

## Offline checkout smoke check

Run `python scripts/offline_smoke.py` from the repository. It executes bundled
capability, source-overlap, scenario preparation, saved review/frozen holdout
and paired execution workflows using temporary fictional outputs and a temporary
cache. No browser, network, credentials or historical personal files are used.
This validates the current runtime; separate platform/Android checks remain.

## Recover saved local API jobs

[Durable job history](DURABLE_JOBS.md) keeps completed results after restart and
supports explicit dependency-matched resume of interrupted/cancelled/failed
attempts. Use `python -m countercurrent.job_history --data-dir <private directory>`
to list or read/export exact jobs without a browser. API follow-up analyses can
reference `discovery_job_id` instead of reuploading full reports. Historical
results retain their source/engine hashes and are not silently made current.

## Compare additional charged moves without mistaking policy errors for equipment strength

```bash
python -m countercurrent.charge_strategy --request examples/charge-strategy-hypothesis.json --output-dir /tmp/countercurrent-charge-001
```

Adapt the equipped team, slot-specific restricted move-use arrays and complete
opponent battery. Read the saved summary: it separates the restricted best,
all-equipped best named policy and expanded best with ignore-move commitments,
while reporting fixed-policy paired losses. All subsets across all slots and
every cell remain saved. See [CHARGE_STRATEGIES](CHARGE_STRATEGIES.md) for exact
scope/budgets. Do not interpret a fixed-policy loss as proof a second slot is
undesirable, or call this bounded static policy search optimal human strategy.

## Build from explicitly supplied ready specimens

```bash
python -m countercurrent.ready_collection --request examples/ready-collection-hypothesis.json --roster /your/private/roster.json --output-dir /tmp/countercurrent-ready-001 --holdout examples/holdout.json
```

Replace the fictional opponent/holdout examples with the declared battery for
the actual question. The supplied roster must include concrete confirmed-ready
specimens, equipped moves, IVs and current CP. Optional effective level is used
exactly; absent level is derived only when CP/IVs have one pinned-source match.
This searches the ready combinations directly, keeps the raw roster intact and
reports missing/conflicting facts. It applies no upgrades and does not change
global discovery. See [READY_COLLECTION](READY_COLLECTION.md).

## Compare spending now with banking for coverage

The open/core/unusual-loadout agent examples now retain the existing policies
and add `bank_for_coverage_protect`. For focused comparisons, add it or
`bank_for_coverage_preserve` to the same team's declared `own_policies`.
[Coverage banking](COVERAGE_BANKING.md) uses own reachable energy targets and
public typing/shields; it can wait for an unaffordable efficient attack.
Preserve raw policy results and the whole battery. It does not predict survival
or hidden enemy actions, and a new battery requires a separate history.
