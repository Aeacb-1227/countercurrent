# Game Master review lists, 2026-11-14

Supporting tables for findings R50 and R53 in
`docs/REVIEW_2026-11-13.md`. These are observations from the pinned
`data/pvpoke/gamemaster.json` (timestamp 2026-11-12 03:17:57) against
the official dump `alexelgt/game_masters` `GAME_MASTER.json` (batch
2026-11-11 01:25:39 ET).

## R50. `shadowPokemon` list problems

The typo and the missing Shadow form are the Medium issue. The rest is
R52 (Low).

| Kind | Id | Notes |
| --- | --- | --- |
| Typo, not a species id | `morellul` | Official Morelull is Shadow-eligible. Pin has `morelull` with no `shadoweligible` tag and no `morelull_shadow`. |
| Duplicate list entries | `meowth`, `persian`, `gardevoir_mega`, `salamence_mega`, `exeggutor_alolan` | Each appears twice. |
| Mega ids with no `*_mega_shadow` species | `venusaur_mega`, `charizard_mega_x`, `charizard_mega_y`, `beedrill_mega`, `alakazam_mega`, `gyarados_mega`, `ampharos_mega`, `scizor_mega`, `houndoom_mega`, `tyranitar_mega`, `swampert_mega`, `gardevoir_mega`, `banette_mega`, `gallade_mega`, `sableye_mega`, `salamence_mega`, `abomasnow_mega`, `sharpedo_mega`, `pinsir_mega`, `mawile_mega`, `metagross_mega`, `mewtwo_mega_x`, `mewtwo_mega_y`, `aggron_mega`, `manectric_mega`, `latios_mega`, `latias_mega`, `sceptile_mega`, `blaziken_mega` | Same id set the expander cannot turn into a Shadow Mega. |
| Shadow species also tagged `shadoweligible` | `kadabra_shadow`, `sharpedo_shadow` | Tag should be `shadow` only. |

## R53. Unreleased pin forms whose movepools do not match official

All of these have `released` false. Official values are from the
matching `pokemonSettings` template (including elite quick/cinematic
moves). Pin stub pools are summarized, not exhaustive.

| Pin `speciesId` | Official gap |
| --- | --- |
| `cyclizar` | Official `cinematicMoves` include `TRAILBLAZE`. Pin charged moves are only Dragon Claw and Body Slam. |
| `eternatus_eternamax` | Official `eliteCinematicMove` is `DYNAMAX_CANNON`. Pin does not have that move; charged pool is Sludge Bomb, Flamethrower, Hyper Beam. |
| `toxtricity_amped` | Official Amped includes `SWIFT`. Pin form omits it. The released default `toxtricity` already has Swift. |
| `toxtricity_low_key` | Official Low Key includes `SWIFT`. Pin form omits it. |
| `basculegion_male` | Pin is Splash / Struggle. Official has a real Water/Ghost pool (not copied here in full; replace the stub from the official template). |
| `basculegion_female` | Same stub as male, with the female official stats already on the pin (199 / 144 / 260). |
| `miraidon`, `miraidon_ultimate` | Pin fast move is Dragon Tail (or similar stub). Official has `DRAGON_BREATH`. |
| `terapagos` | Pin has Splash. Official has `TAKE_DOWN`. |
| `magearna` | Pin has Struggle. Official has a real pool, not Splash-only. |
| `necrozma_ultra` | Pin copies the base Necrozma charged pool and does not use official Ultra moves (official also lists `SPLASH` as a fast move, which the pin does not). Recheck the official template when filling this form; do not invent Ultra-only moves that official does not have. |

Signature moves that official combat defines but official species
templates omit (Roar of Time, Spacial Rend, Freeze Shock, Ice Burn,
Sunsteel Strike, Moongeist Beam, Behemoth Blade, Behemoth Bash, Dragon
Ascent) are already on the pin as `legacyMoves` or elite. Those were
treated as special-acquisition encodings, not as pin errors.
