# Countercurrent data provenance

## Pinned references

| Dataset | File | Reference | Observed upstream blob |
| --- | --- | --- | --- |
| Species, form, moveset, moves | `data/pvpoke/gamemaster.json` | [PvPoke source](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/data/gamemaster.min.json) | `a3c436908774a3b0e26f2dbc0f430fe1e4b4fd5c` |
| Half-level CP multipliers, 1.0 through 55.0 | `data/reference/cpms_pvpoke.json` | [PvPoke Pokémon implementation](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/pokemon/Pokemon.js) | `2935ecf78fece4e088c1717d730afd2d66145b3c` |

The checked-in Game Master has internal timestamp **2026-11-24 16:56:51**,
1,753 species/form records and 357 move records. Its SHA-256 is
`d8e690f82c24d4037e3bb15ff664b63ff7a11005e8255e40c903e1b01712009b`.
See the [November promotion review](SOURCE_REVIEW_2026-11-25.md).

Headless searches can opt into the December 1 GBL move and learnset update
with `--season daydream-destinations`. The overlay is anchored to this exact
November snapshot, and its fingerprint travels with seasonal reports.
The December 28 review adds the shipped Pyukumuku, Mega Glalie Ice Beam+,
Mega Manectric Discharge+ and Shaymin metadata updates without replacing
the November pin.
[Daydream data review](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md)

Earlier pins stay in Git and are not the live file:

- 2026-10-09 import blob `12efea0394f67726db8b2a1f80e8aedd5e4a7a93`.
- Reviewed promotion `data/pvpoke/review-2026-10-12.json`: internal timestamp **2026-10-10 00:17:18**, 1,751 species/form records, 352 move records, sha256 `b0d532faaba5e81f449ff5af4943ffb419bcaa119e7f75ddaa16334ccb326f55`, upstream commit `c15fb6f7e8613169740d904d6f96baa1824de480`.
- [October 31 promotion](SOURCE_REVIEW_2026-10-31.md) used upstream commit
  `6477226670913974993c1f7c936331d55cd7d893` and SHA-256
  `2ab858404ba403a8555cf16aab3e1a426b2688d4e911b8bd1b7531cef6ec7c5a`.

Source format follows PvPoke conventions. PvPoke is MIT-licensed; original license reproduced in `third_party/PVPOKE_LICENSE.txt`.

The November `Pokemon.js` hash changed. All 109 multiplier values still
match the checked-in table. The provenance was refreshed after comparing the
array and reviewing the separate Super Max level behavior.

**These are reference snapshots, not first-party Niantic certification.** PvPoke's `released` field is retained as a third-party declaration. Move pools indicate what the source model treats as selectable; they do not establish an Elite TM, legacy, field availability, or cup rule independent of the source.

## Why we pin a version

A battle outcome predicted using one move-stat table cannot be assumed to hold when a move's damage or energy changes. Reproducible reports must include at least a Game Master fingerprint and rules/CPM version. A source diff is an *observation*, not an automatic replacement of trusted mechanics.

## Full-source integrity

`countercurrent/source_audit.py` validates counts, identifiers, duplicate species, move references, stat ranges, types, move timing/energy, source release flags and reference spreads. It never rejects something solely because its name is not in a list of accepted Pokémon.

When the source reports a Great League reference IV spread below the species `levelFloor`, the reference is retained for provenance but **must not be treated as an obtainable specimen**. The IV scanner uses the actual level floor instead. Whether the species is *truly available* still requires an independent availability source.

## Automatic checks

On the main branch, `.github/workflows/monitor.yml` is scheduled twice a day (11:17 and 23:17 UTC), and every three hours on December 1–3 for the Season 29 data drop, to stay inside the GitHub Free Actions allowance (see [ACTIONS_BUDGET.md](ACTIONS_BUDGET.md)). It downloads the upstream Game Master **and** the raw PvPoke `Pokemon.js` source associated with the pinned CP multiplier table. It checks integrity, records version fingerprints, and compares Game Master records and the complete JavaScript blob SHA to their pinned versions before uploading review artifacts. Any JavaScript change creates a review alert, even with an unchanged Game Master, but may only reflect unrelated code edits—not altered multipliers. The issue deduplication key combines both observed sources. Pinned values are **never** updated automatically. When a material Game Master or CPM-source change is detected it opens a review issue per combined source fingerprint; it does **not** automatically update the pinned snapshot.

Scheduled GitHub Actions can be delayed or omitted. The monitor is not instantaneous, and a malformed upstream feed may fail the job before an issue can be created. Workflow failures should therefore also be watched.

## Empirical meta observations

`countercurrent/observations.py` accepts JSONL battle events with date, source kind, exact cup/format, Elo (only if known), lead, revealed backline and revealed moves. `null` means unknown, not absent. Recency-weighted sample shares are descriptive and explicitly *not* population estimates: nonrandom sources, selective submissions and duplicate submitters still require robust calibration.

Reviewed owner notes live in `data/battle_logs/`. A blank battle date is unknown; the day the note arrived is not a substitute. Opponent-only copies live in `data/meta/` and omit wins, ratings, and the owner's team. Those files are not a population sample. Raw battle dumps from other sites are not added unless their terms allow republication. Videos, consent records, and exact private rosters stay outside Git.

## Next independent validations

- Niantic/official availability and active league rule signals.
- Auditable coverage for special mechanics, seasonal changes and new level caps.
- PvPoke parity with a headless upstream runtime and independent edge cases.
- Recurrent player-behavior calibration against held-out logged battle decisions.
- Whole-team adaptive search rather than independent 1v1 matchup ranking.
