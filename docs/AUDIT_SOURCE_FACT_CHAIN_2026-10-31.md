# Source fact chain — October 31, 2026

**Status: partial audit. Issues #67 and #29 stay open.** This pass checks the
then-checked-in PvPoke snapshot against the damage and stat code in that
snapshot's commit. It does not certify live Pokémon GO. It did not itself
promote a newer Game Master.

The checked-in file is now the later reviewed promotion in
`data/pvpoke/review-2026-10-31.json`. The identity test follows that pin and
still requires its `previous_sha256` to be the October 12 promotion below.
Damage scalars stay the constants transcribed from commit `c15fb6f`. The same
stat and damage loops run on every form in the current pin.

## What was compared

The Game Master at this pass matched
`data/pvpoke/review-2026-10-12.json`: sha256
`b0d532faaba5e81f449ff5af4943ffb419bcaa119e7f75ddaa16334ccb326f55`, timestamp
`2026-10-10 00:17:18`, upstream commit `c15fb6f7e8613169740d904d6f96baa1824de480`.
Damage scalars were transcribed from that commit's `DamageCalculator.js`.
CP and HP were transcribed from that commit's `Pokemon.js` `calculateCP` and
stat assignment, with the separate minimum of 10 that catalog already applies.
The defender type chart was transcribed from `getTypeTraits`. The July 2026
battle announcement at `https://pokemongo.com/news/pvp-updates2026` was read
for turn order only.

`research_engine/source_fact_chain.py` lists the file chain from the Game
Master and CPM table through catalog stats, damage, the 3v3 runner, and phase
snapshots. The tests in `research_engine/test_source_fact_chain.py` repeat the
scalar literals locally instead of importing them from the implementation.

## Confirmed and aligned

- Every form matches an independent CP/HP/Attack/Defense calculation at
  the source `cp1500` spread and at level 25 with IVs 7/8/9. The original
  pass covered the 1,751-form October 12 pin. The current pin has 1,752
  forms and 354 moves, and the same test covers that file. Shadow forms
  keep raw stats in catalog and in `reference_stats.attack`; the adapter's
  effective stats apply the pinned 1.2 and 0.83333331 factors once.
- The static-feature STAB constant was binary64 `1.2`. `getStab` uses the
  single-precision value `1.2000000476837158203125`. The adapter now uses that
  same constant as battle damage.
- Mega Levels 1–4 were `1 + 0.1 * (level - 1)`, which is not the pinned
  `MEGA_BONUS` table. At power 100, Attack 150, Defense 90, and STAB, nominal
  1.3 floors to 170 and the pinned Level-4 bonus floors to 169. Modeled Mega
  members now store the pinned bonuses. A boolean `True` is not accepted as
  Level 1.
- Every ordinary move's damage matches the transcribed floor formula across
  neutral, STAB, shadow, and stage cases, including each Mega bonus on Mega+
  moves. A shield still deals 1.
- The type chart matches the transcribed defender traits for every attack
  type against single types, secondary `none`, and both dual-type orders.
- Game Master settings are party size 3, max stages 4, and divisor 4, matching
  the team size and stage formula.
- Ordinary fast slots cover durations 1 through 5 and declare no buffs.
  Charged slots all have positive energy and zero energy gain. The only
  non-ordinary fast slots are Ditto's Transform and Magearna's Struggle.
  Extra slots are either Mega+ attacks or Cramorant's percent-HP gulp
  missiles. Those exceptional slots stay rejected or on their existing routes.
- Present nonboolean `isMegaMove` is still rejected. The historical
  `bool(isMegaMove)` claim is still not a demonstrated defect. Buff chances
  in this pin are decimal strings (`"1"`, `".125"`, `".1"`). They parse with
  `float`. A boolean chance is rejected so `float(True)` cannot become 1.
- Venusaur's catalog Attack/Defense/HP for Vine Whip survive into a phase
  snapshot and into `ordinary_damage`.

## Turn behavior exercised from the 2026 announcement

See `research_engine/test_2026_source_turn_boundaries.py` and the October 31
section of `docs/2026_TURN_MECHANICS_PARITY.md`. One- through five-turn pinned
fast moves, charge-before-fast, a charge that still lands when the fast would
faint its user, zero-turn end-of-charge swaps on both sides, one-turn quick
swaps, and zero-turn forced swaps are regression-locked.
`eligible_for_strategic_ranking` remains false.

## Left unverified

`UNVERIFIED_BOUNDARIES` in `research_engine/source_fact_chain.py` is the list.
The blockers are:

- No permissioned dated real-game action recording is in the repository, so
  #29 and the live half of #67 cannot close.
- A pending fast still blocks that side's end-of-charge swap. The
  announcement does not say whether it should.
- A Charged Attack that faints the fast user still suppresses that fast. The
  leak sentence does not cover a fainted attacker. This was not changed.
- CMP, the 90-turn cooldown length, and stage reset are existing engine
  behavior. The announcement does not state them.
- PvPoke's `calculateCP` omits the minimum CP of 10. Catalog clamps it. No
  checked-in reference spread falls below 10, so the clamp is not confirmed
  against a live sub-10 CP.
- Exceptional forms and third charged slots are not live-replay certified.
- Issue #33's joint decision, human, and opponent-evidence work was not
  implemented here.
