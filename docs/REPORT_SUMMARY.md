# Read teams, opponents and hunts in one digest

From the repository root with Python 3.12, run

```sh
python -m countercurrent.report_summary
```

The [example digest](../examples/report-summary/digest.md) shows the result.
The defaults read the saved Great, Ultra and Master [Box baselines](../examples/box/baselines/)
including their Mega editions, Little Cup, and the Great League Fantasy,
Holiday and Love cups, a
[fictional six-battle summary](../examples/report-summary/battle-summary.json)
and [priorities from fictional scans](../examples/trade-list/trade-list.json).
Each example section keeps its own label if you replace only one input.

The saved-report path reads local JSON with the Python standard library.
It doesn't load the simulator, open battle caches, call the network, search
teams or rescan an inventory. It describes the input snapshots, even after
a rules or roster change.

## Use your own results

Keep private inputs and outputs outside the checkout. With an existing
[battle summary](BATTLE_LOG.md) and [trade list](TRADE_LIST.md), run

```sh
python -m countercurrent.report_summary \
  --battle-summary ../private/battle-summary.json \
  --trade-list ../private/priorities-01/trade-list.json \
  --top 3 --output ../private/digest-01.md
```

- **Teams** — Use `--baselines-dir ../private/baselines` for a directory of
  Box baseline JSONs, or repeat `--baseline PATH` for individual files.
  Either choice replaces the default set. Supply one `box` report per
  format and cup. The separate `meta` screens serve a different purpose.
- **Opponents** — Use the JSON printed by `battle_log`. Its optional
  `--meta-out` file contains opponent teams for Box and lacks battle results.
  To create the summary once, run

  ```sh
  python -m countercurrent.battle_log ../private/battles.txt > ../private/battle-summary.json
  ```

  Alternatively, substitute `--battle-log ../private/battles.txt` for
  `--battle-summary`. This reads the shorthand directly and loads the local
  species catalog to resolve names. It never simulates a battle.
- **Hunts** — Pass the version 1 `trade-list.json` from the priority generator.
  Its inventory projections cover Great and Master, including their Mega editions.
  Use its full report to check individual scans, moves, costs and form access.
- **Display** — `--top` limits each opponent table, the list of open hunts
  and the number of power-up groups independently. It defaults to five.
  Omit `--output` for standard output. With `--output` or `-o`, choose a
  fresh file in an existing directory. Existing files are never overwritten.

## Interpret the numbers

**Best saved Box teams.** Each row keeps the three slots in battle order.
The [Box query](BOX.md) selects the best saved order on that format's
own weighted panel. A tie earns half a win. Recoveries show wins out of
adverse starts, both weighted. A dash means no adverse starts. Compare
saved and tested counts to spot older files that kept only a shortlist.
Modeled teams do not demonstrate ownership or predict a ladder win rate.

**Observed opponents.** Shares divide sightings by all logged battles.
Each species counts at most once per battle. An incomplete lineup can
still contribute a known lead or species. Records show your wins, losses
and ties. Win rates count only wins in the numerator and include ties
in the denominator. The digest omits unresolved labels, ratings, notes,
your logged teams and scan identifiers. The aggregate results can still
reveal information about your play and collection.

**Hunt and trade priorities.** Ranks come from the full priority list,
so gaps are expected. The table keeps missing, over-cap and replaceable
targets. Request options follow the saved form and trade restrictions.
A gain is the improvement in percentage points on the trade report's own
panel. For example, Melmetal's GL gain uses the hunt report's meta screen.
“First team” means there was no initial team
to compare, while “unchanged” means the saved gain was zero. Forms grouped
under one power-up candidate share a scan. Check competing uses before
investing in that copy.
