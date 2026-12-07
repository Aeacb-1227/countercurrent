# December 1, 2026 Game Master review

The PvPoke candidate matched the existing November 24 Game Master byte for
byte. It contains 1,753 Pokémon and form records and 357 moves. The source
timestamp is `2026-11-24 16:56:51`, and the SHA-256 is
`d8e690f82c24d4037e3bb15ff664b63ff7a11005e8255e40c903e1b01712009b`.
PvPoke's latest commit touching the Game Master was still `797820327642`.
[PvPoke commit](https://github.com/pvpoke/pvpoke/commit/797820327642f49deb8e9706492090ccac680bc7) ·
[November promotion](SOURCE_REVIEW_2026-11-25.md)

The monitor found zero added, removed, or modified Pokémon, moves, or
non-metadata sections. The CPM source, `Pokemon.js`, still had the pinned
Git blob SHA `2935ecf78fece4e088c1717d730afd2d66145b3c`.
[CPM provenance](DATA_PROVENANCE.md)

There was no candidate to promote. Season 29's announced move changes were
still absent from the observed PvPoke source. The announcement checker is
on the open preparation PR and was outside this checkout. This review covers
PvPoke source only. [Season 29 preparation PR](https://github.com/Aeacb-1227/countercurrent/pull/147)

```bash
python -m countercurrent.source_monitor --output build/source-monitor
cmp data/pvpoke/gamemaster.json build/source-monitor/gamemaster.json
```

The monitor and byte comparison both exited successfully. The monitor writes
the full comparison and CPM-source check to `diff.json` and
`cpm-source-review.json` in the output directory.
