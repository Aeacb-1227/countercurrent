# Current plan and document authority

The owner's live to-do list is [TODO_FOR_AGENTS.md](TODO_FOR_AGENTS.md). A newer
owner instruction there overrides this plan.

Reviewed November 5, 2026 against main `0ea1dfe1feccfba3a317885cc5921fedb7f8fa7e`
(tree `7aa663c655a4403a2111c7046bc054d7c293592a`), the implementation in
[PR #122](https://github.com/Aeacb-1227/countercurrent/pull/122), live open issues
and the cited official mechanics/release pages. Verify the live merge status and
exact-head CI before treating a PR as installed. This is the active work order;
dated audits/checkpoints elsewhere are evidence of their date, not instructions
to repeat work. A newer owner instruction overrides this order.

## Owner priorities and division of work

The primary reasoning track concentrates on complete-team strategy and search.
A separate objective-data track follows
[OBJECTIVE_DATA_COMPLETION_HANDOFF.md](OBJECTIVE_DATA_COMPLETION_HANDOFF.md),
using scripted reconciliation and update checks for repeatable collection work.
Both tracks preserve exact moves, stats, form, order, policy, source revisions
and information available at each decision. Neither uses ownership or popularity
to limit independent discovery. The owner wants every currently obtainable or
retained historical player-PvP option covered; source inventory alone is not that
completion claim.

Do not suspend all strategy implementation until every empirical gate closes.
Develop and test conditional decisions while the data track supplies independent
facts; withhold claims whose required mechanics/evidence remain unknown. Fix
concrete correctness defects before building a recommendation on them.

## Verified implementation map and remaining boundaries

| Capability | Current implementation | Remaining work |
| --- | --- | --- |
| Complete teams | Native three-member search/scoring, moves/order/policies, anchors, review, exact specimens | Better contingent plans, joint search quality and human validation |
| Equipment facts | Exact moveset traits, persistent atlas, source refresh, combined team characteristics (#118) | Scenario-based roles and measured marginal contribution; facts are not viability scores |
| Special forms | Cramorant, Mimikyu, Morpeko, Aegislash and Minior routes (#117) | Independent live parity; some dynamic survival forecasts correctly abstain |
| Megas | Explicit rulesets, one per team, source extra attacks and Levels 1–4 (#116). [Public threat estimates](MEGA_PROFILE_COVERAGE_2026-11-05.md#public-threat-estimates) use the same battle level limits as the simulator. | Independent capped scaling, timing and game parity; source declarations are not certification |
| Historical coverage | #122 supplements Return/Frustration, purified identities, retained Incarnate attacks, one-charge Smeargle and reviewed recent Mega fields | Independent form-aware acquisition history, joint move/stat constraints, current bans and remaining conflicts |
| Decisions | Public history, bounded banking/catch/endgame/survival policies; static/shield-phase move commitments | Adaptive full-team counterplay, inferred beliefs, action planning and measured regret |
| Strategy knowledge | Sourced strategy library and team timing/threat diagnostics | Diagnostics do not yet drive a validated tactical planner or score bonus |
| Execution | Frozen paired missed-input/delay and wrong-charge sensitivity (#114) | Calibrated rates, counting/latency/recovery and execution-aware plans |
| Evidence | Canonical opponent ensembles, missing facts, family/date splits, frozen holdout and observation comparators; optional owner battle annotations and descriptive log analysis | Representative current observations, independent annotation/parity and population calibration; log associations and author loss labels are not causal diagnoses |
| Persistence/delivery | Saved CLI/Python/HTTP workflows, durable jobs, explicit resume, rosters/selections | Full supported-platform/device acceptance, migration and remaining schema/product work |
| Exhaustive cup search | `python -m countercurrent.exhaustive_search --cup data/cups/<cup>.json` applies the cup file, prunes by the declared static comparison, scores shield duels and builds teams from a strong pool. The reviewed dynamic entries use native form-aware cells. | The team metric combines independent duels. Broader coverage, independent form parity and near-tie stability remain open. [Search mechanics](EXHAUSTIVE_SEARCH.md) · [Trajectory results](END_TO_END_REALITY_AUDIT_2026-12-01.md#near-tie-reruns) |

Catalog coverage, factual-profile coverage, modelable forms, evaluated candidate
coverage, legal acquisition, mechanics parity and human calibration are separate
metrics. No strategic-ranking eligibility gate is changed by this plan.

## Next strategy implementation sequence

1. **Time and legal decision boundaries — critical #119.** The first
   opt-in implementation now tracks a separate millisecond switch countdown
   alongside PvP turns and compares late versus too-early post-charge swaps,
   cancelled CMP charges and zero-turn versus regular switches. See
   [the November 6 conditional-clock checkpoint](ELAPSED_SWITCH_CLOCK_2026-11-06.md).
   It requires an explicit hypothetical extra Charged Attack duration and does
   NOT establish real gameplay accuracy. Next: independently timestamp live
   Charged Attack sequences, add event-specific timing intervals, reconcile
   public cooldown beliefs and test both players' decision windows against
   footage. The legacy 90-turn proxy remains the labeled default.
   Reuse `strategy_intelligence.py` timing/threat diagnostics and existing public
   history rather than adding a competing heuristic timer.
2. **Credible threats and complete-team counterplay.** The first
   [public lethal-threat shield increment](PUBLIC_NUKE_SHIELD_2026-11-06.md)
   now uses observed completed moves, source-wide possible attack costs and
   damage envelopes. It can call an early cheap throw when the stronger nuke
   cannot possibly be ready, while respecting a possible lethal attack once
   enough energy is public. It does not see the hidden charged button. This is
   a conservative uncalibrated shield hypothesis, not a whole-team must-shield
   solution. A second [bounded team-reserve hypothesis](TEAMWIDE_SHIELD_RESERVE_2026-11-06.md)
   now tests credible-lethal **calls with both shields unused**, but only where
   publicly visible active-matchup evidence and surviving own reserves establish
   strict dominance gates. This is not calibrated or globally optimal.
   Next: develop *paired* nuke/bait/call/bank/pivot responses from
   observable state, compare teamwide opportunity costs and both clock windows,
   and test adversarial best responses. No guessed shield percentages, hidden
   move intent or automatic pressure bonus.
   The next [public two-window counterplay increment](PUBLIC_COUNTERPLAY_2026-11-06.md)
   now evaluates exact own charge/fast/switch actions against conditional
   publicly possible opponent fast/charge/shield/call responses and possible
   stage effects with a bounded **all-three-own-member** resource utility.
   Early two-shield calls remain eligible. Unknown counter-switches are
   explicitly unscored. [Public CMP continuation](PUBLIC_CMP_COUNTERPLAY_2026-11-06.md)
   now branches on source-bounded simultaneous Charged Attack priority,
   cancels unthrown KOs without consuming energy, and evaluates nukes
   becoming affordable after later Fast Attacks. These paths are
   cross-checked with the native ordinary 3v3 resolver, but comprehensive
   independently verified 2026 CMP/queued Fast timing, catch/animation,
   unknown backline and counter-switch trees are **not** yet solved.
   Treat the 64-cell hypothetical full-team battery as a regression,
   not a measured ladder improvement.

   [The revealed-reserve counter-switch increment](REVEALED_COUNTER_SWITCH_2026-11-06.md)
   now conditions a voluntary pivot on possible adversarial switches to
   *already seen* surviving opponent species, with public moves/source
   stats and conserved HP and energy across the known enemy team.
   An unknown surviving third member or missing known source keeps
   optimistic pivots excluded; opponent timing/reaction and all unknown
   backline continuations remain unverified. Do not equate this bounded
   two-window search with expert full-tree team play.

   The opt-in `public_counterplay_forced` policy continues the bounded
   search through an opposing knockout when every living reserve was seen
   and has supported public combat bounds. It compares our replacements
   only with that same lineup evidence. Incomplete information uses the
   revealed-matchup fallback, and simultaneous knockouts use blind slot
   order. Entries consume no decision window and preserve the switch clock.
   See the [forced replacement policy](TEAM_SEARCH.md#forced-replacement-policies).

   The [timed banking increment](TIMED_BANKING_2026-11-06.md) adds complete
   multi-fast wait bounds to equipped charged-energy thresholds, followed by
   separate shield/call continuation scores. It can select the next Fast Attack
   toward a stronger threat beyond the original two-window horizon, only when
   public history establishes the last opposing survivor. Opponent effects
   during the wait, longer switch/alignment trees, equal-time regret and human
   shield likelihood remain unresolved. The owner has clarified the strategic
   requirement; no universal bank/bait rule or owner decision is pending.

3. **Contextual roles and joint equipment search.** Measure what an exact kit
   contributes to a trio under paired opponent/state conditions. Changing a move
   must reopen partner equipment, team order and policies unless explicitly
   locked. Test loss of alignment, punished pivots, lure failure, debuff clearing,
   banked energy and endgame recovery. Safe switch/closer/core breaker are
   conditional findings, not permanent species labels or sums of static traits.
4. **Measure the improvement.** Match budgets, seeds and batteries against tiny
   exhaustive references and existing baselines. Retain negative cases, original
   candidates and all evaluated cells. Measure recovery/regret/coverage and
   execution sensitivity. Freeze selected teams/policies before later holdout.
   Model utility is not a ladder win probability.

The opt-in `belief_action_protect` and `belief_action_preserve` policies
port the scorer and synthetic regret fixture from PR #107. The scorer uses
public HP and cooldown ranges, observed moves and inferred energy bounds,
alongside the player's own equipment and switch readiness. It compares throw,
wait, farm and voluntary switch actions. A catch is an anticipatory switch
based on an observed charge and the public energy lower bound. The bounded
scores are heuristics and carry no human probabilities or strategic-ranking
eligibility.

Run `(cd research_engine && python -m unittest test_opponent_belief test_role_policy_regret)`
for the decision-invariance regression, catch counterexamples and synthetic
frozen-split regret. The fixture reports the discovery-selected order and
policy against a later scenario and retains the labeled oracle comparison.

The objective-data track handles #81/#67 and relevant source reviews, supplies
the timing evidence for #119/#29, and reports exact unresolved cases. S6P3 remains
a future extension after useful three-member optimization. UI redesign and
future purchase/resource optimization are secondary to the active strategy work.

## Plan review and supersession register

| Document | Disposition after this review |
| --- | --- |
| [Practical GBL plan](PRACTICAL_GBL_ENGINE_PLAN_2026-11-04.md) | Detailed tactical/evidence roadmap retained; Mega-level gap marked repaired, clock task promoted, old operational ordering superseded here |
| [Moveset Role Atlas plan](MOVESET_ROLE_ATLAS_IMPLEMENTATION_PLAN_2026-11-04.md) | Team-first contract retained; factual atlas exists, proposed module split is illustrative, contextual roles/search remain next; Cradily is an example rather than a required starting species |
| [Completion plan](COMPLETION_PLAN.md) | Product acceptance checklist retained; current priorities reconciled here, dated checkpoint “next” instructions are historical |
| [Engine design](ENGINE_DESIGN.md) | Architectural invariants retained; roster blindness clarified to preserve IV/CP/level mechanics in discovery |
| [Finishing status](FINISHING_STATUS.md) | Working capability/gate map retained with current pointer; wrong-charge sensitivity is shipped, broader execution work remains |
| [Delivery status](DELIVERY_STATUS.md) | Historical delivery changelog; old memory-only persistence and test counts do not describe current delivery |
| [October 12 issue triage](ISSUE_STATUS_2026-10-12.md) | Archived dated triage; refresh GitHub before acting on an issue state |
| [October 30 resume audit](RESUME_AUDIT_2026-10-30.md) | Archived checkpoint; #96 integration and later survival work have shipped; do not repeat its merge sequence |
| [2026 mechanics parity](2026_TURN_MECHANICS_PARITY.md) | Independent parity gate retained; explicit real-time-clock limitation added; synthetic 90-turn checks are not wall-time proof |
| [Phase trace comparator](PHASE_TRACE_PARITY.md) / [video observations](VIDEO_OBSERVATION_PARITY.md) | Existing harnesses retained; observed/ranged facts cannot supply hidden exact opponent state; no invented reviewers or footage parity |
| [Strategy intelligence](STRATEGY_INTELLIGENCE_2026-11-05.md) | Active sourced knowledge and diagnostics; implementation gaps and empirical limits remain explicit |
| [App product concept](APP_PRODUCT_CONCEPT.md) | Future design, not a shipped native app or current implementation priority |
| [Start-here rollup](../START_HERE_COUNTERCURRENT.md) / [AGENTS.md](../AGENTS.md) | Entry points now link this active order and the objective-data handoff |

The [November 25 source review](SOURCE_REVIEW_2026-11-25.md) records the
promotion of PvPoke's November 24 snapshot and the diff against the October
29 pin. The reviewed battle supplement still supplies historical equipment
and other audited fields. Reconcile #111 and older review tickets against
the applicable fields and hashes before closing them. Verify tests against
the current checkout.

## Grounding and maintenance

The [official 2026 battle-system description](https://pokemongo.com/news/pvp-updates2026)
and [deployment notice](https://pokemongo.com/news/pvp-updates-competitors-cup-2026)
ground the action-order specification. The
[official timer adjustment](https://pokemongo.com/news/go-battle-league-tales-of-transformation)
does not give a universal charged-animation duration. Source implementation,
independent recorded behavior and human strategy evidence must stay distinct.
Recent [Sableye](https://pokemongo.com/news/halloween-part-2-2026) and
[Chandelure](https://pokemongo.com/news/chandelure-super-mega-raid-day-2026)
announcements support their release/attack claims; they do not independently
prove every source scalar or capped conversion formula.

For each accepted increment, refresh this current capability/priority map,
the relevant detailed plan and the exact validation record. Preserve dated
history as history. Do not create another competing active roadmap. Confirm
current code, PR state, source revision and relevant official changes at the
start of the next session; this document's review date is not an evergreen
claim of live freshness.
