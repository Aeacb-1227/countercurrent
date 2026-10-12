# Dated opponent evidence and explicit scenario hypotheses

The team builder can prepare an opponent battery from complete opponent-only
observations. It resolves unknown attacks into sampled, reproducible source
hypotheses instead of treating a default attack as observed. Preparation takes
place before selecting your candidates and never uses your lineup, ownership,
outcome, rating or search feedback to choose opponent hypotheses.

## Run through ChatGPT or a checkout

```bash
python -m countercurrent.run_search --anchor ledian --opponent-evidence /your/private/opponent-evidence.json --budget broad --output-dir /tmp/countercurrent-evidence-001
```

If anchor mode has no `--format-id`, the evidence's exact format label is used.
An existing `--request` must already have the same label. Guided requests become
explicit-battery optimizer requests; anchors, moves, positions, IV locks and
candidate scope remain intact. `--opponent-evidence` replaces the template's
opponent battery. The original/effective requests are saved. Do not combine it
with `--holdout`: an optional later split comes from the evidence file.

A reproducible offline example is available:

```bash
python -m countercurrent.run_search --anchor ledian --opponent-evidence examples/opponent-evidence-hypothesis.json --budget broad --output-dir /tmp/countercurrent-fixture-001
```

**The bundled observations are fictional fixtures**, explicitly labeled
`evidence_kind: hypothetical_fixture`. Their battle/source/creator/recording
identities are fictional too. They demonstrate the workflow, not today's meta,
authenticated footage or independent game accuracy. For actual supplied
observations, use `evidence_kind: caller_declared_observations`; that label does
not authenticate them.

Preparation alone runs without battles or a cache:

```bash
python -m countercurrent.scenario_ensemble --request /your/private/opponent-evidence.json
```

Python supports `prepare_ensemble(catalog, evidence_request)`,
`attach_ensemble(catalog, team_request, evidence_request)`, and
`run_request(catalog, team_request, opponent_evidence=evidence_request)`.
The latter runs discovery and attaches preparation metadata; its holdout
scenarios can be evaluated separately with the existing frozen evaluator.
The saved CLI performs the optional holdout automatically after saving discovery.
Authenticated HTTP `POST /api/opponent-ensemble` returns the same preparation;
submit its scenarios through the existing versioned team-builder endpoint.
There is one existing battle/scoring implementation behind all these paths.

## Version 1 input

Required top-level fields: `schema_version: 1`, `evidence_kind`, `format_id`,
`league: great`, `as_of` (ISO calendar date), and `observations` (array).
Optional controls: `max_age_days` (default 30), `hypotheses_per_team` (default 2,
1–30), `sampling_seed` (default 0), `holdout_from` (ISO calendar date),
`discovery_probes`, and `adversarial_scenarios`. Inspect the example for syntax.

Each observation requires:

- `source`, `battle_id`, `source_family`, `recording_id`, `creator_id`: explicit
  caller-declared identities for deduplication and leakage checks. Do not invent
  real-looking provenance when identities are unknown.
- `reported_date`, `observed_date`: observed may be null; reported cannot replace
  an unknown actual battle date. Observed dates cannot be after reported dates.
- Exact `format_id`, `league`, `source_kind` (firsthand, self_report, crowdsourced,
  published_footage or tournament).
- `team`: all three exact source form IDs, with the observed lead first. Incomplete
  triples and repeated Pokédex species, including alternate forms, are rejected.

Optional `duplicate_group_ids` link declared copies of the **same battle**.
Optional `backline_order_known` defaults false: second/third reveal order is not
proof of original bench order, so both orders enter the hypothesis space.

A member needs only `species_id`. Optional `fast_move` is an observed exact
source attack (null means unknown); `charged_moves_seen` is an array of 0–2
observed attacks. `charged_moves_complete: true` asserts the equipped slots are
fully known. A single revealed charge otherwise retains compatible one/two-slot
possibilities. No unrevealed attack is relabeled as seen.

