# Teamwide reserve shielding — first conditional opportunity-cost increment (November 6, 2026)

**Status: opt-in finite policy hypothesis; not an optimized shield planner, calibrated human model or verified live GBL predictor.** This builds on [public credible-lethal threat shielding](PUBLIC_NUKE_SHIELD_2026-11-06.md), with [current priority](CURRENT_PLAN.md) and [critical timing issue #119](https://github.com/Aeacb-1227/countercurrent/issues/119) still binding.

## Why both shields can be deliberately preserved

The number of shields left is **not** a mandate to shield. Even the first credible lethal incoming move may be better called if the active is a poor current investment and a teammate can take over. This increment does *not* have a "save only the last shield" rule: its candidate sacrifice is checked at **either one or two shields**. It also does not automatically sacrifice the lead; both policies are fixed alternatives subjected to complete-team adversarial battles.

Two new named policies:

- `team_reserve_pressure`: public-only team-reserve shield decision, typed-pressure throws and visible-matchup pivots.
- `team_reserve_bank`: the same shield decision, coverage-energy banking and conservative stay.

The original `public_threat_pressure`, `public_threat_bank`, `protect` and `preserve` policies are not changed.

## Explicit decision rule

Start with the public-energy, source-wide credible lethal assessment. If no affordable source-possible KO exists, call; if source/history are unknown, keep the conservative shield. At a credible possible KO, shield **unless** an obvious reserve handoff survives these gates:

1. Our active has no *currently ready* Charged Attack; our team has at least one live bench Pokémon. An active at exactly one HP cannot benefit from a normal charged shield's one-HP chip.
2. The opponent's **already observed** Fast Attack is consistent with the source. Unseen equipment, actual queued move, enemy exact stats/energy and hidden bench never enter the decision.
3. One bench Pokémon has a strictly higher current HP fraction, nonzero Fast Attack energy generation, at least one reachable equipped Charged Attack, *no worse* resistance to the observed opposing Fast Attack, and at least as strong a typed Fast Attack pressure proxy against the **visible** active.
4. At source upper Attack/stat-stage and the public possible energy upper bound, that same bench survives **every** affordable source-possible Charged Attack plus one observed Fast Attack. Unsupported damage paths, unverified move effects, unspecified Fast Attack or missing source conservatively keep the shield.
5. The rule ignores source-possible charged stat-stage effects as a reason to call; if any affordable charge can change a stage, it keeps the conservative shield. It does not predict human bait likelihood, opponent future switches, unknown bench matchups, future charge damage, timing precision or global endgame utility.

This is a conservative handoff *hypothesis*, **not proof that a shield is worth more on the bench**. It is intentionally stricter than an expected-value player model and can miss good calls. Conversely, an unseen counter-switch or synergistic backline may punish its sacrifice. Those failures must remain visible in battery comparisons; no synthetic prior or strategic bonus is added.

## Reproduce

```bash
python -m countercurrent.run_search \
  --request examples/team-reserve-counterplay-hypothesis.json \
  --output-dir /tmp/team-reserve-hypothesis-001 \
  --db /tmp/team-reserve-hypothesis-001.sqlite3 --top 1
```

The example has **four hypothetical opponent trios**, including three separately labeled stress teams from the open-agent fixture: six own policies by three opponent policies by four scenarios by one chance seed = **72 battle cells**, with simultaneous resolution on exact Attack ties. It is **not** ladder data. Compare its policy results and unresolved outcomes; never report its win fraction as GBL win rate. Freeze any selected variant before an independent later opponent holdout and match the exact complete teams/movesets/seeds. No source or form coverage gate, global legality gate or independent game parity gate is waived.

## Subsequent two-decision counterplay work

The newer [public two-window counterplay experiment](PUBLIC_COUNTERPLAY_2026-11-06.md)
pairs source-possible opponent response branches with charged/fast/own-switch
choices and a complete own trio resource score. It still does not optimize
the full observed and hidden 3v3 game tree, nor establish real human odds
or precise 2026 animation timing. Compare the old reserve variants as
unchanged baselines in each declared battle battery.

## Checks and next strategic tasks

- `research_engine/test_team_shield_reserve.py`: two shields held at first possible nuke; identical decision for hidden bait/nuke and attacker stat; missing observed Fast Attack, unavailable reserve, earned active charge and stage-effect guards; real three-Pokémon trajectory and intact shield count.
- `tests/test_public_shield_policy_integration.py`: full 3v3 policy battery, unchanged protected/preserve baselines, integrity-checked cache and frozen-holdout infrastructure.
- `.github/workflows/public-shield-regression.yml`: focused policy, observable history, full-team and saved-example regression.
- Next: genuinely contingent multi-action shield/call/farm/charge/pivot search with separate switch clocks, unknown opponent backline and *paired best-response* fixtures; evaluate risk-adjusted results and measured regrets against fixed baselines. Then separately timestamp actual 2026 charged and switch windows and calibrate human decision distributions using labeled evidence.

**This policy must not be called a solved shield optimizer merely because it preserves two shields in one fixture.**
