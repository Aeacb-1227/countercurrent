# Which team fits my box?

From the repository root, choose a format. Read the first entry of
`baseline` for the highest scoring lead and two teammates in order.
Use `--top 1` for a shorter report. The links open the refreshed box reports.

| Format | Command | Legal orders | Opposing orders |
| --- | --- | ---: | ---: |
| [Great](../examples/box/baselines/great.json) | `python -m countercurrent.box great` | 60 | 14 |
| [Great Mega](../examples/box/baselines/great-mega.json) | `python -m countercurrent.box great-mega` | 120 | 26 |
| [Ultra](../examples/box/baselines/ultra.json) | `python -m countercurrent.box ultra` | 60 | 15 |
| [Ultra Mega](../examples/box/baselines/ultra-mega.json) | `python -m countercurrent.box ultra-mega` | 120 | 16 |
| [Master](../examples/box/baselines/master.json) | `python -m countercurrent.box master` | 60 | 14 |
| [Master Mega](../examples/box/baselines/master-mega.json) | `python -m countercurrent.box master-mega` | 96 | 41 |

**These are modeled starting pools.** The [roster](../examples/box/roster.json)
uses five forms rated comfortable or higher in the [Great familiarity file](../data/reference/owner_great_league_familiarity.json)
and forms from [David's Master sessions](../data/battle_logs/2026-12-01-owner-mega-master.txt)
and [prior comparisons](SEASON29_MEGA_MASTER_ROSTER_RESULTS.md).
Sableye Mega and ordinary Metagross are planning assumptions. Familiarity
and past use do not establish ownership, equipment or current readiness.
For a ready-only audit use [ready collection](READY_COLLECTION.md).

## Find every saved league and cup

```sh
python -m countercurrent.box status
python -m countercurrent.box summary --json
```

Both commands read the public report directories without starting the
simulator or touching SQLite. Each row shows the format, mode, top team
in battle order and weighted score. The next line is the command to
regenerate that public report from the repository root. Running it
replaces the named JSON file. The JSON view also gives paths and order
counts. A missing or invalid report still gets a regeneration command
when its format is registered. An unregistered custom file has no
known regeneration command. A shortlist covers only the available rows.

Status describes saved snapshots. It does not verify freshness or
compare engine versions. Compare teams on a shared panel. A higher box
score than meta is possible because their candidates and budgets differ.

## Ultra League and Ultra League Mega Edition

```sh
python -m countercurrent.box query ultra
python -m countercurrent.box query ultra-mega --mode meta --rank recovery
python -m countercurrent.box ultra --box ../my-box.json --meta ../ultra-teams.json
python -m countercurrent.box ultra-mega --add steelix_mega --top 1
```

Both formats cap battle CP at 2,500. Ordinary Ultra excludes Megas.
Mega Edition permits at most one. The `ultra` roster applies to both
and `ultra-mega` adds Mega Edition options. These public builds are
planning examples. No verified Ultra inventory was available. The five
ordinary species have positive Great League familiarity ratings.
Swampert Mega is a hypothetical addition. Replace them with your
private equipped builds and IVs for an owned-box comparison.

The [ordinary panel](../examples/box/ultra.json) and
[Mega panel](../examples/box/ultra-mega.json) are synthetic practice
teams. Weights emphasize selected matchups against Water, Steel,
Dragon and Fairy cores. They do not measure ladder frequency.
[Ultra kits](../examples/box/ultra-kits.json) freeze 20 move choices
from the existing Great and Master references, preferring Great on
overlap. Ultra stats come from the pinned 2,500 CP model. Supply a
build object for missing kits or to compare other equipment. Mixed
input files use `ultra` or `ultra-mega` as the format. The
[trade-list inventory planner](TRADE_LIST.md) scores Great, Ultra and
Master, including their Mega editions.

## Read a saved report in milliseconds

```sh
python -m countercurrent.box query great
python -m countercurrent.box query master-mega --lead palkia_origin
python -m countercurrent.box query great --core azumarill talonflame --top 3
python -m countercurrent.box query holiday --mode meta --rank safe-swap
python -m countercurrent.box query master --rank closer
python -m countercurrent.box query great-mega --rank recovery --min-losses 50
python -m countercurrent.box query --report ../result.json --core clodsire
```

The command reads one JSON file without loading the engine, opening
SQLite or simulating battles. The default is the box report. Use
`--mode meta` for the separate sample-only search. Reports describe the
saved panel and engine version, even after a game update. A missing file
is an error. No matching order gives an empty `results` array.

Use exact IDs. `--lead` requires slot one. `--core` requires all supplied
forms anywhere. Combine both filters before ranking. Best returns one
order by default. Other rankings return up to five. Change either with
`--top`.

- Safe-swap and closer group by the second and third slots respectively.
  Each species gets the mean team score across its matching orders, an
  order count and its best example. These are position proxies. A battle
  can use a different first switch or finish with a different Pokémon.
- Recovery sorts by recovery rate, then weighted recovery wins and the
  usual team ranking. `--min-losses` sets a minimum weighted exposure
  (default 1). Check the denominator before favoring a perfect rate.

The saved `order_index` maps three zero-based build positions in `box`
to the weighted counts named by `index_fields`. It covers every tested
baseline order even if the displayed shortlist was truncated. In a
trade report this is the original box. The acquisition comparison stays
in `with_addition`. Older reports without an index can answer from their
shortlist only. Check `complete` and `saved_orders` for coverage.
Complete means all tested orders were saved, regardless of search budget.

## Little and specialty cups

For an instant answer, use `query` with the saved name. Running the name
without `query` starts a new screen. Both query modes read local JSON
without network access, the battle engine or a database.

| Preset | Rules | Box report | Meta report |
| --- | --- | --- | --- |
| [little](../examples/box/cups/little.json) | 500 CP, unevolved and can evolve | [Box](../examples/box/baselines/little.json) | [Meta](../examples/box/meta/little.json) |
| [love](../examples/box/cups/love.json) | 1,500 CP, archived red and pink list | [Box](../examples/box/baselines/love.json) | [Meta](../examples/box/meta/love.json) |
| [fantasy](../examples/box/cups/fantasy.json) | 1,500 CP, Steel, Dragon or Fairy | [Box](../examples/box/baselines/fantasy.json) | [Meta](../examples/box/meta/fantasy.json) |
| [holiday](../examples/box/cups/holiday.json) | 1,500 CP, six eligible types | [Box](../examples/box/baselines/holiday.json) | [Meta](../examples/box/meta/holiday.json) |
| [fighting](../examples/box/cups/fighting.json) | 1,500 CP, Fighting and three forbidden types | [Box](../examples/box/baselines/fighting.json) | [Meta](../examples/box/meta/fighting.json) |
| [jungle](../examples/box/cups/jungle.json) | 1,500 CP, eight eligible types | [Box](../examples/box/baselines/jungle.json) | [Meta](../examples/box/meta/jungle.json) |
| [championship](../examples/box/cups/championship.json) | 1,500 CP, Megas allowed, official type and species bans | [Box](../examples/box/baselines/championship.json) | [Meta](../examples/box/meta/championship.json) |

```sh
python -m countercurrent.box query little --lead bronzor
python -m countercurrent.box query fantasy --mode meta --rank recovery
python -m countercurrent.box query love --core talonflame clefable
python -m countercurrent.box status
python -m countercurrent.box little --box ../my-box.json --output ../my-little.json
python -m countercurrent.box query --report ../my-little.json
```

Box mode tests every legal order from the modeled roster. Supply a private
roster with a `little` array for Little or a `great` array for Great League
cups. Championship also accepts a supplemental `great-mega` array. These
keys identify the underlying format in mixed samples. Meta mode samples six backlines per lead.
These practice panels measure performance on hypothetical opponents.
They do not establish ownership, current eligibility or ladder usage.

- **Little** preserves all 12 lines, weights and equipment from the
  [preparation study](../examples/little-cup-preparation.json).
  The pinned Little filter excludes Shuckle, Smeargle and Meltan.
  The first-stage rule excludes evolved forms. Level 50 is the maximum.
  The battles use the runner's Daydream overlay.
- **Love** uses the 159 distinct IDs from the [February 2025 PvPoke
  list](https://github.com/pvpoke/pvpoke/blob/471fcec252d8e3c279d32430d25ce34627c11925/src/data/gamemaster.json)
  after normalizing Mr. Mime, Mime Jr. and two legacy XL aliases.
  The pinned catalog lacks a color field. This conservative snapshot
  may omit newer forms. Only explicitly listed Shadow forms enter.
- **Fantasy** uses the pinned PvPoke Fantasy filter. A single eligible
  type suffices. All four cups exclude Megas.
- The [Love](../examples/box/love.json) and [Fantasy](../examples/box/fantasy.json)
  panels each rotate 12 leads. The first four lines have weight three,
  the next four weight two and the rest weight one. The practice kits
  favor existing Great then Master references with explicit Love builds
  for Alomomola, Ariados, Electrode, Magcargo and Seaking.

### Season 29 Fighting, Jungle, and Championship Cup

```sh
python -m countercurrent.box query fighting
python -m countercurrent.box query jungle --mode meta
python -m countercurrent.box query championship
```

The [official Daydream Destinations announcement](https://pokemongo.com/en/news/go-battle-league-daydream-destinations)
gives the rules for these Great League cups. Fighting runs January 5–12,
2027 and Jungle January 12–19. The schedule calls the February 9–23
rotation the 2027 GO EUIC Cup and lists its rules under 2027 GO
Championships Series Cup. The Championship preset includes the 16
published species bans and their catalog variants, including Alolan
Grimer, both Minior forms, Mega Sableye, and Mega Malamar. It allows
at most one eligible Mega per team. A forbidden secondary type
disqualifies a Pokémon even if its other type is allowed.

The saved screens use small modeled rosters and hand-built weighted
opponent lines with exact catalog movesets. The weights are scenario
weights. No observed usage or player inventory was used.

### Holiday Cup and future specialty baselines

```sh
python -m countercurrent.box holiday
python -m countercurrent.box holiday --mode meta
python -m countercurrent.box holiday --box ../my-box.json --meta ../holiday-teams.json
```

Read the [box report](../examples/box/baselines/holiday.json) or
[meta report](../examples/box/meta/holiday.json). The
[Holiday preset](../examples/box/cups/holiday.json) applies the
[Daydream Destinations rules](https://pokemongo.com/en/news/go-battle-league-daydream-destinations)
at 1,500 CP. At least one type must be Normal, Grass, Electric, Flying,
Ice or Ghost. The pinned GO Battle League filter and release checks
apply, Megas are excluded and Shadows are allowed. The pinned catalog
lacks a dedicated Holiday filter. The Great League announcement lists
no additional species bans. Restrictions specific to 500 CP do not apply.

The [16 weighted lines](../examples/box/holiday.json) are constructed
practice opponents spanning common leads, dual types, anti-Flying
coverage and Ghost matchups. Weights emphasize repeated stress cases.
They are hypotheses, with no claim of measured usage.
The [five modeled options](../examples/box/holiday-box.json) are eligible
forms rated comfortable or better in the familiarity file. Use an exact
private Great League array to check actual availability.

To register another preset, add a CupSpec in `examples/box/cups/NAME.json`
whose `cup_id` matches NAME. Use a unique lowercase name. Add
`examples/box/NAME.json` for opponents and `examples/box/NAME-box.json`
for the default league roster. An optional
`examples/box/NAME-kits.json` array can provide preset-specific builds
keyed by their `species_id`. Use the underlying format in mixed
samples. The runner discovers presets by filename. Each `allow_types`
rule requires at least one matching type. Existing species, type and
tag bans still apply. Run both commands in the regeneration loop with
NAME to make the reports available to query. For a one-off cup continue
using `--cup` and `--meta` with the underlying league.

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
[Ultra](../examples/box/meta/ultra.json),
[Ultra Mega](../examples/box/meta/ultra-mega.json),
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
for f in great great-mega ultra ultra-mega master master-mega little love fantasy holiday fighting jungle championship; do
  python -m countercurrent.box "$f" --mode meta --output "examples/box/meta/$f.json" || exit 1
  python -m countercurrent.box "$f" --output "examples/box/baselines/$f.json" || exit 1
done
python -m unittest discover -s tests -p 'test_box*.py'
```
