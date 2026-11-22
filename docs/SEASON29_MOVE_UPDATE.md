# Season 29 move update (December 2026)

**Status on 2026-11-22: announced, not shipped.** The pinned Game Master is
unchanged. Do not simulate Season 29 until the shipped data passes the check
below.

The changes were shown during the 2027 LAIC livestream on 2026-11-21. There is
no written pokemongo.com post yet. The stream graphic gives exact Trainer Battle
power for most changes and only a direction ("increased" or "decreased") for
energy. PvPoke master (last Game Master commit 2026-11-20) does not include
them yet. Sources and the full list are in
[`data/announcements/gbl-season29-2026-12.json`](../data/announcements/gbl-season29-2026-12.json).

## Announced attack changes (Trainer Battles)

| Move | Field | Pre-season (pinned) | Announced |
| --- | --- | --- | --- |
| Rock Throw | energy gain | 5 (8 power, 2 turns) | decreased |
| Psystrike | energy | 45 | increased |
| Rock Slide | power / energy | 75 / 45 | 70 / decreased |
| Mud Bomb | power / energy | 65 / 45 | 75 / increased |
| Sandsear Storm | power | 60 | 70 |
| Wildbolt Storm | power | 60 | 70 |
| Bleakwind Storm | power | 60 | 70 |
| Heat Wave | power | 75 | 85 |
| Brutal Swing | power | 55 | 60 |
| Dig | energy | 50 | decreased |
| Triple Axel | energy | 45 | decreased |
| Cross Chop | power | 55 | 60 |
| Synchronoise | power / energy | 80 / 50 | 65 / decreased |

Every announced old power matches the pinned file.

## Announced new moves (from Japanese summaries)

Fast: Flaaffy Thunder Shock; Eelektrik and Boltund Volt Switch; Electabuzz
Karate Chop; Sudowoodo and Carracosta Low Kick; Wartortle Waterfall.

Charged: Eelektrik Lunge, Aqua Tail; Eelektross Lunge, Psychic Fangs; Boltund
Psychic Fangs, Dig; Electabuzz Wild Charge, Cross Chop; Alolan Graveler Earth
Power, Rock Slide; Alolan Golem Brick Break, Rock Slide; Armaldo and
Carracosta Rock Slide; Hariyama, Abomasnow, Avalugg and Palossand Chilling
Water; Beartic Brick Break; Garganacl Dynamic Punch; Staraptor Blaze Kick;
Drampa Heat Wave; Clefable Mystical Fire; Regice Ice Beam; Starmie and Flamigo
Triple Axel; Litleo and Pyroar Swift; Tyrunt Psychic Fangs; Regirock Meteor
Beam; Omastar Scald.

Open disagreement: one summary says Eelektrik and Eelektross get Leech Life
instead of Lunge. Two say Lunge. The checker assumes Lunge; the shipped data
decides.

## Applying it when the data ships

1. Run `python -m countercurrent.season_update` (checks PvPoke master against
   the frozen pre-season pin). Exit 0 means every announced item matches; 1
   means a contradiction; 2 means still pending. `UNANNOUNCED` lines are
   changes the stream did not mention. Review each one.
2. Run `python scripts/season29_probe.py <candidate file>` and compare with the
   table below.
3. Promote the snapshot the usual way (new `data/pvpoke/review-*.json`, a
   source review doc, and an update to the tests that lock the current pin, such
   as `tests/test_reviewed_source_2026_10_31.py`). Record the exact new energies
   in the review doc.
4. After promotion, earlier search results, saved histories, loadout atlases and
   docs such as `LAIC_2026_EXHAUSTIVE_TOP.md` are pre-season results. Rebuild
   any atlas and rerun searches before using them for Season 29.

## Damage probe (Great League, fixed IVs)

`scripts/season29_probe.py` uses the engine's own damage function. Energy does
not affect these numbers, so they are exact once the powers ship.

| Attacker | Move | Defender | Pre-season damage (hits to KO) | Season 29 damage (hits to KO) |
| --- | --- | --- | --- | --- |
| Machamp | Cross Chop | Registeel | 49 (3) | 54 (3) |
| Machamp | Rock Slide | Azumarill | 50 (4) | 46 (5) |
| Quagsire | Mud Bomb | Registeel | 48 (3) | 55 (3) |
| Landorus (Therian) | Sandsear Storm | Registeel | 59 (3) | 68 (2) |
| Thundurus (Therian) | Wildbolt Storm | Azumarill | 87 (3) | 101 (2) |
| Tornadus (Therian) | Bleakwind Storm | Azumarill | 47 (5) | 55 (4) |
| Magcargo | Heat Wave | Registeel | 55 (3) | 62 (3) |
| Galarian Weezing | Brutal Swing | Azumarill | 20 (10) | 22 (9) |
| Gardevoir | Synchronoise | Azumarill | 64 (3) | 52 (4) |

Hits to KO assume no shields and no stat stages. Bleakwind, Sandsear and
Wildbolt Storm lower the target's Attack, not Defense, so later hits do the
same damage. The Machamp Cross Chop value was also checked by hand with the
plain formula.
