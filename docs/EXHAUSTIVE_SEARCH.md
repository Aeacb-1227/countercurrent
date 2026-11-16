# Exhaustive cup search

This search lists every released Pokémon that the cup file allows, including
Shadows, at the cup's CP cap. Each one gets every legal moveset: one fast move
and one or two charged moves, including elite and legacy moves. Those moves are
flagged, not deleted.

A moveset is removed only when another moveset on the same Pokémon is strictly
better on paper (damage, energy, typing, and guaranteed stat changes). A
different fast-move duration is kept. Usage and popularity do not remove
anything.

Team scores combine separate lead, switch and closer 1v1 means with default
weights 0.40 / 0.30 / 0.30, plus the labeled timing and shared-weakness terms.
The best answer receives no extra weight. The report publishes the three means
separately. Shields reset for each duel; this is not a shared-resource 3v3.
Old reports retain their historical scoring and must be rerun to compare.

Each remaining moveset is scored with 1v1 duels in the shield counts written
in the cup file (by default 0, 1, and 2 shields on both sides). Teams of three
are then built from the strongest species in that list, not from every possible
trio of every Pokémon. The report gives the best teams and a separate list of
teams that use a close alternate moveset. If the repo has no battle log for
that exact format, the alternate list is not called a usage ranking.

Form-change Pokémon (Aegislash, Morpeko, Mimikyu, Cramorant, Minior, and any
other species whose Game Master entry has `formChange`) are listed and not
given an ordinary score. A special damage move is treated the same way.

## Cup files

Bans live in `data/cups/*.json`. A new cup is a new file. It needs a CP cap, a
league, the ban rules, and an https source. It can also point at a Game Master
cup with `pvpoke_cup` if that cup's include/exclude list is the rule you want.

Shipped files:

- `data/cups/open-great-league.json` — 1,500 CP, no type bans, no Megas.
- `data/cups/2026-go-laic.json` — the 2026 GO LAIC Cup taken from Leek Duck on
  10 November 2026: 1,500 CP; Fire, Dark, Steel, and Fairy banned; Legendary,
  Mythical, and Ultra Beast tags banned; the named ban list; no Megas in the
  GBL version. The Game Master's `laic2027` cup is a different ruleset and is
  not used.

## How to run

From the checkout root:

```bash
python -m countercurrent.exhaustive_search \
  --cup data/cups/2026-go-laic.json \
  --output-dir /tmp/countercurrent-laic-001 \
  --workers 4
```

Open Great League:

```bash
python -m countercurrent.exhaustive_search \
  --cup data/cups/open-great-league.json \
  --output-dir /tmp/countercurrent-great-001 \
  --workers 4
```

The output directory gets `summary.md`, `report.json`, and `scores.sqlite`.
Run the same command again to continue. If the cup or the moveset list
changed, the old database is left alone and the command asks for a new
directory.

`--workers 0` uses up to four processes. The first run still has to compute a
best-stat-product IV spread for every legal species, then the duels.

Read `summary.md` first. The score is not a ladder win rate. The assumptions
are listed in [GROUNDED_AND_MODELED.md](GROUNDED_AND_MODELED.md).

A finished 10 November 2026 LAIC run is saved in
[LAIC_2026_EXHAUSTIVE_TOP.md](LAIC_2026_EXHAUSTIVE_TOP.md). It scored 55,807
movesets. The top of that list is mostly one core repeated as Shadow, normal,
and Purified. It is not a ladder ranking.

## Opponent rows

`data/meta` is checked for opponent teams whose format id is listed on the cup.
Open Great League uses rows tagged `great` only. Mega Edition rows are not
treated as the open league or as LAIC. Those files do not record moves, so the
search uses the panel moveset for that species and says so.

## A later classification dataset

A separate dataset was expected on branch `gpt/pvp-classification`, under
`data/classification/`, with a folder per league and cup files under `cups/`.
That branch exists, but as of this change it does not contain
`data/classification/`. This search does not read or edit that branch. If the
folder shows up later, role labels could be joined onto these results by
species id. Any number in that dataset (stats, power, energy, turns) would
still have to be checked against the pinned Game Master before it was allowed
to change a score.
