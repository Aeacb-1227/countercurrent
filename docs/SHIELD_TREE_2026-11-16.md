# Outcome-tree shield policy — Phase A, November 16

Authority: [owner-approved spec](SHIELD_TREE_SPEC_2026-11-16.md). This is an
opt-in experimental policy, with perfect knowledge of both teams' equipment,
exact HP, energy, stages and form state. It is not a public-information player,
calibrated human model, ladder win-rate predictor or proof of optimal play.
The queued charged button is hidden from its current shield commitment.

`shield_tree_bank` matches `bank_for_coverage_protect` except for the new
`outcome_tree` shield policy. `shield_tree_cheap` similarly matches
`protect_cheap`. Neither is a default. Capabilities enumerate their names.
Existing policy IDs, battle commitments and the engine fingerprint separate
cache entries. The older `countercurrent/shield_duel.py` is unchanged.

## Algorithm and outcome ordering

`research_engine/shield_tree.py` drives the native `ordinary_team_battle`
resolver through deterministic replays. At a compare prompt it forces each
candidate commitment across **every affordable equipped charged move**, then
plays through all living members until faint, the caller's turn cap or the
existing event cap. Both sides retain their supplied charge, switch,
replacement and shield policies. A nested `outcome_tree` prompt recursively
chooses from its own defender perspective; other shield policies retain their
original behavior. It does not change an opponent's equipped moves or fabricate
an unseen attack. Future charge choices use the supplied deterministic policy;
only compare prompts branch over throw options.

Outcomes are expected vectors: win/loss (ties neutral), centered team battle
rating, and each side's remaining team-HP fraction. Centered rating is
`500 * (own_remaining_HP / own_max_HP - enemy_remaining_HP / enemy_max_HP)`;
adding 500 gives the usual damage-dealt plus HP-retained battle-rating form,
aggregated over the team. The defender maximizes win first, rating second,
then its own HP fraction. Expectations are taken **before** comparing
commitments, so one shield/call/catch choice covers all unknown throws.
A capped child has unknown outcome, represented by neutral outcome utility
plus its HP diagnostics for planning; it is counted as capped, never recorded
as a resolved draw or win. The outer engine preserves its incomplete result.
This approximation can influence decisions when rollouts cap.

Replay prefixes pin prior throws and choices. Replays reconstruct native
public histories, charge/CMP order and cancellation, seeded chance effects,
execution input state, pending Fast Attacks, special form state, move-use
commitments and animation/switch clocks. They do not invoke caller observers.
The current actual move is recorded in the prefix **after** choosing, so past
revealed moves can be reproduced without revealing today's queued button.
Seeded stat effects are sampled by the existing resolver, not analytically
integrated over every buff outcome. Independent live parity remains unverified.

The per-actual-decision bounded memo includes the full immutable sides, turn,
compare depth, catch targets and replay prefix. The latter also pins RNG and
public-history dependencies. This conservative key may give few transpositions;
there is no cross-battle global cache. Exact expected-terminal-vector ties
are deduplicated after evaluation. This saves selection alternatives, not the
work required to establish their equality. No heuristic dominance is claimed.

## Cases and native catch scope

| Spec case | Implementation |
| --- | --- |
| 5 | HP 1: call, including shield-chip faint; no search. |
| 4 | Last living member, HP > 1, shield available and any affordable equipped hit lethal: shield. Intact Disguise reduces the hit to 1. |
| 1 | Call when no affordable charge is lethal, no possible nonzero stage effect or special form applies, and every charge plus one opposing Fast Attack is below current HP. |
| 6 nonlethal | Call if a pending own Fast Attack KOs and all affordable charges are nonlethal, without a possible stage/form change that could stop the KO. |
| 2, 3, 6 lethal, 7–10 | Compare complete continuations; sacrifice is an outcome, not an automatic lethal shield rule. |
| 11 | Compare both living bench targets at the native catch boundary, without HP or resistance filters. Catch takes the hit without shielding and cancels the defender's own queued attack, exactly as the native catch action does. |
| 12 | Special forms enter compare unless cases 4 or 5 apply. Native adapters carry all form state. No Minior timing or Keldeo behavior changes. |
| 13 | No default low-HP shield prohibition. Optional heuristic described below. |

For case 1, **matchup flip** is deliberately defined as a possible stage effect,
a special form interaction, or immediate charge-plus-one-Fast farm-down. It is
a concrete conservative gate relative to these effects, not a proof that a
longer race cannot flip. Multi-cycle tempo beyond this closed-form gate remains
an approximation. Case 6 only closes when the pending KO remains certain.

