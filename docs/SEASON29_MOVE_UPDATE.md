# Season 29 move update (December 2026)

**Release status.** Daydream Destinations began December 1, 2026 at 4 p.m.
Eastern. PvPoke published the move and learnset changes in snapshot
[`499f7eb`](https://github.com/pvpoke/pvpoke/blob/499f7ebcb201b8e615ea2f3423dbdcc1143bbd83/src/data/gamemaster.min.json).
Countercurrent offers the reviewed move and learnset changes through
`--season daydream-destinations` in supported commands. The default uses the
November 24 pin. A full December snapshot promotion still requires review.
[Official season announcement](https://pokemongo.com/news/go-battle-league-daydream-destinations) ·
[Overlay and snapshot review](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md)

The [checker spec](../data/announcements/gbl-season29-2026-12.json) records the
November 21 LAIC announcement and its frozen October 29 comparison baseline.
The stream gave exact powers and directions for energy changes. The December
snapshot supplies the exact values.

## Announced attack changes (Trainer Battles)

| Move | Field | Pre-season baseline | Announced |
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

The published PvPoke snapshot includes Lunge for Eelektrik and Eelektross,
resolving the conflicting pre-release summaries for this candidate.

## Checking a candidate and reviewing promotion

Run `python -m countercurrent.season_update --candidate <file>` against a local
snapshot. Omitting `--candidate` checks PvPoke master. The default baseline is
the committed fixture named in the spec. The checker verifies its SHA-256
before comparing, including in shallow checkouts.

| Exit code | Meaning |
| --- | --- |
| `0` | Every announcement check passed. The report can still include `UNANNOUNCED` differences. |
| `1` | At least one announcement check failed, even if other items are pending. |
| `2` | At least one announcement check is pending and none failed. |

This behavior is intentional. The checker answers whether the candidate
matches the announcement and surfaces other move and learnset changes for
human review. Review every `UNANNOUNCED` entry and use the full source diff to
check release flags, metadata and other changes outside the checker's scope
before promoting the snapshot.
[Data-update checklist](TODO_FOR_AGENTS.md#standing-rule-every-data-update-re-verifies-what-depends-on-it)

The December 1 snapshot above returned exit `0` with 76 `PASS` checks and
13 `UNANNOUNCED` entries against the frozen baseline. Those entries include
Mega learnset inheritance and separate changes such as Pyukumuku's Soak.
The snapshot shows Rock Throw gaining 4 energy, and costs of 50 for
Psystrike, 40 for Rock Slide, 50 for Mud Bomb, 45 for Dig, 40 for Triple Axel
and 35 for Synchronoise.

Run `python scripts/season29_probe.py <candidate file>` to reproduce the
damage table. All nine candidate rows below matched the December 1 snapshot.
Keep pre-season results and caches tied to their original data and rerun
searches and rebuild atlases before using them for Season 29.

## Damage probe (Great League, fixed IVs)

`scripts/season29_probe.py` uses the engine's own damage function. The damage values use the fixed builds and published powers.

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
