# Joint team and finite charged-move strategy search

Native experiment, adaptive and guided requests now support:

```json
{"charge_strategy_mode": "all_subsets"}
```

and, separately:

```json
{"charge_strategy_mode": "shield_phases"}
```

`all_subsets` evaluates every nonempty charged-move subset on each equipped member,
combined with every declared own policy. A trio with two charged attacks each
has 27 masks. A trio with one two-attack member and two single-attack members
has three. Equipment, stats, anchors and positions remain as declared; an
ignored equipped move is not removed from the build or its feasibility check.

Each team's policy and static move-use commitment are selected together against
the entire declared discovery battery. They are never selected separately for
each opponent, chance outcome or CMP branch. Every cell remains in `cells`;
`strategy_results` provides exact commitments, aggregate/robust bounds and
indexes into that retained evidence. `best_tested_charge_allowlists` identifies
the selected commitment. Per-policy selected results and the separate
`full_equipment_policy_results` expose losses caused by fixed move selection.

The default `full_equipment` retains the lower-cost existing computation.
The dashboard's Advanced controls can select **Test either or both attacks** or **Test shield-phase attack commitments**;
this raises its declared cell ceiling to 100,000. Headless requests must provide
an adequate `max_battles`. No battery component is silently dropped to fit.
Each experiment counts actual commitments. Adaptive unexhausted rounds use a
declared conservative bound: 27 static masks, or 729 shield-phase pairs, and
63 or 3969 when a Mega extra attack is in the format. Completely affordable
finite team spaces use their actual commitment counts. This can reject a nonexhausted budget that a lucky sample
would happen to fit, rather than beginning work with an unsafe underestimate.

Run the bundled fictional comparison:

```bash
python -m countercurrent.run_search --request examples/joint-charge-review.json --output-dir /tmp/joint-charge-001
```

Saved summaries list equipment separately from selected move use. The shared
Python, saved CLI and authenticated API dispatch preserve exact strategy
selection. Ready-specimen queries and declared-pool benchmarks also support the
mode. Coverage continuation counts candidate-specific strategy workloads.

## Freeze and replay

Frozen holdout preserves both the selected policy and move-use commitment;
there is no holdout reselection. The paired execution evaluator uses that same
commitment for its ideal and disturbed cells, with distinct cache keys for
restricted moves. A zero execution profile preserves the selected ideal
trajectory. Caller-supplied reports still require current dependency hashes;
these checks are not authentication of their origin.

The internal exact replay request uses `charge_allowlists`, three arrays of
nonempty equipped move IDs, with one review candidate. A non-static shield-phase
winner is replayed with `charge_phases` instead. Neither field can accompany
search mode, alternatives, or strategy reselection, and they cannot be combined.

## Shield-phase commitments

`shield_phases` evaluates two nonempty subsets for every equipped member: the
moves the named policy may throw while public shields remain, Disguise is
intact, or the opposing active has fainted, and the moves it may throw
otherwise. A two-move member has nine phase pairs. Three two-move members have
729. One three-move Mega and two ordinary two-move partners have 3969. The
default `full_equipment` path is unchanged and can still show the original
fixed-policy loss.

Every static subset remains in this space as the phase pair that repeats it.
The selected lower-bound objective therefore cannot fall below the best static
commitment solely because a policy can throw an added move. Raw full-equipment
policy losses stay in `full_equipment_policy_results`. One pair is chosen for
the whole battery. Frozen holdout and execution replay that pair and do not
reselect it. A caller can also pin `charge_phases` on one review team.

This is still not a bait-count, catch, farm, or endgame search, and it is not
optimal human play. On an exact objective tie, a static commitment is kept.
A phase split is selected only when its tested bounds are better. Among static
ties, the wider move-use commitment is preferred, then policy name, then
strategy id.

## Interpretation and outstanding work

Adding equipment preserves every previously available static commitment, so
best lower-bound objectives cannot fall solely because the selected policy can
now throw an undesirable added move, under the same complete battery and
supported ordinary mechanics. This finite nesting does not establish optimal
human tactics. `full_equipment` can still expose the original policy regression;
its raw results are deliberately preserved.

Contingent bait/shield/catch/pivot/farm/endgame planning, adaptive opponent
countersearch, survival/hidden-state lookahead and empirical calibration remain
open. Source flags do not prove live equipment availability. Independent game
parity, observed-meta support and actual win-probability claims remain gated.

Regression fixtures reproduce the Acid Spray/Earthquake fixed-policy loss,
retain the option of ignoring Acid Spray, cover all 27 masks, reject partial
budgets, exercise caching and versioned adapters, freeze holdout/execution,
and exhaust six ordered teams with exactly 36 discovery cells. These are
controlled software checks, not observed GBL outcomes.
