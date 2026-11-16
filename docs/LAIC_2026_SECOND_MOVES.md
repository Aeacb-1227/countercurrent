> **Produced before review fixes R4/R5/R6/R9/R10; numbers are historical and a rerun is required.**

# Second charged moves on the LAIC field

This uses the `bank` policy. The older `greedy` policy throws the first
ready charged move and never reads the classification. `bank` reads
bait, nuke, coverage, and debuff from `charged_move_roles`.

## Verified from the Game Master and the CP formula

Shadow Walrein's second moves here are Blizzard, Earthquake, and Water
Pulse, each with Powder Snow and Icicle Spear. Shadow Shelgon does not
have Return. Frustration is on Shadow Shelgon and is Normal, 10 power,
70 energy, so it is not in the grid. The other Shelgon pairs are Twister
with Crunch, Dragon Pulse, or Flamethrower, plus Dragon Pulse with Crunch.
Grumpig's charged moves are Dynamic Punch, Mirror Coat, Psychic, and
Shadow Ball. Night Shade and Trailblaze are not on Grumpig. The fast
moves tried are Psywave and Extrasensory.

Shelgon (Shadow) IVs [3, 15, 1]: level 28.5, CP 1486.
Grumpig IVs [7, 7, 14]: level 23.5, CP 1488.
Walrein (Shadow) IVs [2, 7, 5]: level 21.5, CP 1500.

## Modeling assumptions

Order is lead Shadow Shelgon, switch Grumpig, closer Shadow Walrein.
The opponent field is the same 34 teams as the prediction, and Snowy
Castform stays in that field. He has no Snowy Castform, so a team that
includes one is not a recommendation for him. Throw counts are this
model, not recorded presses. Each Pokémon is counted over 306 battles
(34 teams, 3 opponents, 3 shield states).

## Best sets under the bank policy

### 1. ranking 610.4, worst closer damage share 39%

Field score 586.9. Synergy 0.67. Worst closer damage share 0.39. Gap to the next set: 1.0.
Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse).
Worst case: Grumpig removes 39% from Cofagrigus (Shadow).
Shelgon (Shadow) — Dragon Breath / Flamethrower, Twister
- Flamethrower: 6% of charged throws, 0.09 per battle (28 throws; 0 shields 27, 1 shields 1, 2 shields 0)
- Twister: 94% of charged throws, 1.49 per battle (456 throws; 0 shields 74, 1 shields 167, 2 shields 215)
Grumpig — Psywave / Dynamic Punch, Shadow Ball
- Dynamic Punch: 57% of charged throws, 1.01 per battle (309 throws; 0 shields 65, 1 shields 100, 2 shields 144)
- Shadow Ball: 43% of charged throws, 0.76 per battle (233 throws; 0 shields 62, 1 shields 73, 2 shields 98)
Walrein (Shadow) — Powder Snow / Icicle Spear, Water Pulse
- Icicle Spear: 87% of charged throws, 1.76 per battle (538 throws; 0 shields 69, 1 shields 177, 2 shields 292)
- Water Pulse: 13% of charged throws, 0.26 per battle (81 throws; 0 shields 56, 1 shields 23, 2 shields 2)

### 2. ranking 609.5, worst closer damage share 39%

Field score 585.9. Synergy 0.67. Worst closer damage share 0.39. Gap to the next set: 0.9.
Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse).
Worst case: Grumpig removes 39% from Cofagrigus (Shadow).
Shelgon (Shadow) — Dragon Breath / Crunch, Twister
- Crunch: 29% of charged throws, 0.45 per battle (138 throws; 0 shields 41, 1 shields 40, 2 shields 57)
- Twister: 71% of charged throws, 1.09 per battle (333 throws; 0 shields 60, 1 shields 126, 2 shields 147)
Grumpig — Psywave / Dynamic Punch, Shadow Ball
- Dynamic Punch: 57% of charged throws, 1.01 per battle (309 throws; 0 shields 65, 1 shields 100, 2 shields 144)
- Shadow Ball: 43% of charged throws, 0.76 per battle (233 throws; 0 shields 62, 1 shields 73, 2 shields 98)
Walrein (Shadow) — Powder Snow / Icicle Spear, Water Pulse
- Icicle Spear: 87% of charged throws, 1.76 per battle (538 throws; 0 shields 69, 1 shields 177, 2 shields 292)
- Water Pulse: 13% of charged throws, 0.26 per battle (81 throws; 0 shields 56, 1 shields 23, 2 shields 2)

### 3. ranking 608.5, worst closer damage share 39%

