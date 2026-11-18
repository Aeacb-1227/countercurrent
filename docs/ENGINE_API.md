**November 17 policy contract:** `outcome_tree` is the only selectable native
shield mode. All `shield_tree_*` names below combine it with charge/farm/switch
choices. Removed modes are rejected; old saved requests require explicit
migration and reevaluation. `opponent_source: "verified"` resolves complete
format-matched pinned observations; explicit hypothesis scenarios remain
supported. [Migration details](SHIELD_TREE_POLICY_MIGRATION_2026-11-17.md).

# Team-builder request contract, version 1

This interface wraps the existing experimental engines. Python, saved-run CLI and authenticated HTTP use the same adapter and agree on normalized requests, candidate results, coverage and source/engine dependencies. It does not establish current cup eligibility, empirical prediction accuracy or global optimality.

## Inspect supported capabilities first

```bash
python -m countercurrent.run_search --capabilities
```

Python: `countercurrent.engine_contract.capabilities(catalog)`. HTTP: authenticated `GET /api/capabilities`. This performs no battles and does not create a cache or run directory.

Capabilities include request versions/kinds, policy IDs, catalog counts, dependency hashes, the supported 1500-CP adapter, maximum reference level, delivery/collection features and evidence gates. A catalog form can be present without a supported state adapter or verified live legality. Format labels do not enable new leagues or certify cups. Default search eligibility is `source_released`: the pinned PvPoke `released` boolean, cited on the ruleset manifest. See [source-declared release filter](RELEASE_LEGALITY.md).

## A versioned request

```json
{
  "schema_version": 1,
  "kind": "guided",
  "request": {
    "experiment": {
      "mode": "search",
      "format_id": "great-hypothesis",
      "anchors": [{"species_id": "talonflame"}],
      "max_candidates": 12,
      "search_seed": 0
    },
    "rounds": 3,
    "beam_width": 3,
    "scenario_count": 4,
    "scenario_seed": 1701
  }
}
```

The [request envelope schema](schemas/team-builder-request-v1.schema.json) allows exactly `schema_version`, `kind` and `request`. Version must be integer 1; booleans, unsupported versions, unknown fields/kinds and nested version envelopes are rejected. The selected engine validates its native request body and its numeric/source/eligibility boundaries. This envelope is not a substitute for those checks.

| Kind | Native body | Meaning |
| --- | --- | --- |
| `experiment` | Existing plain `mode`, `format_id`, `scenarios`, etc. | One declared comparison/search battery. |
| `optimize` | `experiment`, optional `rounds` and `beam_width`; explicit scenarios in the experiment | Existing bounded multi-round search. |
| `guided` | `experiment` without scenarios; optional rounds/beam and automatic scenario count/seed | Existing synthetic opponent generation plus search. |

For an explicitly reviewed opponent battery with exact locked Talonflame moves, use `examples/agent-core.json`. It now has a version-1 envelope; its underlying hypothetical/adversarial scenarios are unchanged. See [CHATGPT_RUNBOOK](CHATGPT_RUNBOOK.md) for open/core/review, frozen holdouts and owned-form search. Quick `--anchor` commands also save versioned requests. Legacy native experiment/optimizer/guided files remain accepted.

Search bodies may set `sampling: random` (legacy independent sampling) or `sampling: balanced` (least-represented-form sampling). Adaptive balanced restarts account for forms already evaluated. This field is rejected in review mode. Saved CLI budget profiles select balanced sampling without shrinking the supplied battle battery. Both single-pass and adaptive search reports expose a `coverage.form_coverage` ledger with represented/absent form IDs and core-constraint exclusions; these are evaluated-form counts, not all-team/all-move completeness claims.

Search bodies also accept `prior_forms`, a distinct list of exact source form IDs for balanced sampling history. Directly supplied history is a caller assertion, not proof of previous evaluation. Prefer CLI `--continue-report`: it checks a completed report's dependencies, team/request identities and matched discovery scope, constructs the history and reevaluates cumulative finalists. This orchestration is currently a CLI workflow, not an HTTP job option. Reports expose both latest-batch and cumulative form coverage. See [continuation instructions](CHATGPT_RUNBOOK.md#continue-discovery-without-losing-earlier-teams).

