# GitHub issue triage — October 12, 2026

The owner asked whether the GitHub issues had been dealt with. Nine open issues
were read directly from GitHub in this pass: #29, #33, #41, #67 and #79–#83.
Passing tests and shipped partial components do not automatically close broad
acceptance issues. This table records the current implementation/evidence split.

| Issue | Current finding | Required next work |
| --- | --- | --- |
| [#80](https://github.com/Aeacb-1227/countercurrent/issues/80): Shadow IV damage defaults | Reproduced: Machamp Shadow/Counter versus Wigglytuff/Charm defaults to 12 outgoing/18 incoming; explicit Shadow gives 14/21 in the pinned reference case. The fix infers source tags per form and preserves disclosed explicit boolean overrides; Python/CLI tests cover both sides and mixed opponent forms. | Closed as completed after [fa62051](https://github.com/Aeacb-1227/countercurrent/commit/fa62051d9a93afe5bda738e70c07d44fd2ff50fd) and [successful main CI](https://github.com/Aeacb-1227/countercurrent/actions/runs/38223057794). This addresses the default propagation defect, not general game parity. |
| [#79](https://github.com/Aeacb-1227/countercurrent/issues/79): charge banking | Existing cheap/expensive/overfarm and typed/revealed policies are finite hypotheses; they do not perform future-state action lookahead. | Implement information-limited energy/coverage/endgame planning and compare against appropriate baselines. |
| [#83](https://github.com/Aeacb-1227/countercurrent/issues/83): additional moves can lower fixed-policy scores | A richer loadout can expose a poor decision by the tested policy. The separate [charge-strategy workflow](CHARGE_STRATEGIES.md) now exhausts static equipped-move subsets × named policies, retaining earlier strategies and raw fixed-policy losses. | Integrate move-use strategies with ordinary team search and stronger contingent planning. The new analysis establishes finite-space nested objectives, not optimal human strategy; keep open. |
| [#81](https://github.com/Aeacb-1227/countercurrent/issues/81): released/obtainable legality | Global source discovery retains source-declared/unreleased entries and exposes unverified legality. It is an experimental candidate universe, not a playable-only recommendation contract. | Add dated independently reviewed availability/access manifests and explicit live recommendation eligibility while retaining an honest research mode and off-meta eligibility. |
| [#82](https://github.com/Aeacb-1227/countercurrent/issues/82): format label versus rules | Capabilities disclose 1500 CP support and that free-text labels do not establish rules or cup legality; labels are still not enforced rulesets. | Bind supported recommendation requests to explicit reviewed format/ruleset versions and reject contradictions. |
| [#29](https://github.com/Aeacb-1227/countercurrent/issues/29): post-charge swaps/parity | The old description's missing post-charge action window is partly stale: `_post_charged_switch` and scheduler tests exist. Dedicated exceptional routes exist in research; source adapters reject unverified routes. Strategic-ranking flags remain false. | Independent dated intermediate-state replay parity, additional branches/comparisons and exceptional-route evidence remain acceptance blockers. |
| [#67](https://github.com/Aeacb-1227/countercurrent/issues/67): fact-chain audit | Numerous targeted scalar/cache/input/scheduler repairs and dependency disclosures shipped; the whole independent chain is not certified. | Complete the graph/boundary audit and independent evidence linked to #29/#41. |
| [#41](https://github.com/Aeacb-1227/countercurrent/issues/41): source change | Outstanding Zoroark source delta still requires review; the pinned baseline was not silently replaced. | Inspect the exact diff, corroborate provenance/relevant live facts, promote/rollback deliberately and run affected regressions. |
| [#33](https://github.com/Aeacb-1227/countercurrent/issues/33): broad strategic milestone | Shared engine, broad coverage/continuation/refinement, exhaustive small-pool benchmarks, dated opponent preparation and hypothetical execution sensitivity shipped. | Joint contingent strategy optimization, independent human/mechanics calibration and measured advantage against declared external baselines remain. |

The same pass adds durable jobs and repairs restart result loss, submit-after-close
orphaning, mutable queued inputs, in-memory history expiry and queued cancellation
lifecycle. Those changes advance M1/M6 durability but do not discharge any of the
unrelated human/mechanics/source acceptance issues above. No private account
records were imported and no issue is closed merely to reduce the open count.
