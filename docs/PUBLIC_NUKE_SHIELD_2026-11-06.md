# Public credible-nuke shield policy — November 6, 2026

**Status:** opt-in uncalibrated shield counterplay hypothesis in the 3v3
experimental engine, not a learned or globally optimal human decision model.

See [the current strategy order](CURRENT_PLAN.md) and
[critical issue #119](https://github.com/Aeacb-1227/countercurrent/issues/119).

## Problem and first implemented behavior

The existing `protect` shield policy shields every Charged Attack; `preserve`
never shields; `lethal` sees the **actual hidden queued move and opponent
stats**, so is explicitly oracle-only. Experienced players instead count
completed Fast Attacks, track spent Charged Attack energy and the source-possible
moves, then assess whether a dangerous move could already be reachable. A
40-energy throw cannot convincingly threaten an unearned 60-energy attack from
a fresh zero-energy start. The source-possible move is still unknown until
revealed.

`research_engine/public_shield_threat.py` adds a conservative *possible-lethal*
policy that reads ONLY:

- Own exact available shields, current HP, type/stats and public special-form
  state (including intact Mimikyu Disguise).
- Opponent visible active species, typing and public-history **energy interval**
  (known zero at a declared fresh start; otherwise unknown or inferred from
  observed completed Fast/Charged Attacks).
- Source-wide possible Charged Attacks, their energy costs and move effects,
  plus legal IV/level Attack envelopes and publicly observable stage ranges.

For each source-consistent attack affordable at the **publicly possible
energy upper bound**, calculate conservative unshielded damage against our
exact active Pokémon using the opponent's source-max Attack. This is a
possibility envelope, *not* a damage prediction based on hidden exact IVs.
If at least one such attack can KO, the `public_threat` shield mode protects;
if none can, it calls. Missing/contradictory source/history or unsupported
dynamic stat details remain **unknown and conservatively shielded** rather
than incorrectly "safe." An intact Disguise avoids spending a shield on the
first non-instant Charged Attack. It does not infer the actual attack or move
button from the simulation.

The policy can still be successfully baited at or after the dangerous move
becomes affordable. That is intentional: actual human knowledge, opponent
reaction probabilities, and teamwide shield tradeoffs are not calibrated.
No rarity-based bonus, guessed 80% shield chance, or "expert always calls"
assumption is installed. A source-move whose stage debuff creates a losing
later matchup may merit shielding even when not instantly lethal; that case
is explicitly **not** handled by this initial KO-only hypothesis.

## Available complete-team policies

The shared `experiment_request` / `run_search` policy catalog now includes:

- `public_threat_pressure`: public-threat shield decision paired with
  typed-pressure Charged Attacks and visible-Fast-type-driven pivots.
- `public_threat_bank`: public-threat shield decision paired with
  coverage-energy banking, no automatic pivot.

Compare them within the **same full 3v3 battery** against
`typed_pressure_protect`, `typed_pressure_preserve`,
`bank_for_coverage_protect` and adversarial opponent policies. Never
reinterpret a battery score as a measured ladder win rate. The original
policies are preserved. Freeze the selected strategy before held-out
scenarios instead of reselecting based on test outcomes. No exact moveset
is substituted after ranking.

A runnable, **non-private** frozen policy-stress example is saved in
[`examples/public-shield-counterplay-hypothesis.json`](../examples/public-shield-counterplay-hypothesis.json).
From the checkout root:

```bash
python -m countercurrent.run_search \
  --request examples/public-shield-counterplay-hypothesis.json \
  --output-dir /tmp/public-shield-counterplay-001 \
  --db /tmp/public-shield-counterplay-001.sqlite3 --top 1
```

Its opponent trio is **hypothetical**, not a live sampled meta prior.
Read both unresolved reasons and each policy's performance: a policy that
works for one counter-example may fail against another. The focused CI
checks that all declared experiment cells survive.

A hypothetical request excerpt (all required ordinary fields still apply):

```json
{
  "own_policies": [
    "public_threat_pressure",
    "public_threat_bank",
    "typed_pressure_protect",
    "typed_pressure_preserve"
  ],
  "opponent_policies": [
    "public_threat_pressure",
    "protect_cheap",
    "preserve_expensive"
  ]
}
```

## Traces and reproducible checks

Each relevant `charge` event gains `public_shield:shield=...:
reason=...:energy=...:lethal=...`. It records source-possible moves, not
the actual hidden thrown move as a decision input.

- `research_engine/test_public_shield_threat.py`: pre-nuke bait call,
  possible-lethal protection, **same shield decision when the actual hidden
  throw is cheap versus nuke**, unknown source handling, Disguise handling,
  and real three-member battle sequences with observed energy gain.
- `research_engine/test_public_battle_history.py` and
  `test_public_survival.py`: existing public-knowledge constraints preserved.
- `tests/test_public_shield_policy_integration.py`: complete 3v3 policy
  comparison, integrity-checked cache replay, non-certified reports and
  frozen later-hypothesis holdout.
- Focused GitHub workflow: `.github/workflows/public-shield-regression.yml`.

## Subsequent conditional experiment

[Teamwide reserve shield hypothesis](TEAMWIDE_SHIELD_RESERVE_2026-11-06.md)
now tests a conservative possible **two-shield opening call** against the
original policy in a full-team battery. It is one bounded Pareto-style handoff
gate, **not** a general teamwide shield-opportunity-cost optimizer.
The follow-up items below still apply.

## Required follow-up

1. Separate **plausible KO** and **teamwide must-shield** decisions. Opportunity
   cost depends on banked energy, active/bench health, alignment, other shields,
   whether the attack is resisted, debuffs, future fast-farm and the opponent's
   ability to switch. One lethal candidate alone is *not* optimal play.
2. Add explicit opponent best-response batteries (call bait, shield nuke,
   switch on throw, farm, bank) and multi-step contingent own action policies,
   using observable information and the verified 2026 turn scheduler.
3. Bridge the optional elapsed-real-time switch model with conservative
   public-history cooldown ranges. Do not infer a charged-animation duration
   from a battle turn.
4. Evaluate matched seeds/teams/movesets, prove source-independent decision
   trace parity for hidden moves, and freeze holdout with representative
   complete teams where available. Human shield probabilities remain unknown.
5. Independently validate real Charged Attack, shield, CMP, special-form and
   switch timing from dated footage before claiming live predictive utility.

References: [Niantic's 2026 battle update](https://pokemongo.com/news/pvp-updates2026)
for turn/switch rules; [PvPoke's team building guide](https://pvpoke.com/articles/strategy/ultimate-guide-to-team-building/)
for consistency and shield-bait dependence. Neither source validates a
particular live shield probability or this synthetic policy.