Optimizer/guided native wrappers additionally accept `proposal_strategy`
(`random`, the established default, or `mixed`) and `initial_teams` (1–20 distinct
exact search teams fitting the candidate allowance). Seed teams must satisfy
the actual pool/core/IV assumptions and supported adapter. Mixed proposals add
bounded explicit move/order neighborhoods, joint fast-plus-charge changes,
composition-diverse parents and evaluated-member recombination. All evaluated
candidates remain retained; no discovery score excludes a species/combination.
Reports disclose the strategy, seed IDs, proposal bounds and accepted edit kinds.
CLI `--refine-report` constructs matched parent seeds and verifies their retention;
see the [refinement workflow](CHATGPT_RUNBOOK.md#refine-tested-teams-without-excluding-untested-combinations).

## Execute the same request

Python:

```python
import json
from pathlib import Path
from countercurrent.catalog import Catalog
from countercurrent.run_search import run_request

request = json.loads(Path("examples/agent-core.json").read_text())
report = run_request(Catalog.pinned(), request)
```

CLI:

```bash
python -m countercurrent.run_search --request examples/agent-core.json --output-dir /tmp/countercurrent-v1-001
```

HTTP: authenticated `POST /api/team-builder` with the complete versioned object. This returns a job ID; poll `GET /api/jobs/<id>` using the same local session token. Existing `/api/experiment`, `/api/optimize` and `/api/guided-search` routes retain their strict kinds and legacy request schemas. A versioned request sent to one of those routes must match that route's kind.

The generic endpoint requires a versioned envelope and validates its version/shape/kind before queuing. Deeper native engine errors appear as a failed job with an error string. Python raises the corresponding validation exception; CLI returns exit code 1 and preserves completed artifacts. Unsupported versions never fall back to another engine. A uniform structured error schema remains future contract work.

## Result and reproducibility boundary

Results retain the existing engine report fields: `status`, `format_id`, `run_id`, `dependencies`, normalized evaluation `request`, `coverage`, `results`, `original_team_id`, cache/cell counts and `limits`. Each candidate retains its exact team/moves/order, tested policy, utility bounds, unresolved cells, scenario bounds and failure examples. Versioned requests add `interface: {"request_schema_version": 1, "kind": ...}`. This metadata does not alter scores, run IDs or policy selection.

Saved `request.json` is the complete submitted/effective request, including its version envelope. A report's normalized evaluation `request` can differ after adaptive search; rerun the saved original/effective request, not that internal evaluation request. Dependency hashes bind source, CPM data and engine code. An old discovery report with mismatched dependencies cannot be used for current frozen evaluation.

Logical utility bounds are not confidence intervals or ladder probabilities. Reports remain ineligible for validated strategic ranking. The full nested result/error schemas, broader capability/eligibility preflight, durable HTTP jobs and complete empirical/mechanical validation remain open M1/M2 work. Request versioning and conformance are shipped interface improvements, not completion of those gates.

## Opponent evidence preparation

`countercurrent.scenario_ensemble.prepare_ensemble` and authenticated
`POST /api/opponent-ensemble` prepare version-1 opponent-only evidence without
battles. `attach_ensemble` preserves a team request's constraints and replaces
its opponent battery; the resulting request uses the existing version-1 engine
endpoint. Python `run_request(..., opponent_evidence=...)` performs the same
preparation before discovery. Saved CLI `--opponent-evidence` additionally saves
inputs/ledgers and runs an optional frozen later holdout. This does not change
the version-1 team-request envelope or scoring path. Full schema, limits and
provenance/sampling distinctions are in [OPPONENT_ENSEMBLES](OPPONENT_ENSEMBLES.md).

## Own-player execution sensitivity

`countercurrent.execution_sensitivity.evaluate_execution` and authenticated
`POST /api/execution-sensitivity` (discovery/request envelope) compare frozen
parent policies under ideal and caller-declared hypothetical inputs. The HTTP
operation returns the existing asynchronous job/progress/cancellation contract;
the saved CLI preserves parent inputs, complete paired cells and summaries.
This separate analysis does not change version-1 native search requests or
silently select practical policies. [EXECUTION_SENSITIVITY](EXECUTION_SENSITIVITY.md)
defines profiles, budget/seed constraints and unmodeled human factors.

## Durable job lifecycle

Authenticated `GET /api/jobs` lists persisted summaries; `/api/jobs/<id>` reads
saved results, including after restart. POST `/api/job-resume`, `/api/cancel`,
and `/api/job-delete` accept an exact `job_id`. Resume creates a new linked
attempt under matching dependencies; terminal deletion does not delete cached
battle cells. Holdout/guided-holdout/execution endpoints accept exactly one
`discovery` object or `discovery_job_id` with `request`. See
[DURABLE_JOBS](DURABLE_JOBS.md) for state/schema, writer lease, crash recovery,
read-only CLI exports and remaining migration/collection scope.

## Exact current stat/equipment profiles

A build may include `level` with explicit `ivs`: a finite half-level in 1..50.
The adapter uses those exact current stats rather than powering up to the cap.
Without `level`, existing explicit-IV best-legal-level and reference-IV behavior
remains. Review move edits and frozen evaluation preserve an explicit level.

Single-pass `experiment` search requests may include `candidate_builds`, an
array of 1..5000 distinct exact source builds. This pool is never expanded into
other source moves/stat profiles. If `candidate_species` is supplied, every
explicit build must be inside it. Exact anchors must match pool equipment and
any supplied IV/level constraints. Unsupported builds fail before scored cells.
The full pool is retained in the request fingerprint; coverage identifies its
exact-profile basis. This field is rejected by review, adaptive and guided
schemas. It does not establish ownership, readiness or live legality by itself.

[READY_COLLECTION](READY_COLLECTION.md) prepares this ordinary request from an
explicitly supplied ready roster and retains the original facts, specimen IDs,
current CP checks and diagnostics. Its scoring replays through Python, saved
CLI and authenticated `/api/team-builder` using version 1 `kind: experiment`.
The specimen preparation is currently a separate CLI/Python workflow.

## Captured inputs and battle-result protocol

Scoring entries capture validated private source/input snapshots, including frozen parents and execution profiles. Caller changes require a new run; they cannot change active scoring or its captured request provenance. Catalog indexes derive from copied authoritative raw source. Loaded/disk code drift requires a Python restart.

Every cached/fresh cell validates 0/0.5/1 utility, terminal reason/winner/HP consistency, integer turn/HP bounds, event arrays and current false strategic eligibility. Unknown/unsupported outcomes remain unscored; malformed/nonfinite/scalar JSON and bad row types fail without record deletion. Preserve a rejected cache and choose a new private --db/output directory. See [BATTLE_RESULT_INTEGRITY](BATTLE_RESULT_INTEGRITY.md). This is an inner-cell contract, not completion of all planned nested result/error schemas or empirical gates.

## Public-energy endgame policies

`shield_tree_endgame` and `shield_tree_endgame_overfarm` retain the affordability-only baseline. The completed bounded `shield_tree_survival` / `shield_tree_survival_pivot` path also compares whole-bank survival, fast-only finishes and ready KO damage bounds with public stat/energy/stage information, shields, Disguise and possible losing CMP. The version-1 request envelope is unchanged. Python, saved CLI, generic asynchronous API, joint commitments and frozen holdout/execution share the scorer. Every decision/unknown/computation-limit status remains in cell events. Forecasts assume the visible opponent stays and use conservative source envelopes, never hidden builds or chosen actions. See [completed scope and reproduction](SURVIVAL_CHOICES_2026-11-01.md). Adaptive team counterplay, optimal human strategies and independent game/human calibration remain separate gates.

Exact open-Great search defaults to `shield_tree_lookahead`, and `experienced`
also uses native charge lookahead. `shield_tree.charge_lookahead_turns` defaults
to 8 (range 1–40). At a legal decision boundary each affordable intended button
and hold get a native replay. The two sides compare independently against the
other side’s baseline. Rollouts use coverage banking for later adaptive charge
decisions and the shield tree’s depth-cap fallback with seeded shield errors.
The live simulated trajectory still runs the configured outcome tree. A hold
can continue into a native Fast Attack or the configured switch decision.
The bounded planner can use simulated private state and seeded continuation
information, and its scores do not guarantee equipment dominance in general.

Shield-tree experiments default to own `shield_tree_bank`/`shield_tree_cheap`
and opponent `experienced`/`bait_heavy`/`nuke_heavy` (0.70/0.15/0.15).
`shield_tree` accepts `max_depth` (default 1, range 0–4), `thrower_model` and
`epsilon`; `opponent_policy_weights`, `shield_error_rates`,
`opponent_moveset_pool` and `workers` configure the battery. Worker count also
reads `COUNTERCURRENT_WORKERS`, otherwise `os.cpu_count()`. The optional GL
moveset pool uses `enabled`, `meta_weight` (0.75), `niche_cutoff` (0.10) and
`max_per_member` (1). Weights/rates are uncalibrated hypotheses. See
[the full configuration and limitations](SHIELD_TREE_2026-11-16.md). Explicit
policy lists must use current tree IDs; removed legacy names are rejected.
Disable the opponent pool only for an explicitly supplied exact hypothesis battery.

The default open-Great example uses `opponent_source: "weighted_evidence"`.
`agent-open-verified.json` retains the exact-format verified battery. Weighted
evidence keeps all 131 owner rows with their original cup labels and includes
public complete-team aggregates. This pinned mode accepts up to 3,000 base
scenarios before moveset expansion. Own eligibility stays ordinary Great League
and the default is `source_released`. The default weighted request draws three
distinct form and stat trios.
`owner_cup_weights` overrides the individual positive fractions `great`,
`great_mega_no_mega`, `great_mega_with_mega`, and `rule_changed`.
Report source metadata records sample weights and the declared opponent
rulesets. See [the data provenance](../data/meta/README.md#weighted-great-league-evidence-november-17-2026).

Weighted ordinary Great League search defaults to `best_combo: true` in
both request kinds. `max_candidates` counts distinct exact form and stat
trios. The engine uses a single draw, with optional exact seeds, and considers
the joint product of viable kits in all legal team orders. For a ranked exact
form, eligible kits include its pinned recommendation and source-modelable
one- or two-charge kits whose moves reach 10% of the highest legal simulation
uses for their respective slot. Unranked forms use all modelable source kits.
Explicit equipment and anchor constraints apply throughout.

The engine reports a planned cell count over every configuration, policy,
commitment, variant, chance seed, and CMP orientation. Omitting `max_battles`
uses that full plan as the budget. A smaller explicit limit fails before
evaluation. The weighted CLI presets draw 1, 3, or 5 trios with an automatic
cell budget. `best_combo: false` selects the legacy sampler and its existing
cell limits. In an optimizer request, `finalist_movesets_per_member` can
still specify a legacy equipment comparison when best-combo mode is disabled.

Screening uses the same battle settings as the full evaluation. Missing and
unresolved cells receive utility 1 for the optimistic bound. Take the maximum
across policies and charge commitments, then across configurations. A trio
may be screened only below the Kth completed trio's lower bound minus 0.01.
`leaderboard_size` sets K (default 10). Within a surviving trio, its own best
completed lower bound supplies the cutoff for any skipped remaining cells.
Set `best_combo_pruning: false` to evaluate all cells. The main leaderboard
publishes at most one fully evaluated configuration per trio, with the
highest full-battery lower bound and the usual upper-bound and team-ID ties.
`best_combo_comparison` records other completed configuration scores, all
screened configurations and trios, and both planning and bound evidence.
See [the Phase H audit](PHASE_H_SEARCH_AUDIT.md) for coverage limits.
