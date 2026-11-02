**November 1 continuation:** The [public survival decision path](SURVIVAL_CHOICES_2026-11-01.md) completes bounded damage/survival/CMP-aware throw/bank/farm comparisons alongside the affordability-only baseline below. Its current scope, acceptance and limitations supersede this historical next-work list.

# Public energy windows before catch delays — October 30

Baseline: main `6c72e47b8c688d619ee1895f2f6445ce31240c58` (PR #100).
Implementation: [4e4a5ef](https://github.com/Aeacb-1227/countercurrent/commit/4e4a5efab1817a1ad5f54fe03b0cfafda3dc7dfd).

## Behavior and information boundary

Optional `public_endgame_protect` / `public_endgame_preserve` compare a ready
throw, banking for coverage and one Fast Attack of catch delay. They keep all
source-declared opposing charge options, including unrevealed attacks, supported
alternate-form attacks and Mega extras. Selected opposing equipment, IVs, true
energy, bench identities, pending inputs and policy never enter the chooser.

`charge_window` intersects charge costs with public energy now and through the
next own fast move. Unknown opposing fast phase allows a completion next turn;
a charge at the return boundary remains possible because CMP is unknown.
Before an opposing fast is observed, every source fast option remains possible.
Missing, conflicting or wrong-species source knowledge retains an unknown
attack. Source declarations do not certify live availability or mechanics.

If any retained attack could become affordable during the delay, prefer a ready
throw. A cheaper ready alternative can replace waiting for an unaffordable
coverage attack. Otherwise, the original guard's catch/cooldown/own-HP/energy-cap
conditions allow one catch delay per own-member/opponent-entry pair. Re-evaluate
afterward; do not delay indefinitely. Earlier policies remain available.

The shared scorer explicitly declares fresh battles: initial energy is known
zero, and an unseen member cannot have generated energy on the bench in the
supported model. Public completed moves then update its energy. Direct
arbitrary-state `run_battle` calls retain unknown initial energy `[0, 100]`.
`fresh_battle=True` rejects nonzero initial energy, prior switches/cooldowns or
pending actions. Snapshots retain schema version 1 and disclose their energy
basis. Partial recordings must keep the unknown-start profile; late first
sighting alone never establishes a fresh battle.

The source option map is snapshotted before caller callbacks. Only the visible
active species' immutable options enter a policy view. The source builder does
not consult chosen attacks or move-use restrictions. No branch weights, human
action likelihoods, damage estimates or survival guarantees are assigned.

## Connected workflows and reproduction

Python, saved CLI and authenticated API use the shared scorer. Joint move-use
selection retains one commitment across the whole battery. Holdout and execution
sensitivity freeze that commitment/policy and reproduce zero-error trajectories.
Dashboard Advanced controls have readable labels for the new policies and
previous banking/catch policies; defaults are unchanged.

```bash
python -m countercurrent.run_search --capabilities
python -m countercurrent.run_search --request examples/public-endgame-review.json --output-dir /tmp/countercurrent-public-endgame-001
python -m unittest discover -s tests -p 'test_public_endgame_workflows.py' -v
python -m unittest discover -s research_engine -p 'test_public_endgame.py' -v
```

The example retains typed pressure, banking and the old guard alongside the new
policy, with an opposing new-policy branch. It is a fictional mirror, not current
meta evidence or a team recommendation. Ordinary agent examples are unchanged;
adding a policy to an existing battery requires a new search history.

`analyze_public_endgame` returns every charge-feasibility row: impossible,
possible or guaranteed affordable. None means the opponent will throw.
Version-1 `public_endgame` trace events retain the chosen intent/reason, ready
alternative, catchers, public energy, horizon, source basis and all distinct
affordable costs. Large move pools are not arbitrarily truncated; full options
remain reproducible from the pinned source and engine fingerprints.

## Synthetic acceptance and limits

These full-team fixtures use no oracle policy:

| Fixture | Earlier policy | New policy |
| --- | --- | --- |
| Revealed expensive spend before a sacrifice catch | Immediate throw is caught; loses | Public energy excludes a charge during one fast; delays and wins |
| Apparent catch opportunity can be an immediate charge race | Old guard delays; loses | Retains charge possibility, throws and wins |
| Hidden energy makes waiting safe, but public energy stays uncertain | Old guard happens to win | Conservative throw is caught; loses |

The negative case is deliberately retained. These establish a mechanism and its
tradeoff, not overall superiority, calibrated probabilities or a ladder gain.
Controls cover unseen moves/fast phase, duration, unknown/locked cooldowns,
fainted catchers, low own HP, energy cap, move-use masks, immutable snapshots,
caller mutation and unchanged decisions under changed hidden opposing state.

## Verification

All **712 core, 224 research and 19 frontend tests passed locally (955 total)**,
including 21 new energy/decision/workflow checks. JavaScript syntax, whitespace
and all 12 bundled offline commands passed. Baseline tests passed before changes.
The saved fictional comparison resolved all 48 declared cells and retained
228 public-endgame decision events; all four own policies tied on this fixture.
This confirms workflow completion, not a team/policy quality improvement.

Reproduction fingerprints:

- Engine SHA-256: `799e463049f764b367a290deaf778f625024f41679bd5e7109a980121d6619de`
- Catalog SHA-256: `d2b3fa840a422070892be82085c9649ae21671c4a0ab620a40d9e40e90261fe1`
- CPM SHA-256: `4182d2ee3e7469712b01355f0ee413800df9f89809b6980fe9d4ee6a051d1ecb`
- Fictional run ID: `976a7985b1db5c812afa9f87efb38a31e07c1ea3c86acf5210b37caf0b1b322d`

An intermediate full test attempt was discarded after runtime edits triggered
the existing loaded-engine drift protection. The final 955-test verification
used the completed source; no protection was bypassed.
No private logs, inventories or research reports are committed.

## Next unchecked work

1. Add explicit damage/stat hypotheses and survival/CMP bounds before calling
   a charge lethal or a fast-only finish safe. Affordability cannot prove either.
2. Compare throw, longer farm, pure wait, switch and opponent counterplay over
   bounded contingent branches. Keep earlier policies and wrong-read controls.
3. Connect reviewed chronological/source-family-held-out decisions before
   assigning human probabilities or a "most likely" label.
4. Continue independent mechanics/device acceptance and source review #99.
   This increment does not close #33/#79/#83 or M2–M5 acceptance gates.
