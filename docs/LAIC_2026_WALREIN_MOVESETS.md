> **Produced before review fixes R4/R5/R6/R9/R10; numbers are historical and a rerun is required.**

# Shadow Walrein moves on the LAIC field

The team is Shadow Shelgon, Grumpig, then Shadow Walrein. Shelgon keeps
Dragon Breath / Crunch, Twister. Grumpig keeps Psywave / Dynamic Punch,
Mirror Coat. Each row changes only Walrein. The score
is the same ranking as [LAIC_2026_META_PREDICTION.md](LAIC_2026_META_PREDICTION.md):
field score, plus type synergy, minus the dead-end penalty. Worst closer damage share is
the worst damage share any of the three can deal to the other teams'
closers at 0, 1, and 2 shields.

## Verified from the Game Master and the CP formula

Pinned Game Master `data/pvpoke/gamemaster.json` (timestamp 2026-10-29).
Shadow Walrein's fast moves are Frost Breath, Waterfall, and Powder Snow.
Ice Shard is a move in the file, and it is not on Walrein.
Shadow Walrein's charged moves are Blizzard, Earthquake, Water Pulse,
Icicle Spear, and Frustration. Surf, Body Slam, Avalanche, and Ice Beam
are in the file, and they are not on Walrein or on ordinary Walrein.
Frustration is Normal, 10 power, 70 energy. The other four charged moves
are all stronger and all cost less energy, so pairs that include
Frustration were not scored.

Shelgon (Shadow) IVs [3, 15, 1]: level 28.5, CP 1486, attack 124.80, defense 121.24, HP 116.
Grumpig IVs [7, 7, 14]: level 23.5, CP 1488, attack 115.27, defense 126.28, HP 132.
Walrein (Shadow) IVs [2, 7, 5]: level 21.5, CP 1500, attack 113.97, defense 113.35, HP 152.

Those levels are the highest half-level at or under 1500 CP, from the
CP formula in `best_legal_level`. Walrein lands at level 21.5 and CP 1500.

## Modeling assumptions

Order is lead Shadow Shelgon, switch Grumpig, closer Shadow Walrein.
That is the order named for this check. The earlier search had saved
Shelgon, Walrein, Grumpig at IVs 1/15/14, 0/12/15, and 1/14/15.
The field is the same 34 teams as the prediction: 15 search teams, 10
surprise movesets, and 9 published teams. This Walrein team is scored
against those 34. It is not added into their scores.
Shields, bait, CMP, and the worst closer damage share weights are unchanged. A published
team's closer is still the last Pokémon on the page. Throw counts come
from this shield model, not from a person. Each count is over
34 teams × 3 opponents × 3 shield states = 306 battles.

## Top 5

### 1. Powder Snow / Blizzard, Icicle Spear — ranking 588.6, worst closer damage share 37%

Field score 569.6. Synergy 0.67. Worst closer damage share 0.37. Gap to the next (Powder Snow / Earthquake, Icicle Spear): 0, same score.
Worst case: Shelgon (Shadow) removes 37% from Castform (Snowy) at 1 shield.
Walrein's own worst closer share is 47%. The team worst closer damage share above is the worst of the three teammates.
Walrein charged throws:
- Blizzard: 0% of charged throws, 0.00 per battle (0 throws; 0 shields 0, 1 shields 0, 2 shields 0)
- Icicle Spear: 100% of charged throws, 2.12 per battle (648 throws; 0 shields 153, 1 shields 204, 2 shields 291)

### 2. Powder Snow / Earthquake, Icicle Spear — ranking 588.6, worst closer damage share 37%

Field score 569.6. Synergy 0.67. Worst closer damage share 0.37. Gap to the next (Powder Snow / Icicle Spear, Water Pulse): 0, same score.
Worst case: Shelgon (Shadow) removes 37% from Castform (Snowy) at 1 shield.
Walrein's own worst closer share is 47%. The team worst closer damage share above is the worst of the three teammates.
Walrein charged throws:
- Earthquake: 0% of charged throws, 0.00 per battle (0 throws; 0 shields 0, 1 shields 0, 2 shields 0)
- Icicle Spear: 100% of charged throws, 2.12 per battle (648 throws; 0 shields 153, 1 shields 204, 2 shields 291)

### 3. Powder Snow / Icicle Spear, Water Pulse — ranking 588.6, worst closer damage share 37%

Field score 569.6. Synergy 0.67. Worst closer damage share 0.37. Gap to the next (Waterfall / Blizzard, Icicle Spear): 15.9.
Worst case: Shelgon (Shadow) removes 37% from Castform (Snowy) at 1 shield.
Walrein's own worst closer share is 47%. The team worst closer damage share above is the worst of the three teammates.
Walrein charged throws:
- Icicle Spear: 100% of charged throws, 2.12 per battle (648 throws; 0 shields 153, 1 shields 204, 2 shields 291)
- Water Pulse: 0% of charged throws, 0.00 per battle (0 throws; 0 shields 0, 1 shields 0, 2 shields 0)

### 4. Waterfall / Blizzard, Icicle Spear — ranking 572.7, worst closer damage share 37%

