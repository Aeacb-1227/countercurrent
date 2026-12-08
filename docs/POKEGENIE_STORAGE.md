# Poké Genie storage analyzer

1. Export the Poké Genie batch to a private folder outside the Countercurrent
   checkout. Give exactly that batch one in-game tag, for example `Bozo`.
2. From the Countercurrent checkout, run the command below with Python 3.12 or
   newer. Set the cutoff date to the day you want to analyze.
3. Open the JSON report. Each entry in `rows` has the Poké Genie Index,
   current CP and IVs, one action, its league tag, and a short reason.
   `build_profile` points to that copy's exact projections and matchup details.
   `in_game_searches` groups selectors by action and tag.

```bash
python -m countercurrent.pokegenie_storage \
  --input /your/private/pokegenie.csv \
  --output /your/private/storage-report.json \
  --cache /your/private/storage.sqlite \
  --batch-tag Bozo --as-of 2026-12-08 --workers 3
```

Exports, tag maps, reports and optional caches stay outside the public checkout.
A location inside another Git checkout must be ignored by that checkout. The
report is written atomically. A path passed to `--tags` supplies league tags
already applied to specific CSV indices, such as
`{"44":["Great League"],"18":["Little League"]}`. Omit it if none are tagged.

## What the panels cover

The default uses the reviewed Daydream Destinations battle catalog alongside
the existing Season 29 studies. Panel provenance in the report provides exact
opponent builds, evidence dates, source paths, and the inference basis.

- Mega Great League uses the December 4 usage snapshot to select opponents
  with exact study kits and calculated reference IVs. Open Great uses those
  sources and Season 29 stress kits restricted to ordinary forms.
- Ultra uses compatible cross-format study builds at its own cap. Open and
  Mega Master reuse November 19 Mega Master evidence and source-declared kits,
  replayed with Season 29 mechanics. These are matchup hypotheses for the
  target leagues. The repository evidence does not establish current
  format-matched Ultra or open Master usage.
- The compiled rulesets, reviewed LAIC cup, and named source cups with usable
  cap/filter data receive compatible opponent pools. Little Cup uses the
  historical preparation scenarios. Source cup filters do not verify
  in-app legality, Catch Cup dates or every special cup restriction.
- Default panels use ordinary opponent mechanics for bulk runtime. Use
  `--include-dynamic-opponents` to include eligible dynamic forms such as
  Mimikyu and Cramorant. Unsupported special attacks remain outside default
  opponent selection. Unresolved focal mechanics stay visible in the report.

Use `--panels /your/private/panels.json` to add exact matchup evidence.
`--custom-panels-only` uses just that file. Each panel object specifies
`name`, `source`, `observed_from`, `observed_through`, a supported
`ruleset_id` or `cup_file`, and an `opponents` list. Each opponent
specifies `species_id`, `level`, three `ivs` in Attack, Defense, Stamina order,
`fast_move`, and `charged_moves`. Opponent loadouts and level/CP
eligibility are validated. The `pinned` season option uses the base catalog.

## How a decision is made

- Exact IV, CP, HP, and reconciled level ranges drive projections. Poké Genie's
  league-name columns can describe evolved forms and play no role in scanned
  identity. The analyzer checks known reachable forms at each relevant cap.
- Each source-declared moveset is screened over the panel with equal shields
  from zero through two and two fixed seeds. The same-form stat-product
  reference uses the same loadout and opponent. The report shows Fast Attack
  damage and survival threshold changes, CMP, and reference wins or draws
  converted to losses. The Master tag requires at least 14 in every IV as
  well as results. A finite fixed-policy panel does not establish all possible
  matchups or full-team viability.
- The resolver selects a main physical copy for a scanned form. It favors a
  qualifying S-rank build at 99.5% or more of stat product when it covers the
  same scopes. A secondary needs additional tested wins. For an equal gain,
  a differently built copy beats a second S-rank in the same scope. The
  CP tiebreak is 1500, then 1499 or 1498, in Great League and 2500, then
  2499 or 2498, in Ultra League, for identical tested win coverage.
- A distinct-IV transfer needs retained copies to cover every tested winning
  or drawn matchup without missing scope or unresolved outcomes. The best available copy stays when all-format
  exclusion is unproven. Absent battle loadouts across all reachable forms can
  establish exclusion in the pinned catalog. A panel that produces no wins
  cannot establish that on its own. Absolutes and unresolved coverage can
  exceed the two selected slots.
- Hundos, nundos and S-rank copies stay. S-rank includes projected stat
  product at or above 99.5% and any Poké Genie Stat Product percentage at
  or above 99.5% in the Great, Ultra or Little League columns. An applicable protected-copy untag refers to the
  named league and leaves the copy in storage. Rows held for incomplete
  evidence use the `PvP Review` holding tag and state the reason.
- The selector uses the batch tag, dex, current CP/HP and in-game IV buckets.
  When two rows collide on a selector and their actions differ, the report
  withholds the direct search and supplies an optional manual transfer group.
  In-game counts and individual identities still matter for similar copies.

The cache keeps completed exact comparisons across runs and invalidates them
when dependencies change. It contains specimen-related calculations and belongs
with the private export. Cold runtime depends on unique exact builds, not just
row count. The report stores shared build profiles once for repeated exact scans.
