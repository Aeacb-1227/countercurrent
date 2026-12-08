# Season 29 Mega Master roster search

The search starts from [PR #171](https://github.com/Aeacb-1227/countercurrent/pull/171)
at `d936221`. It applies the reviewed Daydream Destinations overlay and
`mega_master_uncapped_v1`. The fixed opposing policy is
`public_threat_pressure` with chance seed 0 and the default switch clock.
The opponent panel repeats the 600 draws (251 distinct ordered scenarios)
from the November 19 freeze. Those are Season 28 encounter weights and
reference builds, with Season 29 battle data applied in the simulator.
The panel is reused at every stage and for every acquisition. These scores
measure simulated performance in that battery. [Calibration details](SEASON29_MEGA_MASTER_CALIBRATION.md)

## Run with a private roster

Use a private JSON file with these keys.

- `base` maps each included form ID to a list containing its reference build
  for the opening screen.
- `additions` maps each acquisition label to a separate one-form mapping with
  the same build structure. The entered acquisition and two base forms are
  required for each candidate in that group. Compare the group's maximum
  with the base maximum. A positive difference improves the expanded roster.
  A negative difference leaves the base team available for a zero-point gain.
- `keldeo` maps each available or hypothesized Keldeo form to its own
  reference build. This is a separate group and does not affect the base or
  the individual acquisition groups.

Each build needs `fast_move`, `charged_moves`, `ivs` and `level`.
`mega_level` is optional. Keep the input and raw results outside Git.

```sh
python scripts/season29_mega_master_roster.py --roster /private/roster.json \
  --out /private/mega-master-search
python scripts/season29_mega_master_refine.py --roster /private/roster.json \
  --out /private/mega-master-search --group base --group keldeo --threshold
```

Pass `--group` repeatedly to select acquisition labels for refinement. Run
both the base and Keldeo refinements before the threshold calculation.

## Coverage and scoring

Every legal trio and all six positions enter the opening screen with a
reference kit per form. The engine requires distinct Pokédex species and
allows at most one Mega or Primal. The first screen uses four ordered
scenarios, one for each of the four most frequent leads in the frozen draws.
Subsequent screens use nested 24-, 96- and 600-draw panels. The advancing
budgets are 900, 170 and 40 configurations for the base search, 500, 120
and 30 for the two-form Keldeo search, and 350, 90 and 24 for each single-form
acquisition. Every cutoff admits at most two configurations per unordered
trio. The smaller addition pools advance a larger share of their opening
configurations. The first three screens
use `revealed_matchup_protect` and first surviving forced entry. The same
player policy and forced-entry override apply in the fourth screen.

Refinement starts with the best full-panel order of up to ten distinct base
trios and two trios per other group. It screens every source-declared
ordinary two-charge kit change on one slot at a time and compares a single
Best Buddy placement on eligible base teammates. Acquisition specimens stay
at level 50. Kit variants screen on the 24-draw panel and up to two per trio
advance to the full panel. The reference-kit finalists remain eligible.
Up to 15 distinct base trios and four per other group then compare the
three player policies used in PR #171 on the matched full panel. All use
first surviving forced entry.

Ranking scores give one point per draw won and half a point per tie. When
scores match, strict wins break the tie. Unresolved draw mass is tracked
separately. Repeated opponent IDs within a stage share an evaluation for each
configuration. Later screens add new draw weight to the completed stage
totals.

The four-scenario screen can eliminate promising orders or teams. The kit,
buddy and own-policy refinements cover selected trios with one build edit
at a time. They leave the full joint space of multi-slot changes, moves,
levels and policies unevaluated. The search establishes the best tested
configurations under this historical panel and seasonal mechanics.

When a Keldeo finalist reaches or exceeds the base score, the threshold run fixes the
winning order, equipment, partners and player policy and varies Keldeo's
level at every half-step from 15 through the legal maximum for that lineup.
It reports the first strict crossing. Separate half-levels can straddle
the baseline because damage rounding and policy triggers change.
