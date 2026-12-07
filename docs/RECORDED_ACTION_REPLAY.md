# Explicit-action full 3v3 replay — next mechanics-parity milestone

## Why this is needed

Countercurrent already has [video-observation parity tooling](VIDEO_OBSERVATION_PARITY.md)
from PR #51. It checks manually observed species, shields and visible HP
ranges against complete experimental phase traces.

Its biggest gap was upstream: the original 3v3 engine selects moves,
shields and swaps using **synthetic policies**, not the players' actual
recorded actions. As a result a genuine video could disagree simply
because the simulator chose a different move.

The new \`research_engine/recorded_action_replay.py\` solves that *interface*
problem: **every Fast Attack start, specific Charged Attack ID, intentional
wait, shield/no-shield choice, ordinary switch, post-charge target, CMP-tie
branch and forced replacement is supplied explicitly**.

This is not automatic footage extraction, not proof of 2026 rule fidelity,
and not a model of what humans will choose in future games.

## Action schema and strict boundaries

The caller constructs **exact initial team states** as
\`ordinary_team_battle.SideState\` values, including verified source moves,
six Pokémon, CP-derived stats where possible, initial HP, energy, shields
and form state. Unknown opponent IVs and unexplained starting energy
**must not be silently replaced with reference values**. Replay only
after assumptions are documented, or run separate plausible branches.

Action frames can be manually written as JSON:

~~~json
{
  "schema_version": 1,
  "frames": [
    {
      "turn": 0,
      "a": {"mode": "fast"},
      "b": {"mode": "fast"}
    },
    {
      "turn": 1,
      "a": {"mode": "continue"},
      "b": {"mode": "continue"}
    }
  ]
}
~~~

Then:

~~~python
import json
from recorded_action_replay import frames_from_json, run_recorded_actions
from phase_trace_parity import capture_phase

with open("/private/recorded-actions.json", encoding="utf-8") as f:
    frames = frames_from_json(json.load(f))

# The caller supplies *explicit* verified initial SideState instances.
# Never import an unverified private account roster automatically.
states = []
action_uses = {}
result = run_recorded_actions(
    starting_side_a, starting_side_b, frames,
    phase_observer=lambda phase, a, b, turn:
        states.append(capture_phase(phase, a, b, turn)),
    action_observer=lambda index, side, kind, move_id:
        action_uses.__setitem__((index, side, kind), move_id),
)
~~~

The \`states\` array can be compared against video annotations with the
already-existing \`observational_parity.compare_video_observations\`. Supply
`action_uses=action_uses` when comparing footage. An attack being
equipped no longer suffices: only an actually executed selected Charged
Attack or a recorded Fast Attack start meets a directly observed move
annotation. A selected CMP attack canceled by a prior knockout is not
recorded as cast. This remains an experimental trace, not Niantic parity.
For a complete live replay, **frames from the actual recording must be
accurately annotated**, including difficult same-turn ordering choices.

### Exact actions

- \`{"mode":"fast"}\`: begin a Fast Attack now
- \`{"mode":"continue"}\`: previously queued Fast Attack still underway
- \`{"mode":"charge","move_id":"EXACT_SOURCE_MOVE_ID"}\`: spend energy
  and throw this exact equipped Charged Attack. Unequipped or unaffordable
  attacks are rejected. Supply a numerical strength to model an undercharge.
- \`{"mode":"swap","target":2}\`: ordinary quick swap to exact team slot
- \`{"mode":"wait"}\`: explicit inactivity without an attack
- \`"shield":true/false\`: required if an incoming Charged Attack can be
  shielded, even if the defender is performing another recorded action.
  Omit this field when CMP cancels the incoming move before a shield prompt.
- \`"post_charge_target":2\`: optional chosen zero-turn destination at
  the end of a Charged Attack sequence; no inferred automatic safe swap
- \`"forced_a_target":2\`, \`"forced_b_target":1\`: explicit forced
  replacements when current active is fainted, never silently choosing
  the first surviving bench
- \`"cmp_tie_winner":"a"|"b"\`: explicit ordering on equal-Attack CMP

Frames cover every PvP turn from zero without omissions or silent policy
fallback. A missing or illegal action raises an error. Exhaustion of
annotated frames returns \`reason="recorded_actions_exhausted"\` with no
winner, not a fabricated defeat/victory. A terminal fainted team can
produce an explicit terminal BattleRecord.

For an exact or explicitly hypothetical charge strength, add
`"charge_multiplier": 0.75` to the charge action. Values from 0.25
through 1 use the ordinary damage formula and do not change the energy
cost or shield chip. Omit the value for a full charge. A boolean
`"undercharge": true` by itself still fails because it supplies no
strength. This field carries an input assumption, with no inference from
the in-game rating or swipe animation. [Charge quality reference](https://bulbapedia.bulbagarden.net/wiki/Trainer_Battle_(GO)#Activating_Charged_Attacks)

On the action turn after a resolved charge, use `continue` for a queued
Fast Attack or `wait` if none is pending. An otherwise legal ordinary swap
is also accepted. Fresh attacks are blocked. A queued Fast Attack completes
that turn under the same November PvPoke timing rule as the native simulator.
The optional zero-turn `post_charge_target` still belongs to the charge's
own frame. [Timing basis](2026_TURN_MECHANICS_PARITY.md)

For the standalone local video comparator CLI, serialize the same
`action_uses` map emitted above as a companion **event list**, without
modifying or duplicating the original video annotation schema:

~~~python
events = {"schema_version": 1, "events": [
    {"checkpoint_index": index, "side": side, "kind": kind,
     "move_id": move_id}
    for (index, side, kind), move_id in action_uses.items()
]}
with open("/private/actual-used-moves.json", "w", encoding="utf-8") as f:
    json.dump(events, f)
~~~

Pass this file as `--action-events` to
`python -m observational_parity` alongside `--evidence` and `--trace`.
All private local input files must remain outside the Git checkout.
These are reviewer/caller-provided actions, **not** authenticated video
facts or independently proven game behavior.

The experimental mechanics engine still conservatively refuses a
post-charge swap while a Fast Attack is pending. That choice is an
**unverified rule assumption** and footage proving otherwise should
surface as a replay discrepancy for correction, not be silently accepted.

## What is now testable

Using literal recorded actions prevents four different false positives:

1. Assuming the opponent always throws the cheapest move.
2. Assuming the opponent always shields.
3. Assuming the opponent always selects first available swap target.
4. Attributing a simulation-policy mismatch to Niantic's turn mechanics.

The module's tests cover specific move selection, shielded charge resolution, **rejection of an
unverified undercharge strength**, Fast Attack queue continuation,
declared CMP tie order, ordinary versus
zero-turn swaps, forced selection, rejected unknown or impossible actions,
no-shield availability and explicit no-ranking results.

## Critical next steps

- Obtain **licensed and permissioned actual recorded 3v3 footage**, with
  reviewable timing and full visible action sequences, preferably multiple
  independently agreeing annotators.
- Build a verified or uncertainty-bounded **initial-state reconstruction**
  layer for opponents with unknown IVs and stored energy, rather than
  selecting one unverified source-reference build.
- Match reviewed action frames to real game footage, including 2026
  window timing, sneak/leak and unresolved simultaneous actions.
- Compare the new experimental trace with the existing video-observation
  fixture contract and examine disagreements.
- Iterate only on independently reproduced discrepancies, build
  adversarial negative controls and withhold separate recordings for
  final parity acceptance.
- Keep issue #29 open and all battle
  \`eligible_for_strategic_ranking=False\` until full parity is
  independently certified. Issue #33's human-opponent policy modeling
  remains separate.

This work is a significant missing connector; it is **not** the claim
that the complete game engine has been validated against Niantic.
