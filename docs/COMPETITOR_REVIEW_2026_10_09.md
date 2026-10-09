# External team-builder comparison and correctness audit — 2026-10-09

Reviewed current Countercurrent main commit `5b0da0b07660a34fe73c867221e034453b7926f3` against public feature descriptions. Advertised features are **not** proof of simulator accuracy. No independent comparative win-rate benchmark has been conducted.

## Existing systems worth learning from

| Tool | Established capabilities | Design lesson |
| --- | --- | --- |
| [PvPoke Team Builder](https://pvpoke.com/team-builder/) | Coverage, threat scorecards, suggested replacements, selected movesets and shield/bait settings | Provide equally transparent explanations, editable teams and understandable matchups |
| [PvPoke Battle Matrix](https://pvpoke.com/battle/) and [Custom Rankings](https://pvpoke.com/custom-rankings/) | IV and move overrides, matchup matrices, starting energy, shield settings, custom filters; explicitly permits excluding lower-ranked species to save computation | Keep fully enumerated source input coverage, but benchmark the cost of not truncating candidate discovery |
| [GO Battle Log](https://gobattlelog.com/guide) and [advanced options](https://www.gobattlelog.com/secret_menu) | Personal log reports; lead and backline usage; Elo-specific meta; safe, ABB and energy team suggestions; include/exclude and specific counter-team targets; PvP IV matchup flips | Test against observed battle usage, but correct for reporting/censoring bias; provide comparable user workflows |
| [BattleFlow](https://battleflow.app/team-builder/) | Collection-aware team selection with threat, coverage, fallback recovery and consistency dimensions | Make evidence-backed changes understandable, fast and usable on a phone |
| [gopvpsim](https://github.com/mglerner/gopvpsim) | Python simulator with specific 2026 new-turn regression fixtures and documented PvPoke differences | Independently validate complete battle traces and published turn ordering, not just synthetic local tests |

## Audit priorities

**Critical existing blockers:** [issue #29](https://github.com/Aeacb-1227/countercurrent/issues/29) documents missing free post-Charged-Attack switching and incomplete 2026 3v3 replay parity. Source Pokémon and third-party release flags are not independently certified live cup legality. Real opponent-policy training and calibration on permissioned human battles remain unproven. The battle engine must remain ineligible for strategic ranking until these gates pass.

**Confirmed and addressed in this audit:**
- The same observed battle originally could not be annotated under two different advice IDs because the feedback deduplication key ignored advice identity. It now separates per-advice records while checking underlying played-battle consistency.
- Nonfinite decay half-lives could produce NaN lead shares; a sufficiently tiny half-life on old samples could underflow all weights to zero. Scope validation and scale-invariant normalization address both.
- Source work-inventory coverage did not validate its global count summary; damaged header totals could still report completeness. This is now included in the gate. **Inventory completeness is still not completed computation.**

**Features still needed:** verified format/move access; actual exhaustive computed source stat cache with source-dependent invalidation; joint 3v3 team-search including specific cores/moves and edit-attribution; action-aware conditional opponent teams; calibrated consented feedback learning; UI for accepting/declining/reverting individual moves or members; fast/warm-cache and slow/high-accuracy search budgets.

## Conditions for an *objective* superiority claim

1. Compare game-state, damage, timing and turn-by-turn 3v3 replay against independent actual battles using pinned mechanics and disclosed exceptions.
2. Evaluate opponent action/backline probabilities on held-out, future-dated and uploader-separated human battles with proper scoring rules; monitor abstentions.
3. Test recommended changes in paired counterfactual simulator scenarios and prospective observed practice; do not infer causal gains simply from accepted vs rejected win rates.
4. Compare robust-team-search regret, sleeper candidate recall and failure chains against exhaustive small-format oracles and simple PvPoke/GO Battle Log baselines.
5. Report cold and warm latency, memory, source version, cache validity and reproducible experiments.
6. Independently review privacy/consent handling and accessibility of the final user interface.

Today Countercurrent does **not** have evidence of objectively superior win rates, strategic recommendations or user performance. These are measurable future acceptance tests, not marketing claims.

## Full-team Training and evidence layers

PvPoke has a real [interactive 3v3 Training mode](https://pvpoke.com/train/)
and [Training Analysis](https://pvpoke.com/train/analysis/) containing
human-versus-bot team outcomes. This is distinct from the matchup-based
Team Builder and 1v1 regular rankings. Both are competitors to compare
fairly; training data are not direct real-world GBL battle results.

[GO Battle Log](https://gobattlelog.com/guide) collects structured,
rating-scoped actual player battle summaries. Prefer broadly sampled,
permissioned battle records for lead, backline and team-result distributions.
Precise shield timing, charged-move decisions, energy and catch intent instead
require separately reviewed detailed turn events or recordings. Unknown moves
must remain unknown, including when another tool fills a moveset by default.

For team optimization, explicitly vary the individual exact movesets and
lead/safe-swap/closer positions within complete 3v3 team outcomes. A move
losing more isolated 1v1 matchups can still improve the actual team's
strategy. Validate with paired opponent scenarios and independent game
mechanics, not only team scorecards.
