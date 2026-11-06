# Countercurrent: evidence and optimization design contract

**Current work order:** [CURRENT_PLAN](CURRENT_PLAN.md). Historical source and
implementation checkpoints below are not a live feature/eligibility checklist.

For the current implementation sequence and the owner's clarified human-aware,
repository-runnable product goal, read [COMPLETION_PLAN](COMPLETION_PLAN.md).
The [October 11 audit](AUDIT_2026-10-11.md) maps implemented components and
reproduced defects. This document retains the architectural principles; dated
historical status is not the current feature checklist.

## North-star criterion

A recommendation is good only when it is supported by versioned mechanics, measured or explicitly hypothetical opponent behavior, and demonstrably resilient full-team outcomes. Rarity, PvPoke rank, current ownership, and the desire for a unique team must **not** act as preselection filters.

### Layer A: mechanically verifiable facts

Inputs: versioned Game Master with provenance, PvP rules, CP multipliers, species/form data, fast and charged move pools, availability and move-access methods (independently corroborated).

- Enumerate every viable legal candidate, including off-meta species and alternate move sets.
- Separate form and species; distinguish ordinary and special-move/dynamic-state routes.
- Preserve source hashes, retrieval time, reported source timestamp, audit reasons, unknowns.
- Validate full-state mechanics against independent reference trajectories, not merely type-chart approximations.
- Derive GL stats at explicit IVs when provided. Otherwise use transparent *reference/representative* IV assumptions—not "average" without definition.
- Keep individual specimen quality and ownership strictly downstream of candidate search.
- Distinguish unreleased, released, legal in current cup, unobtainable move, and owned/buildable-now.

### Implemented source-universe census (unranked)

`countercurrent/candidate_universe.py` performs a roster-blind, all-form scan
of the pinned PvPoke catalog and counts both one- and two-charged-slot source
possibilities. It includes entries whose upstream release flag is false,
records an unambiguous canonical source hash, and marks form-change, dynamic
extra moves and exceptional source moves as requiring mechanics review.
No owner information, popularity or rarity acts as an input or filter.

**Boundary:** This does *not* independently verify active cup legality,
obtainability, moveset accessibility, in-game release timing or battle
performance. Its output is an unranked inventory that must feed future
verified legality stages and the existing experimental full-team evaluator. The
`Catalog.move_sets` historical two-slot default is unchanged.

### Pinned-source cup filter audit (not live legality)

`countercurrent/source_cup_filters.py` evaluates known include/exclude
rules from the pinned PvPoke `cups` section against **all** source species.
It refuses unknown filter types/schema, preserves cap-specific filter scopes,
and never treats a third-party release flag as an automatic exclusion.
The source filter matches are *hypotheses*, not current GO cup legalities.
Other cup fields, IV/CP feasibility, Niantic releases, special rules and
move access are marked unapplied. This supplies a reviewable input to future
separately verified format/legality checks, not a production ranked pool.

### Confirmed 2026 transition: mechanics parity remains an acceptance gate

