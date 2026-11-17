# R5: measured animation time and deferred Fast Attacks

## Owner-provided evidence

The owner confirmed these mechanics and supplied measurements on November 15,
2026. They supersede the earlier request to leave both durations unknown.
The measurements were supplied by the owner; this implementation did not
independently remeasure the footage. Both constants are **MEASURED, not official**.
The owner reports that Niantic has published no official total sequence duration.

Sources: [GBL footage HwKoCakHPrk](https://youtube.com/watch?v=HwKoCakHPrk)
and [GBL footage IN9bGLpgph4](https://youtube.com/watch?v=IN9bGLpgph4).

| Constant | Default | Owner's observations | Evidence label |
| --- | --- | --- | --- |
| `CHARGED_ANIMATION_DURATION` | 10.0 seconds | Six clean sequences, button fade-out to button return: 9.60–10.60 seconds; mean 10.17 seconds; ±0.2 second measurement error | MEASURED, not official |
| `FORM_CHANGE_ANIMATION_DURATION` | 3.5 seconds extra | Two Morpeko sequences in the same footage: +3.1–3.9 seconds | MEASURED, not official |

The charge sequence includes approximately 7.0–7.4 seconds of minigame/shield
decision and 2.4–3.2 seconds of “used” text/effects. These components are
descriptive measurements, not additional increments above the 10.0-second total.
The observed ranges are sensitivity bounds, not statistical confidence intervals.

## Minior form-change time (owner decision 2026-11-16, locked)

David asked to research it, then average and lock it in. No Minior-specific
measurement was found (GO Hub Minior PvP analysis, Bulbapedia Battle-Only Form
(GO), PoGoMate PvP gimmicks guide and Serebii give the HP trigger only). Inputs:

| Input | Seconds | Kind |
| --- | --- | --- |
| PvPoke gamemaster `minior_meteor.formChange.animationTime` | 5.0 | source model value |
| Owner footage, two Morpeko form changes (3.1–3.9) | 3.5 | measured mean |
| r/PokemonGOBattleLeague 1ny73eh (Morpeko "about 3 full seconds") | 3.0 | community anecdote |
| David's estimate for Minior | 3.0 | owner estimate |

Mean 3.625 s, rounded to the 0.5 s PvP turn grid = **3.5 s**, identical to the
measured Morpeko mean. `FORM_CHANGE_ANIMATION_DURATION` (3.5 s) therefore
applies to every actual in-battle form change, Minior included. The 3.1–3.9 s
sensitivity range is unchanged. Provenance is exported as
`form_change_estimate` in every timing report (`research_engine/elapsed_clock.py`).
This closes the open Minior owner question; it is an estimate, not an
official or Minior-measured value.

## Implemented mechanics

Both switch clocks advance by the same shared charge duration for every
resolved Charged Attack, regardless of its move ID, Game Master `turns`, shield
use, or damage. Both sides remain in that atomic charge sequence; neither starts
new Fast Attacks during the animation. A cancelled second CMP charge spends
neither energy nor animation time. Two resolved CMP charges count twice.

A real form transition adds the separate form duration to both clocks. This
includes Morpeko changing after **any** Charged Attack, Aegislash, and an intact
Mimikyu's Disguise breaking. An unchanged form adds nothing. Cramorant's instant
Gulp Missile does not count as another Charged Attack sequence. Ordinary Fast
Attack turns contribute 500 milliseconds independently of animation time.

Both sides can use Fast Attacks until a charge begins. An opposing Fast Attack
in progress at that boundary is consumed and resolves after the charge's
damage, stat effects and form changes if its user survives. It uses the resulting
stats, grants energy once, and clears its progress. If its user faints, it grants
no energy and deals no damage; the trace explicitly records the cancellation.
A newly started opposing Fast Attack at the charge boundary follows this same
rule. Subsequent ordinary Fast Attacks still take their full source turn counts.

Protect Shields and Disguise block damage only; the move's buff/debuff effects
still apply according to its proc rule. The owner's confirmation withdraws the
requested suppressions in R26/R27. Their existing source-compatible effect paths
are retained. This does not convert probabilistic effects into guaranteed procs.

## Configuration and interpretation

`AnimationTimingModel` in `research_engine/elapsed_clock.py` takes integer
milliseconds within the observed ranges. Both `run_battle` and `duel` accept
`animation_timing_model`; `fight_three` forwards it. Experimental requests expose
the same configuration and include it in their cache keys:

```json
"animation_timing_model": {
  "charged_duration_ms": 9600,
  "form_change_duration_ms": 3100
}
```

Omitting the field selects 10000 and 3500 milliseconds. To test the upper observed
endpoints, use 10600 and 3900. Reports preserve the selected durations, both
observed ranges, sources, measurement label, event counts and elapsed interval.
Native battle traces also record a timing disclosure so serialized experiment
cells retain their dependence on measured durations. Switch-clock metadata flags
when the interval crosses readiness. For example, with 10000 milliseconds left,
one charge leaves 400 milliseconds at the lower endpoint and unlocks at the upper
endpoint. A result using one setting is conditional on that setting.

Resuming saved `SideState` clocks also preserves the dependence on prior charge
or form animations, even if no new animation occurs in the resumed segment.
Both native metadata and the serialized timing event disclose that inherited
dependence; the elapsed time of the new segment is still counted separately.

The older `elapsed_clock_model.extra_ms_per_charge` API remains an **explicit
synthetic comparator**, with its original 500-ms-plus-extra formula and evidence
label. It is not the default, a footage measurement, or combinable with the new
measured-range configuration. Its form transitions still receive the separate
measured increment. Its presence is disclosed in native timing metadata.

The full trajectory, public-history forecasting, human policies and independent
replay parity are still unvalidated. A measured animation duration does not make
the existing turn-cap diagnostic a real match timer, certify a ladder win rate,
or finish issue #119's broader strategic/replay acceptance work. R9/R10 and the
other review findings retain their own scope and status.

## Regression coverage

`tests/test_review_r5_owner_mechanics.py` contains the four required regressions:
equal charge duration across different moves; extra duration only on a real form
change; surviving deferred Fast Attack after stat effects; and a fainted user's
cancelled Fast Attack with zero damage/energy. All four are also run against the
last verified pre-fix source tree for the PR's before/after evidence. The KO
damage/energy guard already existed; its new cancellation audit and cleared
pending action make consumption explicit without inventing a previous energy bug.

`tests/test_review_r5_timing_integrity.py` checks measured provenance/range
validation, clock intervals, CMP cancellation, Morpeko using a non-Aura-Wheel
charge, Aegislash transitions, sensitivity-dependent switching, and instant
Gulp Missile accounting. Existing source-boundary and phase-trace tests retain
their checks with the owner-confirmed ordering. Historical policy comparisons
remain explicit synthetic fixtures where measured timing changes their premise;
the measured outcomes are asserted separately. No test is skipped or xfailed.
