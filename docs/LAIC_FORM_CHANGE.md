# Form-change entries in the 2026 GO LAIC Cup

With the [November 24 PvPoke pin](SOURCE_REVIEW_2026-11-25.md) and the
[GBL cup rules](../data/cups/2026-go-laic.json), exactly two released forms
fit under 1,500 CP and reach the exhaustive search's `formChange` exclusion.
Both are reported as `form_change_not_scored_by_the_ordinary_duel`.

| Entry | Pinned Game Master trigger | State the duel needs |
| --- | --- | --- |
| Cramorant (`cramorant`) | `charged_move` for `DIVE` or `SURF`, with a variable target form and `resetOnSwitch: true`. The two target forms return to base on their respective Gulp Missile moves. | The native handler arms Arrokuda above half HP and Pikachu at or below half HP. The next unshielded, non-instant Charged Attack triggers the missile even if Cramorant faints. The missile applies max-HP-based damage and lowers the attacker's Defense (Arrokuda) or Attack (Pikachu). Shielding preserves the armed form. |
| Minior (`minior_core`) | `battle_start` sets `minior_meteor`. Meteor has `trigger: hp`, `amount: 0.5`, and `animationTime: 5000`. Both records have `resetOnSwitch: false`. | Start with Meteor Attack and Defense from the capped form conversion. Change to Core Attack and Defense after surviving Fast or Charged Attack damage that leaves HP strictly below half. Preserve the entry specimen's HP and energy, and keep Core after switching. The 5,000 ms value is in the source record. The native state transition models HP and stats without charging that animation time to an elapsed clock. |

The remaining released form-changing entry species fail cup rules first.
`aegislash_shield` is Steel, `mimikyu` is Fairy and `morpeko_full_belly` is
Dark. The alternate forms are battle-only records. These classifications use
`Catalog.pinned()` and `eligible_species()` with the bundled LAIC cup file.

The smallest scoring increment is a form-aware 1v1 path for these two entries.
Reuse the source checks and stat conversion in
[`special_adapters.py`](../countercurrent/special_adapters.py) and the
existing handlers in
[`special_mechanics_state.py`](../research_engine/special_mechanics_state.py).
Start with a small, labeled LAIC matchup panel at 0, 1 and 2 shields. Check
that the wrapper agrees with the native battle model on missile activation,
shielding, retaliation on faint, and Minior's strict HP boundary after both
attack types. Compare ordinary matchups under matched policies before
combining the two scoring paths. The full-team tests already cover these
transitions in `test_special_adapters.py` and `test_dynamic_form_entries.py`.
The exhaustive [LAIC report](LAIC_2026_EXHAUSTIVE_TOP.md) leaves both entries
unscored.
