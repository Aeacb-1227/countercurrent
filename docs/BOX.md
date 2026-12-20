# Which team fits my box?

From the repository root, choose a format. Read the first entry of
`baseline` for the highest scoring lead and two teammates in order.
Use `--top 1` for a shorter report. The links open the refreshed box reports.

| Format | Command | Legal orders | Opposing orders |
| --- | --- | ---: | ---: |
| [Great](../examples/box/baselines/great.json) | `python -m countercurrent.box great` | 60 | 14 |
| [Great Mega](../examples/box/baselines/great-mega.json) | `python -m countercurrent.box great-mega` | 120 | 26 |
| [Master](../examples/box/baselines/master.json) | `python -m countercurrent.box master` | 60 | 14 |
| [Master Mega](../examples/box/baselines/master-mega.json) | `python -m countercurrent.box master-mega` | 96 | 41 |

**These are modeled starting pools.** The [roster](../examples/box/roster.json)
uses five forms rated comfortable or higher in the [Great familiarity file](../data/reference/owner_great_league_familiarity.json)
and forms from [David's Master sessions](../data/battle_logs/2026-12-01-owner-mega-master.txt)
and [prior comparisons](SEASON29_MEGA_MASTER_ROSTER_RESULTS.md).
Sableye Mega and ordinary Metagross are planning assumptions. Familiarity
and past use do not establish ownership, equipment or current readiness.
For a ready-only audit use [ready collection](READY_COLLECTION.md).

## Search the sample without ownership constraints

```sh
python -m countercurrent.box great --mode meta
python -m countercurrent.box master-mega --mode meta --meta ../sample.json
python -m countercurrent.box great --mode meta --meta examples/box/mixed.json --orders-per-lead 0
python -m countercurrent.box great --mode box --meta examples/box/mixed.json --box ../my-box.json
```

Box mode searches every legal order of the supplied builds. Meta mode
ignores ownership and takes every distinct equipped build in the sample
as a candidate. The report's `box` field lists that pool. Every eligible
lead gets up to six randomly sampled legal ordered backlines without
replacement (seed 0). The saved screens cover
[Great](../examples/box/meta/great.json),
[Great Mega](../examples/box/meta/great-mega.json),
[Master](../examples/box/meta/master.json) and
[Master Mega](../examples/box/meta/master-mega.json).
These are best tested teams. Use `--orders-per-lead 0` for all orders
within the sample. With n distinct species that can cost up to
n × (n−1) × (n−2) battles per opponent. Use box mode for trades.

### Mix usage and observed teams

The [mixed example](../examples/box/mixed.json) is synthetic. Supply
`format`, a `usage` object mapping exact form IDs to positive numeric
weights, and a `teams` array of observed orders in the format below.
Either source can stand alone. Put both on the same scale. In the example
usage totals 5 and observed teams total 5, so each contributes half.
The runner converts decimal weights to common integer units, giving
20 weighted units here. Counts in reports are weighted units.

Usage alone cannot identify teammates. Each usage entry leads one
synthetic line with its declared weight. Sort by decreasing usage then
ID, wrap around and take the first legal pair following the lead.
Supply enough usage forms for a legal trio for each lead. The
`synthetic_lines` count precedes merging identical orders. Use
observations alone to avoid inferred partners. Both modes use the
same panel, so their scores can be compared on identical inputs.

### Reading recoveries

The primary score counts every full battle win, including comebacks.
A lead loss means either our lead alone fainted before any voluntary
switch, or our lead lost an isolated one-shield duel under both
charged-move priority tie outcomes. The latter is a matchup proxy
that captures escapes by switching. It uses typed pressure on both
sides with seed 0. An actual opening knockout and a bad matchup
in the same battle count once. `opening_knockouts` and
`opening_recoveries` isolate the actual first case.

`recovery_wins` counts full wins from those adverse starts.
`recovery_rate` divides by `lead_losses` and is null without exposure.
For equal overall scores, more weighted recoveries rank first, followed
by more actual opening recoveries and then candidate order. A single
lucky escape cannot outrank a stronger overall result.

## Change the question

Copy the roster outside Git once and edit it there. Each league array is
shared with its Mega Edition. The corresponding `-mega` array adds options.
Use exact catalog IDs or replace any ID with a build like
`{"species_id":"palkia_origin","fast_move":"DRAGON_BREATH","charged_moves":["AQUA_TAIL","SPACIAL_REND"],"ivs":[15,15,15],"level":50}`.
Include several builds of the same species to compare equipment jointly
with order. Only one can enter a trio. Keep private inputs and saved
reports outside Git because the report includes the resolved box.

```sh
python -m countercurrent.box great --box ../my-box.json --meta ../new.json --output ../result.json
python -m countercurrent.box master-mega --trade kyogre_primal --top 1
python -m countercurrent.box great --add '{"species_id":"jumpluff","fast_move":"FAIRY_WIND","charged_moves":["ENERGY_BALL","ACROBATICS"]}'
python -m countercurrent.box great --cup data/cups/2026-go-laic.json --box examples/box/laic-box.json --meta examples/box/laic.json
```

`--trade` and `--add` model gaining one option while keeping the box.
They do not model the cost, outgoing specimen or trade IV distribution.
`with_addition` forces the option, `expanded_best` allows it, and
`delta_pp` measures the improvement in percentage points over the
original best on the same opponents. Zero includes ties. An already
present build adds no orders. For an addition missing a reference kit,
the first catalog combination is a probe flagged by `kit_warning`.
Specify equipment before making a spending decision.

Supply a nonempty JSON array of lead-first teams, for example
`[{"team":["altaria","melmetal","cramorant"],"weight":2}]`.
Members accept the same IDs or builds. Positive integer weights default
to one. Duplicate identical orders add weight. Count CSVs use
`species_ids,count` with slash-separated IDs as in
[the Master sample](../data/meta/2026-11-19-ml-teams.csv).
Filter to the intended population first. Raw trainer notes and ambiguous
names need conversion to exact IDs. Invalid opponents stop the screen.
For specialty cups provide a matching CupSpec and a dedicated panel.
Cup species exclusions are listed, level violations stop the run.
The LAIC example is a synthetic smoke test. Only rules represented by
the cup filter and underlying battle format apply.

## Evidence and speed

The [Great Mega battery](../examples/daydream-mega-marowak/battery.json)
supplies all 26 weighted stress lines. Ordinary Great uses the first
14 without Megas. Master combines counts across sources in the November
19 CSV by ordered IDs, sorted by descending count with first occurrence
breaking ties. Ordinary Master uses all 14 non-Mega lines (only 18 draws).
Mega uses the first 14 plus every twentieth starting at rank 15.
These small historical panels favor particular opponents. Replace them
with representative data before generalizing.

Great kit priority is the Daydream battery, November 6 opponent kits,
then the Daydream open panel. Master uses archived d02018e rankings,
with the fourth Mega+ move represented through Mega level 4.
Missing stats use engine references (normally level 50 perfect IVs
in Master). The Daydream overlay, source release checks, CP limits,
one boosted buddy and one Mega where allowed apply. Capped Mega
scaling remains hypothetical. No live eligibility check runs.

Each legal order plays each distinct opponent once with seed zero,
first replacement on our side, the policies in the report and a
900-turn limit. Unresolved cells stop scoring. Score is weighted
wins plus half ties divided by total weight. This fixed-policy screen estimates neither ladder win rate nor
global optimality across strategies, moves or IVs.

The first run builds a private SQLite panel and battle cache at
`../countercurrent-private/box.sqlite3`. Use `--cache` for another
outside-repo path. Reports are snapshots, independent of that cache.
Engine, catalog, CPM, format or cup changes isolate cached results.
Panel inputs and kits identify resolved panels. Reweighting reuses
battles between unchanged builds. Adding a form only needs new matchups
on a warm cache. Cold work grows with legal orders times distinct foes.
Hits and misses go to stderr. Preserve a rejected cache and choose a new
path. Regenerate public reports after relevant changes with

```sh
for f in great great-mega master master-mega; do
  python -m countercurrent.box "$f" --mode meta --output "examples/box/meta/$f.json" || exit 1
  python -m countercurrent.box "$f" --output "examples/box/baselines/$f.json" || exit 1
done
python -m unittest discover -s tests -p test_box.py
```
