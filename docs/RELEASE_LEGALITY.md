# Source-declared release filter

Default team search admits a form only when the pinned PvPoke Game Master
boolean `pokemon.released` is true. The applied ruleset carries
`release_manifest`, which cites:

- publisher and work: PvPoke Game Master
- local file: `data/pvpoke/gamemaster.json`
- upstream: the PvPoke `gamemaster.min.json` path recorded in [data provenance](DATA_PROVENANCE.md)
- the snapshot's own `timestamp`
- `catalog_sha256`, the same canonical catalog digest stored on run dependencies
- the fields actually read: `released`, `fastMoves`, `chargedMoves`, `eliteMoves`, `legacyMoves`

That timestamp is the snapshot's timestamp. It is not a later review that the
flag is still true. `live_legality_verified` and `independent_corroboration`
stay false and null. No expiration, promotion, or rollback manifest is
attached, because this repository does not have an authenticated Niantic
availability feed to expire.

## What the filter does

| Input | Default `source_released` | Explicit `source_all` |
| --- | --- | --- |
| `released: true` | admitted, reason `source_released_flag_true` | admitted, labeled research |
| `released: false` | excluded; census keeps the loadout count and reason `source_unreleased_under_selected_eligibility` | admitted, reason `explicit_source_all_research`, flag remains false |
| missing or non-boolean `released` | excluded in both modes | excluded in both modes |

`source_pool` uses the same default. A research caller passes
`eligibility="source_all"`. Submitted teams, anchors, alternatives, and
opponent scenarios go through the same decision before battles.

Released-format battle builds also apply Mew's reviewed acquisition floor of
level 15 and IVs of at least 10 per stat. It applies to automatic capped
profiles and explicit builds, plus the public forecasting envelope for Mew.
Explicit `source_all` research can still model hypothetical stats. Other forms
retain their existing source constraints until their acquisition is reviewed.
[Mew evidence](END_TO_END_REALITY_AUDIT_2026-12-01.md#cp-availability-and-formats)

A move is admitted when it appears in that form's `fastMoves` or
`chargedMoves`. `eliteMoves` and `legacyMoves` add the classes `source_elite`
and `source_legacy` on the result's `source_legality` record. They stay
selectable. Current TM, Elite TM, legacy, and event access are unverified.

Each tested team records `source_legality` beside its members. The team ID
still hashes the build. Battle cache keys also include the effective
eligibility mode. Discovery, frozen holdouts, charge comparisons and
execution sensitivity can share matching battles within a mode. Omitting
the mode uses the same cache entries as explicit `source_released`.

## Source fields this filter leaves unused

These fields are present on the pinned snapshot. Applying them as legality
would add a judgment the field does not state.

- `greatLeagueIneligible` is a PvPoke ranking list. Many listed forms can be
  placed under 1500 CP by the stat model, including Mewtwo. The list is not a
  Great League ban in this filter.
- `teambuilderexclude` marks duplicate size forms in the source team builder.
  Pumpkaboo and Gourgeist size forms with `released: true` stay eligible.
- Cup `include` / `exclude` blocks remain the separate source-filter audit in
  `countercurrent/source_cup_filters.py`. Supported battle scope is still an
  explicit `ruleset_id`.
- `moves[].unlisted` hides a move from a generic dropdown. Hidden Power stays
  admitted on a form whose move list contains it.

## Observations versus recommendations

Opponent-evidence preparation expands a declared observed form even when its
release flag is false. An observation is not a recommendation. Scoring that
scenario under the default mode rejects the form and names it. `source_all`
is the explicit research opt-in.

## Still open

Issue #81 also asks for authenticated, dated live form, move-access, and cup
manifests with expiration, promotion, and rollback. This filter does not
supply that evidence. A future manifest needs its own citation and must stay
separate from this snapshot flag.
