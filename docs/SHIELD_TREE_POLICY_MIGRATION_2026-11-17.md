# Native shield policy migration (Phase F)

`Policy.shield` accepts only `outcome_tree`. The native full 3v3 resolver uses
its shield/call/catch commitment; direct resolver calls without a rollout use
`assess_public_counterplay_shield` with a public-information view. No current
queued move is read by that fallback. `public_shield_threat` and
`public_team_shield` remain because `public_counterplay` depends on them.
Their functions are internal fallback building blocks, not selectable modes.
Mimikyu damage is one through intact Disguise; special form state stays in the
tree comparison. These are modeled mechanics, not independently verified parity.

The owner required removal of the replaced shield strategies while retaining
charge/farm/switch variety. Redundant shield-only variants consolidate. For
formerly paired protect/preserve charge strategies, the second current variant
uses `overfarm_one`, explicitly named `_overfarm`, except survival, whose
chooser owns its farming decision: that variant uses `after_charge_first`,
explicitly named `shield_tree_survival_pivot`. This is a changed farming
hypothesis, never a compatibility alias or a promise of historical results.

| Former policy IDs | Current ID(s) |
| --- | --- |
| protect_cheap | shield_tree_cheap |
| preserve_expensive | shield_tree_expensive |
| bank_then_throw | shield_tree_overfarm |
| pivot_first / post_charge_pivot / sacrifice | shield_tree_pivot / shield_tree_post_charge_pivot / shield_tree_sacrifice |
| typed_pressure_protect / typed_pressure_preserve | shield_tree_pressure / shield_tree_pressure_overfarm |
| bank_for_coverage_protect / bank_for_coverage_preserve | shield_tree_bank / shield_tree_bank_overfarm |
| catch_guard_protect / catch_guard_preserve | shield_tree_catch_guard / shield_tree_catch_guard_overfarm |
| public_endgame_protect / public_endgame_preserve | shield_tree_endgame / shield_tree_endgame_overfarm |
| survival_protect / survival_preserve | shield_tree_survival / shield_tree_survival_pivot |
| revealed_matchup_protect / revealed_matchup_preserve | shield_tree_matchup / shield_tree_matchup_overfarm |
| disguise_first_protect / disguise_fast_pressure | shield_tree_matchup / shield_tree_disguise_pressure |
| public_threat_pressure / team_reserve_pressure | shield_tree_matchup |
| public_threat_bank / team_reserve_bank | shield_tree_bank |
| public_counterplay | shield_tree_counterplay (counterplay charge/switch retained) |

Experienced, bait-heavy and nuke-heavy styles remain. Historical docs/results
with removed IDs are historical only; supplied saved requests must be migrated
explicitly and rerun. All current examples and workflow callers use current IDs.
`EXPERIMENT_CELL_VERSION=3` enters experiment and paired-execution keys, and
all source modules/data pins enter the dependency fingerprint. Old entries
miss; nothing is deleted or silently regraded.

## Test migration rationale

No assertion is dropped merely to accommodate a policy rename. Workflow tests
use renamed tree policies and retain cache, frozen-policy, cell-count and
uncertainty assertions. When two former shield-only policies become identical,
a distinct explicit farming variant preserves the declared number of choices.

Native mechanics tests that previously used preserve/protect as a source of
known button presses now supply those presses through the existing forced-input
hook (`scripted_battle` in `test_shield_tree`) or `forced_shield` on `_charge`.
They keep their original numerical/trace assertions. This includes charge
allowlists/phases, wrong-button tests, CMP cancellation, clock and observed-fast
KO cancellation, special-form state, and shielded damage/stage effects.
Recorded-action replay likewise sends the recorded shield boolean directly to
`_charge`; it never reconstructs a removed policy.

Whole-game sacrifice/shield reversals retain both terminal outcomes under
scripted comparison inputs and the real tree on the tested defender.
Oracle tests now reject the removed lethal mode and still require explicit
opt-in for oracle catch switches. Public-threat native traces assert tree
provenance rather than obsolete public-threat reason strings. The historical
reserve helper's unit assertions remain; its native test now verifies the
full-game tree's shield (the helper no longer mandates a call). The shield-miss
fixture uses a last-survivor lethal to guarantee a real intended tree shield,
rather than relying on the removed always-shield policy.

## Legacy duel boundary

The Phase F hard rule forbids changing `countercurrent/shield_duel.py` and its
R6 shield-on-publicly-affordable-KO rule. The later request to replace that duel
therefore cannot be applied in this phase. It remains **legacy**, including
`should_shield` (public affordable lethal; unknown kit shields), its greedy/bank
charge heuristics, pairwise `duel` and `fight_three` continuation, and consumers
in `exhaustive_search` and `laic_*` reports. These paths do not use the native
3v3 outcome tree. Their behavior and `exhaustive_search.CACHE_VERSION` remain
unchanged. Do not present their historical results as new tree results.

The final experiment/execution cell version is **3**. Native lookahead now
projects the current static/shield-phase move-use commitment into possible
throws, without changing the actual equipped team/checkpoint. With nonzero
wrong-button sensitivity it retains every affordable physical button. A red
regression saw `CHIP, NUKE` despite a NUKE-only commitment; green sees only
NUKE. The wrong-button negative control still sees both. Existing physical
single-move equivalence assertions remain intact and pass.

The asynchronous mirror fixture now explicitly sets own shield errors to zero;
its non-style opponent already has zero errors. This restores its intended
symmetrical experiment without changing the production 5% own-error default
or weakening the 0.5 mirror assertion. The guided summary assertion now checks
verified historical observations instead of a synthetic-opponent label.

[The existing-test register](SHIELD_TREE_TEST_MIGRATION_2026-11-17.md) lists each
changed existing method and shared fixture. The optional fuzz timing control is
now explicitly `shield_tree_cheap`, compared with tree-bank. It is a current
charge-policy comparison, never the removed legacy shield baseline. A real
one-sample benchmark regression verifies its recorded policy label.