Field score 585.0. Synergy 0.67. Worst closer damage share 0.39. Gap to the next set: 1.0.
Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear).
Worst case: Grumpig removes 39% from Cofagrigus (Shadow).
Shelgon (Shadow) — Dragon Breath / Flamethrower, Twister
- Flamethrower: 6% of charged throws, 0.09 per battle (28 throws; 0 shields 27, 1 shields 1, 2 shields 0)
- Twister: 94% of charged throws, 1.49 per battle (456 throws; 0 shields 74, 1 shields 167, 2 shields 215)
Grumpig — Psywave / Dynamic Punch, Shadow Ball
- Dynamic Punch: 57% of charged throws, 1.01 per battle (309 throws; 0 shields 65, 1 shields 100, 2 shields 144)
- Shadow Ball: 43% of charged throws, 0.76 per battle (233 throws; 0 shields 62, 1 shields 73, 2 shields 98)
Walrein (Shadow) — Powder Snow / Earthquake, Icicle Spear
- Earthquake: 5% of charged throws, 0.10 per battle (31 throws; 0 shields 29, 1 shields 2, 2 shields 0)
- Icicle Spear: 95% of charged throws, 1.82 per battle (558 throws; 0 shields 71, 1 shields 199, 2 shields 288)

### 4. ranking 607.6, worst closer damage share 39%

Field score 584.0. Synergy 0.67. Worst closer damage share 0.39. Gap to the next set: 0.6.
Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear).
Worst case: Grumpig removes 39% from Cofagrigus (Shadow).
Shelgon (Shadow) — Dragon Breath / Crunch, Twister
- Crunch: 29% of charged throws, 0.45 per battle (138 throws; 0 shields 41, 1 shields 40, 2 shields 57)
- Twister: 71% of charged throws, 1.09 per battle (333 throws; 0 shields 60, 1 shields 126, 2 shields 147)
Grumpig — Psywave / Dynamic Punch, Shadow Ball
- Dynamic Punch: 57% of charged throws, 1.01 per battle (309 throws; 0 shields 65, 1 shields 100, 2 shields 144)
- Shadow Ball: 43% of charged throws, 0.76 per battle (233 throws; 0 shields 62, 1 shields 73, 2 shields 98)
Walrein (Shadow) — Powder Snow / Earthquake, Icicle Spear
- Earthquake: 5% of charged throws, 0.10 per battle (31 throws; 0 shields 29, 1 shields 2, 2 shields 0)
- Icicle Spear: 95% of charged throws, 1.82 per battle (558 throws; 0 shields 71, 1 shields 199, 2 shields 288)

### 5. ranking 607.0, worst closer damage share 39%

Field score 587.9. Synergy 0.56. Worst closer damage share 0.39. Gap to the next set: 0.3.
Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse).
Worst case: Grumpig removes 39% from Cofagrigus (Shadow).
Shelgon (Shadow) — Dragon Breath / Dragon Pulse, Twister
- Dragon Pulse: 7% of charged throws, 0.10 per battle (32 throws; 0 shields 31, 1 shields 1, 2 shields 0)
- Twister: 93% of charged throws, 1.48 per battle (452 throws; 0 shields 70, 1 shields 167, 2 shields 215)
Grumpig — Psywave / Dynamic Punch, Shadow Ball
- Dynamic Punch: 57% of charged throws, 1.01 per battle (309 throws; 0 shields 65, 1 shields 100, 2 shields 144)
- Shadow Ball: 43% of charged throws, 0.76 per battle (233 throws; 0 shields 62, 1 shields 73, 2 shields 98)
Walrein (Shadow) — Powder Snow / Icicle Spear, Water Pulse
- Icicle Spear: 87% of charged throws, 1.76 per battle (538 throws; 0 shields 69, 1 shields 177, 2 shields 292)
- Water Pulse: 13% of charged throws, 0.26 per battle (81 throws; 0 shields 56, 1 shields 23, 2 shields 2)

## Every scored set