Observed `ivs` are an explicit three-integer array or null. If unknown, callers
can supply `iv_hypotheses`, an array of 1–20 explicit distinct spreads; these are
assumptions. Without either, pinned reference IVs are used and labeled. Exact
attack/IV build failures and unsupported special adapters fail preparation
before search. Source/model coverage and source-release flags are reported;
they do not certify availability, live cup eligibility or game parity.

## Hypotheses, weights and scope

For each complete team, the Cartesian space includes all compatible ordinary
modelable loadouts, explicit IV hypotheses and unknown backline orders. Large
spaces are sampled uniformly without replacement with a record-specific seed;
small affordable spaces are exhausted. The ledger reports option counts, sampled
coverage, known facts, source-reference assumptions and every generated ID.
Sampling uniformity is a computational assumption, not measured human frequency.

Each deduplicated observation contributes total weight 1, divided equally among
its generated scenarios. Thus a team with more unknown attacks does not receive
more total mass merely because more hypotheses were generated. Repeated actual
battles can contribute separate mass; duplicate identities/copies cannot.
Weights describe this self-selected declared sample, never the whole ladder.

`discovery_probes` use ordinary scenario syntax with `basis: hypothesis`;
`adversarial_scenarios` require `basis: adversarial`. They supplement the observed
structures explicitly. `battery_sections` preserves all three roles. Their
weights remain explicit sensitivity assumptions. They do not become usage
observations or filter your global candidate species.

Each combined partition is limited to the existing engine's 30 scenarios;
oversized inputs fail instead of discarding evidence. The full candidate ×
scenario × policy × seed × CMP-tie workload must also fit the normal cell cap.
For large batteries, use a saved request with an explicit affordable candidate
budget/round count. Do not silently trim scenarios or policies to fit a preset.

## Frozen later evaluation

`holdout_from` separates dates before candidate selection. Whole declared
creator/source-family/recording/duplicate groups stay together, including
transitive links. If a group spans the boundary, its earlier observations remain
in discovery and its later observations are quarantined with a reason. They are
not reassigned into training or presented as independent test data. Other later
groups form the holdout. If none remain, the output explicitly reports no
independent holdout; discovery remains usable under its stated assumptions.

Missing actual dates, future/unreported dates, stale records and other scopes
are listed as exclusions. Repeated source/battle identities must agree.
Declared duplicate-battle groups must agree on their observed facts, or require
manual reconciliation. Related copies with undeclared links remain undetectable.

The existing frozen evaluator requires no exact discovery loadouts in the test
battery, as well as later declared dates and no battle/recording/creator/duplicate
links. A repeated exact holdout loadout therefore fails preparation rather than
being silently removed. A later observation of the same real team can be useful
new evidence; this strict current evaluator does not advertise it as a new
simulator sensitivity case. Policies remain frozen and holdout scores never
rerank or select the candidates.

## Existing opponent log bridge and saved files

`project_meta_teams(catalog, rows, form_mapping=..., provenance_by_battle=...)`
projects existing `MetaOpponentTeam` records only. Supply explicit token→exact
form mappings and per-`(source, battle_id)` creator/family/recording metadata.
Unresolved forms/provenance fail. Unknown observed dates remain null. It never
reads owner teams, W/L, rating or personal data, and no historical files are
loaded automatically.

Saved runs add `opponent-evidence-input.json` and `opponent-ensemble.json`, plus
an optional `holdout-request.json`/`holdout.json`. These are private atomic files
outside Git. Read `summary.md` first; the full ledger retains assumptions,
excluded rows, source/model coverage and battery roles. Prepared files and
completed discovery survive a later holdout failure.

This ships the evidence-to-scenario software connection. Representative current
observations, source authentication, independent mechanics parity and held-out
human/execution calibration remain separate unfinished completion gates.
