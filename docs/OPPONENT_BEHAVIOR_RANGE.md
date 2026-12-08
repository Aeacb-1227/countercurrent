# Opponent behavior range

A team can score very differently against players who shield early, save
shields, switch on a bad matchup or bank energy for a stronger charge. The
behavior range reports sensitivity to specified opponents while preserving the
point score and the conditions that produced it.

| Opponent policy | Behavior exercised |
| --- | --- |
| `protect_cheap` | Shields the first two available charges, throws the cheapest ready charge, stays until fainting. Repeated cheap pressure can draw shields. |
| `typed_pressure_protect` | Keeps the early-shield and stay choices, selects charge pressure using visible typing. |
| `revealed_matchup_protect` | Uses early shields and typed charge pressure, can pivot or choose a replacement based on revealed attacks and matchups. |
| `revealed_matchup_preserve` | Same pivot and charge choices as the preceding policy, never shields. This brackets shield-hoarding and bait-calling as a stress case. |
| `public_threat_pressure` | Uses public information about incoming threats to decide when to shield, with typed charge pressure and revealed-matchup switching. |
| `bank_then_throw` | Uses early shields and stays until fainting, targets the more expensive charge with extra energy banked where possible. |

Only the two `revealed_matchup` rows differ solely in shielding.
The `protect_cheap` baseline throws a cheap attack whenever ready and has
no intention model. A successful shield draw in this policy is a proxy for
cheap pressure. Other rows combine decisions. The [public player
evidence](PUBLIC_PLAYER_EVIDENCE_2026-12-01.md) and [owner
notes](OWNER_BATTLE_NOTES_2026-12-01.md) support testing these styles.
Their frequencies, rating dependence and complete coverage remain assumptions.

Scores use a win as 1 and a tie as 0.5. Within each policy the scenario
weights and chance seeds match. Low, typical and high use the minimum,
median and maximum across the policy scores, giving each policy equal weight
in the median. When a cell is unresolved, the statistics are applied
separately to the lower and upper policy bounds, with unresolved cells worth
0 in the lower bound and 1 in the upper. “Typical” is the median of these
declared hypotheses. The range is conditional and has no statistical or
ladder calibration.

- For `python -m countercurrent.two_stage_team_search search`, add
  `--behavior-range` and optionally repeat `--stress-seed`. The original
  score and ordering still use the declared default opponent. Only the exact
  finalist builds are replayed, including their moves, lead, own policy and
  replacement rules. The original Stage B score uses seed 0. Stress always
  pairs the policies on the selected seeds, so a different seed set can
  change the score for the reference policy inside the stress panel.
  Repeat `--stress-opponent-policy` to extend or choose a custom panel.
- Native review, search and frozen holdout report the range when the request
  includes multiple `opponent_policies`. Their original utility bounds
  still summarize their declared battery. The range uses the selected charge
  commitment and own policy against every opponent policy. To use all six
  policies, supply their IDs in the request or select their opponent entries
  in the dashboard. This changes the declared search battery. For a fixed
  previously selected team, use a frozen evaluation or fix the team and its
  own policy explicitly in a review request.
- For the owner panel, run the paired replay. Add `--with-frozen-baseline`
  to also score the frozen 600-draw battery and the optional 95/5 blend.

```bash
python scripts/owner_mega_master_stress.py --behavior-range \
  --seed 0 --seed 1 --seed 2 --workers 2 --out /tmp/owner-behavior.json
```

## David's Mega Master team

Kyurem White / Best Buddy Mega Metagross / Palkia Origin, with its exact
November 22 equipment and fixed replacement order, scored **67.50%** against
the default `protect_cheap` on the owner panel. The behavior range was
**62.50% / 74.38% / 95.00%** (low / typical / high). All 738 cells resolved
across 41 explicit lineups, three matched chance seeds and six policies.
The original frozen-panel point was **65.19%**.
[Owner panel construction and point baseline](OWNER_MEGA_MASTER_STRESS_2026-12-01.md)

| Opponent policy | Owner panel utility |
| --- | ---: |
| `protect_cheap` (default) | 67.50% |
| `typed_pressure_protect` | 62.50% |
| `revealed_matchup_protect` | 73.75% |
| `revealed_matchup_preserve` | 95.00% |
| `public_threat_pressure` | 75.00% |
| `bank_then_throw` | 80.00% |

The recorded Mega Master opponents are a small set from one trainer. The
95.00% endpoint assumes that the opponent never shields. These results
show sensitivity to play under the declared assumptions.