- 1. ranking 610.4, field 586.9, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 2. ranking 609.5, field 585.9, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 3. ranking 608.5, field 585.0, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 4. ranking 607.6, field 584.0, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 5. ranking 607.0, field 587.9, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 6. ranking 606.7, field 582.2, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 7. ranking 605.4, field 581.9, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 8. ranking 605.1, field 586.0, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 9. ranking 604.8, field 580.4, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 10. ranking 604.4, field 580.9, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 11. ranking 603.6, field 581.3, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 12. ranking 602.0, field 575.3, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 13. ranking 601.9, field 582.9, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 14. ranking 601.7, field 579.5, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 15. ranking 601.2, field 576.8, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 16. ranking 600.9, field 583.1, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 17. ranking 599.7, field 573.0, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 18. ranking 599.2, field 572.6, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 19. ranking 599.1, field 581.3, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 20. ranking 598.1, field 575.9, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 21. ranking 597.8, field 574.2, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 22. ranking 596.8, field 574.6, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 23. ranking 596.2, field 569.5, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 24. ranking 596.1, field 569.4, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 25. ranking 595.5, field 572.0, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 26. ranking 595.5, field 577.7, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 27. ranking 595.1, field 571.5, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 28. ranking 593.3, field 571.1, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 29. ranking 593.0, field 566.4, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 30. ranking 592.7, field 573.7, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 31. ranking 592.1, field 568.6, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 32. ranking 591.9, field 568.4, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 33. ranking 590.2, field 567.9, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 34. ranking 589.3, field 570.2, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 35. ranking 589.0, field 565.4, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 36. ranking 587.7, field 565.5, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 37. ranking 587.6, field 563.1, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 38. ranking 586.2, field 567.1, worst closer damage share 39% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 39. ranking 585.1, field 562.8, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 40. ranking 584.2, field 559.8, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 41. ranking 582.5, field 564.7, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 42. ranking 581.5, field 559.3, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 43. ranking 580.6, field 556.2, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 44. ranking 579.1, field 561.3, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 45. ranking 575.6, field 557.8, worst closer damage share 42% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 46. ranking 551.8, field 573.3, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 47. ranking 551.1, field 574.1, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 48. ranking 550.1, field 571.6, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 49. ranking 549.2, field 572.2, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 50. ranking 548.4, field 572.1, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 51. ranking 546.6, field 570.4, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 52. ranking 546.5, field 568.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 53. ranking 546.3, field 574.5, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 54. ranking 546.1, field 569.1, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 55. ranking 544.6, field 572.7, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 56. ranking 543.1, field 566.8, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 57. ranking 542.2, field 569.6, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 58. ranking 541.7, field 561.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 59. ranking 541.0, field 569.2, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 60. ranking 540.4, field 563.4, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 61. ranking 540.3, field 567.8, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 62. ranking 539.7, field 558.9, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 63. ranking 539.6, field 558.9, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 64. ranking 539.1, field 558.3, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 65. ranking 538.9, field 561.9, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 66. ranking 537.6, field 560.6, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 67. ranking 537.6, field 556.9, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 68. ranking 537.0, field 560.7, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 69. ranking 537.0, field 556.3, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 70. ranking 536.9, field 556.2, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 71. ranking 536.9, field 556.2, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 72. ranking 536.7, field 564.2, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 73. ranking 536.2, field 559.2, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 74. ranking 536.1, field 555.4, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 75. ranking 535.5, field 554.8, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 76. ranking 535.5, field 554.8, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 77. ranking 534.4, field 557.4, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 78. ranking 534.2, field 558.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 79. ranking 534.2, field 558.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 80. ranking 534.1, field 553.4, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 81. ranking 533.5, field 552.7, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 82. ranking 533.3, field 552.6, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 83. ranking 533.1, field 560.5, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 84. ranking 533.1, field 556.1, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 85. ranking 533.0, field 554.5, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 86. ranking 532.9, field 556.6, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 87. ranking 532.8, field 556.6, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 88. ranking 532.7, field 552.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 89. ranking 532.0, field 551.3, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 90. ranking 531.5, field 553.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 91. ranking 531.5, field 555.2, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 92. ranking 531.3, field 558.8, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 93. ranking 531.3, field 555.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 94. ranking 530.7, field 554.4, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 95. ranking 530.6, field 549.9, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 96. ranking 530.3, field 554.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 97. ranking 530.1, field 553.9, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 98. ranking 529.7, field 551.2, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 99. ranking 529.2, field 548.5, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 100. ranking 528.7, field 552.5, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 101. ranking 528.2, field 549.7, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 102. ranking 528.0, field 556.2, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 103. ranking 527.9, field 551.7, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 104. ranking 527.8, field 555.2, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 105. ranking 526.7, field 550.4, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 106. ranking 526.6, field 548.1, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 107. ranking 526.6, field 554.8, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 108. ranking 526.6, field 550.3, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 109. ranking 526.5, field 550.3, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 110. ranking 526.1, field 547.6, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 111. ranking 526.1, field 553.5, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 112. ranking 525.9, field 548.9, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 113. ranking 525.2, field 548.9, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 114. ranking 524.8, field 552.9, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 115. ranking 524.7, field 546.2, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 116. ranking 524.0, field 547.7, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 117. ranking 523.8, field 546.8, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 118. ranking 523.6, field 546.6, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 119. ranking 523.4, field 550.9, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 120. ranking 523.4, field 544.9, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 121. ranking 523.4, field 551.5, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 122. ranking 521.8, field 550.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 123. ranking 521.7, field 544.7, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 124. ranking 521.5, field 544.5, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 125. ranking 521.2, field 549.4, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 126. ranking 520.4, field 544.1, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 127. ranking 520.3, field 543.3, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 128. ranking 519.9, field 547.3, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Psywave / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 129. ranking 519.8, field 541.3, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 130. ranking 519.8, field 548.0, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 131. ranking 519.6, field 542.6, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 132. ranking 518.6, field 546.7, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 133. ranking 518.0, field 541.0, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Dynamic Punch, Mirror Coat) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 134. ranking 517.4, field 544.8, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 135. ranking 516.1, field 539.1, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Dynamic Punch, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 136. ranking 515.6, field 543.1, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 137. ranking 515.0, field 543.2, worst closer damage share 22% — Shelgon (Shadow) (Dragon Breath / Dragon Pulse, Twister) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 138. ranking 514.8, field 542.2, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 139. ranking 513.1, field 540.5, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 140. ranking 511.2, field 538.7, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Mirror Coat, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 141. ranking 511.0, field 538.5, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
- 142. ranking 509.5, field 537.0, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Psychic, Shadow Ball) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)
- 143. ranking 508.5, field 535.9, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Earthquake, Icicle Spear)
- 144. ranking 504.9, field 532.4, worst closer damage share 20% — Shelgon (Shadow) (Dragon Breath / Crunch, Dragon Pulse) / Grumpig (Extrasensory / Mirror Coat, Psychic) / Walrein (Shadow) (Powder Snow / Blizzard, Icicle Spear)


