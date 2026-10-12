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
