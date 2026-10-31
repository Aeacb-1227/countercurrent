# Countercurrent data provenance

## Pinned references (2026-10-09 initial import)

| Dataset | File | Reference | Observed upstream blob |
| --- | --- | --- | --- |
| Species, form, moveset, moves | `data/pvpoke/gamemaster.json` | [PvPoke source](https://github.com/pvpoke/pvpoke/blob/master/src/data/gamemaster.min.json) | `12efea0394f67726db8b2a1f80e8aedd5e4a7a93` |
| Half-level CP multipliers, 1.0 through 55.0 | `data/reference/cpms_pvpoke.json` | [PvPoke Pokémon implementation](https://github.com/pvpoke/pvpoke/blob/master/src/js/pokemon/Pokemon.js) | `a6a0bfbae03a81b6a0772252908ff1865e9ebdfc` |

The table above records the 2026-10-09 initial import. The checked-in Game Master is the later reviewed promotion in `data/pvpoke/review-2026-10-12.json`: internal timestamp **2026-10-10 00:17:18**, 1,751 species/form records, 352 move records, sha256 `b0d532faaba5e81f449ff5af4943ffb419bcaa119e7f75ddaa16334ccb326f55`, upstream commit `c15fb6f7e8613169740d904d6f96baa1824de480`. Source format follows PvPoke conventions. PvPoke is MIT-licensed; original license reproduced in `third_party/PVPOKE_LICENSE.txt`.

**These are reference snapshots, not first-party Niantic certification.** PvPoke's `released` field is retained as a third-party declaration. Move pools indicate what the source model treats as selectable; they do not establish an Elite TM, legacy, field availability, or cup rule independent of the source.

## Why we pin a version

A battle outcome predicted using one move-stat table cannot be assumed to hold when a move's damage or energy changes. Reproducible reports must include at least a Game Master fingerprint and rules/CPM version. A source diff is an *observation*, not an automatic replacement of trusted mechanics.

## Full-source integrity

`countercurrent/source_audit.py` validates counts, identifiers, duplicate species, move references, stat ranges, types, move timing/energy, source release flags and reference spreads. It never rejects something solely because its name is not in a list of accepted Pokémon.

When the source reports a Great League reference IV spread below the species `levelFloor`, the reference is retained for provenance but **must not be treated as an obtainable specimen**. The IV scanner uses the actual level floor instead. Whether the species is *truly available* still requires an independent availability source.

## Automatic checks

On the main branch, `.github/workflows/monitor.yml` is scheduled at minute 17 every three hours. It downloads the upstream Game Master **and** the raw PvPoke `Pokemon.js` source associated with the pinned CP multiplier table. It checks integrity, records version fingerprints, and compares Game Master records and the complete JavaScript blob SHA to their pinned versions before uploading review artifacts. Any JavaScript change creates a review alert, even with an unchanged Game Master, but may only reflect unrelated code edits—not altered multipliers. The issue deduplication key combines both observed sources. Pinned values are **never** updated automatically. When a material Game Master or CPM-source change is detected it opens a review issue per combined source fingerprint; it does **not** automatically update the pinned snapshot.

Scheduled GitHub Actions can be delayed or omitted. The monitor is not instantaneous, and a malformed upstream feed may fail the job before an issue can be created. Workflow failures should therefore also be watched.

## Empirical meta observations

`countercurrent/observations.py` accepts JSONL battle events with date, source kind, exact cup/format, Elo (only if known), lead, revealed backline and revealed moves. `null` means unknown, not absent. Recency-weighted sample shares are descriptive and explicitly *not* population estimates: nonrandom sources, selective submissions and duplicate submitters still require robust calibration.

## Next independent validations

- Niantic/official availability and active league rule signals.
- Auditable coverage for special mechanics, seasonal changes and new level caps.
- PvPoke parity with a headless upstream runtime and independent edge cases.
- Recurrent player-behavior calibration against held-out logged battle decisions.
- Whole-team adaptive search rather than independent 1v1 matchup ranking.
