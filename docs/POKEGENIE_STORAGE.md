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
- The selected kit is compared with the same-form reference. A meaningful
  win leaves more than 3 HP, at least 8 energy, or a shield. A functional
  copy preserves the reference's meaningful wins and shows a meaningful
  win under both seeds for at least one opponent and shield setting.
  Seed-sensitive gains without a tested replacement remain review holds.
- The resolver picks a main copy and adds a second for a functional role
  in another league, an evolution or cup role, or repeatable meaningful
  wins unavailable to the main. Extra wins from arbitrary alternate kits
  do not require another copy. A possible third role stays in review until
  its coverage can be resolved within the two slots.
- For equivalent fights in a league, the order is higher exported
  Poké Genie Rank %, higher reconciled current level and standard XL
  investment, then current CP closest to 1500 in Great or 2500 in Ultra.
  Open-league function gets first consideration for the main slot.
  A second copy needs a distinct form/league role or repeatable matchup gain.
  Before a transfer is reported, the analyzer records the actual replacement
  for each functional role. The audit checks exported Great, Ultra and Little
  ranks regardless of the cup that supplied the replacement. It holds any
  proposed transfer with a higher rank than an assigned copy or with no
  equally ranked retained copy in a league where the export supplies a rank.
- The final transfer check requires a retained copy of the same species form
  in each relevant league. Its fights may be equivalent or better, provided
  it covers the candidate's useful results. Different leagues can use
  different retained copies.
  Copies that need a replacement built first stay as keeps. Hundos and nundos
  receive a keep without a league assignment. XL figures use the standard
  power-up schedule and exclude discounts.
- Use `--format grouped` for the complete source-verified keep or transfer
  list. It shows the exported Great, Ultra and Little ranks for each copy.
  A dash means Poké Genie supplied no rank. Keep this report outside the
  repository.
- Use `--ignore-master` to exclude Master League from the fight evidence.
  Use `--format compact` for counts and the transfer list.
- The selector uses the batch tag, dex, current CP/HP and in-game IV buckets.
  When two rows collide on a selector and their actions differ, the report
  withholds the direct search and supplies an optional manual transfer group.
  In-game counts and individual identities still matter for similar copies.

The cache keeps completed exact comparisons and selected-kit win margins
across runs and invalidates them
when dependencies change. It contains specimen-related calculations and belongs
with the private export. Cold runtime depends on unique exact builds, not just
row count. The report stores shared build profiles once for repeated exact scans.


## Practical breakpoint and bulkpoint report

Run the storage command with `--format points` and a private `--cache`
database. Great and Ultra stages need to reach 80% of the cap. Little uses
first stages that can evolve. Master stays outside this report. Use the
exported rank columns for display and the exported stat-product columns for
the old letters.

The report compares each stage with a reference independent of ownership.
It enumerates legal IVs to build a shortlist of stat-product, attack and
bulk extremes, published spreads and eight attack-band representatives.
It selects the lowest weighted neutral-stage point loss from that shortlist.
No single spread necessarily reaches every attack, bulk and CMP threshold.

The static sweep uses fast and charged moves from legal ranked and panel kits,
and multiple builds of each opponent in the panel and usage union. The duel
spot checks use up to two opponents, three equal-shield starts and two seeds.
Grades use the weighted share of missed point opportunities. CMP and duel
points count twice, and correlated opponent spreads share their species'
weight. S has zero misses. A, B and C
cover up to 2%, 8% and 20% respectively. Higher shares are D. These exposure
weights are sample weights. Actual ladder encounter rates can differ.

Transfers compare physical copies directly across every modeled stage and
league and require coverage of each practical point. Unresolved mechanics,
unmatched damage advantages and more-invested copies can block a transfer.
