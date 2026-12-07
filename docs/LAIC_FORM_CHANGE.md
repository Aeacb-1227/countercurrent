# Form-change entries in the 2026 GO LAIC Cup

With the [November 24 PvPoke pin](SOURCE_REVIEW_2026-11-25.md) and the
[GBL cup rules](../data/cups/2026-go-laic.json), exactly two released forms
fit under 1,500 CP and need form-aware scoring. Cramorant and Core Minior
were omitted from the historical exhaustive run. The current matrix admits
both through the native state handlers.

| Entry | Pinned Game Master trigger | State the duel needs |
| --- | --- | --- |
| Cramorant (`cramorant`) | `charged_move` for `DIVE` or `SURF`, with a variable target form and `resetOnSwitch: true`. The two target forms return to base on their respective Gulp Missile moves. | The native handler arms Arrokuda above half HP and Pikachu at or below half HP. The next unshielded, non-instant Charged Attack triggers the missile even if Cramorant faints. The missile applies max-HP-based damage and lowers the attacker's Defense (Arrokuda) or Attack (Pikachu). Shielding preserves the armed form. |
| Minior (`minior_core`) | `battle_start` sets `minior_meteor`. Meteor has `trigger: hp`, `amount: 0.5`, and `animationTime: 5000`. Both records have `resetOnSwitch: false`. | Start with Meteor Attack and Defense from the capped form conversion. Change to Core Attack and Defense after surviving Fast or Charged Attack damage that leaves HP strictly below half. Preserve the entry specimen's HP and energy, and keep Core after switching. The 5,000 ms value is in the source record. The native state transition models HP and stats without charging that animation time to an elapsed clock. |

The remaining released form-changing entry species fail cup rules first.
`aegislash_shield` is Steel, `mimikyu` is Fairy and `morpeko_full_belly` is
Dark. The alternate forms are battle-only records. These classifications use
`Catalog.pinned()` and `eligible_species()` with the bundled LAIC cup file.

The exhaustive matrix now uses the reviewed source checks and stat
conversions in [special adapters](../countercurrent/special_adapters.py),
and the existing native mechanics in [the form duel adapter](../countercurrent/form_duel.py).
Aegislash, Mimikyu and Morpeko enter the same route in cups that admit them.
Battle-only phases remain ineligible as starting builds. An unrecognized
contract is reported as an exclusion. Static move dominance is skipped for
supported dynamic kits.

In a pinned rank-1 1,500 CP test, Cramorant with Peck and Surf loses to
Altaria with Dragon Breath and Sky Attack if the form is treated as ordinary.
With the form handler active, a Gulp Missile retaliates for 22 HP, and
Cramorant wins with 32 HP. This is a modeled matchup with zero shields on
both sides. The comparison checks that the form changes the actual scored
trajectory. [Regression](../tests/test_exhaustive_search.py)

The dated [LAIC report](LAIC_2026_EXHAUSTIVE_TOP.md) still records the older
run. No full matrix ranking has been regenerated.
