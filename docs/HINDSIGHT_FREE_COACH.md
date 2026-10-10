# Hindsight-free replay coach — information-set foundation

**Problem:** after a battle, the complete opponent team is often known,
but when a shield, swap, sacrifice or charged-move choice was made, one or
two backline Pokémon may have been unknown. A retrospective optimizer can
accidentally punish rational actions for failing to predict a hidden
Skeledirge or other third Pokémon.

**Core invariant:** a decision has access only to facts revealed *before
that specific decision event*. Reveal order is recorded explicitly; two
events on the same PvP turn are ordered by their position in the timeline.

This is useful independently of full game simulation. Later, when a
validated decision evaluator exists, the information set will prevent
unfair or clairvoyant recommendations.

## Source-local implementation

The new pure module countercurrent.decision_timeline accepts an ordered
Replay with ReplayEvent records. Nothing is uploaded, trained, or inferred
from an owner's past ChatGPT conversations. There is **no hidden roster
overlay**. The optional CLI reads a manually authored local JSON file
**outside** the Git checkout, using the same repo-path and symlink guard
as the existing private battle log.

~~~bash
python -m countercurrent.decision_timeline --input /private/replay.json
~~~

Example (hypothetical, **not an actual owner's saved battle**):

~~~json
{
  "battle_id": "illustrative-001",
  "observed_date": "2026-10-10",
  "format_id": "great-mega",
  "source_kind": "player_report",
  "events": [
    {"turn": 0, "kind": "opponent_reveal",
     "opponent_seen_index": 0, "species_id": "cradily"},
    {"turn": 0, "kind": "own_state_observation",
     "own_hp": 120, "own_energy": 0, "own_shields": 2,
     "opponent_shields": 2},
    {"turn": 8, "kind": "decision", "choice": "shield"},
    {"turn": 8, "kind": "opponent_reveal",
     "opponent_seen_index": 1, "species_id": "charjabug"},
    {"turn": 8, "kind": "decision", "choice": "switch"},
    {"turn": 21, "kind": "opponent_reveal",
     "opponent_seen_index": 2, "species_id": "skeledirge"},
    {"turn": 22, "kind": "end", "result": "loss"}
  ]
}
~~~

When reporting the first shield decision, the output can mention **only
Cradily**. When reporting the switch decision, it can mention **Cradily
and Charjabug**, never unrevealed Skeledirge. The eventual result of the
battle does not retrospectively add knowledge to either snapshot.

Opponent indexing means **first-sighting order**, not a known original
team-array slot. Duplicate identities and reassigning an index are rejected.
Unknown backline stays null; there is no "probably X" insertion.

For own HP/energy and both players' shield counts, the output retains the
**last reported value with its observation turn and event index**, never
silently claims it is still the current state after unlogged actions. Opponent
energy estimates are likewise timestamped. A decision with incomplete logs
must remain explicitly incomplete, not receive invented intermediate state.

Observed opponent moves must have been seen before being recorded and the
ordinary schema rejects three distinct Charged Attack slots until a
separately verified Mega-specific mechanic route exists. Exact player
observations remain reports, not automatically source-certified learnsets.

**Opponent energy is not visibly displayed in GO Battle League.** A separate
opponent_energy_estimate event may record a player-inferred energy range,
but it must say whether the basis was player_inferred or
reviewed_fast_turn_count. The output labels that data as **estimates**, not
publicly observed energy or certified real game state. Unknown remains null
rather than zero.

## Next useful app feature

A privacy-first mobile/desktop "**What did I know?**" replay panel:

- Drag a turn-by-turn timeline slider, see the known opponent species,
  revealed moves and public shields at each decision.
- Separate **actionable at the time**, **learned after the fact**, and
  **cannot know without speculation**.
- Give one nonclairvoyant replay experiment per loss, *only* after the
  full-game state machine is independently validated.
- Optional offline video annotation for manually timestamped shields,
  swaps and attack reveals; retain recordings on device by default.
- Show "unverified" and source timestamps prominently, and permit
  deletion/export of private match data.

Potential platform targets include Android, iOS, desktop/Linux with a
reusable Python mechanics core and a separately designed local UI. No mobile
app, auto video reader, or app store submission exists in this PR.

## What remains blocked

This layer supplies no policy decision or battle prediction. It does not
claim that the best counterfactual shield or swap is knowable from a simple
text report. Real decision valuation needs independently replay-matched
2026 rules (#29), opponent behaviors, uncertainty and team optimization
(#33). No current output is eligible as a performance/skill ranking.
