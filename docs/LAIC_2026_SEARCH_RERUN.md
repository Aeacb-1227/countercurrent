# 2026 GO LAIC Cup — shield-model search, one row per trio

This is the finished rerun of `python -m countercurrent.exhaustive_search` on
`data/cups/2026-go-laic.json`, written 10 November 2026. It uses the shield
and bait rules: a shield is spent on a faint or on a large share of the HP
still left, and a cheap move is thrown only when a harder ready move is a
real threat. Higher Attack throws first.

55,807 movesets were scored. 8,359 movesets were removed first because another
moveset on the same Pokémon was strictly worse on paper. 11,295 purified
copies with no Return and the same kit were folded. The opponent panel was
3,610 movesets across 1,349 species. The strong pool was 36 species. Shadow, normal, and Purified copies of the
same three species were folded, and 1,632 rows remained in the two lists
(a standard moveset and an alternate moveset on the same three species can
both remain). The top 15 and 10 surprise rows are below. Two form-change species were listed and not given an ordinary score.

No battle log in `data/meta` matches this cup, so this is not a usage ranking
and it is not a ladder win rate. The duel cache was not committed. The Game
Master fingerprint starts `2ab858404ba403a8`.

The field ranking that adds published teams, type synergy, and the comeback
number is in [LAIC_2026_META_PREDICTION.md](LAIC_2026_META_PREDICTION.md).
The earlier Jumpluff list is in [LAIC_2026_EXHAUSTIVE_TOP.md](LAIC_2026_EXHAUSTIVE_TOP.md).

---

# 2026 GO LAIC Cup

2026 GO LAIC Cup at 1500 CP. Every released Pokémon that passes the cup file was given its legal movesets. Only strictly worse movesets were removed. Scores are shield duels plus a labeled team model, not a ladder win rate.

## Best teams in this search

1. Score 738.6
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Hypno (Shadow) CONFUSION / ICE_PUNCH, PSYSHOCK level 28.0 IVs [0, 13, 13] CP 1500 (elite PSYSHOCK; shadow)
   - Walrein (Shadow) POWDER_SNOW / BLIZZARD, ICICLE_SPEAR level 21.0 IVs [0, 12, 15] CP 1499 (elite POWDER_SNOW, ICICLE_SPEAR; shadow)

2. Score 736.7
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Hypno (Shadow) CONFUSION / ICE_PUNCH, PSYSHOCK level 28.0 IVs [0, 13, 13] CP 1500 (elite PSYSHOCK; shadow)
   - Castform (Snowy) POWDER_SNOW / BLIZZARD, WEATHER_BALL_ICE level 41.5 IVs [0, 14, 15] CP 1496

3. Score 736.4
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Walrein (Shadow) POWDER_SNOW / BLIZZARD, ICICLE_SPEAR level 21.0 IVs [0, 12, 15] CP 1499 (elite POWDER_SNOW, ICICLE_SPEAR; shadow)
   - Cofagrigus (Shadow) SHADOW_CLAW / DARK_PULSE, ENERGY_BALL level 25.5 IVs [0, 11, 14] CP 1500 (shadow)

4. Score 736.0
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Walrein (Shadow) POWDER_SNOW / BLIZZARD, ICICLE_SPEAR level 21.0 IVs [0, 12, 15] CP 1499 (elite POWDER_SNOW, ICICLE_SPEAR; shadow)
   - Grumpig PSYWAVE / DYNAMIC_PUNCH, MIRROR_COAT level 24.0 IVs [1, 14, 15] CP 1499

5. Score 735.6
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Cetitan POWDER_SNOW / BODY_SLAM, ICICLE_SPEAR level 18.0 IVs [1, 15, 15] CP 1500
   - Hypno (Shadow) CONFUSION / ICE_PUNCH, PSYSHOCK level 28.0 IVs [0, 13, 13] CP 1500 (elite PSYSHOCK; shadow)

6. Score 735.2
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Golisopod (Shadow) FURY_CUTTER / AQUA_JET, X_SCISSOR level 18.0 IVs [0, 8, 15] CP 1499 (shadow)
   - Hypno (Shadow) CONFUSION / ICE_PUNCH, PSYSHOCK level 28.0 IVs [0, 13, 13] CP 1500 (elite PSYSHOCK; shadow)

7. Score 734.9
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Grumpig PSYWAVE / DYNAMIC_PUNCH, MIRROR_COAT level 24.0 IVs [1, 14, 15] CP 1499
   - Castform (Snowy) POWDER_SNOW / BLIZZARD, WEATHER_BALL_ICE level 41.5 IVs [0, 14, 15] CP 1496

8. Score 734.7
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Castform (Snowy) POWDER_SNOW / BLIZZARD, WEATHER_BALL_ICE level 41.5 IVs [0, 14, 15] CP 1496
   - Cofagrigus (Shadow) SHADOW_CLAW / DARK_PULSE, ENERGY_BALL level 25.5 IVs [0, 11, 14] CP 1500 (shadow)

9. Score 733.9
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Cetitan POWDER_SNOW / BODY_SLAM, ICICLE_SPEAR level 18.0 IVs [1, 15, 15] CP 1500
   - Cofagrigus (Shadow) SHADOW_CLAW / DARK_PULSE, ENERGY_BALL level 25.5 IVs [0, 11, 14] CP 1500 (shadow)

