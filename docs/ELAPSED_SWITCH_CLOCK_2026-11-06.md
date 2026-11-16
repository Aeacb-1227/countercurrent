# Conditional real-elapsed switch-clock sensitivity — November 6, 2026

**Current status, November 15:** R5 now uses the owner's measured shared
10.0-second charge sequences and separate 3.5-second form increments by default,
with configurable observed ranges and provenance. See
[R5_MEASURED_ANIMATION_TIMING.md](R5_MEASURED_ANIMATION_TIMING.md).
Independent full-trajectory timing and intelligent timing policies remain
unvalidated. The implementation notes below describe the historical explicit
synthetic comparator, which remains available and is no longer the default.
This is the first mechanical increment toward critical [issue #119](https://github.com/Aeacb-1227/countercurrent/issues/119),
not a declaration that the battle simulator is game-accurate.

## Why this matters

Pokémon GO makes combat decisions in half-second PvP turns. The ordinary voluntary
switch lock is **45 seconds of real elapsed time**, and it does **not stop**
during the Charged Attack mini-game. The official June 2026 PvP changes give
one-turn normal quick swaps, zero-turn end-of-Charged swaps, charged-first
resolution, and swaps before damage. They do **not** provide a universal real
animation/mini-game/shield prompt duration.

Previously, `ordinary_team_battle.SideState.tick()` advanced a synthetic
90-turn switch countdown exactly once per action turn, including Charged
Attacks. A nearly expired clock could therefore look locked after a Charged
Attack even if the corresponding real-time animation would have unlocked it.
Opposite timing errors were also possible. That legacy default has now been
replaced by the measured animation clock. The explicit synthetic comparator
below remains available for historical sensitivity cases.

Sources:
- [2026 official turn/swap behavior](https://pokemongo.com/news/pvp-updates2026)
- [Trainer Battle cooldown and animation behavior](https://bulbapedia.bulbagarden.net/wiki/Trainer_Battle_(GO))
- [current evidence and independent replay acceptance](2026_TURN_MECHANICS_PARITY.md)

## Historical explicit synthetic comparator

- `research_engine/elapsed_clock.py`: `ElapsedClockModel` requires an explicit
  nonnegative integer `extra_ms_per_charge`, optionally trace-linked with
  `evidence_basis="timestamped_trace_pending_review"` and a `source_id`.
  The value is the **additional real duration beyond the regular 500 ms turn**.
  It is **not** a claimed measured duration unless independently documented.
  Default basis is `synthetic_sensitivity`.
- `SideState.switch_remaining_ms` is authoritative **only when the model is
  explicitly enabled**. The old `switch_clock` becomes a ceiling-rounded
  compatibility projection. Normal quick switches start 45,000 ms; a turn
  decrements 500 ms. A Charged Attack decrements 500 ms **plus explicit extra
  time for each attack that actually resolves**. Both players' cooldowns
  advance during that interval. A CMP-cancelled second attack adds no fake
  animation time. Fast Attack progress still advances only one action turn.
- A voluntary or end-of-Charged switch consults the authoritative real-time
  clock if present; ordinary quick swaps still cost a turn and end-of-Charged
  swaps cost zero additional turns. Forced replacements do not start a new
  voluntary cooldown.
- `run_battle(..., elapsed_clock_model=ElapsedClockModel(...))` accepts the
  research hypothesis. `BattleRecord.switch_timing_basis` and
  `BattleRecord.elapsed_real_ms` disclose which model was used. No
  `BattleRecord` becomes eligible for certified strategic ranking.
- `countercurrent.experiments.experiment_request` and normal experimental
  search requests can opt in with this exact field:

```json
"elapsed_clock_model": {
  "extra_ms_per_charge": 8000,
  "evidence_basis": "synthetic_sensitivity"
}
```

**8000 is an illustrative hypothetical duration, not an actual GO animation
measurement.** Omit the field for the measured animation default described in
the current R5 note. A timestamped trace
basis requires `source_id` but is still pending independent review. Research
cache keys include the complete model, so hypotheses are not accidentally
reused across different timing assumptions. Reports include the model and
`elapsed_clock_calibrated_to_live_play: false`.

## Targeted acceptance and limitations

Tests: `research_engine/test_elapsed_clock.py` and
`tests/test_elapsed_clock_integration.py` cover late/early post-charge swaps,
two resolved charges, a cancelled second CMP charge, one-turn quick swaps,
exact millisecond math, invalid timing inputs, cache separation and
non-certification. The full existing test suite remains mandatory.

The historical acceptance work below remains broader than R5. The owner has
now supplied the charge/form observations and configurable ranges described in
the current note; independent full-trajectory acceptance still blocks claims of
validated live strategic advantage:

1. Independently timestamp multiple real 2026 battle traces, including 0/1/2
   shield prompts, either/both players throwing, multiple CMP charges, opponent
   replacement waits, form animations and game pauses; retain source/date and
   reproducible timestamp extraction. Do not invent a universal duration.
2. Model observed ranges or per-event timing intervals, not only one
   caller-declared constant; branch or abstain when opposite switch decisions
   become legal at different possible clock times.
3. Reconcile public-information history/catch/banking policies against **real
   time** for switch cooldown, not just the old estimated 90 turns. Until then,
   their probabilities and strategic rankings are unvalidated.
4. Test pending Fast Attack/forced faint/replacement and post-charge swap for
   both players on real recordings; verify the 2026 phase ordering and
   outstanding special-form/Mega cases against independent footage.
5. Evaluate whole-team throw/farm/bank/shield/counter-switch strategies under
   the verified timings, with opponent best-response and execution robustness.
   Then run frozen later-game holdouts before making claimed win-rate gains.

**Do not** hard-code the example duration into default candidate search or
interpret success on synthetic scenarios as a player-Elo win probability.
