# November 25, 2026 Game Master promotion

Countercurrent pins the exact November 24 PvPoke snapshot. The
[machine-readable review](../data/pvpoke/review-2026-11-25.json) records the
source hash, Oct 29 predecessor, field-level diff and rollback information.
[Upstream revision](https://github.com/pvpoke/pvpoke/commit/797820327642f49deb8e9706492090ccac680bc7)

## Battle data changes

| Record | Reviewed change |
| --- | --- |
| Kingambit | Kowtow Cleave added to the Charged Attack and Elite lists. PvPoke records 75 power and 40 energy. Pawniard Community Day granted the move by evolution on November 21. |
| Magnezone and Shadow Magnezone | Magnet Bomb added to the Charged Attack and Elite lists. PvPoke records 70 power and 40 energy. The global Wild Area event granted the move by evolution. |
| Hisuian Sliggoo and Hisuian Goodra | Release flags changed to true after their November 6–8 in-person Wild Area debut. Their stats and move pools are unchanged. |
| Mega Chandelure | 227 base Defense, corrected reference IV spreads, true release flag, and capped-format tags are now upstream. The historical supplement already applied those fields. |
| Mega Sableye | The Super Mega tag and Night Shade+ are now upstream. They agree with the reviewed supplement. |
| Hangry Morpeko | Upstream now records the battle form's toggle on any Charged Attack. Countercurrent uses its existing native form adapter. |
| Mega Clefable | Added as a Fairy/Flying preview with Moonblast+. Its release flag is false and the source-released pool excludes it. |
| Moves | New source rows for Moonblast+, Night Shade+ and Soak. No existing move parameters changed, and the source has no selectable Soak learner. |
| Other source sections | PvPoke updated `cups`, `formats`, and `greatLeagueIneligible`. Countercurrent's bundled LAIC and ordinary Great Cup files govern its exhaustive searches. |

Release and access evidence includes the [Pawniard Community Day announcement](https://pokemongo.com/news/communityday-november-2026-pawniard),
[global Wild Area move announcement](https://pokemongo.com/gowildarea/global),
and [Sendai release announcement](https://pokemongo.com/gowildarea/sendai/gameplay?hl=en).
Elite labels describe equipment in the source. Current TM availability and
specimen ownership depend on separate evidence.

The 109 extracted CPMs are identical to the previous values, and
`DamageCalculator.js` is byte-identical to the already reviewed source. The
updated Pokémon implementation and Niantic's season rules disable the
Super Max battle-level bonus in Master League. Countercurrent keeps the
Mega+ attack multiplier and the supplied or reference specimen level in
that format. Capped formats retain their experimental downscaling path.
[Official Master League rule](https://pokemongo.com/news/go-battle-league-twilight-trails)

## PvPoke regression

Replayed all 2,610 previously recorded battle cases against the exact new
PvPoke code and Game Master. All PvPoke outcomes and final HP values were
unchanged across the four fixtures. Both Countercurrent engines matched
435 of 435 winners and 434 of 435 final HP pairs in the mechanical control.
The new fixture retains the seed-7 specimens and settings for comparison.
[Active parity procedure](../scripts/pvpoke_parity/README.md)

## November 29 coverage recheck

The expanded catalog contains 2,288 entries. All eight ledgers classified
every entry and exercised the following modelable forms with zero coverage
gaps.

| Ruleset | Modelable forms exercised |
| --- | ---: |
| Ordinary Little | 708 |
| Ordinary Great | 2,037 |
| Ordinary Ultra | 2,044 |
| Ordinary Master | 2,044 |
| Mega Great | 2,148 |
| Mega Ultra | 2,157 |
| Mega Master | 2,159 |
| Mega Halloween | 687 |

The cup opponent-name loader found zero unresolved names in the bundled
LAIC and Open Great League inputs. The full cup rankings require separate
exhaustive runs on this pin.

The [October review](SOURCE_REVIEW_2026-10-31.md) and the
[November 10 LAIC results](LAIC_2026_EXHAUSTIVE_TOP.md) describe their
original data. Rerun saved team selections before using them as current advice.
