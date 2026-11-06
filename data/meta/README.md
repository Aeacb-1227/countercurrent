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