10. Score 733.5
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Grumpig PSYWAVE / DYNAMIC_PUNCH, MIRROR_COAT level 24.0 IVs [1, 14, 15] CP 1499
   - Cetitan POWDER_SNOW / BODY_SLAM, ICICLE_SPEAR level 18.0 IVs [1, 15, 15] CP 1500

11. Score 732.7
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Hypno (Shadow) CONFUSION / ICE_PUNCH, PSYSHOCK level 28.0 IVs [0, 13, 13] CP 1500 (elite PSYSHOCK; shadow)
   - Pidgeot (Shadow) GUST / AIR_CUTTER, TWISTER level 27.0 IVs [0, 14, 14] CP 1498 (elite GUST, AIR_CUTTER; shadow)

12. Score 732.3
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Gourgeist (Super) INCINERATE / FOUL_PLAY, SEED_BOMB level 21.5 IVs [1, 15, 14] CP 1498
   - Pidgeot (Shadow) GUST / AIR_CUTTER, TWISTER level 27.0 IVs [0, 14, 14] CP 1498 (elite GUST, AIR_CUTTER; shadow)

13. Score 731.6
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Hypno (Shadow) CONFUSION / ICE_PUNCH, PSYSHOCK level 28.0 IVs [0, 13, 13] CP 1500 (elite PSYSHOCK; shadow)
   - Fearow PECK / DRILL_PECK, DRILL_RUN level 28.5 IVs [0, 15, 14] CP 1498

14. Score 731.1
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Trumbeak (Shadow) PECK / DRILL_PECK, ROCK_BLAST level 48.5 IVs [0, 15, 15] CP 1500 (shadow)
   - Hypno (Shadow) CONFUSION / ICE_PUNCH, PSYSHOCK level 28.0 IVs [0, 13, 13] CP 1500 (elite PSYSHOCK; shadow)

15. Score 730.6
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER level 28.0 IVs [1, 15, 14] CP 1499 (shadow)
   - Fearow PECK / DRILL_PECK, DRILL_RUN level 28.5 IVs [0, 15, 14] CP 1498
   - Gourgeist (Super) INCINERATE / FOUL_PLAY, SEED_BOMB level 21.5 IVs [1, 15, 14] CP 1498

## Surprise movesets

No format-matched usage table was found, so this list is not a usage ranking. A surprise team keeps a moveset that scored close to that Pokémon's best and is not the top moveset, often an elite or legacy attack. Low usage is not claimed.

1. Score 738.6
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER
   - Walrein (Shadow) POWDER_SNOW / BLIZZARD, ICICLE_SPEAR
   - Hypno (Shadow) CONFUSION / PSYSHOCK, THUNDER_PUNCH

2. Score 736.9
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER
   - Hypno (Shadow) CONFUSION / PSYSHOCK, THUNDER_PUNCH
   - Castform (Snowy) POWDER_SNOW / BLIZZARD, WEATHER_BALL_ICE

3. Score 736.4
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Walrein (Shadow) POWDER_SNOW / BLIZZARD, ICICLE_SPEAR
   - Cofagrigus (Shadow) SHADOW_CLAW / DARK_PULSE, ENERGY_BALL

4. Score 736.0
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Walrein (Shadow) POWDER_SNOW / BLIZZARD, ICICLE_SPEAR
   - Grumpig PSYWAVE / DYNAMIC_PUNCH, MIRROR_COAT

5. Score 735.7
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER
   - Hypno (Shadow) CONFUSION / PSYSHOCK, THUNDER_PUNCH
   - Cetitan POWDER_SNOW / BODY_SLAM, ICICLE_SPEAR

6. Score 735.2
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Golisopod (Shadow) FURY_CUTTER / AQUA_JET, X_SCISSOR
   - Hypno (Shadow) CONFUSION / ICE_PUNCH, PSYSHOCK

7. Score 734.9
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Grumpig PSYWAVE / DYNAMIC_PUNCH, MIRROR_COAT
   - Castform (Snowy) POWDER_SNOW / BLIZZARD, WEATHER_BALL_ICE

8. Score 734.7
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Castform (Snowy) POWDER_SNOW / BLIZZARD, WEATHER_BALL_ICE
   - Cofagrigus (Shadow) SHADOW_CLAW / DARK_PULSE, ENERGY_BALL

9. Score 733.9
   - Shelgon (Shadow) DRAGON_BREATH / DRAGON_PULSE, TWISTER
   - Cetitan POWDER_SNOW / BODY_SLAM, ICICLE_SPEAR
   - Cofagrigus (Shadow) SHADOW_CLAW / DARK_PULSE, ENERGY_BALL

10. Score 733.6
   - Shelgon (Shadow) DRAGON_BREATH / CRUNCH, TWISTER
   - Cetitan POWDER_SNOW / AVALANCHE, ICICLE_SPEAR
   - Grumpig PSYWAVE / DYNAMIC_PUNCH, MIRROR_COAT

## What was left out

Special form-change or special-damage movesets left unscored: 2.
Charged Attack timing in the team score uses engine turns, including the Game Master turn count. It is not a measured animation clock. See issue #119.
