# 2026 GO LAIC Cup — top teams from the exhaustive search

This file is the earlier search, from before the shield and bait rules and
before duplicate Pokédex trios were folded. Use
[LAIC_2026_SEARCH_RERUN.md](LAIC_2026_SEARCH_RERUN.md) for the later list.
The Jumpluff / Vigoroth / Runerigus scores below are not the current shortlist.

This is the run of `python -m countercurrent.exhaustive_search` on
`data/cups/2026-go-laic.json`, finished 10 November 2026. It scored **55,807**
movesets against a panel of **1,395** species, at 0, 1, and 2 shields on both
sides. **8,359** movesets were removed first because another moveset on the
same Pokémon was strictly worse on paper. **30,641** teams were scored from a
strong pool of 36 species. Two form-change species were listed and not given
an ordinary score.

No battle log in `data/meta` matches this cup, so nothing here is a usage
ranking. The score is the labeled team model in
[GROUNDED_AND_MODELED.md](GROUNDED_AND_MODELED.md). It is not a ladder win rate.

The top of the list is mostly the same three Pokémon — Jumpluff, Vigoroth, and
Runerigus — repeated as Shadow, normal, and Purified, in different orders.
Those forms were scored separately. They are not fifteen different ideas.
Jumpluff is Grass/Flying, so it is legal in this cup even though it knows the
Fairy move Fairy Wind. Fairy-type Pokémon are banned. A Fairy move on a
non-Fairy Pokémon is not.

The duel cache (`scores.sqlite`, about 22 MB) was not committed. The Game
Master fingerprint for the run starts `2ab858404ba403a8`.

---

# 2026 GO LAIC Cup

2026 GO LAIC Cup at 1500 CP. Every released Pokémon that passes the cup file was given its legal movesets. Only strictly worse movesets were removed. Scores are shield duels plus a labeled team model, not a ladder win rate.

## Best teams in this search

1. Score 757.7
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499 (shadow)
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL level 25.5 IVs [0, 11, 14] CP 1500
   - Vigoroth (Purified) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499

2. Score 757.7
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499 (shadow)
   - Vigoroth SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL level 25.5 IVs [0, 11, 14] CP 1500

3. Score 757.7
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499 (shadow)
   - Vigoroth (Shadow) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499 (shadow)
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL level 25.5 IVs [0, 11, 14] CP 1500

4. Score 757.1
   - Jumpluff FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499
   - Vigoroth (Purified) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL level 25.5 IVs [0, 11, 14] CP 1500

5. Score 757.1
   - Jumpluff (Purified) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499
   - Vigoroth (Purified) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL level 25.5 IVs [0, 11, 14] CP 1500

6. Score 757.1
   - Jumpluff FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL level 25.5 IVs [0, 11, 14] CP 1500
   - Vigoroth (Shadow) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499 (shadow)

7. Score 757.1
   - Jumpluff (Purified) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL level 25.5 IVs [0, 11, 14] CP 1500
   - Vigoroth (Shadow) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499 (shadow)

8. Score 757.1
   - Jumpluff FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499
   - Vigoroth SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL level 25.5 IVs [0, 11, 14] CP 1500

9. Score 757.1
   - Jumpluff (Purified) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499
   - Vigoroth SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL level 25.5 IVs [0, 11, 14] CP 1500

10. Score 755.8
   - Froslass (Purified) POWDER_SNOW / AVALANCHE, TRIPLE_AXEL level 28.0 IVs [0, 15, 15] CP 1500
   - Vigoroth (Purified) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499 (shadow)

11. Score 755.8
   - Froslass (Purified) POWDER_SNOW / AVALANCHE, TRIPLE_AXEL level 28.0 IVs [0, 15, 15] CP 1500
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499 (shadow)
   - Vigoroth SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499

