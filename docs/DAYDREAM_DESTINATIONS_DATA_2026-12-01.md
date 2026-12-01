# Daydream Destinations battle data

The season began December 1, 2026 at 4 p.m. Eastern. Niantic publishes the
attack list, new power values and the direction of the energy changes.
Pokémon GO Hub supplies the specific Trainer Battle energy costs and gains.
The local overlay records 16 changed fields on 13 moves and 38 selectable
learnset additions across 28 named Pokémon.
[Official season announcement](https://pokemongo.com/news/go-battle-league-daydream-destinations) ·
[Energy and learnset cross-check](https://pokemongohub.net/post/guide/gbl-daydream-destinations-update/)

The December 1 source monitor found PvPoke's November 24 snapshot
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
and dated reports retain their historical data. Upstream PvPoke still has no
matching Daydream snapshot for an independent season parity fixture.
