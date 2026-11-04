# Public-information charged-move banking hypotheses

The existing cheap/expensive/typed-ready choices can spend energy on an
available move before reaching a better coverage attack. Two optional policies
now test a different intent: **choose a reachable target first, then wait until
it is affordable**.

- `bank_for_coverage_protect`: protect shields plus typed forced replacement.
- `bank_for_coverage_preserve`: preserve shields plus typed forced replacement.

Both use the existing `Policy`/ordinary scheduler and `throw_ready` farming.
They are named experimental alternatives, not a replacement for previously
supported policies or an optimal-human controller. Generic engine defaults
remain compatible. The ordinary agent open/core/unusual-loadout examples add
`bank_for_coverage_protect` to their declared battery while retaining the two
previous policies. Budgets include all additional cells. A changed policy
battery needs a separate discovery history rather than mixing old scores.

## Decision rule

The copied own view supplies equipped/allowed charged options, current energy,
own fast gain and typing. Only public opponent typing and remaining shields
cross the opponent boundary. The policy never reads hidden opponent moves,
energy, stats, HP, action queue, bench, RNG or future battle trajectories.

It considers every reachable charged move, including presently unaffordable
ones. Targets above the 100-energy cap are excluded; without positive own fast
gain, only already affordable targets are reachable. While public shields
remain, or no opponent typing is visible, it targets the least-energy option.
With shields gone, it targets the highest typed move power per energy,
including STAB/effectiveness. Exact ties on that ratio select the stronger
typed hit, so a move such as pinned Brine (100 power / 60 energy) is banked
ahead of pinned Surf (75 / 45): both ratios are 5/3. A further tie keeps the
lower energy cost, then move id. A strictly higher ratio still wins when its
raw power is lower; Hydro Cannon-like 80/40 remains ahead of Brine-like 100/60.
If that target is not yet affordable, it permits ordinary fast attacks instead
of spending on a poorer ready move. Public type or shield changes cause a fresh
choice at each decision boundary. While shields remain, the least-energy option
is unchanged: this engine deals 1 damage on a shielded charged attack, and the
policy does not see whether the opponent will shield.

This typed-power proxy is not actual damage, a KO/survival prediction, a shield
intent model or a learned human prior. Buff effects, enemy energy beliefs,
future swaps, farm-down, baiting, endgame races and execution adaptation are
not optimized. Waiting can be wrong when a player is about to faint; this
controller cannot forecast that event. All move-use masks are respected, so
ignoring an equipped attack also removes it from the banking target options.

## Run a matched comparison

Add one/both policy names to the same `own_policies` array in a saved normal
experiment, without changing teams, opponents or seeds. Compare every policy
result and retain all candidate outcomes. For an equipment/move-use analysis:

```bash
python -m countercurrent.charge_strategy --request examples/coverage-bank-hypothesis.json --output-dir /tmp/countercurrent-coverage-bank-001
```

This source-based example is fictional, not current meta. It evaluates the
same equipment and inherited ignore-move options under typed-ready, typed-bank
and existing overfarm policies. Python/CLI/API ordinary experiments, exact
ready-stat pools, cached cells and frozen holdout use the same named policies.
A frozen holdout never reselects the banker after observing test results.

## Verification and remaining work

A copied-view test shows an affordable Fire attack withheld while banking for
an unaffordable Water coverage move against publicly visible Fire typing; the
scheduler later legally throws Water. Public shields/type changes alter the
intent. Arbitrary changes to hidden opponent energy, loadout, stats, queue and
bench leave the view/initial intent unchanged. A controlled whole-team fixture
loses under typed-ready spending and wins under coverage banking with identical
teams/seeds. A separate race fixture reverses that result: immediate affordable
damage wins while banking loses, proving the survival limitation. Source-cell/cache, saved CLI and frozen-policy workflows are also
checked. These are synthetic software checks, not live mechanics or human
behavior calibration.

GitHub #79 remains open for survival/energy/endgame lookahead, stronger
contingent strategy and independent comparisons. Adding these hypotheses does
not complete M4/M5 or establish ladder superiority. No score removes an
untested species or combination from global discovery.

The saved source equipment fixture evaluated nine strategies and 72 cells, all
resolved. With both moves available, typed-ready had robust lower bound 0.0 and
aggregate utility 0.5; the new coverage banker and existing overfarm policy
both had robust/aggregate lower bounds 1.0. This is one declared fictional
battery, not evidence the banker beats all prior policies or live players.
