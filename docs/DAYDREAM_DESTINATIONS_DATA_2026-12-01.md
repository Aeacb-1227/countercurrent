# Daydream Destinations battle data

The season began December 1, 2026 at 4 p.m. Eastern. Niantic publishes the
attack list, new power values and the direction of the energy changes.
Pokémon GO Hub supplies the specific Trainer Battle energy costs and gains.
The local overlay records 16 changed fields on 13 moves and 38 selectable
learnset additions across 28 named Pokémon.
[Official season announcement](https://pokemongo.com/news/go-battle-league-daydream-destinations) ·
[Energy and learnset cross-check](https://pokemongohub.net/post/guide/gbl-daydream-destinations-update/)

The initial December 1 source monitor found PvPoke's November 24 snapshot
(`797820327642f49deb8e9706492090ccac680bc7`) byte-identical to the existing
pin. The Pokémon, move and other section diffs were empty, and the CPM
source blob matched. The
[overlay file](../data/pvpoke/daydream-destinations-2026-12-01.json) names its
base SHA-256, exact old and new fields, and sources. It leaves the upstream
pin and its historical review in place. A later upstream promotion should
reconcile this overlay field by field before retiring it.

All named attacks already have pinned definitions. Chilling Water uses
60 power, 45 energy and a guaranteed one-stage opposing Attack drop.
It is the ordinary Charged Attack. Mega Slowbro's separate Chilling Water+
release belongs to the Tropical Paradise event and falls outside these
GBL list changes.
[Chilling Water move data](https://db.pokemongohub.net/move/488) ·
[Separate Mega Slowbro announcement](https://pokemongo.com/en/news/tropical-paradise-2026)

The announcement supplies the named base identities. The overlay models the
announced moves as regular selectable attacks on those identities. Shadow
and Mega entries of the same form inherit the equipment, and purified
entries follow the existing derived-form rules. This applies 89 moves to
69 simulator entries after expansion. PvPoke uses one Pyroar battle entry
for both announced genders. Kanto Golem and Hisuian Avalugg keep their
separate learnsets. No release flag, CP floor, damage rule or move effect was
changed. Individual TM access on a live specimen remains outside this check.

Use `--season daydream-destinations` with `countercurrent.run_search`,
`countercurrent.two_stage_team_search search`, `countercurrent.exhaustive_search`
or `countercurrent.battle_coverage`. Python callers can use
`Catalog.pinned(season="daydream-destinations")`. Use a new result directory
and keep the catalog provenance with saved reports. The existing default
and dated reports retain their historical data.

PvPoke published its Daydream snapshot during this analysis. Its 13 move
records agree with all 16 overlay fields. The 38 announced learnset additions
are present, and the fast, charged, elite and legacy move sets match for all
raw forms except Pyukumuku's separate Soak release. The upstream also changes
Mega Clefable's release flag, Shaymin reference metadata and the format list.
Those changes fall outside the announced GBL move packet. The damage and CPM
source blobs are byte-identical to the November revision. The December raw
Game Master SHA-256 is
`1157db1c1d6577e2076cb8cabfd3898fb4c539d9488978185d95e79f55555b4f`.
[Published PvPoke snapshot](https://github.com/pvpoke/pvpoke/blob/499f7ebcb201b8e615ea2f3423dbdcc1143bbd83/src/data/gamemaster.min.json)

## Reviewed Mega corrections

The initial overlay and the historical verification below describe the
December 1 GBL move packet. The current seasonal catalog also includes these
two event corrections, with the November Game Master still serving as its base:

- **Mega Clefable** debuted November 28 in Super Mega Raids. The December 1
  PvPoke snapshot sets `clefable_mega.released` to `true`, so the seasonal
  catalog includes it in source-released Mega formats.
  [Niantic debut](https://pokemongo.com/en/news/clefable-super-mega-raid-day-2026) ·
  [December 1 PvPoke snapshot](https://github.com/pvpoke/pvpoke/blob/499f7ebcb201b8e615ea2f3423dbdcc1143bbd83/src/data/gamemaster.min.json)
- **Mega Slowbro** gained Chilling Water+ in Tropical Paradise, starting
  December 1 at 10 a.m. local time. The December 3 PvPoke snapshot lists
  `CHILLING_WATER_PLUS` as Mega Slowbro's extra Charged Attack and adds its
  `supermega` tag. The sourced Trainer Battle move has 45 power, 40 energy,
  and a guaranteed one-stage opposing Attack drop. Its standard Charged Attack
  slots retain their existing pool.
  [Niantic event](https://pokemongo.com/en/news/tropical-paradise-2026) ·
  [December 3 PvPoke snapshot](https://github.com/pvpoke/pvpoke/blob/25cfce538f253dd0acbd01499be9782363546fbf/src/data/gamemaster.min.json)

The dated Mega Marowak study already applied these facts locally. Its runner
now reads both from the catalog. The dated report records the original run.

## Original December 1 verification

The Season 29 announcement checker returned exit `0` on the published
December 1 snapshot, with 76 passing checks and 13 unannounced move or
learnset differences against its frozen October 29 baseline. Those report
counts use a different baseline from the overlay review, which uses the
November 24 pin. A full promotion still requires review of the source diff.
[Checker results and exit codes](SEASON29_MOVE_UPDATE.md#checking-a-candidate-and-reviewing-promotion)

Both protected pre-season scored-report hashes matched the performance
baseline. Each policy also reproduced its 218 ordered outcome payloads and
rendered summary byte for byte. A bounded exhaustive CLI smoke run over
Boltund, Eelektrik and Flaaffy scored 38 pre-season sets and 105 Daydream sets
in separate SQLite directories. All 2,288 battle-catalog forms kept their
types, stats, level floors, release flags and tags. Format-matched opponent
name resolution stayed identical for the checked-in Open Great League and
2026 GO LAIC cup files. A fresh seasonal Open Great League loadout atlas
accounted for every form and reported zero missing forms. Stat inputs and
CPMs matched, and a fresh Eelektrik stat partition built successfully.
[Protected hashes](PERF_BASELINE.md)

All eight seasonal coverage runs classified 2,288 forms with zero model
gaps. They exercised 708–2,159 eligible entries per ruleset. The archived
PvPoke fixture reproduced 435 of 435 winners and 434 final HP pairs in both
engines. Replaying those same cases against PvPoke's published Daydream
snapshot produced the same agreement counts. Both engines also matched
28 of 28 winners and final HP pairs in focused 0–0 shield probes covering
all 13 adjusted attacks plus Chilling Water on the new snapshot.

## December 15 move review

[Official GBL notes](https://pokemongo.com/en/news/go-battle-league-daydream-destinations)
announce increased Psystrike energy. The [PvPoke December 13 Game Master](https://github.com/pvpoke/pvpoke/blob/e19c05632673bfa9b5f4ea6e4516fb76e1c5297e/src/data/gamemaster.min.json)
confirms 45 → 50 energy with power unchanged at 90. The candidate SHA-256 is
`68308dc5a862595c6b6a51ab4397201f2e1a1714a3c0609c6e50f1c60e4bf8e1`.
Use `--season daydream-destinations` for these values. The historical default
retains 45 energy for reproducibility.

The [reviewed Mega+ inventory](../data/pvpoke/daydream-mega-review-2026-12-15.json)
lists all 20 PvPoke `isMegaMove` definitions by owner, base power and energy.
Each belongs in `extraChargedMoves`. Purified variants inherit the same bonus.
The November pin already supplies 19. The overlay adds Slowbro's Chilling Water+
and enables Clefable, whose Moonblast+ was already defined.

- [Mega Finale](https://pokemongo.com/en/news/more-mega-updates-2026)
  lists Mewtwo X (Dynamic Punch+), Mewtwo Y (Future Sight+), Chesnaught,
  Delphox, Greninja, both Raichu forms, Skarmory, Falinks, Starmie,
  Victreebel, Malamar and Dragonite.
- [Staraptor](https://pokemongo.com/en/news/staraptor-super-mega-raid-day-2026),
  [Chandelure](https://pokemongo.com/en/news/chandelure-super-mega-raid-day-2026),
  [Sableye](https://pokemongo.com/en/news/halloween-part-2-2026),
  [Clefable](https://pokemongo.com/en/news/clefable-super-mega-raid-day-2026)
  and [Slowbro](https://pokemongo.com/en/news/tropical-paradise-2026)
  have separate event announcements.
- [Mega Squads](https://pokemongo.com/en/news/mega-squads-2026) confirms
  Beedrill (Fell Stinger+) and Houndoom (Dark Pulse+).

[November Pawniard Community Day](https://pokemongo.com/en/news/communityday-november-2026-pawniard)
introduced Kowtow Cleave for Kingambit. [December Community Day](https://pokemongo.com/en/news/community-day-december-2026)
offers it again. PvPoke lists it once each in Kingambit's charged and elite
pools (Dark, 75 power, 40 energy). Both lists match the November pin.
There is no further Kingambit addition in the December snapshot.

## December 28 live parity review

The November pin stays the historical default. The current-season overlay now
also carries options that shipped after the December 15 review, checked against
the official announcements and the December 23–24 PvPoke snapshot:

- **Pyukumuku** debuted December 1 with Fast Attack Soak (Water, 6 power,
  8 energy, 2 turns). The overlay sets `released` true and adds Soak.
  [Tropical Paradise](https://pokemongo.com/news/tropical-paradise-2026)
- **Mega Glalie** gained Super Max and Ice Beam+ on December 22 (Ice, 80
  power, 50 energy). [Winter Holiday](https://pokemongo.com/news/winter-holiday-2026)
- **Mega Manectric** gained Super Max and Discharge+ on October 13 (Electric,
  50 power, 35 energy). The November pin omitted that shipped option, so the
  reviewed battle supplement now supplies it on the historical default catalog
  as well. [Fall Marathon](https://pokemongo.com/news/fall-marathon-buddy-trek-2026)
- **Shaymin Land and Sky** keep their mythical identity and now carry the
  live `untradeable` tag plus the December PvPoke reference IV spreads.

Unreleased preview rows stay out of the playable pool: Mega Froslass
(January 9, 2027), Silvally and Multi-Attack (February 2027), and Armor
Cannon / Bitter Blade (January 16, 2027). Costume ranking duplicates such as
`swalotm` are not battle forms.
