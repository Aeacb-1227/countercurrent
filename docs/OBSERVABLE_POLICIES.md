**October 30 implementation update:** Mega extra attacks and move-use replay are integrated across the supported Mega formats (PR #96). [Public battle history and optional catch guards](CATCH_GUARD_2026-10-30.md) now enter the shared full-team scorer, agent examples and frozen/execution workflows. The first guard is a bounded one-fast-delay hypothesis with explicit negative controls; full survival/game-tree planning and empirical human calibration remain unfinished. Preserve the existing policy baselines and continue that work before claiming a learned opponent predictor. Older dated details below describe their checkpoints.

# Visible-information tactical experiments

Status: experimental, deterministic policy hypotheses. No human calibration,
lookahead search, verified game parity, investment advice or strategic eligibility.

## Available in Team Lab and JSON

`typed_pressure_protect` and `typed_pressure_preserve` work as own or opposing
policies in discovery, submitted-team comparisons and frozen-policy evaluation.
The dashboard labels them **Visible typing · protect shields** and
**Visible typing · preserve shields**. They protect every incoming charge while
shields remain or preserve every shield, respectively. Neither shield rule
examines the incoming move. The original six policies remain available and the
default battery is unchanged.

The rules are fixed before the experiment but react to the current observation:

| Decision | Declared rule |
|---|---|
| Charged move, opposing shields remain | Cheapest affordable charge, then move ID. Does not assume the opponent shields or that a bait succeeds. |
| Charged move, no opposing shields | Greatest power × own STAB × effectiveness against visible typing / energy cost among affordable charges. Ties prefer cheaper energy then move ID. |
| No affordable charge | Fast Attack; no future-energy or lookahead optimization. |
| Forced replacement, opponent alive | Surviving bench member with greatest Fast Attack power × own STAB × effectiveness against visible typing / duration. Ties prefer own remaining HP fraction, then slot. |
| Both active members fainted | First surviving own slot. Both choices are computed before either replacement is revealed. |
| Voluntary switching, banking and undercharging | These two policies do not attempt them. Other named hypotheses remain separate. |

Typed power is a **proxy**, not computed damage. It ignores opponent IVs/Defense,
exact HP, energy, equipped moves, action queues, unrevealed backlines and future
choices. It also omits important own Attack/Shadow/stage differences, charge
effects, energy denial, damage rounding, switch planning and multi-turn value.
Those omissions can make its choices poor. Its inclusion is not a claim that it
outperforms any baseline. Discovery selects among declared policies on the same
battery; a later frozen-policy evaluation is still required and hypothetical
opponents still do not supply real-world calibration.

## Information boundary and exceptional routes

`observable_policy.py` receives an immutable `PolicyView`: copied own move/HP/
energy/type facts, own active index, the current living opponent's typing and
public shields. It receives no opponent object, original team-slot index,
identity, move list, exact HP/stats/energy, RNG, battle observer or future trace.
The adapter treats a fainted opposing active as no available target. The original typed-pressure choices ignore history. The revealed-matchup
choices described below additionally receive only the positively observed Fast
Attack type for the current opponent; they receive no bench map.

The ordinary experiment adapter already rejects exceptional forms. Direct
research calls with these policies also reject special own form states or a
special opposing active instead of scoring an incorrect base-form move.
Unsupported/incomplete cells remain [0,1]. No personal data or training is used.
The module participates in the engine fingerprint and therefore invalidates
cached cells and old discovery reports when its implementation changes.

## Scheduler correction and primary rule check (2026-10-11 UTC)

Reading the [official battle-system announcement](https://pokemongo.com/news/pvp-updates2026)
again confirmed the published rule that swaps resolve before damage and a
normal voluntary swap consumes one turn. The previous scheduler skipped an
ordinary `swap_first` or `sacrifice` decision whenever the opponent selected a
charged attack. Only the explicitly oracle `catch` branch could switch then.

The corrected scheduler computes the non-oracle swap independently of the
opponent's charged intent, applies it before damage and prevents a simultaneous
Fast Attack by the swapping member. A ready own charge retains priority over an
own voluntary swap under these declared hypotheses. Charge selection occurs
before opposing switches are revealed; it cannot choose a move against the
future arrival. Forced replacements now also appear in diagnostic event logs.

Two regression tests reproduced the suppressed swap and failed before the fix
(both side orientations), then passed. Additional fictional tests cover hidden
state invariance, double-KO blindness, legal affordability, forced-swap clocks,
unsupported forms, full-team completion, unresolved caps, cache reuse and frozen
policy retention. These prove software invariants, **not** independently observed
real-game trajectories. The official prose does not resolve every input-timing
or special-form edge case; issues #29 and #67 remain open.

The integration preserves the later opponent-only meta-log UI and generic
optimizer composition scaffolding from main `5feec073`. This runnable policy
module connects to the existing full-team experiment engine; it does not turn
the separate generic scoring interfaces into a verified strategic optimizer.
Historical research numbers from earlier engine versions remain historical:
the swap correction changes the engine fingerprint, so old reports cannot be
reused for frozen-policy evaluation under the new engine.


## Revealed Fast Attack matchup policies

`revealed_matchup_protect` and `revealed_matchup_preserve` are optional fixed
hypotheses available to the dashboard, optimizer and frozen evaluation. They
use the existing typed-pressure charge rule and protect-all/preserve-all shield
rules. Neither looks at the identity of the incoming Charged Attack.

The scheduler keeps separate per-observer Fast Attack type memories. It records
an observation only when that Fast Attack actually resolves against a living
target; a merely queued move or a move suppressed by a charged KO is not revealed.
New opponents start unknown; returning opponents retain their revealed type.
Memories use the publicly visible species identifier. Views contain only the
current opponent's observed type, not a hidden bench map or slot identifier.
Direct research battles with duplicate visible species identities are rejected
for these policies instead of distinguishing specimens through hidden slots. This assumes perfect recognition of a completed Fast Attack
within this synthetic model. It is not a claim about human recognition accuracy.

For each surviving own member, the declared matchup proxy is:

`typed own fast power / fast duration × own HP fraction / effectiveness of the revealed enemy fast type against own typing`

When no enemy Fast Attack has been observed, the incoming multiplier is neutral
for forced replacement, and no voluntary matchup switch is attempted. On double
KO, forced replacement remains the first surviving slot. Otherwise forced
replacement chooses the highest proxy, ties going to the lower slot.

An ordinary or post-charge voluntary switch occurs only if the best surviving
reserve exceeds the active proxy by **more than 1.5 times**, the switch clock is
ready and no Fast Attack is pending. An affordable own charge retains priority
over an ordinary swap; a post-charge swap can follow the resolved sequence.
Both sides' views are captured before either simultaneous replacement or
post-charge choice is applied. Existing modeled switch clocks/stage resets apply.

The 1.5 threshold is an explicit uncalibrated assumption. The proxy omits charged
coverage, opponent energy, damage/stats/rounding, switch-lock counterplay,
multi-turn planning, hidden backlines and the value of preserving alignment or
stored energy. It may sacrifice a winning position. No improvement over another
policy, realistic bait/catch prediction, human calibration or optimality is
claimed. These policies extend contingent full-team experiments while evidence
and richer tactical search remain open work.
