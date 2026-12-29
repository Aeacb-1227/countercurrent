# Read teams, opponents and hunts in one digest

From the repository root with Python 3.12, run

```sh
python -m countercurrent.cli report-summary
python -m countercurrent.cli report-summary --format json
```

Both renderers use the same inputs. The [JSON example](../examples/report-summary/digest.json)
includes all current baselines. The [original Markdown example](../examples/report-summary/digest.md)
predates Championship, Fighting and Jungle cups. Markdown is the default. Use `--json` as shorthand for
`--format json`. The existing `python -m countercurrent.report_summary`
entry point accepts the same options.
The defaults read the saved Great, Ultra and Master [Box baselines](../examples/box/baselines/)
including their Mega editions, Little Cup, the Great League Fantasy, Fighting,
Holiday, Jungle and Love cups, and Championship Cup (GL Mega), a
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
  Its inventory projections cover Great, Ultra and Master, including their Mega editions.
  Use its full report to check individual scans, moves, costs and form access.
- **Display** — `--top` limits each opponent table, the list of open hunts
  and the number of power-up groups independently. It defaults to five.
  Omit `--output` for standard output. With `--output` or `-o`, choose a
  fresh file in an existing directory. Existing files are never overwritten.

## JSON and Python interfaces

The JSON object has `schema_version` 1 and three sections.

| Section | Contents |
| --- | --- |
| `baselines` | Ordered array with format, optional cup, team IDs, weighted W/L/T, score, adverse starts, recoveries and search coverage |
| `season` | Battle totals, incomplete lineups, unresolved count, and the most frequent opponent species and leads with shares and records |
| `trades` | Scan and target totals, saved priority ranks, acquisition options, score gains and grouped power-up candidates |

The season covers exactly the supplied log or summary. Pass one season's
data to report on it. Rates and shares are fractions. An empty season has
a null win rate. Upgrade gains are percentage points. A null gain means
the first available team. The `sample` flags on season and trades are
independent. No timestamp, input path or scan ID is added.

For both outputs from a single read, pass parsed JSON objects to
`build_summary` and reuse the result.

```python
from countercurrent.report_summary import build_summary, render_json, render_markdown

summary = build_summary(box_reports, battle_stats, trade_report, top=5)
markdown_text = render_markdown(summary)
json_text = render_json(summary)
```

Both renderers use deterministic ordering and a final newline. JSON uses
sorted object keys and retains numeric values. Markdown rounds rates for
display. The compatibility function `markdown(box_reports, battle_stats,
trade_report)` still returns text.

Run `python -m pytest -q tests/test_report_summary*.py` for the digest tests
or `python -m pytest -q` for the repository suite with pytest installed.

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
