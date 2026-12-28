# Exhaustive cup search

This search lists every released Pokémon that the cup file allows, including
Shadows, at the cup's CP cap. Each one gets every legal moveset: one fast move
and one or two charged moves, including elite and legacy moves. Those moves are
flagged, not deleted.

A moveset is removed only when another moveset on the same Pokémon is strictly
better on paper (damage, energy, typing, and guaranteed stat changes). A
different fast-move duration is kept. Usage and popularity do not remove
anything.

Each remaining moveset is scored with 1v1 duels in the shield counts written
in the cup file (by default 0, 1, and 2 shields on both sides). Teams of three
are built from the strongest species in that list. A hole-filler pass then
looks at each promising pair's losses in those shield scenarios and scans the
rest of the eligible pool, including alternate fast moves and Shadow or Mega
forms, for a third that wins those losses. Those teams are scored with the
same team model and kept when they add a species the strong pool left out.
The report gives the best teams and a separate list of teams that use a close
alternate moveset. If the repo has no battle log for that exact format, the
alternate list is not called a usage ranking.

The opponent panel selects up to two remaining movesets per species. The
first maximizes the static damage and energy score. The second maximizes
additional Charged Attack types, then prefers a different Fast Attack, then
more new Charged Attacks. Static score, Fast Attack ID and Charged Attack IDs
break remaining ties. Each species contributes equal total weight, divided
evenly among its selected sets. Equivalent purified kits are folded before
the panel is selected. Selection does not use popularity or usage. For each
published team, the report includes the weakest sampled best response to a
particular kit and shield scenario, with its outcome counts and rating range.
The ranking averages 32 reproducible integer-effect trajectories for
matchups with chance-based effects. The planner still forecasts expected
stages. Deterministic matchups run once. Use `--chance-samples` and
`--chance-seed` with fresh output directories to check near-ties at higher
precision and with independent samples.

Cells involving a reviewed dynamic entry (Aegislash, Morpeko, Mimikyu,
Cramorant or Minior) use the native form handlers with one active member per
side. They use the 360-turn cap and the same fixed reply as ordinary duels.
The form-aware planner uses the native independent forecast stream for
chance effects. Dynamic kits bypass ordinary dominance pruning because
form triggers can matter. Unsupported starting states and unsupported
equipped special damage stay listed as omissions. [LAIC forms](LAIC_FORM_CHANGE.md)

## Cup files

Bans live in `data/cups/*.json`. A new cup is a new file. It needs a CP cap, a
league, the ban rules, and an https source. It can also point at a Game Master
cup with `pvpoke_cup` if that cup's include/exclude list is the rule you want.
For `league: "little"`, the default requires Pokémon that can evolve and
have never evolved. Use `"little_first_stage_only": false` for a cup whose
published rules allow other stages, and include any further bans or lists
from those rules.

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
search uses the selected panel movesets for each matched species. The
matched-species score uses encounter counts as a separate diagnostic with a
default rank weight of zero. The report gives observed lead and form counts,
source kinds, and dates. Resolved names in a partially unresolved row still
count. The report lists observed forms outside the panel.

## LAIC eligibility classification

The [November-pin LAIC eligibility census](LAIC_2026_ELIGIBILITY.md) records
the cup filter, moveset and form counts, and why entries were excluded. It
can be reproduced without running the duel matrix.
