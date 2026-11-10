# How classification scores are computed

These scores describe one cup's own pool. They are not win rates, not usage,
and not a team ranking. Popularity is not an input. The column
`commonly_known_moveset` is `unverified` until a dated source is attached.
Ultra League is not in this folder yet. That skip is intentional.

The code is `countercurrent/classification_build.py`. The same functions are
tested in `tests/test_classification.py`.

## Who gets a row

A species row is a form the cup file allows, including Shadow forms as their
own rows. The cup rules are the JSON files in `data/cups/`. Purified forms are
included when the battle catalog creates them. They are not usage picks.

Moveset rows are that form's fast move plus one or two charged moves. A set is
removed only when `pruned_movesets` finds a strictly better move on the same
form. The reason is stored in `dominated_movesets.csv`. A different fast-move
duration is not treated as strictly worse.

## CP, level, and IVs

For each form the builder asks `iv_options` for the highest stat product at or
under the cup CP cap. It does that twice: once with a level cap of 50, and
once with a level cap of 51. Stat product is attack times defense times HP
after the CP formula in `countercurrent/catalog.py` (`battle_stats`). Those
attack and defense numbers do not include the shadow multiplier. CP does not
change for a Shadow.

`needs_xl` is true when the level-50-cap spread is above level 40. That is the
game's Candy XL band. It is not a claim about what the owner owns.

`max_attack_ivs` is the legal spread with the highest attack. `max_bulk_ivs`
is the legal spread with the highest defense times HP. Both come from the same
IV search.

## Shadow battle stats

Classification attack and defense, used for percentiles and CMP notes, are:

- Shadow attack = CP attack times `SHADOW_ATTACK` (1.2)
- Shadow defense = CP defense times `SHADOW_DEFENSE` (0.83333331)
- HP stays the CP HP
- Battle stat product = those three multiplied

The multipliers are `research_engine/pinned_pvpoke_scalars.py`. A normal form
uses 1. CMP text on every moveset says higher Attack goes first and an exact
tie is unverified. This file does not break ties.

## Percentiles

For a value in a list of n values, n > 1:

`percentile = 100 * (how many values are strictly smaller) / (n - 1)`

Equal values share a percentile. A single-row pool is 50. This is
`percentile` in `classification_build.py`.

Species percentiles use the level-50-cap battle stats: attack, defense, HP,
bulk (battle defense times HP), and battle stat product.

## Objective class scores

Let A be the attack percentile and B the bulk percentile. D and H are the
defense and HP percentiles.

- Glass cannon = `A * (100 - B) / 100`
- Bulky = `B * (100 - A) / 100`
- Tank = `B/100 * D/100 * H/100 * 100`
- Balanced = `100 - abs(A - B)`

Each result is 0–100. A glass cannon is high attack and low bulk. A tank is
high bulk, high defense, and high HP together. Balanced means the attack and
bulk percentiles are close, not that the Pokémon is good.

## Moveset role scores

Raw features use the Game Master move and the type chart. STAB is the pinned
`STAB` constant when the move type matches a species type.

- Fast DPT = power times STAB, divided by turns
- Fast EPT = energy gain divided by turns
- Fast pressure = DPT times EPT
- Spam = fast EPT divided by the cheapest ordinary charged energy
- Nuke = the highest charged power times STAB, ignoring moves with a special
  `damageMethod`
- Shield bait = 0 unless there are two ordinary charged moves, the higher-energy
  one costs more, and its power times STAB is higher. Then the score is
  `(stronger - cheaper) * (energy gap) / cheaper energy`
- Buff or debuff = for each charged move, chance times helpful stage points,
  minus chance times self-debuff stage points. Helpful points are positive
  self stages and negative opponent stages. This is an expected value, labeled
  as a model of the printed chance, not a simulated coin flip
- Coverage = how many of the 18 single defending types are hit super-effectively
  by at least one move type on the set
- Lead raw = fast pressure times `(0.25 + bulk percentile / 100)`
- Safe-swap raw = `(bulk percentile / 100) * (coverage + 1)`
- Closer raw = nuke raw times `(attack percentile / 100)`

The published `*_pct` columns are the percentile of that raw value among the
cup's kept movesets. A high lead score means this set ranks high on that
formula inside this cup. It does not mean the set wins leads in a battle.

`special_damage` is true when a move has a Game Master `damageMethod`. Those
sets stay in the table. Their damage numbers are not ordinary-formula damage.

## Which move is which

The scores above describe the whole set. The duel also needs the move id.
`charged_move_roles` in `classification_build.py` names four moves with the
same formulas:

- `bait_move` is the cheaper move when `bait_raw` is non-zero. Otherwise it
  is blank.
- `nuke_move` is the ordinary charged move with the highest power times STAB.
  An exact tie keeps the higher energy cost.
- `coverage_moves` lists a charged move that hits at least one single type
  super-effectively when the other charged moves do not. The set's
  `coverage_raw` still counts every type the fast move and the charged moves
  hit together.
- `debuff_moves` lists a charged move that lowers the opponent's attack or
  defense. `buff_raw` still counts self-buffs as well.

A future classification build writes `bait_move`, `nuke_move`,
`coverage_moves`, and `debuff_moves` on each moveset row. The CSV files
checked in on 2026-11-10 do not have those columns. The shield duel calls
`charged_move_roles` directly, so it does not depend on that older file.

The shield duel used to ignore this table. Its old `greedy` policy throws the
first ready charged move and never reads bait, nuke, coverage, or debuff.

## What this is not

No shield behavior, no opponent team, and no usage rate enters a score.
`commonly_known_moveset` would name a source if one were checked. It is
`unverified` here.
