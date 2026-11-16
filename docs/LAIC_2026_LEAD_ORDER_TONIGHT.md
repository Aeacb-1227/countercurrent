> **Produced before review fixes R4/R5/R6/R9/R10; numbers are historical and a rerun is required.**

# Lead order against tonight's teams

David's team is Shadow Shelgon, Grumpig, and Shadow Walrein at the
supplied IVs. Shelgon is Dragon Breath / Twister, Crunch. Grumpig is
Psywave / Dynamic Punch, Shadow Ball. Walrein is Powder Snow /
Icicle Spear, Water Pulse. The charged-move rule is `bank`.

## Verified

Each number below uses a forced faint sequence: the lead fights, and
the next listed Pokémon enters when one faints. This model has
no voluntary switches, catches, or choice of replacement; order is
only the faint sequence, not a full GBL game. Real-time switch
deadlines remain unresolved in issue #119. Shields are shared across the
three shield starts 0-0, 1-1, and 2-2. A team win means at least two of
those three battles were won. Wins after the lead faints is the share of battles
where the lead fainted and the team still won. His W/L marks are his
labels for the night, not sim results.

Skipped:
- Team 2 (Froslass, Cramorant, Rillaboom), he marked W: Cramorant changes form. The ordinary duel does not score it.

## Assumptions