Catch planning is inserted **before** the engine's existing catch/CMP/fast-start
packet, for the first incoming charge when a stay-policy defender is Fast-idle,
has a ready switch clock and a living bench. It can cancel that defender's own
simultaneous charge. A later CMP shield prompt cannot retroactively switch
before an already-resolved throw. Pending-Fast catches and catch composition
with other voluntary-switch policies remain **BLOCKED**: the existing native
catch route excludes pending Fast Attacks and makes different switch-policy
commitments at that boundary. The tree implements only this representable
scope; it does not teleport a switch into a shield dialog. Its catch planning
is conditional on a native throw boundary, an oracle timing approximation,
not a learned human prediction/reaction policy. A true pre-turn uncertain
throw/wait/catch planner is outside Phase A.

## Configuration and visible assumptions

Python callers pass `shield_tree_config=ShieldTreeConfig(...)` to `run_battle`.
Configuration is shared symmetrically by both outcome-tree sides. Phase A's
normal experiment policies use the defaults; arbitrary config is not a new
experiment-request field. Named-policy configs are fixed by code/fingerprint.

| Field | Default | Meaning |
| --- | --- | --- |
| `max_depth` | 4 | 0–4 nested compare decisions; beyond the cap use `assess_public_counterplay_shield` with the native public-history view. Closed forms do not consume depth. Each real prompt starts a new bounded lookahead. |
| `thrower_model` | `experienced` | 70% extra probability mass on strongest effective immediate hit, 30% uniform over all affordable equipped attacks. With two moves this is 85%/15%. |
| alternative model | `bait_heavy` | 80% extra on cheapest, 20% uniform: 90%/10% with two moves. |
| alternative model | `nuke_heavy` | 90% extra on strongest, 10% uniform: 95%/5% with two moves. |
| `epsilon` | 0.0 | Expected selected value is `(1-epsilon)*best + epsilon*mean(other options)`, applied on either defender side at compare nodes. Actual battle execution deterministically chooses the best option; this is value sensitivity, not random button mistakes or a measured player-error model. Closed forms stay fixed. |
| `memo` / `memo_limit` | true / 4096 | Enable memo and bound entries per actual decision. |
| `low_hp_prune_fraction` | 0.0 | Disabled by default. A positive fraction prunes the shield option at/below that HP share **only at compare nodes**, retaining call/catches. It can discard rare winning shield lines and is explicitly a heuristic. |

Strongest ranks immediate effective damage, then energy cost and ID. Cheapest
ranks cost, damage and ID. Every affordable equipped move retains nonzero
weight. These style labels/weights are hypothetical and uncalibrated. They do
not represent a meta/off-meta moveset population or measured bait probability.
Moveset-pool/style mixing and defaults belong to later phases.

`BattleRecord.shield_tree` and its saved `shield_tree:` event expose config,
assumptions, actual closed/tree/fallback counts, replay counts, terminal caps,
memo hits, heuristic/tie prunes, and the last decision's expected vectors and
blended selected value. Actual and hypothetical prompt counts are separate.
The record remains ineligible for strategic ranking.

## Validation and cost

Regression tests live in `research_engine/test_shield_tree.py` and
`tests/test_shield_tree_integration.py`. They include full-game save-vs-spend
reversals, hidden bait/nuke commitment, one-HP catch, memo on/off, deterministic
replay, cap fallback and opt-in catalog-backed 3v3 fuzz. The fixture generator
samples reviewed source-released GL forms/equipment and uses the existing
member adapter; this establishes model legality, not independent live legality.

The heavy test is opt-in; split into batches to keep each process below ten
minutes. `SHIELD_TREE_FUZZ_START`/`COUNT` select the sample interval; use 300 total
for acceptance. Optional benchmarking records matched tree-vs-protect timings
for sample indices 0–49, with both sides using the named bank policy:

```bash
export PATH=/workspace/bin:$PATH
COUNTERCURRENT_SHIELD_TREE_FUZZ=1 COUNTERCURRENT_SHIELD_TREE_BENCHMARK=1 \
SHIELD_TREE_FUZZ_START=0 SHIELD_TREE_FUZZ_COUNT=10 \
timeout 600 python3 -m unittest \
  tests.test_shield_tree_integration.ShieldTreeIntegrationTests.test_catalog_crash_fuzz
```

The authoritative run evidence, timings, suite counts and remaining limitations
are in `/workspace/st/phase_a-final.md`. The spec says “360 turns as now,” but
the actual native default is **900** and callers may supply another cap. This
phase preserves that behavior. Acceptance fuzz explicitly uses 360; it does
not change engine defaults. No exhaustive or broad team search is run.
