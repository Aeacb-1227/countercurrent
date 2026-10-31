# Opponent belief and opt-in action scores

This increment turns the version-1 public battle history into a version-1
belief and scores legal actions from it. It does not train on battle logs,
estimate human execution, or open strategic ranking.

## Belief

`belief_from_public_snapshot` reads one immutable public snapshot and nothing
else. The same snapshot always produces the same belief.

- Active energy remains the inferred range. A seen charged move is a proven
  threat only when the lower bound covers its observed cost. Costs stay on the
  member after the 64-event window drops the original event.
- Seen fast and charged moves keep those observed amounts. Further charged
  moves are possible, and their identities are not guessed from a species pool.
- Known members keep their first-sighting index, faint state and HP-bar range.
  The unseen backline is a count: public remaining Pokémon minus known
  survivors. Species, moves and energy for those slots stay unknown.
- An opponent catch is `available` only when the public cooldown is exactly
  unlocked and a known low-HP bench is legal. A locked cooldown is
  `impossible`. A range that still includes both locked and unlocked is
  `uncertain`. Uncertain is not treated as a positive threat.

Exact energy inside the range, queued actions, future outcomes and human
action probabilities are listed as unknown. They are not filled.

## Opt-in policy

`belief_action_protect` and `belief_action_preserve` call that scorer. Add
one to a request's `own_policies` to use it. The default pair remains
`protect_cheap` and `bank_then_throw`. The checked dashboard policies and the
agent examples are unchanged.

The scorer compares throw, one-fast wait, farm, own catch and pivot:

- A proven opposing charge favors throwing a ready move, then catching on a
  low-HP bench, then pivoting.
- An available opponent catch favors one wait when a move is ready, own HP is
  above half, and another fast would not cap energy. The next decision does
  not wait again for that entry.
- With no positive threat, a strictly better unaffordable move is farmed.
  Equal move quality does not farm. A clearly worse active matchup pivots
  when no charged move is ready and our switch clock is exactly zero.
- Shield count and an intact Disguise remain the existing public fields used
  by the typed-power proxy. They are not hidden intents.

These are disclosed orderings, not probabilities. The policy does not read
the opponent's selected action, so it is not an oracle. It can lose a charge
race when initial energy is still the wide unknown range. Post-charge
zero-turn pivots are not re-scored here.

## Synthetic regret fixture

`research_engine/role_policy_regret.py` exhausts the six orders of three
typed stand-ins (bad lead, pivot, closer) against `policies()`, the exhaustive
shield/charge/farm/switch/undercharge/CMP product. `belief_action` is accepted
by `Policy` and omitted from that product.

Discovery is a water-pressure opponent. The later split is an ice-pressure
opponent, built before selection. The selected row is the best discovery
utility, with the earliest order and policy index breaking ties. Later
utilities are not an input. Regret on the later split is the best later
utility in the battery minus the frozen row's later utility. Oracle lethal
shields and catch policies stay in the battery and are labeled. A separate
non-oracle regret is reported the same way. The belief policy is scored on
the canonical order and is not part of selection.

On this fixture the frozen row is the canonical order with `swap_first`,
discovery utility 1 and later utility 0, so later regret is 1 against both
the full battery and the non-oracle subset. That is a synthetic accounting
result. It is not a ladder rate, a meta recommendation, or evidence that
pivoting is generally correct.

## Blocked owner evidence

These items stay blocked. No stand-in numbers are generated for them.

| Id | Why it is blocked |
| --- | --- |
| `issue_29_independent_mechanics_validation` | Independent 2026 turn, switch and special-mechanics acceptance is open. `eligible_for_strategic_ranking` stays false. |
| `permissioned_real_gbl_logs` | No permissioned structured GBL log is loaded. |
| `human_execution_rates` | No measured rate of missed throws, late switches or miscounts is inferred. |
| `human_decision_calibration` | No chronological held-out human decision sample is available. |
| `current_meta_teams` | No dated ladder or usage sample is included. |

Open PRs #101 and #102 are separate and were not modified. Whether their
charge-window and equal-efficiency banking changes should later compose with
this policy is an owner decision.
