# Timed charged-energy banking — November 6, 2026

Status: opt-in `public_counterplay` extension, conditional on the publicly known
last opposing survivor. This is synthetic tactical research, not calibrated
human bait prediction, independent 2026 timing parity or completed issue #79.

## Strategic requirement

The owner clarified that the right action depends on the race, opponent
shield response, alignment and what follows. There is no owner decision pending
between "always throw cheap" and "always bank the stronger move." A threatening
bank must be reachable before the opponent can punish it. A bait needs earned
nuke energy, meaningful threatened damage, evidence if claiming a likely shield,
and a viable continuation when called. Save both shields when that preserves
the team win condition; do not turn the clarification into unconditional rules.

## Implemented comparison

The old two-window chooser can compare one Fast Attack and a subsequent charge,
but can miss a stronger attack requiring several Fast Attacks. The extension:

1. Enumerates each equipped, reachable, presently unaffordable charge threshold
   up to 100 energy and at most eight own Fast Attacks. It uses the actual own
   energy gain/duration and respects the policy's equipped move-use mask.
2. Calls the existing public-source survival forecast for the **complete wait**.
   Opposing possible Fast Attack durations/phases, charged costs, public energy
   and source damage bounds enter the race. No shield is assumed spent while
   waiting; unknown/exhausted forecasts cannot authorize the longer bank.
3. Conservatively projects own remaining HP, earned capped energy, lower own
   fast damage and an upper opposing energy envelope. The latter ignores
   opposing charge expenditure, deliberately overincluding possible replies.
   A guaranteed early farm-down never earns fictional energy after the KO.
4. At that earned threshold, compares **all equipped affordable throws**,
   including a cheaper move, against separate opponent call/shield columns.
   Possible CMP order, cancellation, post-charge fast damage and the existing
   continuation search remain active. Own shielding uses one commitment across
   the opponent's unknown charged move and shield response, including foe-first
   CMP; splitting the report columns must not create a future-intent oracle.
5. Selects a longer bank only when its worst response improves on every
   selectable original candidate. It commits just the next Fast Attack and
   recomputes the plan at each subsequent public decision. Original candidates,
   rejected waits and both shield/call values remain in the event trace.

Event fields include `bank_target_move_id` and `timed_banking_lines`, with exact
fast count, wait turns, arrival energy, bounded remaining HP, target/throw lower
damage, call utility, shield utility, worst utility and a selectable/status flag.
No human shielding probability or automatic bait-success bonus is created.

## Explicit remaining boundaries

- **Alignment and opposing switching:** a longer wait cannot be selected while
  another opposing survivor remains. Previously seen counter-switch branches
  currently cover our proactive switch, not every possible enemy pivot during
  a multi-fast wait. This restriction avoids treating that missing branch as a
  favorable alignment assumption. Ordinary two-window choices remain available.
- **Effects during the wait:** possible source stat effects on either side are
  not represented by the static outgoing bank projection, so such waits remain
  unknown. Effects on the final charged throw use existing outcome branches.
- **Horizon/utility:** a longer candidate extends beyond the original two-window
  horizon. The conservative score is a heuristic, not an equal-elapsed-time
  regret benchmark or a globally optimal continuation. Matched-time exhaustive
  references and terminal team win conditions still need implementation.
- **Timing and humans:** the public-source race bound is not independent live
  parity. It does not certify animation/switch deadlines, know opposing intent,
  predict a likely shield or make an early unaffordable nuke a credible bluff.
- **Budget:** eight own Fast Attacks, existing survival horizon/state limits and
  a separate bounded continuation budget. Exhaustion leaves the original
  two-window choice intact; no partially evaluated column authorizes a bank.

## Verification

`research_engine/test_timed_banking.py` contains a red/green reproducer: the old
chooser throws the cheap move, while the extension can plan three Fast Attacks
to a stronger hit. A paired native three-slot **resumed endgame** fixture changes
from a loss to a win. It is invented test equipment, not a real ladder sample.
Negative controls retain an immediate cheaper KO, reject a punished slow bank,
keep called bait and shield results separate, preserve actual move-use masks,
recheck a wounded continuation, forbid post-KO energy, cap energy and maintain
invariance to hidden actual opponent stats/energy/equipment/queue.

```bash
cd research_engine
python -m unittest test_timed_banking test_public_counterplay -v
```

The full saved 128-cell adversarial 3v3 battery, core/research tests, dashboard,
offline workflows, cache replay and frozen holdout remain the integration gates.
Their outputs must retain all original policy outcomes and negative cases.
