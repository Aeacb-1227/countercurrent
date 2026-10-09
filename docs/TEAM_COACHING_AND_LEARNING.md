# Exhaustive source coverage, constrained team search and learning review

**Design checkpoint, October 2026.** APIs in this change only express
requests, enumerate source-declared possibilities and summarize raw feedback.
They do **not** simulate accurate 3v3 battles, compute strategic improvements,
produce win percentages or train models.

## 1. Exhaustiveness has a domain and a proof

- **Completely enumerate the finite input universe** for each verified
  format/source version: exact Pokémon/form IDs (including hypothetical
  source-unreleased entries kept as review-required), declared fast moves,
  one- and two-charged move subsets, IV spreads (4,096 per form), legal
  half-level stat cells, and separately typed exceptional mechanics.
- Version every record by pinned Game Master hash, rules/moves/CPM hashes,
  league, source legal/available classifications and solver release.
  Recalculate all dependent cells after move, formula or cup changes.
- Plan all stat-level cells for each source form, recording zero cells where
  its source level floor exceeds the requested maximum. Special-mechanics
  forms are **not** declared valid merely because they were enumerated.
- When a known mechanics route is unsupported, **report the gap**. It is not
  permission to omit the Pokémon silently or treat its hypothetical score
  as a valid strategic zero.
- Exhaustive means exact coverage of these finite lists, with independent
  cardinality checks and missing/duplicate detection. The current
  `exhaustive_source_plan` remains a count-only work inventory. The
  separately implemented `stat_precompute` now computes actual
  max-CP-eligible level/CP/Attack/Defense/HP cells for all 4,096 IV spreads
  per form, with resumable per-form SQLite partitions and payload/dependency
  integrity checks. It does NOT yet cache all intermediate half-level cells,
  legal moveset combinations or team simulation states. Source completeness
  requires running the whole catalog and passing its audit; this has NOT been
  claimed simply by shipping the implementation.
- Full battle trees include unbounded-seeming combinations of energy,
  turn alignment, queued actions, switches, shields, buffs, opponent
  uncertainty, and policies. Exhaustive advance enumeration of *all*
  strategic 3v3 games is computationally impractical. Instead use on-demand
  transposition caches, state hashing, adversarial and stochastic
  simulations, confidence-aware search and progressive widening. Measure
  missed opportunities using exact enumeration on tractable subsets.

## 2. Modes and source-only enumeration

- **Open:** No owned collection or prior ranking may limit what is analyzed.
- **Anchored core:** One to three locked Pokémon/forms, optional exact
  fast/charged moves, optional fixed lead or other position. Unspecified
  choices still expand to their complete source-declared options; exact
  move locks yield one option.
- **Submitted team:** Keep the original and enumerate individual alternate
  fast moves, charged moves, unlocking a second charged slot when one known
  move is equipped, species replacements and team orders. The
  input may have genuinely unknown equipped moves; these remain unknown,
  not silently guessed from a popular set. A source species replacement
  has unknown moves until its movesets are explicitly enumerated.
- Current enumeration is **unranked and source-only**. Every change requires
  an independently checked live cup, release, move-acquisition and special
  mechanics gate before it can become a playable suggestion.
- A caller must never auto-accept advice or replace an original Pokémon;
  present alternatives, estimated matchup changes, confidence, execution
  risks, estimated build costs and the option to keep the original.

## 3. What makes a recommendation good

The eventual evaluator should compare *paired* alternatives:

1. Freeze the same source/format/meta evidence, opponent structures and
   plausible opponent strategies, random effect seeds and user execution
   assumptions for the original team and the proposed edit.
2. Vary exactly one requested move, member, lead or tactical policy at a
   time for attribution; also allow joint changes with their interactions
   explicitly disclosed.
3. Simulate full 3v3 state and switch/energy/shield ramifications, not
   independent 1v1 stat product or shallow matchup coverage.
4. Report incremental performance distribution, sensitivity to opponent
   decisions, uncertainty and failure chains. A niche improvement may be
   strictly conditional; never claim universally better from a few wins.
5. Challenge improvements against counterteams and counterstrategies;
   evaluate against delayed, independently gathered human outcomes.
6. Maintain a fast anytime estimate with a deeper optional search, but
   do not silently remove low-usage or off-meta candidates solely due to
   their popularity.

## 4. Feedback is observational until the counterfactual is tested

When a user accepts/rejects/modifies advice, capture their actual decision
**only with the applicable local permission**. Separate context including
team/moves/format/source version, advice version, rating, timestamp, actual
opponents and result where genuinely observed, confidence of annotation,
and consent. Retain private recordings and user result histories outside
the Git repository. Respect vault review/provenance/retention gates.

A run of five wins after refusing a suggestion is evidence that our
**prediction deserves scrutiny**, but does not establish that the alternative
team would have lost those same five games. Matchmaking, opponent teams,
skill, decision-making, game updates and reporting bias can confound the
comparison. Win share under `accepted` and `rejected` is never itself
causal uplift.

**Proposed learning design:** keep an immutable prediction log, compare
predictions to subsequent independent observations, measure calibration
and forecast quality with matched league/date/Elo contexts, use observational
data to update scoped opponent/meta models *after* consent and validation,
and separately use paired simulator counterfactuals to diagnose advice.
Where practical use optional randomized recommendation presentation or
careful matched-pair evaluation, without forcing anyone to follow advice.
Never silently change a player's submitted team, silently train on personal
data, or update ranked claims on one noisy match.

`recommendation_feedback.feedback_review` intentionally returns
`causal_uplift=None` and `automatic_model_update=False` regardless of how
strong the raw decision-vs-win pattern looks. Future learning must have a
separate trusted evidence gate and prospective holdout.

## 5. Measurable next milestones

1. Independently certify current live format and 3v3 mechanics, especially
   June-2026 quick/free swaps, charge priority and uncommon form interactions.
2. Extend the now-working source-stat SQLite partition cache beyond each IV's
   max CP-eligible level to all intermediate half-level cells and verifiable
   move/format dependencies; benchmark cold/warm workloads and run the
   full-source completion audit. Existing unit tests cover small partitions,
   not measured complete-catalog compute time.
3. Add legality and full-state candidate/coach evaluator consuming the
   source contracts, with paired seeded comparisons and no oracle peeking.
4. Implement future opt-in private event recording and independent feedback
   holdouts; measure calibration before learning affects strategic ranks.
5. Evaluate speed/recall at multiple budgets against exhaustive tiny-format
   exact baselines. Do not quote response-time guarantees until benchmarked.
