# Paired own-player execution sensitivity

The engine can compare each saved team's frozen policy under ideal inputs and
explicit hypothetical own-input profiles. Teams, opponent scenarios/policies,
chance seeds, the CMP rule, elapsed switch-clock settings and turn caps stay matched. Opponent execution
remains ideal in this initial comparison; game chance and execution sampling use
separate RNG streams. No skill or personal error rate is inferred.

```bash
python -m countercurrent.execution_sensitivity --discovery /tmp/countercurrent-open-001/report.json --request examples/execution-hypothesis.json --output-dir /tmp/countercurrent-execution-001
```

The discovery report must match current source/engine dependencies. After a code
or source update, run a fresh discovery first rather than relabeling an old report
as current. Use a new output directory; optionally share the usual `--db` cache.
All frozen teams, profiles and seeds must fit `max_cells` (1–100,000). The complete
matrix fails explicitly if too large, without dropping candidates or scenarios.

Python `evaluate_execution(catalog, discovery, request, cache=..., ...)` uses
the same battle-cell implementation. Authenticated HTTP
`POST /api/execution-sensitivity` with `{"discovery": ..., "request": ...}`
returns an ordinary asynchronous job supporting existing progress/cancellation.
The CLI saves the complete parent discovery, request, report, summary and
prepared/completed manifest privately outside Git. Completed cells remain cached
on cancellation or interruption. This does not yet implement durable HTTP jobs.

## Profile inputs

`profiles` is an array of 1–5 objects, each with a distinct nonempty `id` (the name
`ideal` is reserved). Optional fields are:

| Field | Meaning | Range |
| --- | --- | --- |
| `charge_delay_turns` | Wait after a particular own charge intent becomes ready; ordinary fast inputs continue, and the throw waits for a legal boundary | Integer 0–20 |
| `miss_charge_probability` | Per eligible attempted throw, suppress the intended charged input | Finite 0–1 |
| `miss_switch_probability` | Per intended voluntary/catch/post-charge switch, suppress that input | Finite 0–1 |
| `miss_shield_probability` | When the frozen policy intends to shield with an available shield, fail to execute it | Finite 0–1 |
| `wrong_charge_probability` | After delay/miss handling permits a throw, press a uniformly selected different affordable equipped charged button, if any | Finite 0–1 |

Defaults are zero. `execution_seeds` contains 1–10 distinct integer seeds,
default `[0, 1, 2]`. The example's rates and one-turn delay are **hypotheses**, not
observed frequencies, personal estimates, recommended settings or calibrated
human skill. They describe individual command attempts, not a fraction of
battles. A missed throw may be attempted again at a later legal boundary; a
missed initial/zero-turn switch opportunity may be lost. A changed move/active
intent starts a new delay. There is no hidden opponent state in the input-error
controller: it receives only own intended commands, affordable own button IDs
and the turn clock. No move damage, effectiveness or opposing state is supplied.

A wrong-charge draw occurs only when another equipped charged button is
affordable. It cannot create a throw while the policy waits, press an
unaffordable/unequipped move, or consume energy for the intended move after
another move was executed. A delay or missed input takes precedence. A
single-button situation is unchanged, even with `wrong_charge_probability: 1`.
The current Morpeko form's Aura Wheel and automatic Mega attack buttons are
included when equipped and affordable.

Move-use subsets and shield phases freeze the policy's **intent**. They do not
remove the other equipped buttons from the Pokémon. An execution mistake may
therefore press a move the plan deliberately ignores. Adding an attack can
create an extra error opportunity under this explicit hypothesis; the ideal
static-strategy nesting guarantee is not an execution-robustness guarantee.
`execution:wrong_charge` events retain the intended and executed move IDs.

The `whole_battle` planner forecasts both players executing their intended
commands. Only the live battle applies input delays, misses and wrong buttons.
The planner can respond to the resulting battle state on its next decision.
Its forecasts and cache keys exclude both players' pending inputs and
execution RNG states.

The simulator's original damage, energy, shields, switch clock, action completion
and chance-effect rules are untouched. A delay/missed command changes the action
sequence through the same scheduler. A zero profile reproduces the complete
baseline trace and terminal states. Separate seeds prevent error draws from
consuming the game RNG; different action sequences can still change which game
chance draws occur, as disclosed.

## Reading results

`teams_in_frozen_discovery_order` preserves every parent team and selected policy.
Each row contains ideal utility bounds, each profile's utility bounds, paired
change bounds, resolved-cell counts, actual simulated input-error event counts,
all paired cells/traces and up to three loss-of-utility examples. No policy is
reselected on disturbed results, and no hidden reranking or eligibility filter
is applied. Paired unresolved outcomes retain intervals rather than becoming
wins or known losses.

The summary shows the same comparison compactly. Utility is the existing
win=1/tie=0.5/loss=0 experimental battery measure, not a ladder probability.
Profiles can cause improvements as well as losses because the frozen policy is
not an optimal decision-maker. Report the outcome under the declared assumption;
do not interpret every beneficial deviation as a human advantage or every miss
as inevitably harmful. Input-error counts are simulated events, not observations.

## Remaining planned execution/human work

This implements missed throw/shield/switch inputs, affordable wrong charged
buttons and a fixed throw delay plus paired evaluation. It does not yet model
counting errors, unaffordable-button presses, wrong switch targets,
forced-replacement delays, real latency distributions, decision complexity,
learned reaction rates or recovery/adaptation. It does not optimize contingent
policies jointly for an execution profile. Hidden-information beliefs, action
lookahead and links to independently calibrated shield/action/cast evidence
remain separate planned work. No arbitrary difficulty score is introduced.

Independent replay/mechanics parity and measured human validation remain open.
Controlled synthetic regressions demonstrate that consistently missed throws
or wrong charged buttons can change a full-team winner; they are not evidence
about real players or a claim
that this profile covers every execution error.
