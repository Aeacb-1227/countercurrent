# Pokémon GO PvP 2026 turn resolution — evidence and parity coverage

**November 5 priority correction:** the 90-turn cooldown checks below lock current
software behavior; they do not validate 45 seconds of real elapsed time through
charged animations. Separate clocks and independent timing traces are critical
[#119](https://github.com/Aeacb-1227/countercurrent/issues/119) work in
[CURRENT_PLAN](CURRENT_PLAN.md). Five special-form entry adapters and Mega extra
slots exist, while their independent live parity remains open.

**Status: incomplete mechanics parity.** This is a documented acceptance
plan, not a statement that Countercurrent can simulate accurate full 3v3
battles or assign validated win probabilities.

## November 22 owner decision on post-charge move timing

On 22 November 2026 the owner chose PvPoke's post-Charged Attack turn rule
for both `shield_duel` and ordinary `run_battle`. A Charged Attack resolves
in its own turn, ahead of Fast Attacks due in that turn. The following turn
blocks new attacks and admits switches under the engine's switch rules.
Any Fast Attack still queued lands then and credits energy once. PvPoke
uses a 500 ms action cooldown for a Charged Attack and resets both active
Pokémon's action cooldowns to 500 ms after it resolves. The same timing
applies to all Charged Attacks, including Muddy Water with `turns: 2` in
the pinned Game Master.

Sources at PvPoke commit `a8c8179` are [Battle.js lines 326–343 for the new
action gate](https://github.com/pvpoke/pvpoke/blob/a8c817915e2978b433a38317b93dce267b64bde7/src/js/battle/Battle.js#L326-L343),
[lines 401–411 for the queued Fast Attack](https://github.com/pvpoke/pvpoke/blob/a8c817915e2978b433a38317b93dce267b64bde7/src/js/battle/Battle.js#L401-L411),
and [lines 303–308](https://github.com/pvpoke/pvpoke/blob/a8c817915e2978b433a38317b93dce267b64bde7/src/js/battle/Battle.js#L303-L308),
[377–379](https://github.com/pvpoke/pvpoke/blob/a8c817915e2978b433a38317b93dce267b64bde7/src/js/battle/Battle.js#L377-L379),
and [546–550](https://github.com/pvpoke/pvpoke/blob/a8c817915e2978b433a38317b93dce267b64bde7/src/js/battle/Battle.js#L546-L550)
for decrementing, setting, and resetting the cooldown. The
[gopvpsim 2026-09-03 note](https://github.com/mglerner/gopvpsim/blob/main/docs/validations/2026-09-03_new_turn_system_ground_truth.md)
uses footage to support same-turn priority of swaps, charged damage and
effects, then fast damage. The exact post-charge action gate comes from
the November PvPoke revision above.

Against the committed 435-case 0–0 shield fixture, both engines went
from 349 to 434 exact final HP matches and from 432 to 435 winner matches.
The research run used the stay policy with one living member per side.
Shadow Ninetales with Ember and Solar Beam ends on 63 HP against Whimsicott
with Razor Leaf and Hurricane. The sole HP difference is Aron versus
Flamigo, with Aron on 64 HP in Countercurrent and 62 HP in PvPoke.
That gap is PvPoke's move choice, not turn timing. Flamigo reaches 56
energy (Brave Bird costs 55) on turn 14, the turn after Aron's Body Slam.
On turn 15 PvPoke's `ActionLogic.decideAction` picks one more Wing Attack
(2 damage) and throws Brave Bird on turn 17. The research engine throws it on
turn 15 (event log); the shield duel ends on the same 64 HP. Measured with PvPoke `a8c8179` in debug mode on 22 November 2026.

[Whole-battle Charged Attack planning](CHARGE_PLANNER.md) documents the
planner, the fixed-policy controls and the two objective comparisons.

## November 6 opt-in elapsed-clock increment

[The implementation checkpoint](ELAPSED_SWITCH_CLOCK_2026-11-06.md) records
an optional real-time switch countdown using explicitly declared additional
Charged Attack sequence milliseconds. `switch_clock` is a legacy projection;
`switch_remaining_ms` becomes authoritative **only** in opt-in mode.
One PvP turn still advances Fast Attack resolution by one turn, while real
switch time advances by 500 ms plus declared extra time for each actually
resolved charge. Both players' clocks advance. Tested synthetic near-expiry,
too-early, simultaneous and CMP-cancelled cases are not independent game
measurements. No default Charged Attack animation duration has been invented;
replay parity and full human-strategy optimization remain open in #119.

## Evidence hierarchy

1. Official rules description: [Pokémon GO battle update](https://pokemongo.com/news/pvp-updates2026)
   and [June 23, 2026 deployment notice](https://pokemongo.com/news/pvp-updates-competitors-cup-2026).
   Confirms end-of-turn damage/energy, swap priority, charged-before-fast
   effects, ordinary quick-swap cost one turn, forced and end-of-charge swaps
   costing zero turns, and simultaneous one-turn fast ties.
2. Independent, footage-linked secondary evidence:
   [gopvpsim documented ground truth](https://github.com/mglerner/gopvpsim/blob/main/docs/validations/2026-09-03_new_turn_system_ground_truth.md),
   citing Caleb Peng's [side-by-side 2026 PvP demonstrations](https://youtu.be/p6hGHYMShb0).
   The cross-check reports the action phase order as
   **swap > charged (and effects) > fast**, within a turn.
3. Simulation-source cross-check: [PvPoke](https://github.com/pvpoke/pvpoke)
   and [gopvpsim](https://github.com/mglerner/gopvpsim) have implemented
   the new engine, but related implementations are not fully independent of
   PvPoke, and PvPoke agreement is not by itself verification against GO.

**Important interpretation:** "Charged Attacks begin at the start of the
next turn" must not be misread as always adding a whole extra turn of damage
delay. The independent footage-linked investigation documents a model that
added this delay, failed its observational check, and was corrected to
phase-ordered charged priority within the resolution turn. Do not change the
Countercurrent scheduler to introduce a delay solely from that phrase.

## Regression coverage added here

`research_engine/test_2026_turn_order_evidence.py` tests:

- Simultaneous lethal one-turn fast moves both apply damage **and energy**.
- A self-Defense-debuffing Charged Attack fires before an incoming fast
  resolves, causing the latter to deal **94 instead of 63** damage in the
  deliberately chosen invariant.
- Ordinary quick swap changes the fast-damage recipient and costs a turn.
- Forced replacement does not cost a turn.
- Every output from the experimental 3v3 generator carries an explicit
  `experimental_not_independently_replay_validated` status and a
  `eligible_for_strategic_ranking == False` safeguard.

These are selected regression invariants, not broad differential replay.

## Targeted correction: end-of-charge voluntary swaps and Fast Attack clocks

The ordinary research trajectory now includes an explicit
`switch="after_charge_first"` **test policy**, which swaps to the first
available bench member at the end of a Charged Attack resolution sequence
when the switch timer is ready. It applies no extra turn cost, starts a
90-turn cooldown, preserves energy and resets stage changes on exit.
Attack timing uses the November 22 rule above.

The policy deliberately **abstains from zero-turn voluntary swapping while a
Fast Attack is pending**; exact 2026 fast leak / end-of-charge overlapping
input and multiple exceptional form states still require live replay. It does
not model the player's optimal bench target or a calibrated human probability.
Other opponent behaviors remain synthetic; oracle policies still require
explicit opt-in. All `BattleRecord` values remain ineligible for
strategic rankings.

References: [Official Pokémon GO turn-system announcement]
(https://pokemongo.com/en/news/pvp-updates2026), including
"Swaps during the end of the Charged Attack sequence will not cost a turn",
and [independent footage-linked mechanics review]
(https://github.com/mglerner/gopvpsim/blob/main/docs/validations/2026-09-03_new_turn_system_ground_truth.md).

## October 31 source-backed increment

`research_engine/test_2026_source_turn_boundaries.py` exercises the pinned
fast moves BITE, ACID, AIR_SLASH, CONFUSION, and INCINERATE (durations 1
through 5). Each credits its source energy once on the final turn, and a
near-cap start does not exceed 100. CLOSE_COMBAT's self Defense drop is
applied before a one-turn fast that was already pending, including when that
fast faints the charger. Both sides' end-of-charge swaps leave the switch
clock at 90 and clear recorded stages. A quick swap in the same one-turn
window ends at 89. A forced replacement at the turn cap stays at 0. A higher
underlying Attack's charge is recorded first, and a knockout cancels the
second charge. `eligible_for_strategic_ranking` stays false.

`source_fact_chain.UNVERIFIED_BOUNDARIES` names what this did not establish.
A five-turn fast started on the charge turn still blocks that side's
zero-turn swap. A Charged Attack that faints the fast user still suppresses
that fast. Neither behavior was changed. CMP order, the 90-turn cooldown
length, and stage reset are locked as current engine behavior; the 2026
announcement does not state them, and no real-game recording is in the tree.

## Still unverified / unsolved

- Complete freedom and timing parity in **post-Charged Attack swap windows**:
  an experimental first-bench after-charge policy now exists on both sides.
  A still-pending fast blocks that side's swap; the 2026 announcement does
  not settle that case. Player-selected targets and live replay parity are
  still unverified.
- Fast durations 1–5 now credit source energy once on the final turn, and a
  pending one-turn fast is applied after a charged self-debuff, including a
  lethal fast. Shields, every fast-versus-charge alignment, and mutual
  knockouts are not covered.
- CMP for unequal Attack is the existing engine order and is not stated by
  the 2026 announcement. Incoming swaps with a pending Fast Attack,
  faint/forced switch with pending damage, and switch-clock edge cases remain
  open. The 90-turn cooldown length is unchanged and was not restated.
- Super Max third Charged Attacks, form-changing species (including
  Aegislash, Mimikyu, Morpeko and Cramorant), priority of special effects.
- Recorded complete **3v3** turn traces reviewed independently against the
  live game; scripted policy batteries are not a substitute.
- External source divergence/correction handling when future updates change
  the current mechanics.

## Ranking gate

No `BattleRecord` from this research engine may be treated as a validated
strategic outcome today. A future team evaluator must require separately
dated verified mechanics and recorded replay parity; its opponent policies
must not depend on unrevealed move identity or future throw intent.
A simulated `winner` is at most a *hypothetical trajectory outcome*.

All experiments remain roster-blind. Account data is not used or required.
