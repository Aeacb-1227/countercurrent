# Objective fact chain: typing and discrete-state integrity — October 10, 2026

**Status: partial correctness audit, not certification of 2026 live-game parity.** The larger audit remains tracked by [#67](https://github.com/Aeacb-1227/countercurrent/issues/67).

## Reconstructed evidence

- Original `main` base: `2f963ae34a4b5b704cb6901688d16ced924a1106`. An authenticated GitHub Actions checkout was transferred to an offline container because direct `git clone` failed DNS resolution. All **128 of 128** tracked checkout files matched their Git blob hashes.
- Inspected `research_engine/battle_state_core.py` and its regression tests, ordinary 3v3 attack consumers, special Cramorant damage, `countercurrent/matchup_ivs.py`, and `countercurrent/team_pressure_audit.py`.
- Verified the pinned third-party PvPoke Game Master: **1,751 forms, 220 different defensive profiles, 809 with a secondary `none` placeholder, zero duplicate type profiles and zero primary `none` profiles**. The pinned source is not automatically authoritative current Niantic live legality.

## Confirmed defect 1: an impossible defensive profile changed damage

**Before:** `Combatant("bad", ("grass", "grass"), 100, 100, 100, 100)` was accepted. `type_effectiveness("fire", ("grass", "grass"))` produced about **2.56×** instead of the single Grass effectiveness **1.6×**. An empty type profile produced an invented **1.0×** neutral matchup, and a first-slot `none` was also incorrectly tolerated. These are invalid Pokémon type identities; the numeric damage primitive disagreed with the more strictly guarded symbolic classifier.

**Fix:** reject empty, duplicated, over-two, and first-slot-`none` defensive profiles in `Combatant.__post_init__` and `type_effectiveness`; retain legal single and dual profiles and the pinned secondary-`none` source convention.

**Regression:** independently specified invalid profiles are rejected. All **1,751 × 18 = 31,518** source-form/attack-type combinations remain valid with the corrected implementation.

## Confirmed defect 2: silent fractional transitions

**Before:** `with_hp_delta(-2.9)` lowered 100 HP to **98** and `with_energy_delta(7.9)` granted **7** energy rather than rejecting invalid noninteger inputs. Boolean and numeric-string inputs were silently coerced into legitimate-looking transitions; negative elapsed cooldown turns were silently treated as zero, and infinity produced an inconsistent `OverflowError`.

**Fix:** the HP and energy delta methods require actual integers, excluding booleans; `tick_switch_clock` requires a nonnegative actual integer. Integer clamp semantics are preserved.

**Regression:** fractional, boolean, string, nonfinite and negative-turn cases; valid HP changes, energy cap, and cooldown expiry.

## Verification and remaining boundaries

The new `research_engine/test_objective_chain_state_integrity.py` failed against the original unmodified implementation, demonstrating both defects before correction. Its tests passed after correction. Local full suites passed **337 core + 156 research = 493 tests** before committing; GitHub Actions results must be checked separately for the final commit.

In a second inspection pass, ordinary damage, charged energy deduction, simultaneous Fast Attacks, Cramorant missile damage, and the relevant static combatant consumers were reviewed for use of integer damage and energy. The direct pinned-source typing census also passed. No personal roster data, meta rankings, stat cache formulas, or upstream source snapshots were modified.

**Unfinished:** entire source-to-simulation dependency inventory, independent current move/access rules, 2026 battle-phase observation parity, additional special-mechanic and serialization boundaries, and a comprehensive second-pass audit. See [#67](https://github.com/Aeacb-1227/countercurrent/issues/67), [#29](https://github.com/Aeacb-1227/countercurrent/issues/29), and [#41](https://github.com/Aeacb-1227/countercurrent/issues/41). Green synthetic tests cannot establish complete live Niantic parity.

The historical `audit/objective-fact-chain-pass` suggestion about `bool(isMegaMove)` is **not a demonstrated defect**: present nonboolean source values already fail validation before that conversion. No change was made to that path, and the old audit branch was not overwritten.
