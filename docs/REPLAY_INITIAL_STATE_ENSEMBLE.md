# Replay initial-state uncertainty — bounded correlated hypotheses

**Status:** Experimental research infrastructure, not independently verified
2026 Pokémon GO replay parity or a live-legal team evaluator.

## Problem this solves

The existing explicit recorded-action scheduler reconstructs what both
players did, and the video-observation comparator checks only visible
Pokémon, shields, revealed attacks, HP bars and bounded energy estimates
against its phase trace. But footage rarely proves opponent IVs, level,
maximum HP, stored energy or bench condition. Substituting one PvPoke
reference-IV specimen for the true unknown state gives false confidence.

The new research_engine/replay_initial_state_ensemble.py tests several
**individually sourced, internally correlated starting-state hypotheses**
against the SAME recorded action timeline and the SAME video evidence.
It never selects one matching hypothesis as the proven real opponent.

## API contract

- **InitialOption(label, combatant, basis, evidence_ref)**: a complete
  hypothesized initial Pokémon state, including Attack, Defense, HP, max HP,
  energy and other battle state. Provenance is caller-declared.
- **MemberAxis(side, slot, options)**: alternatives for exactly one of the six
  members, preserving form identity, types, Shadow status and equipped moves.
- **iv_level_option(...)**: computes complete correlated CP-capped stats from
  a caller-supplied exact IV, level, remaining HP and stored energy using the
  pinned source. It does not guess unknown IVs or pretend the resulting
  specimen is owned or representative.
- **run_initial_state_ensemble(a, b, frames, evidence, axes)**: evaluates
  every Cartesian-product combination. Reports, for each variant, whether
  all provided observations agree, one or more disagree, or the action
  schedule cannot be executed legally under those assumptions. A selected
  Charged Attack requiring more energy than hypothesized counts as a
  replay execution error, not as a camera-observation mismatch.
- Strict compute limits: at most 6 member axes, 16 options per axis, and
  128 total initial-state branches; oversize requests are rejected rather
  than silently truncated.
- Each branch has a SHA256 digest of the COMPLETE six-member starting state,
  including members not varied. Sensitive raw hypothetical stats are not
  copied into the output report.
- Results explicitly deny exhaustive opponent coverage, exact hidden-IV
  authentication, live-game parity and strategic ranking. A fraction of
  matching branches is NEVER a statistical win probability.

The implementation is an importable Python research API. No mobile
interface, account sync, automated video extraction or private collection
import exists yet.

## Example: two hypothetical opponent starting energies

~~~python
from dataclasses import replace
from replay_initial_state_ensemble import (
    InitialOption, MemberAxis, run_initial_state_ensemble
)

# base_a / base_b are explicitly built SideState objects.
# frames is a reviewed tuple of recorded TurnFrame actions.
# evidence uses the existing observational_parity schema.
original = base_b.members[0].combatant
variants = (
    InitialOption("energy-30", replace(original, energy=30),
                  "unverified_scenario", "local-hypothesis-a"),
    InitialOption("energy-40", replace(original, energy=40),
                  "unverified_scenario", "local-hypothesis-b"),
)
report = run_initial_state_ensemble(
    base_a, base_b, frames, evidence,
    (MemberAxis("b", 0, variants),)
)
~~~

30 and 40 energy are sensitivity-test cases, NOT assertions that an actual
opponent had either amount. One can similarly enumerate explicitly
computed IV/level/HP/energy combinations, keeping Attack, Defense and HP
correlated to a single legal IV and level source.

Recorded selected move **execution events** now accompany every branch
into the visible video comparator. Equipping a move does not prove that
a given cast happened; post-CMP canceled Charged Attacks will not pass
a direct observed cast merely because they were equipped. Action events
still inherit the recording's unverified provenance.

## What matching means

A matching branch means only that, **under one declared candidate start
and experimental mechanics**, all individually submitted visible/derived
observations agree. It does not prove true IVs, the engine's full hidden
game state, win probabilities, player skill or source-recording authenticity.
If several branches match, those branches remain observationally
indistinguishable under the supplied constraints. If all fail, it may be
an incorrect source hypothesis, invalid annotation, missing action,
unsupported mechanic or mistaken simulator rule.

## Remaining correctness gates

1. Independently reviewed licensed October 2026 full 3v3 recordings with
   authenticated provenance and action timelines
2. Independently sourced known team builds and appropriately broad
   uncertainty over opponent IVs, level, bench HP, stored energy and moves
3. True frame-to-phase alignment, including CMP, all 1–5-turn attacks,
   Charged Attack shield ordering, voluntary and forced switches,
   zero-turn post-charge swaps and form-specific changes
4. Independent negative controls and held-out recordings, with acceptance
   criteria specified before examining held-out outcomes
5. A separate representative human opponent-policy model and test of
   team recommendation performance, neither supplied by this ensemble

See open issue #29 (mechanics parity) and #33 (full team optimizer).
Personal account ownership and previous battle logs are never imported;
unlisted owned status remains unknown.