- Team 1 Swalot (swalot), he marked W. Cup-legal form. Moves and IVs copied from the existing 34-team field (1 of 1 copies): level 29.5, IVs [0, 14, 14]. Moves: INFESTATION / SLUDGE, ICE_BEAM.
- Team 1 Dusknoir (dusknoir), he marked W. Cup-legal form. Moves and IVs copied from the existing 34-team field (1 of 1 copies): level 24, IVs [0, 14, 13]. Moves: ASTONISH / SHADOW_PUNCH, DYNAMIC_PUNCH.
- Team 1 Crustle (crustle), he marked W. Cup-legal form. Not in the 34-team field. Rank-1 stat product under 1500, level 22.5, IVs [0, 13, 13]. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair when one exists, otherwise the highest nuke score. Moves: FURY_CUTTER / ROCK_BLAST, X_SCISSOR.
- Team 3 Swalot (swalot), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (1 of 1 copies): level 29.5, IVs [0, 14, 14]. Moves: INFESTATION / SLUDGE, ICE_BEAM.
- Team 3 Blastoise (blastoise), he marked L. Cup-legal form. Not in the 34-team field. Rank-1 stat product under 1500, level 23, IVs [1, 15, 15]. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair when one exists, otherwise the highest nuke score. Moves: WATER_GUN / HYDRO_PUMP, SKULL_BASH.
- Team 3 Aurorus (aurorus), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (2 of 2 copies): level 20.5, IVs [0, 12, 13]. Moves: POWDER_SNOW / WEATHER_BALL_ICE, METEOR_BEAM.
- Team 4 Shadow Machamp (machamp_shadow), he marked L. Shadow form from the cup-legal list. Not in the 34-team field. Rank-1 stat product under 1500, level 18.5, IVs [0, 14, 11]. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair when one exists, otherwise the highest nuke score. Moves: KARATE_CHOP / CLOSE_COMBAT, DYNAMIC_PUNCH.
- Team 4 Fearow (fearow), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (2 of 2 copies): level 28.5, IVs [0, 15, 14]. Moves: PECK / DRILL_PECK, DRILL_RUN.
- Team 4 Altaria (altaria), he marked L. Altaria is on the cup's named ban list. It is still simulated because it was on a team he faced. The build is not a cup-legal recommendation. Not in the 34-team field. Rank-1 stat product under 1500, level 29, IVs [0, 14, 15]. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair when one exists, otherwise the highest nuke score. Moves: DRAGON_BREATH / DAZZLING_GLEAM, DRAGON_PULSE.
- Team 5 Cetitan (cetitan), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (5 of 6 copies): level 18, IVs [1, 15, 15]. Moves: POWDER_SNOW / BODY_SLAM, ICICLE_SPEAR.
- Team 5 Crustle (crustle), he marked L. Cup-legal form. Not in the 34-team field. Rank-1 stat product under 1500, level 22.5, IVs [0, 13, 13]. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair when one exists, otherwise the highest nuke score. Moves: FURY_CUTTER / ROCK_BLAST, X_SCISSOR.
- Team 5 Swalot (swalot), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (1 of 1 copies): level 29.5, IVs [0, 14, 14]. Moves: INFESTATION / SLUDGE, ICE_BEAM.
- Team 6 Decidueye (decidueye_hisuian), he marked L. Both Decidueye forms are legal in this cup file. Hisuian is used, as requested when both are legal. Not in the 34-team field. Rank-1 stat product under 1500, level 19.5, IVs [0, 15, 13]. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair when one exists, otherwise the highest nuke score. Moves: MAGICAL_LEAF / AURA_SPHERE, ENERGY_BALL.
- Team 6 Dusknoir (dusknoir), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (1 of 1 copies): level 24, IVs [0, 14, 13]. Moves: ASTONISH / SHADOW_PUNCH, DYNAMIC_PUNCH.
- Team 6 Lapras (lapras), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (2 of 2 copies): level 22, IVs [0, 10, 14]. Moves: PSYWAVE / SPARKLING_ARIA, ICE_BEAM.
- Team 7 Swalot (swalot), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (1 of 1 copies): level 29.5, IVs [0, 14, 14]. Moves: INFESTATION / SLUDGE, ICE_BEAM.
- Team 7 Cetitan (cetitan), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (5 of 6 copies): level 18, IVs [1, 15, 15]. Moves: POWDER_SNOW / BODY_SLAM, ICICLE_SPEAR.
- Team 7 Lapras (lapras), he marked L. Cup-legal form. Moves and IVs copied from the existing 34-team field (2 of 2 copies): level 22, IVs [0, 10, 14]. Moves: PSYWAVE / SPARKLING_ARIA, ICE_BEAM.
- Team 8 Cradily (cradily), he marked L. Cup-legal form. Not in the 34-team field. Rank-1 stat product under 1500, level 26, IVs [0, 15, 15]. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair when one exists, otherwise the highest nuke score. Moves: BULLET_SEED / BULLDOZE, STONE_EDGE.
- Team 8 Marowak (marowak), he marked L. Alolan Marowak is Fire/Ghost, so the Fire ban removes it. Kanto Marowak is the form used. Not in the 34-team field. Rank-1 stat product under 1500, level 33.5, IVs [0, 14, 14]. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair when one exists, otherwise the highest nuke score. Moves: MUD_SLAP / BONE_CLUB, EARTHQUAKE.
- Team 8 Feraligatr (feraligatr), he marked L. Cup-legal form. Not in the 34-team field. Rank-1 stat product under 1500, level 20, IVs [0, 11, 13]. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair when one exists, otherwise the highest nuke score. Moves: WATERFALL / HYDRO_CANNON, CRUNCH.

This is not the full switch-clock team battle. A new Pokémon enters
only when the active one faints. There is no voluntary switch.

## Six orders

The current order is Shelgon, Grumpig, Walrein.

- Walrein, Shelgon, Grumpig: average 552.0, wins 5 of 7 teams (15 of 21 battles), wins after the lead faints 71%.
- Shelgon, Grumpig, Walrein: average 551.9, wins 6 of 7 teams (14 of 21 battles), wins after the lead faints 67%.
- Grumpig, Walrein, Shelgon: average 538.4, wins 3 of 7 teams (10 of 21 battles), wins after the lead faints 48%.
- Shelgon, Walrein, Grumpig: average 533.1, wins 5 of 7 teams (14 of 21 battles), wins after the lead faints 67%.
- Grumpig, Shelgon, Walrein: average 527.4, wins 5 of 7 teams (13 of 21 battles), wins after the lead faints 62%.
- Walrein, Grumpig, Shelgon: average 493.7, wins 3 of 7 teams (7 of 21 battles), wins after the lead faints 33%.

