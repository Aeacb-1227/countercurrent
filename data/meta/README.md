# Opponent summaries

This folder stores only the three opposing Pokémon from battles where all three were seen. It does not store who won, your rating, your team, or anyone's name.

The file `2026-11-06-received-opponents.csv` is that view of the note received on 6 November 2026. The battle date is blank because it was not written down. The receipt date is 6 November 2026. The format is Great League Mega Edition (`great-mega`). Ten teams is a note you wrote, not a measure of how often those teams appear.

## Columns

The program already expects this header, in this order:

```text
source,battle_id,reported_date,observed_date,format_id,league,source_kind,opp_lead,opp_second,opp_third
```

`observed_date` is blank when the battle day is unknown. `reported_date` is the day the note was received. `league` is `great`, `ultra`, or `master`. Wins, ratings, and your own Pokémon are not columns here. Adding them makes the file fail to load.

Read it with `countercurrent.meta_opponent_log.parse_csv`. Counts from `report` describe this file only. They are not a ladder percentage.

## Other websites

Do not commit raw battle lists, training dumps, or scraped logs from other sites unless that site's terms allow republishing them. A mechanics snapshot already stored under `data/pvpoke/` is covered by the PvPoke MIT license and is not a battle log. It does not belong in this folder.

## Public usage snapshot (6 November 2026)

`2026-11-06-public-usage-snapshot.txt` is a browser reading of two public pages, taken on 6 November 2026 without logging in.

- GO Battle Log, https://gobattlelog.com/ (crowd-sourced logs)
- BattleFlow, https://battleflow.app/usage/great-league-mega-edition/

David states he has permission to pull logs from mainstream log sites. That is his statement, recorded here. It is not a separate legal review of those sites. The text file is the reading as captured. Ultra and Master second, third, and backline lists from GO Battle Log were left out of that reading for length. The Ultra and Master BattleFlow pages did not load and were not captured.

`2026-11-06-public-usage-snapshot.csv` is the same reading in one row per figure. It is not the opponent-team table above, and `parse_csv` will not accept it.

| Column | Meaning |
| --- | --- |
| source | `GO Battle Log` or `BattleFlow` |
| league | `great`, `ultra`, or `master` |
| cup | `Mega`, as the page heading labeled it |
| rating_floor | `0`, `2000`, or `all` when the page said all ratings |
| battles | How many battles the page said were in that slice |
| window_start, window_end | The dates printed on the page. BattleFlow's window was still in progress on the day it was read. |
| section | The list name on the page, such as `meta`, `lead`, `top_cores`, `most_used`, or `closers` |
| pokemon | The name, `?` unknown bucket, team (`a/b/c`), or core (`a+b`), copied as shown |
| value | The count, the percent, or wins-losses |
| value_kind | `count`, `pct`, or `wl` |
| trend_pct | The page's trend when it printed one, with its plus or minus. Blank when the page left the trend empty. |

A GO Battle Log record written `3W/4L` is stored as wins-losses `3-4`. A record written `4-0` stays `4-0`. Percents stay as printed, including `10.0`. These rows are the sites' published figures for those windows. They are not a ladder probability and they are not the owner's own ten battles.

## Historical owner observations recovered on 6 November

The `*-reported*-opponents.csv` files add 121 complete opposing teams from the
owner's older 1500 CP notes. Together with the ten already saved, there are 131
complete opposing teams. Eleven incomplete or unreported opposing teams stay
in `data/battle_logs/` and contribute no row here. The three aggregate-only
sets likewise contribute no invented opponents.

Dates and leagues are retained separately per historical session; see the
[historical import register](../battle_logs/HISTORICAL_IMPORT_2026-11-06.md).
In particular, the Halloween records use `great-mega-halloween`, and the
October 13 `great` source label is not silently recast as `great-mega`. Unknown
actual dates stay blank, even when the report date is known. Use stable
source/battle IDs when importing again; a repeated team in a different battle
is still a separate observation. These are self-selected owner observations,
not calibrated population frequencies. Wins, rating and owner team information
are absent from every opponent CSV.

## Weighted Great League evidence, November 17, 2026

`2026-11-17-gl-provenance.json` identifies the pinned derived tables, their
SHA-256 digests, source URLs, dates, and sample windows. GBL contributes
`oppo_team` counts from public `league_history`. PokeSHIORI Japanese labels
are mapped using each row's linked Pokémon ID. The party ranking combines
normal and Shadow sightings. The loader simulates the published order and
form as equipment and order hypotheses. Footer content was removed from the
exports. Rows with Megas in the public open Great League tables are recorded
as exclusions. BattleFlow contributes individual usage and two-member cores.
holoholo corroborates the GBL usage and receives no additional team mass.

The default owner row weights are 1 for open GL and Mega Edition without
a Mega/Primal, 0.102 for Mega Edition containing a Mega/Primal, and 0.25
for Halloween or another rule-changed cup. The Mega Edition estimate uses
134 of 1,309 *opponent* teams. PokeSHIORI term 9 and BattleFlow week Nov 3–10
are supporting readings. Cup labels and source rows stay attached. Owner
Mega/Halloween rows are simulated as weighted transfer cases against an
ordinary GL candidate. These rows contribute no open GL species frequencies.
Unspecified Gourgeist size is modeled as Average. The Shadow Giratina label
uses the catalog's Shadow Altered form. Both mappings are marked assumptions.

Each public complete team contributes published count × quality × freshness.
The GBL and PokeSHIORI term 10 per-count multipliers are 0.80. The
season-wide PokeSHIORI multiplier is 0.28 because that sample is older and
overlaps term 10. More published observations increase total mass. Evidence
signals may overlap across publishers and the result is a weighted sample.
The retained November 16 PvPoke pin contributes zero usage mass. Its
legal exact-form recommendations and niche sets are opponent equipment
hypotheses. A missing or incompatible recommendation uses declared source
moves, with legal base-form recommendations preferred for Mega forms.
