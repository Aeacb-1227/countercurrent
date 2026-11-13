# PvPoke snapshot 2026-11-12

Retrieved 2026-11-13 from
`https://raw.githubusercontent.com/pvpoke/pvpoke/master/src/data/gamemaster.min.json`.
This is PvPoke's published table, not a Niantic server capture and not a
statement that the live game matches it.

The previous pin stays at `data/pvpoke/gamemaster-2026-10-29.json`.
The live pin is `data/pvpoke/gamemaster.json`.

| | 2026-10-29 pin | 2026-11-12 pin |
| --- | --- | --- |
| Timestamp | 2026-10-29 05:02:09 | 2026-11-12 03:17:57 |
| Species records | 1,752 | 1,753 |
| Move records | 354 | 357 |
| SHA-256 | `2ab858404ba403a8555cf16aab3e1a426b2688d4e911b8bd1b7531cef6ec7c5a` | `1d8cac793e5828ee7f8e5bec784193fcb756a0a9c4fc012b4a07dd378583ca8d` |

## Verified from the two files

No move that existed on 2026-10-29 changed type, power, energy, energy gain,
turns, cooldown, or buffs.

Three moves were added and are not on any species' ordinary fast or charged
list:

- Soak, Water, power 6, energy gain 8, 2 turns. No learner.
- Moonblast+, Fairy, power 80, energy 50, 10% attack drop. Only
  `clefable_mega` `extraChargedMoves`. The move is not marked `isMegaMove`.
- Night Shade+, Ghost, power 55, energy 45. Only `sableye_mega`
  `extraChargedMoves`. It is marked `isMegaMove`.

One species was added: `clefable_mega`, Fairy, `released` false.

`chandelure_mega` defense went from 182 to 227. It is now `released` true,
and its tags gained `include1500` and `include2500`. Attack and HP did not
change. It is Ghost/Fire.

`sableye_mega` gained the `supermega` tag. Its stats and moves did not change.

`greatLeagueIneligible` no longer lists `groudon_primal` or `kyogre_primal`.
This project's open Great League file does not apply that list.

A new cup `laic2027gbl` is titled "LAIC 2027 Championship Series Cup (GBL)".
It bans Dark, Fairy, Fire, and Steel, bans the legendary, mythical,
ultrabeast, and mega tags, and bans the same 14 species ids our
`data/cups/2026-go-laic.json` names. The older `laic2027` cup is the
championship list that allows a set of Megas. Its include list changed.
That cup is not the GBL ruleset.

## What this does not change

Open Great League in this repo leaves Megas out (`allow_megas` false).
Mega Chandelure, Mega Sableye, and Mega Clefable do not enter that search.
LAIC also bans Fire, Dark, and Fairy, and does not allow Megas, so those
three forms do not enter the 2026 GO LAIC pool either. No ordinary species
gained or lost a fast or charged move. LAIC and open Great League move
damage, energy, and base stats for the species those cups actually battle
are the same as the 2026-10-29 pin.

The LAIC search write-ups still name the October fingerprint because that
is the file those runs used. They do not need to be rerun to pick up a
move-stat change. There wasn't one.

CP multipliers were not part of this download. `data/reference/cpms_pvpoke.json`
is unchanged.