12. Score 755.7
   - Froslass POWDER_SNOW / AVALANCHE, TRIPLE_AXEL level 28.0 IVs [0, 15, 15] CP 1500
   - Vigoroth (Purified) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499 (shadow)

13. Score 755.7
   - Froslass POWDER_SNOW / AVALANCHE, TRIPLE_AXEL level 28.0 IVs [0, 15, 15] CP 1500
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499 (shadow)
   - Vigoroth SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499

14. Score 755.4
   - Froslass (Purified) POWDER_SNOW / AVALANCHE, TRIPLE_AXEL level 28.0 IVs [0, 15, 15] CP 1500
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499 (shadow)
   - Vigoroth (Shadow) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499 (shadow)

15. Score 755.3
   - Froslass POWDER_SNOW / AVALANCHE, TRIPLE_AXEL level 28.0 IVs [0, 15, 15] CP 1500
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL level 43.0 IVs [0, 14, 14] CP 1499 (shadow)
   - Vigoroth (Shadow) SCRATCH / BODY_SLAM, BRICK_BREAK level 29.0 IVs [1, 15, 15] CP 1499 (shadow)

## Surprise movesets

No format-matched usage table was found, so this list is not a usage ranking. A surprise team keeps a moveset that scored close to that Pokémon's best and is not the top moveset, often an elite or legacy attack. Low usage is not claimed.

1. Score 755.5
   - Cetitan POWDER_SNOW / ICICLE_SPEAR, SUPER_POWER
   - Hypno (Shadow) CONFUSION / PSYSHOCK, THUNDER_PUNCH
   - Kommo-o DRAGON_TAIL / BRICK_BREAK, CLANGING_SCALES

2. Score 755.1
   - Cetitan POWDER_SNOW / ICICLE_SPEAR, SUPER_POWER
   - Hypno (Purified) CONFUSION / PSYSHOCK, THUNDER_PUNCH
   - Kommo-o DRAGON_TAIL / BRICK_BREAK, CLANGING_SCALES

3. Score 755.1
   - Cetitan POWDER_SNOW / ICICLE_SPEAR, SUPER_POWER
   - Kommo-o DRAGON_TAIL / BRICK_BREAK, CLANGING_SCALES
   - Hypno CONFUSION / PSYSHOCK, THUNDER_PUNCH

4. Score 754.7
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL

5. Score 754.7
   - Jumpluff (Shadow) FAIRY_WIND / AERIAL_ACE, ENERGY_BALL
   - Shelgon (Shadow) DRAGON_BREATH / FLAMETHROWER, TWISTER
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL

6. Score 754.6
   - Cetitan POWDER_SNOW / ICICLE_SPEAR, SUPER_POWER
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL

7. Score 754.6
   - Cetitan POWDER_SNOW / ICICLE_SPEAR, SUPER_POWER
   - Shelgon (Shadow) DRAGON_BREATH / FLAMETHROWER, TWISTER
   - Runerigus SHADOW_CLAW / ROCK_TOMB, SHADOW_BALL

8. Score 754.5
   - Cetitan POWDER_SNOW / ICICLE_SPEAR, SUPER_POWER
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Cofagrigus SHADOW_CLAW / DARK_PULSE, ENERGY_BALL

9. Score 754.5
   - Cetitan POWDER_SNOW / ICICLE_SPEAR, SUPER_POWER
   - Shelgon (Shadow) DRAGON_BREATH / FLAMETHROWER, TWISTER
   - Cofagrigus SHADOW_CLAW / DARK_PULSE, ENERGY_BALL

10. Score 754.5
   - Cetitan POWDER_SNOW / ICICLE_SPEAR, SUPER_POWER
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Cofagrigus (Purified) SHADOW_CLAW / DARK_PULSE, ENERGY_BALL

## What was left out

Special form-change or special-damage movesets left unscored: 2.
Charged Attack timing in the team score uses engine turns, including the Game Master turn count. It is not a measured animation clock. See issue #119.
