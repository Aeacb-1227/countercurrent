# Public two-window counterplay planner — November 6, 2026

**Status:** opt-in, experimental two-decision *public-source maximin resource model*. It is not a solved legal 2026 GBL game tree, not an empirical human shield model, and is **ineligible for certified strategic ranking**. This increment builds on [public credible-threat shielding](PUBLIC_NUKE_SHIELD_2026-11-06.md), [team reserve shielding](TEAMWIDE_SHIELD_RESERVE_2026-11-06.md), and [the current plan](CURRENT_PLAN.md).

## Later timing and energy correctness increment

See the [public same-turn CMP and earned-energy checkpoint](PUBLIC_CMP_COUNTERPLAY_2026-11-06.md).
After this initial two-window implementation, the same opt-in policy gained
source-bounded simultaneous Charged Attack CMP order branches, canceled
charge energy conservation, optional post-Charged Fast Attack completions,
and future source Charged Attacks becoming affordable after Fast energy.
The model is still not independently certified against live 2026 timing.

## Subsequent revealed-opponent continuation

The newer [publicly revealed counter-switch research](REVEALED_COUNTER_SWITCH_2026-11-06.md)
adds adversarial proactive-switch responses from source-validated living
foes already visible in public history. Their HP/energy resource bounds
persist through hypothetical switching. It does not fill unknown hidden
roster slots or claim independent exact 2026 switch-timing parity.

## What was implemented

The subsequent [timed banking checkpoint](TIMED_BANKING_2026-11-06.md) extends
the short horizon to multi-fast charged-energy thresholds for the publicly
known last opponent. It uses a complete no-shield wait damage bound and keeps
call/shield continuations separate. These longer, conservative candidates and
the original two-window candidates are heuristic comparisons; equal-elapsed
regret, human shield likelihood and midgame long-bank switching remain open.

The fixed named policy `public_counterplay` now uses a common public-information planner at:
- **Ready action boundary:** enumerate every currently *affordable equipped* Charged Attack, one Fast Attack (farm/bank), and each legal voluntary switch to an alive own teammate. It chooses a bounded two-own-decision maximin continuation, not a single move-power ratio.
- **Incoming Charged Attack boundary:** commit to **shield or call before knowing the actual opposing move**. For each commitment, enumerate every currently affordable **source-possible** attack under the public energy upper bound and evaluate its worst possible continuation after choosing the next own action. Both shields can remain untouched.
- **Opponent responses:** for our Charged Attack, compare call versus shield (when publicly available). Against fast/voluntary switch actions, compare source-compatible completed Fast Attacks and cheap/expensive Charged Attacks. If a charged reply may occur before our fast is completed, enumerate a separate conservative branch that credits *no unearned fast damage or energy*. An opposing charged move can apply a stat effect even through a shield. Chance effects generate **both possible outcomes**, not guessed probabilities.
- **All-three-member own opportunity cost:** exact own HP, energy, charge equipment, Fast Attack pressure, survival and remaining shields enter the continuation resource utility. Voluntary switching requires the **actual known own switch-clock readiness**; a prior member's stages reset on switch. Known own fainted members cannot be swapped into.
- **Unseen opposition remains unseen:** opponent Fast/Charged move options, Attack/Defense/HP and stat stages come from public source and observed history, using conservative source bounds. No exact hidden equipped attacks, exact opposing IVs/energy, queued input, unrevealed bench identities or hidden reaction probabilities are passed into the planner.

The opponent may be able to counter-switch into **an unrevealed team member**. That branch is explicitly labeled `possible_unknown_opponent_counter_switch_not_scored`. We still enumerate potential own switches for comparison but **do not select a new proactive switch** from the active-only surrogate while that unknown counter-switch remains legal; a forced replacement after a KO is still possible. Known/unknown switch-clock ranges are not treated as measured 2026 elapsed-time durations.

## Critical boundaries of the model

- The two "decisions" are abstract receding-horizon tactical windows. Opponent responses are modeled as possible continuations, **not** a certified 2026 turn-by-turn scheduler inside the lookahead. Actual complete three-member outcomes are evaluated afterward by the native `run_battle` engine with real programmed policies and the current conditional timing assumptions.
- The planner's score is a **declared synthetic resource utility**, not a battle win probability: (0.65\times\) each own HP fraction, (0.35\times\) each living own member, (0.21\times\) shields, and (0.03\times\) stored energy fraction, minus corresponding values for the one visible opposing active. The opponent's unknown bench cannot be assigned fictitious species/HP. The weights are sensitivity parameters, not measured values.
- A pessimistic source-wide maximin is not synonymous with what an expert *expects* against a real opponent; overconservative play is possible. Existing simpler policies remain available as reference points. More than two contingent own decision windows, simultaneous CMP throws/cancellations, bait-then-switch catches, known revealed opposing bench switch responses, exact real animation clocks and full unknown opponent team game trees are **still not solved**.
- Dynamic special-form effects and unverified damage methods cause an auditable `unknown_public_continuation_baseline` fallback; unsupported "both-target" stat vectors also abstain. Ordinary guaranteed/probabilistic stat-stage changes *are* branched. No precise opponent switch behavior is invented from an unknown bench.

## Reproducible tests

`research_engine/test_public_counterplay.py` verifies legal charged/fast/switch alternatives, source energy constraints, one-versus-two shield choices, same defender shield decision regardless of actual hidden thrown move or hidden Attack, three own team HP/bench constraints, stat-effect branches, conservative unknowns, charge-before-fast energy integrity, and execution in a **real native three-Pokémon battle**.

`tests/test_public_counterplay_integration.py` compares complete-team policies with integrity-checked experiment-cache replay and a separate frozen-policy holdout. The focused workflow is `.github/workflows/public-counterplay-regression.yml`; it also reruns previous public shield and team reserve regressions.

The saved non-private **64 battle-cell** adversarial battery is at `examples/public-counterplay-adversarial.json`: four hypothetical opponent trios, four fixed own policies, four fixed opponent policies (including response switching), and one chance seed with simultaneous resolution on exact Attack ties. It is a *test fixture*, never a current GBL population sample.

```bash
python -m countercurrent.run_search \
  --request examples/public-counterplay-adversarial.json \
  --output-dir /tmp/public-counterplay-001 \
  --db /tmp/public-counterplay-001.sqlite3 --top 1
```

Read every policy row and incomplete cell. A policy beating a hypothetical opponent is not evidence of real ladder advantage; a failure must also be retained. Always freeze team equipment, order and policy before holdout, rather than reselecting from the later test.

## Next correctness priorities

1. Add **verified simultaneous-action and CMP branches** and replay independent observed 2026 footage; model actual Fast Attack completion/charged animations rather than treating a resource branch as a game frame.
2. Add **known revealed opposing bench counter-switch** branches to the planner and explicitly unresolved unknown backline uncertainty; evaluate catch, bank, bait, shield, call, sac and post-charge pivot as paired best responses across complete teams and both clocks.
3. Benchmark measured regret against a small exhaustively enumerated, state-matched reference; calibrate no human shield or bait probability until documented dated data exists, and never grant global search a synthetic "intelligent" win-rate bonus.
4. Improve resource utility through measured endgame win conditions, shield conservation, opponent replacement, charged effects and marginal teammate contributions, rather than relying on static weight assumptions.

This is a real, source-controlled next increment in adaptive strategy, **not the completion of expert 3v3 tactics**.
