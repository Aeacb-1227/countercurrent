# Poké Genie storage analyzer

Run this offline from the Countercurrent checkout with Python 3.12 or newer.
Keep the export, private tag map and report outside the public checkout. A path
inside another Git checkout must be ignored by that checkout. The analyzer
reads local files and writes its report atomically.

```bash
python -m countercurrent.pokegenie_storage \
  --input /your/private/pokegenie.csv \
  --output /your/private/storage-report.json \
  --batch-tag Bozo --as-of 2026-12-08
```

Use one exported row per physical copy and put exactly that batch under the
in-game batch tag. An omitted `--tags` means no copy already has a league
tag. For later batches, pass a private JSON object keyed by CSV Index, such as
`{"44":["Great League"]}`. Poké Genie's league names and ranking columns do
not specify the scanned identity or its in-game tags.

## Matchup inputs

Pass a dated opponent panel list with `--panels`. Each entry has a unique
`name`, `source`, inclusive `observed_from` and `observed_through` dates,
and exact `opponents`. Use one supported `ruleset_id` from
`countercurrent.rulesets`, or a `cup_file` in Countercurrent's cup schema.
Each opponent specifies `species_id`, `level`, `ivs` in Attack, Defense,
Stamina order, `fast_move`, and the array `charged_moves`. For example,
this is a synthetic Ultra League input for checking the workflow.

```json
[
  {
    "name": "Ultra fixture",
    "source": "Synthetic example",
    "observed_from": "2026-12-01",
    "observed_through": "2026-12-01",
    "ruleset_id": "ordinary_ultra_2500_v1",
    "opponents": [
      {
        "species_id": "giratina_altered",
        "level": 24,
        "ivs": [0, 12, 15],
        "fast_move": "SHADOW_CLAW",
        "charged_moves": ["DRAGON_CLAW", "SHADOW_SNEAK"]
      }
    ]
  }
]
```

`--bundled-great-panel` adds Countercurrent's frozen November 24 PvPoke
Open Great League research panel. Its exact opponent IVs are stat-product
references. The panel came from a ranking snapshot. For an analysis of live
play, supply appropriately scoped, dated opponent evidence. Opponent moves,
levels and IVs must be explicit, including any hypotheses. The default battle
data apply Countercurrent's Daydream Destinations overlay. Select
`--season pinned` to reproduce comparisons against the base catalog.

## Reading the report

- Each input row has exactly one action. Keep includes a recommended league
  tag for a selected tested slot, or `PvP Review` when the copy is protected
  or needs more evidence. That review label is a holding tag.
- The report includes the scanned identity and exact CP/HP-compatible level
  range, projected form/league builds and relative stat product. The stat
  product reference exhausts all possible IV triples under the given cap and
  level limit. Acquisition floors for individual IVs, Elite TM access, and
  the live scaling of capped Mega formats need separate evidence.
- Matchup evidence compares the specimen against the same-form stat-product
  reference under identical opponents, moves, equal shield counts from zero
  through two, and two fixed seeds. It reports wins lost to IV changes and
  differences in Fast Attack damage, survival thresholds, and CMP. Each
  moveset is tested over the full panel. These fixed-policy duels establish
  conditional outcomes. The Master League tag additionally requires at
  least 14 in each IV. Unmodeled form mechanics appear as unresolved cells.
- The first tested slot favors a qualifying S-rank build at 99.5% stat
  product or higher. A second qualifying copy must add tested wins in a
  shared panel. When tested win coverage is identical, Great League CP 1500
  comes first, then 1499 and 1498. Slots are per evolved target and league.
- Hundos and nundos always stay. A confirmed CP-ineligible protected copy
  with an existing league tag gets one named untag action. The report lists
  any further affected tags. Transfer recommendations require a retained
  equivalent with the same exact IVs, scanned CP/HP, level possibilities,
  acquisition markers, gender and recorded equipment. Cases with unresolved
  projections or distinct spreads are held for review. Actual keeps can
  exceed two, including when there are several absolute keeps or coverage
  is insufficient to rule out a copy. This release does not certify any
  species hopeless across all existing cups.
- Searches use the batch tag, dex number, current CP and HP, and the
  game's stat-specific IV buckets. If the same selector would match
  conflicting actions or league tags, its rows are withheld from direct
  searches. For withheld transfers, the report provides an optional manual
  review tag and its grouped search. Apply that tag only to individually
  identified transfer rows. Identical-looking copies require an in-game
  count check. A filter match alone cannot resolve a collision.

Stat references and repeated battle cells are reused within a run. With
`--cache /your/private/storage.sqlite`, completed matchup comparisons survive
interruptions and are reused across batches with identical build, opponent and
engine dependencies. Keep that cache private because it includes specimen
builds. Fresh simulation work grows with the number of unique builds and the
sizes of the supplied opponent panels.
