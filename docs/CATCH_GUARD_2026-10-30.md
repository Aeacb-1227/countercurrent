# Public battle history and conditional catch guard

This increment connects an optional public-history policy to the existing
full-team scorer. It does not train on personal logs or claim calibrated
human behavior, optimal planning or verified live-game parity.

## Observation boundary

`research_engine/public_battle_history.py` consumes visible active identities,
types, HP-bar percentage ranges, public remaining-Pokémon counts, observed
voluntary switches and completed/revealed attacks. It emits immutable version-1
snapshots indexed by first sighting. Original hidden team-array slots, exact
opposing HP/stats/energy, unseen equipment and queued choices never enter them.

The experimental observer assumes it recognizes a Fast Attack when it completes
and a Charged Attack when it is revealed. This is a declared observation profile,
not an implemented video reader or a calibrated model of human counting errors.
HP bars are rounded to one-percentage-point ranges. Arbitrary-state observers
start opposing energy unknown in [0, 100]. The later [public-energy increment](PUBLIC_ENERGY_ENDGAME_2026-10-30.md)
lets the shared fresh-battle scorer explicitly declare zero initial energy;
observed gains/spending update the declared range. A completed
charge proves sufficient pre-throw energy; it never reveals future equipment.

The initial switch cooldown is unknown in [0, 90] turns and shrinks as the
continuously observed clock advances. An observed voluntary switch resets the
inferred 90-turn cooldown; forced replacement does not. Last-seen bench HP
and observed moves retain their timestamps. Recent observations are bounded
to 64 entries; the current member knowledge and cooldown survive that bound.
Earlier snapshots remain unchanged when later members or moves are revealed.

This runtime boundary complements the existing manually supplied coaching
timeline and evidence baselines. It does not silently fill missing events in
an incomplete historical recording or fit the existing action/shield models.

## First optional decision hypothesis

`catch_guard_protect` and `catch_guard_preserve` are named non-oracle policies.
They retain coverage banking and typed forced replacement, with this extra rule:

- Two opponents remain, a healthy active is visible and a previously revealed
  low-HP member is alive on the bench.
- The inferred switch cooldown is definitely unlocked. Unknown or locked
  cooldowns do not trigger the delay.
- An own charged move is ready under the banker's normal target selection.
  Own HP must exceed half of maximum and another fast move must not cap energy.
- Delay by one Fast Attack on the first such opportunity for this active
  entry. Then permit the normal throw; never wait indefinitely for a catch.

These are disclosed thresholds, not learned probabilities. The guard does not
read the other side's selected action. It can lose to an immediate charged
attack or an incorrect catch read. More complete survival/race assessment,
opponent-action weighting, catch destination/timing models and conditional
game-tree search remain open work under #33/#79/#83.

`catch_guard_wait` events mark the intentional delay in normal saved battle
traces. `run_battle(..., public_observer=callback)` can additionally export
immutable per-phase public snapshots for both perspectives. Legacy policies
keep their existing observation boundary and do not require this history.

## Connected workflows

Add the guard alongside existing baselines in a request's `own_policies`,
for example `["bank_for_coverage_protect", "catch_guard_protect"]`. It is
available through the shared Python, saved CLI and authenticated API scorer.
The ordinary agent open/core/unusual-loadout examples now retain their previous
policies and include the optional guard. This changes their declared battery,
so old reports cannot be continued under the new assumptions.

Joint team/move/order/static-commitment selection may choose the guard across
the complete discovery battery. Frozen evaluation and execution sensitivity
retain that policy and replay the same history construction. They do not choose
an outcome-specific tactic or reselect the policy on a held-out opponent.

Own Mega additional-attack power multipliers now also enter the typed-power
proxy. The source attack object stays unmodified, so actual damage still applies
its Mega multiplier exactly once.

## Verification and limits

Synthetic tests cover first-sighting order, unknown energy ranges, observed
spending, stale versus later information, immutable snapshots, cooldown expiry,
fainted/locked/unknown negative controls, own low HP and energy capping, and
unchanged initial observations when hidden opposing stats, energy, equipment
and bench identities change. Invalid observations do not partly advance history.

A full-team fixture demonstrates the intended mechanism: the immediate throw
is caught on a low-HP sacrifice and loses; the guard takes a fast move, preserves
the charged attack for the healthy return and wins. A paired alternative hidden
energy state demonstrates the opposite result: the opponent throws immediately,
and the guard loses a race that the immediate throw wins. Neither case uses an
oracle switch policy. These are controlled fixtures, not evidence of a ladder
advantage or a calibrated likelihood of catching.

Saved-adapter/cache, frozen-policy and zero-error execution tests retain the
new policy and identical deterministic trajectories. Existing policies remain
available. The later [public-energy increment](PUBLIC_ENERGY_ENDGAME_2026-10-30.md) adds
source-wide charge feasibility before one-fast catch delay or coverage banking.
Damage/survival hypotheses, broader throw/wait/farm/switch counterplay and
independent decision data remain necessary before a "most likely" claim.
