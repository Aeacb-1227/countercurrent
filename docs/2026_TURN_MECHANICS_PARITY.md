# Pokémon GO PvP 2026 turn resolution — evidence and parity coverage

**Status: incomplete mechanics parity.** This is a documented acceptance
plan, not a statement that Countercurrent can simulate accurate full 3v3
battles or assign validated win probabilities.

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
Back-to-back Charged Attacks no longer incur an invented mandatory
post-charge idle turn. Fast Attacks that remain queued after a Charged Attack
now decrement one turn rather than being compressed to one remaining turn.
These are controlled logic/ordering corrections, not proof of complete parity.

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

## Still unverified / unsolved

- Complete freedom and timing parity in **post-Charged Attack swap windows**:
  an experimental first-bench after-charge policy now exists on both sides,
  but queued Fast Attack interactions, player-selected targets and complete
  live replay parity are still unverified.
- Fast move sneak/leak timing, including all 1–5-turn combinations, charge
  timing, shields, precise energy credit and mutual knockouts.
- CMP tie lock, incoming swaps with a pending Fast Attack, faint/forced
  switch with pending damage, and switch clock reset edge cases.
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
