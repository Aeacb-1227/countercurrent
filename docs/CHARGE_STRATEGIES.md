# Compare equipment with charged-move strategy

A second equipped charged move can lower a simplistic policy's measured score:
it may spend energy on the new move when the earlier action would work better.
That is evidence about that policy, not proof that fewer equipped moves have a
stronger optimal strategy. This tool separates the physical equipment from a
static commitment to which equipped moves the policy may choose.

From the repository root:

```bash
python -m countercurrent.charge_strategy --request examples/charge-strategy-hypothesis.json --output-dir /tmp/countercurrent-charge-001
```

Read `summary.md` first. `request.json` retains exact input; `report.json`
retains every strategy and complete cell trace; `manifest.json` records
completion and source/engine dependencies. Use a new private output directory
for each run. `--db` chooses the dependency-bound battle cache. Python callers
use `compare_charge_strategies(catalog, request, cache=..., progress=...,
cancelled=...)`. This is a separate saved CLI/Python analysis, not an HTTP
search kind or a replacement for the normal team builder's ranking.

## Request version 1

The example is a hypothetical source-based regression fixture. Replace its
team and declared scenarios for the question being studied. Required fields:

| Field | Meaning |
| --- | --- |
| `schema_version` | Integer 1 |
| `format_id` | Research label; does not establish live cup eligibility |
| `team` | Three exact lead-first equipped source builds, ordinary supported forms, one or two charged moves each; optional explicit IVs |
| `restricted_charged_moves` | Three nonempty arrays of distinct exact IDs, each a subset of that slot's equipment; defines the earlier/restricted action space |
| `scenarios` | Same complete-team hypothesis/adversarial/declared-observation schema used by experiments |

Optional `own_policies`, `opponent_policies`, `seeds`, `max_turns`, `max_cells`
use the existing named policies and ordinary battery. CP scope remains 1500;
if supplied, `cp_cap` must be exactly 1500. Seeds are distinct integers in
0..2^31−1, turn caps 1..1800, cell budget 1..100000. Unsupported ordinary
routes and the complete workload fail before scored cells.

## What is evaluated

Each equipped member has one nonempty move-use subset with one charge, or
three with two charges: first only, second only, both. The tool exhausts the
Cartesian product across all three members, up to **27 masks**, multiplied by
the declared own policy names. It tests each against the entire same
scenario × opponent-policy × chance-seed × CMP-tie battery.

A mask is an action constraint, not removal of an equipped slot or a claim
about build cost. Equipped moves and fighter state remain intact. Charge
selection and overfarm thresholds use only the allowed own moves; observable
own policy views receive the same allowed options. Slot commitments follow
members through switches/faints. No opponent hidden loadout, energy, bench or
future trajectory is added to the policy view. No dynamic form adapter is
supported by these masks. All-equipped masks reproduce the ordinary baseline.

The result identifies three selections, without deleting other results:

- Best strategy inside the restricted action space.
- Best named policy with all equipped moves available to it.
- Best strategy in the expanded subset × named-policy space.

One complete strategy is selected across the whole discovery battery. It is
not chosen separately after seeing an opponent/seed outcome. The objective
is the existing lexicographic pair: worst opponent-policy utility lower bound,
then aggregate battery utility lower bound. Because the expanded space retains
every restricted strategy, its best **objective** cannot worsen. This does not
promise every individual scenario or aggregate component improves when
robustness improves. Unresolved outcomes retain bounds; equality of truncated
traces does not make an unknown outcome known.

Fixed-policy paired changes compare the full restricted commitment with
all equipped moves under the same named policy and identical battery. Raw
negative changes remain reported. Scores are never rewritten to enforce
monotonicity.

## Verified examples and limits

A synthetic scheduler regression has a nuke-only team win, the same fixed
policy with an additional cheap weak move lose, and the equipped two-move team
using the inherited nuke-only commitment reproduce the original winning trace.
Explicit all-equipped masks preserve full events and states; source-backed
single-move comparisons preserve all battle-cell outputs.

The saved source fixture completed nine strategies and 72 cell visits, with
all cells resolved. Under its fictional Amoonguss-lead battery (exact Attack
ties resolve both Charged Attacks, as in PvPoke), adding Acid Spray alongside
Quagsire's Earthquake changed `protect_cheap` utility by −0.5 and
`typed_pressure_protect` and `bank_then_throw` by 0. The best restricted and expanded
objectives were both `(1.0, 1.0)`. These demonstrate a policy artifact and
feasible inherited options; they are not real-meta performance measurements.

Exactness applies only to this finite declared space. It does not exhaust
contingent decisions, lookahead, energy/endgame planning, bait/shield/catch
responses or human play. Acquisition costs, personal collection feasibility,
current release/cup legality and independent mechanics parity remain separate
open gates. Normal search can jointly optimize static masks with `charge_strategy_mode:
all_subsets`. `charge_strategy_mode: shield_phases` on this request, or on a
normal experiment, also tests one shielded subset and one open subset per
member. The shielded subset is used while public shields remain, Disguise is
intact, or no living target is present. The open subset is used otherwise.
Equal phases reuse the static-mask battle. GitHub #83 remains open for bait
counts, catches, farms, endgames, per-opponent plans, and independent
strategy acceptance.
No tested score permanently excludes a species, loadout or untested team.

## Joint engine integration

`charge_strategy_mode: all_subsets` connects static move-use commitments to
ordinary team search and frozen holdout/execution. `shield_phases` is the
narrower public-shield extension above. The default remains `full_equipment`,
which can still rank a two-move build below its one-move restriction. See
[JOINT_CHARGE_SEARCH](JOINT_CHARGE_SEARCH.md).
