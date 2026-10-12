# Measure search quality against exhaustive small pools

Form coverage establishes that a form was represented, not that its best team,
moves or position were found. This benchmark compares bounded optimizer runs
with every ordered modelable loadout in the same explicitly declared small
pool/core. Both use the same full opponent, policy, chance-seed and CMP battery.
No live rankings, roster history or popularity filters enter the comparison.

```bash
python -m countercurrent.search_quality --request examples/search-quality-core.json --candidate-budgets 4 12 24 48 --search-seeds 0 1 2 --output-dir /tmp/countercurrent-quality-001
```

The example locks exact Quagsire and Melmetal builds in slots zero and one.
Altaria and Dunsparce supply the third slot with all modelable pinned source
fast/one-or-two-charged loadouts: 48 ordered teams in total. Its six opponent
teams are the existing hypothetical/adversarial battery, not observed current
meta. This is a solver diagnostic, not a recommended lineup or evidence that
those four species should restrict global discovery.

Use an existing versioned `experiment` or `optimize` search request with an
explicit battery. Review mode and automatic guided opponents are rejected.
Provide a tractable `candidate_species` pool and/or exact anchors; spaces larger
than 200 ordered teams are rejected before battles. The benchmark overrides
candidate count and search seed only. It preserves the submitted battery,
anchors, moves/IV assumptions, pool, rounds and beam. It never shrinks scenarios
or policies to fit a budget.

`--candidate-budgets` and `--search-seeds` accept distinct integers; at most 30
trial combinations are supported. `--max-cell-visits` defaults to 100,000 and
bounds the entire benchmark, including the exhaustive reference and every
trial's cumulative cached reevaluations. Each run must also fit the request's
`max_battles`. All work is checked before battle execution. Use `--db` to select
a cache; reference and trial cells are deliberately shared.

## Read the results

`summary.md` compares budgets/seeds, fraction of teams evaluated, recovery of
the best tested lower-bound objective, robust lower-bound regret and whether
every reference trajectory resolved. `report.json` retains the complete
exhaustive reference, every trial's request/report, dependencies, timings,
workload and metrics. `request.json` and `controls.json` reproduce the benchmark.
`manifest.json` distinguishes preparation from successful completion. Output
directories must be new and outside Git; files use private atomic writes.

The engine first maximizes the worst opposing-policy lower bound, then the
aggregate utility lower bound. Regret is measured for that declared objective.
Aggregate regret is reported only when the robust component ties; a higher
aggregate score cannot compensate for worse robustness under this ordering.
Recall counts all teams tying for the best numeric objective, without making
the deterministic team-ID tie-break a strategic difference.

Unresolved reference cells remain unknown. Recovering a best lower bound is
not proof of the best actual outcome when trajectories are unresolved. Even
fully resolved exhaustive results apply only to this finite declared pool,
reference/locked IVs, source moves and hypothetical opponent/policy assumptions.
They do not establish real-game parity or global optimality. Timings with the
shared cache measure orchestration/reuse, not uncached search speed.

When a small space fits the optimizer's total candidate allowance, open/core
optimization now evaluates the whole space once. It uses the exact one-pass
cell cost and reports declared modelable-pool exhaustion. Larger spaces retain
bounded mutation/restart search, with no completeness or zero-regret guarantee.

Benchmark batteries and seeds are development data. Preserve independent later
scenarios for frozen-policy evaluation; do not tune on a holdout and continue
calling it independent. Next validation should add diverse tractable pools and
measure partner/move/order recall, not infer real-world accuracy from test counts.

## Initial measured case

The twelve-trial example run resolved all 4,608 exhaustive reference cells and
used 41,760 cell visits including cached reevaluation. Across seeds 0/1/2,
budgets 4 and 12 recovered the best lower-bound objective in 0/3 trials, budget
24 in 2/3, and budget 48 in 3/3. Some four-team trials lost 1/6 robustness;
twelve-team trials matched the best robustness but lost 1/12 aggregate utility.
The full 48-team allowance exhausts the declared pool in one round. These
numbers are an initial development diagnostic under hypothetical opponents,
not evidence of ladder advantage or universal recall at a given budget.