## Flips versus Shelgon, Grumpig, Walrein

- Walrein, Shelgon, Grumpig: team 1 win to loss (457 to 454); team 4 win to loss (622 to 430); team 5 loss to win (427 to 571).
- Grumpig, Walrein, Shelgon: team 1 win to loss (457 to 462); team 3 win to loss (581 to 478); team 6 win to loss (685 to 405).
- Shelgon, Walrein, Grumpig: team 1 win to loss (457 to 412).
- Grumpig, Shelgon, Walrein: team 3 win to loss (581 to 522); team 5 loss to win (427 to 501); team 7 win to loss (532 to 415).
- Walrein, Grumpig, Shelgon: team 1 win to loss (457 to 490); team 3 win to loss (581 to 408); team 6 win to loss (685 to 454).

A flip is a change in the 2-of-3 team win. The averages beside it can sit near 500 when only one shield scenario changes.

## Flamethrower instead of Crunch

Flamethrower / Twister changes the best order to Grumpig, Walrein, Shelgon, average 548.8. With Crunch the best order is Walrein, Shelgon, Grumpig.


## Froslass / Cramorant / Rillaboom

This team was skipped above because Cramorant changes form. The shield
duel now calls the same Gulp Missile handler as the full battle. The
opponent order is Froslass, then Cramorant, then Rillaboom. David's
Shelgon still has Twister and Crunch. The same six orders and the same
0-0, 1-1, and 2-2 shield starts are used. Minior is still not scored.

The saved 34-team report is not on this machine, so Froslass and Rillaboom were not copied from that field. They use the rank-1 stat product and the classification bait pair.

- Froslass (froslass). Cup-legal form. Not copied from the 34-team field, because that report is not on this machine. Rank-1 stat product under 1500, level 28, IVs [0, 15, 15]. Moves: HEX / AVALANCHE, CRUNCH. Fast move is the highest energy per turn among same-type fast moves. Charged pair is the classification bait pair. This is an assumption, not a moveset he saw.
- Cramorant (cramorant). Peck / Dive, Fly is the moveset from the skipped DoctorPokeGoGo team. It is not in the 34-team field. Dive is what arms Gulp Missile. Level 27, IVs [0, 14, 11]. Moves: PECK / DIVE, FLY.
- Rillaboom (rillaboom). Cup-legal form. Not copied from the 34-team field, because that report is not on this machine. Rank-1 stat product under 1500, level 17, IVs [0, 12, 13]. Moves: RAZOR_LEAF / ENERGY_BALL, FRENZY_PLANT. Same assumption rule as Froslass.

- Walrein, Grumpig, Shelgon: average 597.5, team win True, 3 of 3 battles, wins after the lead faints 100%.
- Shelgon, Walrein, Grumpig: average 584.2, team win True, 3 of 3 battles, wins after the lead faints 100%.
- Shelgon, Grumpig, Walrein: average 531.5, team win True, 2 of 3 battles, wins after the lead faints 67%.
- Grumpig, Shelgon, Walrein: average 520.2, team win True, 2 of 3 battles, wins after the lead faints 67%.
- Grumpig, Walrein, Shelgon: average 515.3, team win True, 2 of 3 battles, wins after the lead faints 67%.
- Walrein, Shelgon, Grumpig: average 489.4, team win False, 1 of 3 battles, wins after the lead faints 33%.

Versus Shelgon, Grumpig, Walrein on this one team:

- Walrein, Grumpig, Shelgon: same team-win as the current order (531 to 598).
- Shelgon, Walrein, Grumpig: same team-win as the current order (531 to 584).
- Grumpig, Shelgon, Walrein: same team-win as the current order (531 to 520).
- Grumpig, Walrein, Shelgon: same team-win as the current order (531 to 515).
- Walrein, Shelgon, Grumpig: win to loss (531 to 489).
