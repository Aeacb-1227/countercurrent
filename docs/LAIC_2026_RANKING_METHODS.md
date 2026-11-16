# How the LAIC prediction ranks a team

This is a model. It is not a ladder win rate and it is not fit to recorded
shield presses. `data/meta` and `data/battle_logs` do not contain shield or
move-by-move decisions, so none of the weights below come from those files.

The code is `countercurrent/laic_field.py`. The constants are
`CLOSER_DAMAGE_TARGET`, `DEAD_END_WEIGHT`, and `SYNERGY_WEIGHT`.

## Field score

Each team is scored against every other team in the field with the same team
weights the exhaustive search uses (best answer, lead, switch, closer). The
duels use 0, 1, and 2 shields on both sides and the current shield rule:
faint or a large share of remaining HP is shielded, a small hit is called.
The field score is the average of those team scores. Higher Attack wins
Charged Attack priority. An exact tie is the labeled random draw.

Meta teams from a real published source stay in the field. They are useful.
The search side of the field is the top distinct teams plus the search's
own surprise-moveset list. A surprise moveset is not dropped just because a
standard moveset on the same three species scored higher in the 1v1 search.

An off-meta pick is only recommended if it still holds up on this field: its
worst closer damage share is at least 0.30 and its field score is at least
the middle published team.

## Type synergy

For each of the 18 types that hits a teammate super-effectively, count it as
covered when another teammate resists that type or has a move that is
super-effective against it. Answer rate is the covered fraction, averaged
over the three teammates. Shared weaknesses are types that hit two or more
teammates super-effectively.

`synergy = answer rate - 0.04 * shared weakness count`, and it is not allowed
to go below 0.

## Worst closer damage share

Likely closers are the third Pokémon on each other team in the field. Search
teams already order lead, switch, closer. Published pages did not name a
closer, so the last Pokémon on the page is used and the report says so.

For each of your three Pokémon, for each likely closer, for shields 0, 1, and
2 on both sides, run the duel and record

`damage share = HP removed from the closer / the closer's starting HP`.

A KO is 1. The member's worst closer damage share is the worst of those shares. The
team's worst closer damage share is the worst member. That is the Pokémon you do not
want left alone.

## Ranking score

`ranking = field score + 40 * synergy - 250 * max(0, 0.40 - worst_closer_damage_share)`

The 0.40 target means the worst teammate should still be able to take about
40% of the hardest likely closer in the worst shield state. Each 0.10 short
of that costs 25 ranking points. A hard wall costs more than a small synergy
bonus, which is the point of the penalty. The worst closer damage share is reported
next to the score either way.

The 0.40 target and 250-point weight are uncalibrated modeling assumptions,
pending recorded-game evidence. This damage share is distinct from wins after
the lead faints in the forced faint-sequence report. Historical JSON keys
`comeback_worst_share` and `comeback_members` remain for saved-report compatibility.
