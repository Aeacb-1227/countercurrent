# Persistent exact-loadout facts and joint team search

The [historical coverage supplement](HISTORICAL_BATTLE_COVERAGE_2026-11-05.md)
now expands the default battle catalog and profiles one-charge Smeargle facts.
The raw-source counts and deferred two-charge union below describe the November 5
source-only checkpoint; they are not the current complete battle-catalog counts.

The factual/index layer of #115 is now implemented in `countercurrent/loadout_atlas.py`.
It combines typing and source reference stats with each exact Fast plus one/two
Charged Attack combination. It consumes move effects, energy, cadence and source
access flags. It never reads recommended equipment or ranks individual Pokémon.

The native full-team experiment/optimizer can consume the persisted pool through
the shared Python entry point or saved CLI. It still selects **complete ordered
three-member teams, exact equipment and tested policies** against the entire
declared opponent battery. A trait count is never substituted for battle utility.
Changing one member or moveset leaves other partners/equipment/order available
unless the request explicitly locks them.

## Commands

Create or incrementally refresh every source form for the current ruleset:

```bash
python -m countercurrent.loadout_atlas --db /tmp/countercurrent-atlas.sqlite3 build
python -m countercurrent.loadout_atlas --db /tmp/countercurrent-atlas.sqlite3 status
```

Select `--ruleset-id mega_great_1500_v1` (or another supported ruleset) before
`build`/`query` for a separate version. `build --max-new-forms 100` bounds new
work; repeat the command to resume. `--species` builds an explicitly partial
diagnostic index. Never present a partial diagnostic as global source coverage.

Query mechanics, including both species and equipment facts:

```bash
python -m countercurrent.loadout_atlas --db /tmp/countercurrent-atlas.sqlite3 query \
  --trait resists_water --trait guaranteed_opponent_attack_drop --charged-slots 2
```

Queries return stats/typing, exact equipment, typed stage magnitudes/chance,
fast-only energy cadence, conditional form/extra attacks, source access tags and
modelable build profiles. A query has no standalone viability score or automatic
safe-switch/closer label. Cursor pages require the same version and query hashes.
Missing forms and deferred factual rows remain visible, even with zero matches.

Run complete-team search using that pool:

```bash
python -m countercurrent.run_search --request examples/agent-open.json \
  --loadout-atlas /tmp/countercurrent-atlas.sqlite3 --budget broad \
  --output-dir /tmp/countercurrent-atlas-search-001
```

The index must contain every source form requested by the effective request.
A global request cannot silently fall back to a partial species pool. Existing
source-release/cup/team/one-buddy/one-Mega checks are preserved. Review requests,
explicit specimen build pools and synthetic automatic guided batteries retain
their existing paths; the first indexed entry point requires an explicit search
battery. Frozen downstream workflows keep the selected actual equipment.

`examples/atlas-team-search-hypothesis.json` is a tiny declared four-species smoke
example, not current meta or a recommended restriction on global discovery.

## Updates, integrity and storage

Versions include source, engine, CPM and ruleset fingerprints. Per-form partitions
also fingerprint the form, its selected-source move pools and all relevant move
definitions, plus related dynamic forms. On a reviewed source update, rerunning
`build` refreshes affected partitions and reuses unchanged ones. A new move is
enumerated automatically; changing a stage effect rebuilds every dependent form.
Queries/search refuse a missing or stale version rather than using old facts.

The `Exact moveset atlas` GitHub workflow materializes every source form for
ordinary and Mega Great League on relevant PRs and main updates, with separate
versioned caches and coverage-manifest artifacts. A reviewed pinned-source change
therefore triggers refresh automatically. It does not promote an unreviewed live
upstream snapshot; the existing monitor/review boundary remains intact. Other
supported rulesets use the same explicit CLI/API builder.

Schema 2 stores compressed factual rows and normalized integer-keyed trait links
in SQLite outside Git. Each completed form commits atomically. Payload, row-set
and source-count checks protect cache reuse; corrupt rows are preserved and
rejected. Unsupported schemas require a new file rather than destructive migration.
JSON query output is portable and deterministically ordered across restarts.

The pinned source has 1,752 forms and 1,012,601 Cartesian one/two-slot combinations.
Of these, 59,105 non-Smeargle combinations receive factual profiles. Smeargle's
953,496 union-pool combinations have a separate acquisition-review disposition;
they are not fabricated obtainable equipment. Every source form/count is in the
ledger, while `all_source_loadouts_have_factual_profiles` remains false. Factual
coverage and legal/modelable profiles are separate counts.

## Complete-team explanations and validation

Every experimental team row now includes `team_characteristics`: each exact
member's modeled starting stats and equipment, stage effects, shared weaknesses
and resistant backup routes. Conditional extra attacks stay separate from chosen
equipment. These facts describe the combined team; they do not add heuristic
points to its score. Scenario-specific synergy and tactical roles still need
full battle comparisons and independently reviewed evidence.

Tests cover inventory/pagination, restart/resume, selective source refresh,
move-dependent traits plus shared species stats, special-form dispositions,
corrupt caches, native/indexed score agreement, and an exhaustive hypothetical
144-team joint species/move/order space. The offline smoke exercises index build
and a saved CLI search. Phase-trace comparison also accepts the connected Mega
third-attack slot; this protocol correction grants no game-parity certification.

Remaining #115 work includes contextual role measurements, role-directed search
quality improvements, richer paired tactical counterfactuals, current public
opponent cohorts and independent game/human validation. Static facts and finite
policy battles do not prove optimal human play, every IV/partner combination or
live move obtainability. Existing independent ranking gates remain false.
