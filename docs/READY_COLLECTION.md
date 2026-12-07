# Search the supplied collection as it is currently equipped

This is a separate **zero-investment** query over explicitly supplied ready
specimens. It generates/evaluates their combinations directly with the shared
full-team engine. It does not filter a global shortlist or change global scores.

```bash
python -m countercurrent.ready_collection --request examples/ready-collection-hypothesis.json --roster examples/fictional-ready-roster.json --output-dir /tmp/countercurrent-ready-001 --holdout examples/holdout.json
```

Both bundled inputs are fictional offline fixtures, not personal ownership or
current meta observations. For a real query, supply the roster explicitly and
replace the opponent battery with appropriate dated evidence/hypotheses. No
historical account files are imported. Use a new private directory on every run.
`--db` selects the dependency-bound cache; `--top` controls the concise summary.

## Inputs

The request contains `schema_version: 1` and an `experiment` using ordinary
**single-pass search** fields: explicit `mode: search`, `format_id`, complete
`scenarios`, optional policies/seeds/budgets/sampling, source-form anchors and
an optional declared candidate-species scope. Guided/adaptive mutation is not
used because mutations must not silently change an equipped specimen.

The roster uses the existing `flags`/`specimens` JSON format. A ready candidate
requires all of these explicitly supplied facts:

| Specimen field | Required meaning |
| --- | --- |
| `specimen_id`, `species_id` | Unique recorded specimen and exact source form |
| `build_ready` | Explicitly true |
| `move_evidence` | `user_confirmed` or `recording_verified`; the latter requires a traceable source reference |
| `fast_move`, `charged_moves` | Actual equipped source-compatible attacks, one or two charged slots |
| `ivs` | Three supplied integers in 0..15; source reference IVs are never substituted |
| `cp` | Supplied current integer CP |
| `level` | Optional effective battle level; finite half-level. This route currently supports at most level 50 |

The selected ruleset determines the ordinary CP cap. In a capped Mega format,
the shared battle adapter models eligible Megas and Primals at a temporary
lower level when necessary. The report keeps the supplied specimen's CP and
level and records the modeled battle CP alongside them.

An ownership flag without a concrete specimen does not create a stat profile.
No power-up, second move, TM, evolution, buddy activation or acquisition is
applied. `best_buddy` remains supplied metadata; the engine does not activate a
boost from that flag. Current observed CP and effective level must be consistent.

If effective level is missing, the tool enumerates half-levels under the pinned
source and retains a derived level **only if exactly one** matches the supplied
CP/IVs. This is a model calculation, not an edit to raw roster facts. Multiple
matches, no match, cap/level violations, missing inputs, unsupported forms and
source-conflicting moves are preserved as diagnostics. Unknown is not unowned
or weak. Invalid roster schema still fails explicitly before evaluation.

## Exact equipment/stat pool

Eligible physical profiles are deduplicated by form, equipment, IVs and level.
All matching specimen IDs remain attached; each team has three distinct
Pokédex species, including the ordinary/Shadow species clause. Anchors constrain
existing ready profiles and cannot create a new reference-level member. Larger
pools retain bounded sampling and report coverage; small affordable pools are
fully enumerated with all orders.

The resulting ordinary `report.request` contains `candidate_builds`, including
exact IVs/effective levels. It is fingerprinted and can replay the scoring
through shared Python, the normal saved CLI and authenticated version-1
`/api/team-builder` with `kind: experiment`. Exact pools are rejected by adaptive
and guided request schemas. This prevents source-wide move mutation from
escaping equipped constraints. The separate ready tool retains specimen IDs
and original roster provenance that a generic scoring replay does not supply.

Ordinary builds now accept optional `level` **with explicit IVs**. Without
`level`, the existing best-legal-level/reference behavior remains. Review move
edits preserve a supplied level. Different current stat/equipment pools produce
different request fingerprints and cache keys; they cannot masquerade as the
same reference-stat search.

## Saved outputs

- `request.json` and `roster.json`: complete original inputs, including missing
  or conflicting rows. Derived levels do not overwrite these facts.
- `report.json`: exact effective request, every evaluated team, actual modeled
  CP/IV/level/equipment, matching specimen IDs and all specimen diagnostics.
- `summary.md`: concise teams, tested weak scenarios, scope/coverage, current
  stats and missing/conflicting inputs.
- `manifest.json`: completion and dependencies. Discovery completion is saved
  before optional holdout, so a later evaluation failure preserves usable work.
- Optional `holdout-request.json`/`holdout.json`: independent new-scenario
  evaluation with teams, current stats, order and selected policies frozen.

Python: `search_ready_collection(catalog, request, roster_data, cache=...,
progress=..., cancelled=...)`. Outputs and caches belong outside Git. No user
roster is committed or automatically reused.

## Limits

The zero-investment path is not the full future-build optimizer: TM/acquisition
access, Stardust/Candy/XL budgets, evolutions, resource tradeoffs, investment
plans and uncertain-stat ensembles remain open. Current release/cup legality,
independent game parity and human calibration are still unverified. Supplied
readiness/equipment claims are not independently authenticated. A physical
profile's score remains conditional on the declared experimental battery;
untested species/combinations remain eligible in global discovery.
