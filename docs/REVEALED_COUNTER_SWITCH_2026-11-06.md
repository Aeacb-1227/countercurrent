# Source-observed revealed-backline counter-switch responses — 2026-11-06

**Status:** experimental public-only, two-own-decision continuation; **not** a live-certified optimal 3v3 switch planner, not independent 2026 video-frame timing verification.

This extends [public two-window counterplay](PUBLIC_COUNTERPLAY_2026-11-06.md) after the [public CMP and earned-energy correction](PUBLIC_CMP_COUNTERPLAY_2026-11-06.md). Source truth remains the user's `docs/CURRENT_PLAN.md` and `AGENTS.md`.

## Core change

A previous planner correctly refused to *recommend* proactive switches when the opponent could switch, but it treated every possible opposing replacement as an unknowable backline. That discarded useful **already-revealed** information.

`research_engine/public_counterplay.py` now handles an opponent's previously revealed survivor as a **possible reactive counter-switch** after our own legal proactive switch, provided:

1. `PublicSnapshot.members` has recorded the opposing Pokémon's identity, types, last observed HP bar, energy-range inference, observed Fast Attack or Charged Attack, and that it is alive;
2. every opponent survivor is already known (no unobserved surviving species); `snapshot.remaining_count == len(known_living_members)`;
3. the public opponent switch cooldown's **lower bound is zero**, so switching is legal in at least one public history-consistent clock state;
4. a validated `PublicCombatOptions` source envelope is available **for that seen species**.

No opponent team's actual `SideState`, hidden bench slot, private IV, real equipped attack, queued input or shield intention is read. The new `PolicyView.opponent_revealed_combat_options` is a tuple **indexed by the chronological public first sighting** and built from `public_combat` entries **only for `public_opponent.members`**. Even if the source dictionary contains every species, unrevealed species are never selected as opponent members.

For an own voluntary switch the planner compares:
- the opponent **staying** with its current publicly revealed active, including Fast/Charged possibilities;
- the opponent **reactively counter-switching** to *each* previously observed living reserve, using the respective reserve's own **public** HP, possible energy, type, move and stat envelopes.

A child two-window evaluation uses the newly visible opposing type/source for actual outgoing/incoming damage calculations, including charged bait, nuke and fast-counter pressure. It does *not* continue comparing every reply against the original opponent's typing after the counter-switch.

## Resource conservation and uncertainty

- Previously seen *inactive* opponents count toward the synthetic **known team** HP/energy resource score. Swapping a member to active does not invent extra HP, remove a low-HP bench, or cause a change in total known-team resource value by itself.
- If the first hypothetical action already reduced the opposing active's HP or altered its possible energy, those projected values travel with that opponent to the known bench after a later counter-switch. The model must not restore an earlier observed HP/energy bar.
- A public remaining-count mismatch, a still-unrevealed surviving Pokémon, or missing source for a potentially available replacement **does not justify an optimistic proactive switch**. Those cases remain `possible_unknown_opponent_counter_switch_not_scored` or `revealed_counter_switch_source_missing_not_scored`; the planner excludes new proactive swaps from its selected action.
- Possible opponent switch lock intervals are not measured human reaction probabilities. A cooldown with lower bound zero is treated as a possible response; a locked cooldown omits it. The projected opponent switch locks after the hypothetical response, preventing invented immediate repeat switching.
- If the opponent is already fainted, a forced replacement remains distinct from a voluntary switch; exact post-KO forced alignment continues to require further work.

## Test evidence

`research_engine/test_public_counterplay.py` includes adversarial tests of:

- public source first-sighting order, source/identity consistency, and the distinction between seen reserves and still-hidden species;
- the exact same `PolicyView` and action decision against **two different private hidden opposing bench species**;
- missing source, unrevealed surviving third teammate, and a public switch timer still locked;
- a previous sighting with 10% HP and stored 45 possible energy affecting only a **known** reserve;
- resources unchanged by changing opposing active alone, including previously projected damage and energy;
- the adversarial counter-switch outcome never improving a switch's min-reply payoff over the same scenario with no legal counter-switch.

The opt-in policy stays in the native complete-team search and reproducible 128-cell hypothetical adversarial battery. The focused workflow is `.github/workflows/public-counterplay-regression.yml`, with original CMP/reserve/hidden-attack tests and frozen holdout/cache integrity unchanged. This battery is **not** a sample of current GBL humans and is not evidence of a live win rate.

## Official timing evidence and unresolved next steps

Niantic's 2026 PvP system update says:
- normal voluntary swaps always consume one turn;
- forced swaps consume no turn;
- swaps queued as a Charged Attack sequence ends consume no turn;
- incoming swaps resolve before damage, including on Charged Attack boundaries.

Source: https://pokemongo.com/news/pvp-updates2026

The native engine implements ordinary switches, but these two-window counter-switch responses are still **counterfactual options**, not an independently validated reenactment of UI/queue timing. The cooldown range is based on prior source assumptions and not a measured timestamp for this synthetic replay. Actual simultaneous swap reaction windows, counter-switch identity observation, ongoing Fast Attack phase, unknown third opponents, catch windows and multiple alternating switches remain unverified.

The next high-impact step is to **validate these game-mechanic boundaries against independently observed 2026 battle timelines and test regret across adversarial complete-team trajectories**. Until then, do not silently call this human-level or globally optimal strategy.
