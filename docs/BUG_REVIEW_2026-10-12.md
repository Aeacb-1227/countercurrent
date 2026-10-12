# Continued software bug review — October 12, 2026

The owner authorized continued useful work and a thorough project review until
usage ends. This is a growing review log, not a declaration that the whole
project has been exhaustively reviewed or every combination simulated. It
continues the [October 11 architecture audit](AUDIT_2026-10-11.md). No private
roster, historical account facts, media or journals were imported.

## Input/cache repairs

Implementation: [4eb6386](https://github.com/Aeacb-1227/countercurrent/commit/4eb6386ff3102f763693c781ab7058a8b3721fca). Validation: 506 core, 175 research and 13 frontend
tests pass (694 total); JavaScript syntax and whitespace checks pass.

| Defect | Reproduction | Fixed behavior |
| --- | --- | --- |
| Malformed enum raises incidental TypeError | A valid review request with `mode: []`, or scenario `basis: []`, raises `unhashable type: list` | Explicit mode/basis ValueError before battles |
| SQLite failure escapes saved CLI | Cache creation raises `sqlite3.DatabaseError` | Exit 1, clear cache-storage error and fresh-cache guidance; prepared inputs remain |
| HTTP cache failure becomes generic internal error | Job cache open raises `sqlite3.OperationalError` | Failed job reports the cache-storage error directly |
| Dictionary interpreted as charged slots | A supplied specimen has `charged_moves: {"DOUBLE_IRON_BASH": true}` | Reject as a non-array in JSON and JSONL; dictionary keys cannot become confirmed slots |
| Incidental roster type exceptions | Enum arrays, numeric IVs or nonstring source references | Explicit ValueErrors; unknown/malformed fields are rejected and valid roster roundtrips remain |

The repair does not infer any missing values or rewrite stored facts. Legacy
malformed input must be corrected from explicitly verified facts. Cache cells
remain dependency-bound; changes to engine code invalidate older reports/cells
for current frozen evaluation as designed.

## Legacy search-helper repairs

Implementation: [803dc64](https://github.com/Aeacb-1227/countercurrent/commit/803dc64cae99edb0294174e7e9a5330e3d517390). Validation: 511 core, 175 research and 13 frontend tests pass (699 total), including five focused iterator, multiplicity and limit checks. Whitespace checks pass.

- `generate_moveset_mutations('species', ('A', 'B'), ['C', 'D'])` yields four
  mutations; the same alternatives as an iterator yield two. The second slot
  loses alternatives after the first iteration consumes them. Alternatives are now materialized once, preserving both slot neighborhoods.
- `reorder_team(('a', 'a', 'b'), ('a', 'b', 'b'))` accepts a changed member
  multiplicity because it compares sets. This primitive should preserve the
  exact multiset even though team legality belongs to its caller. It now checks exactly three members and matching counts.
- `generate_teams(['a', 'b', 'c'], limit=0)` yields one team before checking the
  limit. Zero now generates no work; negative, boolean and noninteger limits are rejected. `evaluate_teams(top_n=0)` likewise returns no results without consuming or scoring input; invalid result limits are rejected.

These are generic composition/integrity probes, not mechanics validation or
evidence that a team with duplicate Pokédex species is legal.

## Stat/trait input integrity repairs

Implementation: [25fab19](https://github.com/Aeacb-1227/countercurrent/commit/25fab1973991b4d6d02f12da47d5f40192599a3d). All 521 core, 175 research and 13 frontend tests pass (709 total), including five boundary/immutability regressions.

- Trait queries with `require_species_traits: null` and a missing-trait
  allowance call `len(None)` before validating the selector array. An integer
  loadout selector likewise raises TypeError instead of an actionable ValueError.
- `cpm_for(float('inf'), cpms)` raises OverflowError while converting the
  half-level index. Nonfinite levels should fail with a clear ValueError before
  arithmetic/index conversion; malformed IV containers need the same boundary.

These probes are repaired: validate array/container shapes first and reject
nonfinite or invalid parameters before level-index arithmetic. Frozen stats
also convert list IVs to a tuple, avoiding external mutation of recorded IVs
after stats have been computed. Valid finite stat values are unchanged.

## Stat-cache numeric integrity repairs

Implementation: [cbbbe92](https://github.com/Aeacb-1227/countercurrent/commit/cbbbe92bebeaad558255c8c88c66de576fd7349c). All 524 core, 175 research and 13 frontend tests pass (712 total), including three cache-numeric regressions.

A complete 4,096-cell partition with one eligible row edited to have a 20.25
level, NaN Attack or infinite Defense passes `_validate_cells`. Checksums detect
byte changes but do not establish numeric validity when payload/hash match.
The repair rejects nonfinite numeric values and enforces half-level, source-floor
and declared maximum-level bounds before cached stats can be consumed. Boolean
IV components and eligible-count metadata are likewise rejected. Tests include
malformed payloads with matching SHA checksums, separating numeric validation
from integrity of bytes. Valid computed numeric caches retain their keys. This is a local
cache contract probe, not evidence that valid computed cells contain these
values or a change to game formulas.

## Review coverage and remaining work

Reviewed in this pass: headless saved-run/error paths, optimizer proposal and
seed boundaries, guided integration, cross-adapter conformance, roster JSON/
JSONL imports, private specimen parsing, and the older optimizer/team/moveset/
order composition helpers, IV/stat inputs, stat partitions and their numeric
cache boundaries. Additional read-only inspection covered published format
boundaries, experiment cache keys, journal conflict handling, evidence-vault
ancestry/integrity paths and shield-event chronological splits. The new refinement preserves all evaluated results
and full parent reports; candidate priorities do not remove species or
untested combinations from eligibility.

Remaining review includes deeper private stores/job durability, source/format/
CPM contracts, evidence/replay interfaces, state scheduling and mechanical
boundaries, cancellation/recovery, and delivery/browser paths. Current full
tests passing does not replace independent game evidence, representative meta
batteries, human calibration or exhaustive strategic search. Record each next
repair with its implementation commit, failed-before reproduction and checks.

## Durable-job lifecycle and Shadow defaults

Implementation: [fa62051](https://github.com/Aeacb-1227/countercurrent/commit/fa62051d9a93afe5bda738e70c07d44fd2ff50fd). All 575 core, 182 research and 13 frontend tests pass (770 total); offline workflows, JavaScript syntax and whitespace pass.

| Defect | Reproduction | Fixed behavior |
| --- | --- | --- |
| Restart loses completed job | Finish a job, close/reopen server, retrieve ID | Private SQLite request/result history remains accessible |
| Memory eviction erases job access | Submit more than 12 completed jobs | Older jobs remain on disk and are retrievable/exportable |
| Closed server creates orphan | Submit after executor shutdown | Reject before recording or counting a job |
| Mutable queue input/result | Mutate caller input or returned snapshot while queued | Stable private snapshots; later caller edits cannot affect execution |
| Queued cancellation/shutdown races | Cancel a waiting future, evict terminal entry, release worker | Cancel queued futures, preserve terminal state and avoid stale job lookup |
| Imported code differs from disk fingerprint | Edit engine file after process import | Reject new work until restart; resumed attempts require matching dependencies |
| Shadow IV defaults ignore exact form | Machamp Shadow/Counter versus Wigglytuff/Charm yields 12/18 without override, 14/21 with Shadow enabled | Source-tag inference gives 14/21 by default; both sides and mixed form scans tested |

Crash recovery uses a subprocess that exits without cleanup, then verifies lease release and interrupted queue state. Cancellation preserves completed battle cache cells. Corrupt history rows are isolated with diagnostics while raw data remain. Whole-store errors fail explicitly. Saved historical results do not gain current validity from remaining readable. Shadow modifiers affect ordinary damage only; reference CP/base stats/CMP remain unchanged. Windows lease code is implemented but not verified on Windows.

## Charged equipment versus action strategy

Implementation: [6630819](https://github.com/Aeacb-1227/countercurrent/commit/663081935780292cab7f070159a903c4782788db); 783 local tests and main CI pass. A synthetic nuke-only team wins, adding a cheap weak move makes the same fixed policy lose, and the inherited nuke-only action commitment reproduces the original winning trace with the additional move still equipped. A pinned-source Quagsire Earthquake/Acid Spray fixture also preserves negative fixed-policy paired changes. All-equipped masks preserve baseline events/states; single-move masks reproduce actual single-move cell outputs. Masks follow slots through switches and do not expose private opponent information. Every finite strategy and cell is saved; incomplete cells retain bounds.

This is a new separate analysis, not replacement of ordinary search rankings. #83 remains open for integration and stronger contingent strategies. Equipment feasibility and acquisition costs are not inferred. No score is rewritten to hide a losing fixed policy or to exclude an untested species/team.

## Actual ready stats and immutable roster records

Implementation: [9ddd2df](https://github.com/Aeacb-1227/countercurrent/commit/9ddd2dfc9de584e0ba161572c1ee2f26b8c3a305); 803 local tests and main CI pass. An explicit current level with IVs now uses those stats rather than silently powering up to the cap; move edits and frozen scoring preserve it. Exact candidate pools remain fingerprinted/read-only during single-pass generation, so anchors cannot synthesize unequipped/reference-level builds. Public frozen Specimen IV list inputs previously remained mutable aliases; Roster list inputs could be cleared after construction, silently changing positive ownership/specimen facts. Both are now copied to typed tuples, with malformed collection shapes rejected clearly. JSON imports remain backward compatible.

A separate ready collection query generates physical stat/equipment combinations instead of filtering global finalists. Missing/ambiguous/conflicting facts stay diagnostics; original roster JSON remains intact. The fictional four-profile fixture exhausts 24 ordered teams and resolves all 192 discovery/192 frozen holdout cells; a normal CLI replay produces identical scoring rows with full cache reuse. This does not implement future upgrades/resources or certify live eligibility.

## Battle result semantics and source/input aliases

[PR #85](https://github.com/Aeacb-1227/countercurrent/pull/85) merged as [e46cd5e](https://github.com/Aeacb-1227/countercurrent/commit/e46cd5e6544e0aa6d58faca4cea75125a7e67bd4), with 829 passing CI tests and seven offline workflows. Before repair, valid-checksum utility 9 produced bounds [9.0, 9.0]. A progress callback could change source mechanics: the final guard rejected its report but cache reuse after source restoration returned [0.5, 1.0]/one resolved cell instead of fresh [0.5, 0.5]/two. Returned requests and frozen parents also retained caller aliases.

All scoring consumers now check cell semantics separately from checksum integrity; fresh cells are validated before storage/scoring. Private source/input snapshots cover normal, multiround, guided, benchmark/continuation, ready, charge, execution and frozen workflows. Execution detects disk/loaded-code mismatch before battles. The callback/restoration replay now matches fresh results with both cells resolved. Invalid rows remain preserved. Seven protocol and eight snapshot regressions cover these defects; this is not independent mechanics parity or authentication of plausible fabricated results. See [BATTLE_RESULT_INTEGRITY](BATTLE_RESULT_INTEGRITY.md).