## Rerank under the bank policy

The 15 search teams, 10 surprise sets, and 9 published teams were scored
again with `bank`. Snowy Castform teams stay in the opponent field and
are left out of the recommendation list. Extra rows are the same teams
with a species' classified bait-and-nuke pair swapped in, because greedy
play never threw that expensive move.

Shadow Shelgon / Grumpig / Shadow Walrein is the best Castform-free team. Its ranking is 610.4, worst closer damage share 39%. The best Castform-free score is 610.4 (Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)). His score averages all 34 opponents. Each original team averages the other 33, so a team is not scored against itself.

### Top 5 recommendations, Castform excluded

1. ranking 610.4, field 586.9, worst closer damage share 39%. Gap to the next: 9.9. Shelgon (Shadow) (Dragon Breath / Flamethrower, Twister) / Grumpig (Psywave / Dynamic Punch, Shadow Ball) / Walrein (Shadow) (Powder Snow / Icicle Spear, Water Pulse)
2. ranking 600.5, field 570.4, worst closer damage share 53%. Gap to the next: 14.5. Swalot (Infestation / Sludge, Ice Beam) / Dusknoir (Astonish / Shadow Punch, Dynamic Punch) / Hypno (Confusion / Psyshock, Shadow Ball)
3. ranking 586.0, field 562.5, worst closer damage share 45%. Gap to the next: 0.9. Swalot (Infestation / Sludge, Ice Beam) / Dusknoir (Astonish / Shadow Punch, Dynamic Punch) / Hypno (Confusion / Fire Punch, Focus Blast) (from doctor-7)
4. ranking 585.1, field 567.8, worst closer damage share 36%. Gap to the next: 0.8. Shelgon (Shadow) (Dragon Breath / Crunch, Twister) / Grumpig (Psywave / Dynamic Punch, Mirror Coat) / Cetitan (Powder Snow / Body Slam, Icicle Spear)
5. ranking 584.3, field 580.3, worst closer damage share 36%. Gap to the next: 5.5. Abomasnow (Powder Snow / Weather Ball (Ice), Energy Ball) / Grumpig (Psywave / Shadow Ball, Dynamic Punch) / Lapras (Psywave / Sparkling Aria, Ice Beam)

Highest Snowy Castform team still in the field: Mantine (Wing Attack / Twister, Ice Beam) / Castform (Snowy) (Powder Snow / Weather Ball (Ice), Ice Beam) / Grumpig (Psywave / Shadow Ball, Dynamic Punch) at ranking 593.0, worst closer damage share 27%. It is not recommended.

Order changes among the original 34: 32 teams moved. search_best-7, search_best-4, search_surprise-7, search_surprise-4, search_surprise-1, search_surprise-2, search_best-1, search_best-10, search_best-8, search_best-6, search_surprise-10, search_best-2
