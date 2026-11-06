# Current status pointer

Read [CURRENT_PLAN](CURRENT_PLAN.md) for active priorities. This comparator is
implemented; independent live-game parity is not established by its synthetic
fixtures. Three source-connected Mega charged slots are supported. Do not infer
hidden exact opponent state from footage merely to fill this protocol.

# Full-team phase trace comparator — experimental acceptance harness

This module advances issue #29 by making individual intermediate transitions
of the **experimental** 3v3 engine externally observable and machine-comparable.

It does **not** claim the model's phases/turns match Pokémon GO in October 2026.

## Supported phase observation contract

The ordinary battle runner now accepts the optional callback named
phase_observer, receiving (phase_name, side_a, side_b, elapsed_turns).
It does not influence decisions or change results.

Supported labels include:
- ready: forced substitutions processed, before action selection
- after_catch: explicit policy-driven attempted catch
- after_charged: all legal Charged Attacks in the selected sequence resolved
- after_fast_resolution: queued or completed Fast Attacks processed
- after_tick: timers and pending Fast Attack clocks advanced
- after_post_charge_swap: voluntary end-of-charge 2026 zero-turn swap window processed
- after_voluntary_swaps: normal-turn voluntary swap actions processed

Capture each phase with phase_trace_parity.capture_phase. The resulting
serializable checkpoint contains all three members of both teams, actual
HP, energy, attack/defense stages, base combat stats, shields, active indices,
switch clocks, pending Fast Attack clocks and special-form state.

~~~python
from ordinary_team_battle import run_battle
from phase_trace_parity import capture_phase, compare_phase_traces

checkpoints = []
result = run_battle(
    side_a, side_b, policy_a, policy_b,
    phase_observer=lambda phase, a, b, turn:
        checkpoints.append(capture_phase(phase, a, b, turn)),
)
~~~

Use compare_phase_traces(expected, observed, source_kind=..., source_reference=...)
to report the first exact state-field mismatch at each checkpoint, wrong
turn/phase order, missing records and malformed, incomplete three-member
snapshots. A single shared final winner is never treated as sufficient.

## Provenance and validation boundary

Comparison of a trace to its own serialization is a **synthetic plumbing
test only**. Comparing against PvPoke or another simulator is a useful
discrepancy check but not independent proof of live in-game behavior.

A truly independent phase replay fixture must have source-linked dated
recordings, identified format/rules, verified participants' moves and IV
assumptions, reviewed frames/actions (including hidden information
limitations), trace extractor version and reviewer decision. Personal or
external footage needs consent/license and local privacy/retention controls.

The comparison result **always** says:
- independently_certified_2026_game_parity = false
- eligible_for_strategic_ranking = false

Do not flip either flag because a synthetic fixture passes. The real work
still needed includes reconstructing reference traces for simultaneous CMP,
fast-move leak/sneak, shield/debuff priority, zero-turn post-charge swaps,
forced switches, special forms, and complete 3v3 outcomes. Track progress
against issue #29, independent traces and the parity ledger. The optimizer
milestone is issue #33.