Field score 553.7. Synergy 0.67. Worst closer damage share 0.37. Gap to the next (Waterfall / Earthquake, Icicle Spear): 0, same score.
Worst case: Shelgon (Shadow) removes 37% from Castform (Snowy) at 1 shield.
Walrein's own worst closer share is 41%. The team worst closer damage share above is the worst of the three teammates.
Walrein charged throws:
- Blizzard: 0% of charged throws, 0.00 per battle (0 throws; 0 shields 0, 1 shields 0, 2 shields 0)
- Icicle Spear: 100% of charged throws, 1.73 per battle (528 throws; 0 shields 126, 1 shields 168, 2 shields 234)

### 5. Waterfall / Earthquake, Icicle Spear — ranking 572.7, worst closer damage share 37%

Field score 553.7. Synergy 0.67. Worst closer damage share 0.37. Gap to the next (Waterfall / Icicle Spear, Water Pulse): 0, same score.
Worst case: Shelgon (Shadow) removes 37% from Castform (Snowy) at 1 shield.
Walrein's own worst closer share is 41%. The team worst closer damage share above is the worst of the three teammates.
Walrein charged throws:
- Earthquake: 0% of charged throws, 0.00 per battle (0 throws; 0 shields 0, 1 shields 0, 2 shields 0)
- Icicle Spear: 100% of charged throws, 1.73 per battle (528 throws; 0 shields 126, 1 shields 168, 2 shields 234)

## Does Blizzard get thrown on the all-ice set?

No. On Powder Snow / Blizzard, Icicle Spear, Blizzard was thrown 0 times.
That set is tied for first, at 588.6, worst closer damage share 37%.

Powder Snow gives 8 energy. Icicle Spear costs 40 and Blizzard
costs 75. This model throws a charged move as soon as one is
ready. It does not save energy for the more expensive move. Spear is
ready first, the throw spends the energy, and Blizzard's cost is not
reached in these battles. Earthquake (65) and Water Pulse (50)
are in the same spot beside Spear, so those three Powder Snow sets
post one score. A player who banks to 75 can still throw Blizzard.
This count does not say they would.

- Blizzard: 0% of charged throws, 0.00 per battle (0 throws; 0 shields 0, 1 shields 0, 2 shields 0)
- Icicle Spear: 100% of charged throws, 2.12 per battle (648 throws; 0 shields 153, 1 shields 204, 2 shields 291)

## Shelgon and Grumpig on the top Walrein set

Dragon Breath gives 4 energy. Twister costs 40 and Crunch
costs 45, so the same ready-now rule throws Twister and does not
reach Crunch. Dynamic Punch and Mirror Coat both cost 45, so both are ready on the same turn and
both are thrown.

Shelgon (Shadow) (Dragon Breath):
- Crunch: 0% of charged throws, 0.00 per battle (0 throws; 0 shields 0, 1 shields 0, 2 shields 0)
- Twister: 100% of charged throws, 1.59 per battle (487 throws; 0 shields 109, 1 shields 162, 2 shields 216)

Grumpig (Psywave):
- Dynamic Punch: 30% of charged throws, 0.61 per battle (188 throws; 0 shields 34, 1 shields 68, 2 shields 86)
- Mirror Coat: 70% of charged throws, 1.40 per battle (429 throws; 0 shields 97, 1 shields 151, 2 shields 181)


## Every scored Walrein pair

- 1. Powder Snow / Blizzard, Icicle Spear: ranking 588.6, field 569.6, worst closer damage share 37%
- 2. Powder Snow / Earthquake, Icicle Spear: ranking 588.6, field 569.6, worst closer damage share 37%
- 3. Powder Snow / Icicle Spear, Water Pulse: ranking 588.6, field 569.6, worst closer damage share 37%
- 4. Waterfall / Blizzard, Icicle Spear: ranking 572.7, field 553.7, worst closer damage share 37%
- 5. Waterfall / Earthquake, Icicle Spear: ranking 572.7, field 553.7, worst closer damage share 37%
- 6. Waterfall / Icicle Spear, Water Pulse: ranking 572.7, field 553.7, worst closer damage share 37%
- 7. Frost Breath / Blizzard, Icicle Spear: ranking 553.7, field 548.7, worst closer damage share 31%
- 8. Frost Breath / Earthquake, Icicle Spear: ranking 553.7, field 548.7, worst closer damage share 31%
- 9. Frost Breath / Icicle Spear, Water Pulse: ranking 553.7, field 548.7, worst closer damage share 31%
- 10. Waterfall / Blizzard, Water Pulse: ranking 553.2, field 545.5, worst closer damage share 32%
- 11. Powder Snow / Blizzard, Water Pulse: ranking 552.3, field 558.1, worst closer damage share 27%
- 12. Powder Snow / Earthquake, Water Pulse: ranking 552.3, field 558.1, worst closer damage share 27%
- 13. Waterfall / Earthquake, Water Pulse: ranking 548.8, field 545.5, worst closer damage share 32%
- 14. Frost Breath / Blizzard, Water Pulse: ranking 548.5, field 543.5, worst closer damage share 31%
- 15. Frost Breath / Earthquake, Water Pulse: ranking 548.5, field 543.5, worst closer damage share 31%
- 16. Waterfall / Blizzard, Earthquake: ranking 541.5, field 533.7, worst closer damage share 32%
- 17. Powder Snow / Blizzard, Earthquake: ranking 539.8, field 547.8, worst closer damage share 26%
- 18. Frost Breath / Blizzard, Earthquake: ranking 515.0, field 538.9, worst closer damage share 20%