Pokémon GO's [official rebuilt Trainer Battle system](https://pokemongo.com/news/pvp-updates2026)
was rolled out to all Trainers on **June 23, 2026** according to
[its deployment notice](https://pokemongo.com/news/pvp-updates-competitors-cup-2026).
It specifies turn-end fast damage and energy, next-turn charged activation,
charged effects before queued fast resolution, switches preceding damage,
and free forced/end-of-charge switches (vs one-turn ordinary quick swaps).

**Current limitation:** `research_engine/ordinary_team_battle.py` is an
*experimental trajectory generator*, not a verified 2026 rules engine. Its
charged timing/pause and queued fast-move handling have not been differentially
replayed against this newer official specification or independent footage.
Do not feed its apparent wins into a calibrated team ranking until trace fixtures
cover one- to five-turn Fast Attacks, catch/switch vs pending damage, queued
charged actions, CMP/KO precedence, simultaneous damage, and the Super Max
third charged slot. Unknown timing and third-slot effects must fail closed,
not be assigned a favorable win.

Input integrity now also requires explicit boolean undercharge intent, valid
finite nonnegative observed weights, integral turn/event counts and no
unsupported three-slot ordinary move set. Passing these guards does **not**
constitute mechanics-parity certification.

### Policy observation boundary: oracle tests are not human simulations

The experimental ordinary solver historically made two decision policies
appear realistic despite giving them information the human opponent cannot
observe at decision time:

- `shield="lethal"` reads the exact *incoming* charged move and evaluates its
  exact damage. An actual shield choice is made before the move identity is
  revealed. This policy is an oracle, not a prediction of shielding behavior.
- `switch="catch"` sees the opponent's already selected charged action before
  choosing whether to catch. Humans predict throw timing; they cannot inspect
  the actual opponent input in advance.

As of the current audit, `run_battle` rejects these oracle policies by
default. An analyst may explicitly enable them with
`allow_oracle_policies=True` for adversarial stress tests. Every returned
`BattleRecord` carries `oracle_assumptions` even if the run ends at a turn
or event cap. Downstream evaluation must **never** count these as calibrated
human-policy outcomes or ordinary win rates.

The Aegislash overfarm policy now checks the *active form's* Fast Attack energy,
not its original fast slot. This is a deterministic consistency correction,
not certification of Aegislash's full mechanics.

### Independent 2026 turn-order evidence and acceptance gate

The [2026 mechanics parity ledger](2026_TURN_MECHANICS_PARITY.md) records
official rules, footage-linked independently derived phase ordering, existing
regression coverage, and unsupported 3v3 trajectories. The experimental
`BattleRecord` explicitly states it is **not** eligible for strategic ranking
until comprehensive live 3v3 replay acceptance checks pass. This remains
true even if an experimental battle returns a non-null winner.

### Expanded coaching requirements: constraints, edits and feedback

Read [team coaching and learning contract](TEAM_COACHING_AND_LEARNING.md).
Strategic discovery must remain roster-blind and never prune source forms
using popularity. Locked-core and exact-moveset constraints restrict a
requested **analysis**, not the canonical open-search baseline. Submitted
teams must be reviewed without changing them automatically; every proposed
single fast move, single charged move, lead/order and species replacement
requires full 3v3 **paired counterfactual** validation, with legality and
availability reviewed separately. Recommendations must preserve the original
team as a selectable option.

The full, finite *source-level* precompute inventory (source forms, ordinary
move slots, IV spreads and half-level stat cells) must be exhaustively covered,
hashed and audited, with specific exception states for unsupported mechanics.
This does not imply all combinatorial 3v3 trajectories can be precomputed;
branching scenario search requires reproducible adaptive optimization.

Acceptance/rejection/edits and subsequent results are **observational**
feedback, not labels proving a recommendation good or bad. Opponent selection,
skill/execution, time, matchups and the counterfactual unplayed team are
unobserved confounders. Never update a win-rate model directly from
accept/reject difference; require temporal/uploader-heldout evidence,
source permissions, sufficient support and calibration.

### Layer B: observable practice

Every observation record should include:
- anonymized team, moves, lead, and observed battle events where available;
- source and extraction method (firsthand recorded, crowdsourced log, high-rank video, professional team report);
- battle date, season, format, Elo band when reliably known;
- whether opponent's backline and charged moves were *actually observed*;
- deduplication keys and confidence/provenance.

Unknown moves **must not** become asserted moves; unseen third Pokémon remain censored. Sources with repeat submitters and voluntary reporting are not representative random samples; avoid pooling without adjustment. Estimate distributions by format, Elo band, and date. Show effective sample size and confidence/credible intervals. Separate usage from success and distinguish tournament S6P3 from blind GBL 3v3.

### Layer C: opponent policy model

An opponent-policy is a distribution over legal decisions conditional on publicly observable battle state and uncertainty:
- fast, charged A/B, shield/no-shield, intentional undercharge, bank energy, safe/sacrifice switch, wait;
- player belief about our unrevealed team and hidden charged moves;
- elapsed turns, available energy, shields, switch timer, HP, revealed moves;
- opponent expertise/skill-stratum hypotheses, with calibration checks.

Use multiple plausible policies: conservative, aggressive, high-rank, bait-sensitive, read/catch attempts. Never assume all opponents make one fixed "optimal" move, or that a prediction is certain. Opponent strategy should adapt as unexpected information is revealed. A surprise move's value declines after disclosure and should be stress-tested before and after disclosure.

### Layer D: team evaluator

For each candidate trio and position:
1. Draw complete opposing team structures from dated, source-weighted evidence. Include uncertain/off-meta tail and deliberately adversarial teams.
2. Roll forward legal battle actions with stateful 3v3 simulator. Explore user and opponent counter-switch branches; track shields, HP, energy, turn alignment, timeouts and error policies.
3. Evaluate strategy quality over diverse opponent policies and random seeds. Record confidence intervals and policy sensitivity rather than inventing a single win rate.
4. Inspect failure chains: bad lead → pivot → counter-pivot → downstream alignment; response compression; shield or switch traps; energy-leak/cash-out risk.
5. Compare against simple strong baselines and tournament-informed structures; use out-of-sample evaluation for discovered strategies.
6. Penalize execution fragility: perfect CMP, perfect catch, unobserved move bait assumption, and serial 50/50 shield reads.
7. Challenge top candidates against an optimizer seeking opponent counterstrategies (adversarial test) instead of accepting surface coverage.
8. Publish a **defensible counterfactual playbook** for the team rather than three individual matchup summaries.

If empirical sample coverage is poor, report "insufficient evidence" and prioritize collecting the discriminating battles rather than asserting a definitive best team.

### Layer E: owner's positive roster overlay

First generate and compare species/forms/sets using their battle-relevant IV/CP/level/buddy mechanics and legal constraints, **without the owner's roster, specimen availability, rarity or account resources as discovery filters**. Reference assumptions and exact candidate stats remain explicit. Next overlay:
- confirmed exact-form ownership;
- unresolved form ownership (never infer absent);
- known move access/built state and temporary TM/candy/dust restrictions;
- exact confirmed specimen IVs when relevant;
- personal execution profile derived from observed battle evidence.

Unknown does not equal unowned or unusable. Missing access requires a question only once a candidate is finalist-worthy.

### Live adaptation triggers

- upstream Game Master structural/content diff;
- separately verified release/move access/cup rule update;
- sufficient meta shift in observed lead, team-core or move frequency;
- stable personal battle evidence of structural compression or missed technical win condition.

Re-run only affected model sections where possible. Preserve last known good recommendation and source snapshot if data is invalid or unavailable. In automated mode generate a report or PR, not silently promote changed mechanics into authoritative production.

### Validation gates

A. Parser tests: schemas, duplicates, truncated downloads, invalid IDs, changed move costs.

B. Mechanics parity: both reference and owned solver across differential test fixtures; edge cases for turn completion, switch timing, high-priority charged actions, hidden effects, and special forms.

C. Behavior calibration: held-out real battles; log loss/Brier score, frequency calibration per rating/format, out-of-distribution warnings. Avoid leakage from the same creator or event across train/test.

D. Team-search calibration: compare expected win bands against subsequently observed user battles and baseline teams; report uncertainty and post-hoc failure analysis.

E. Source reliability: rate limit compliance, attribution, source terms and data access; no unsupported "live meta" claims.

The production UI must tag each result as **mechanical fact**, **observed distribution**, **modeled estimate**, or **unvalidated hypothesis**.

## Historical status (foundation PR #1; superseded)

At that checkpoint: migrated selected experimental battle modules and unit tests; upstream source monitor with offline tests and a scheduled artifact check; CI definitions.

Subsequent work added a local dashboard, connected full-team research search,
roster matching, guided workflows and passing GitHub CI. Current remaining work
and validation gates are maintained in [COMPLETION_PLAN](COMPLETION_PLAN.md)
and [DELIVERY_STATUS](DELIVERY_STATUS.md), rather than this historical list.

The repository now runs experimental team comparisons. It still does not
establish independently validated, human-aware competitive recommendations.
