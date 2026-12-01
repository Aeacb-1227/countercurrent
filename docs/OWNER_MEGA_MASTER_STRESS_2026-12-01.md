# Mega Master stress panel from the November 20 and 22 sets

This is an opt-in, 5%-weight sensitivity panel for the frozen November 19 Mega
Master sample. The original inputs, order, ranking and weights remain intact.
The 95/5 blend is a diagnostic in the standalone report. Five percent is a
deliberate stress weight, with no inferred encounter rate.
[Owner evidence](OWNER_BATTLE_NOTES_2026-12-01.md) ·
[Frozen panel provenance](../data/meta/2026-11-19-ml-provenance.json)

## Inputs and weighting

- The panel uses all 20 modelable complete owner trios, in their written order.
  One row includes both Mega Mewtwo X and Primal Kyogre and one omits the
  third opponent. Both remain in the observation log and outside the scores.
  Nov 20 preceded the owner's switch to the tested Kyurem White team, so
  those battles are counterfactual matchups for that team.
- An observation gets one twentieth of the panel. Alternate forms, alternate
  kits and seeds share that row's mass evenly. Regular/Origin Palkia and
  Hero/Crowned Zacian or Zamazenta are conditional interpretations of shorthand.
  The alternate interpretations do not create extra exposure.
- Opponent equipment is the historical PvPoke reference kit except for Palkia
  coverage. Both forms use Aqua Tail. Origin pairs it with Spacial Rend and
  regular Palkia pairs it with Draco Meteor as controls. On the two November 20
  Palkia rows associated with the Fire Blast report, each form also has a Fire
  Blast branch in place of its control move. This keeps four equal branches in
  each row. Which opponent, or which form, used Fire Blast in each live battle
  is uncertain. The Sacred Sword Keldeo entry uses Ordinary Keldeo with the
  reported attack.
- All specimens use 15/15/15 with the frozen panel's convention of level-51
  Palkia Origin when present and level-51 lead otherwise. Other specimens are
  level 50. Eligible opponent Super Max forms use Mega Level 4. These are
  hypothetical stats and profiles, including the tested owner's stats, gear
  and Best Buddy on Mega Metagross.
- Both batteries use Kyurem White with Dragon Breath / Fusion Flare / Ice Burn,
  Mega Metagross with Shadow Claw / Earthquake / Meteor Mash, and Palkia Origin
  with Dragon Breath / Aqua Tail / Spacial Rend. First surviving replacement
  preserves the supplied slot order for forced entry. The default scorer uses
  `public_counterplay` against `protect_cheap`, with no simulated input errors.
  Variants preserve the written opponent start, not a claim about the order
  they entered play. The panel contains no owner win/loss or ELO data.

Scores give 1 for a win and 0.5 for a tie. Unresolved outcomes span 0 to 1.
The lower and upper bounds are averaged over variants and observations.
The optional blend assigns 95% of the total to the 600 frozen draws and 5%
to the owner panel. It uses the same tested team, policies and seeds in
both parts. The results describe the model's outcomes against these
declared assumptions.

## Reproduce

```bash
python scripts/owner_mega_master_stress.py \
  --with-frozen-baseline --seed 0 --seed 1 --seed 2 --workers 3 \
  --out /tmp/countercurrent-owner-mega-master.json
```

The JSON carries the original written order, each exact simulated team,
per-seed outcomes, row-level and overall bounds, excluded rows and source
fingerprints. Without `--with-frozen-baseline`, the report scores only the
separate owner panel. The original two-stage search never reads it.
[Opponent-only file](../data/meta/2026-12-01-owner-mega-master-opponents.csv)

## Results

All 123 owner variant/seed cells resolved. With seeds 0, 1 and 2,
`public_counterplay` versus `protect_cheap` scored **67.50%** by encounter
weight, versus **65.19%** across the 600 frozen draws. The 95/5 blend was
**65.31%**, a difference of **+0.12 percentage points**. The unweighted
owner cells contained 78 wins and 45 losses. Dividing those totals would
give extra weight to observations with more interpretations.

The November 20 trios scored **20.00%** across five encounters. The November
22 trios scored **83.33%** across 15 modeled encounters. A separate run
against `revealed_matchup_preserve` scored **95.00%** on the same owner
panel. That policy holds shields and can reactively switch, so the two
results cannot isolate the effect of either behavior. The contrast shows
how strongly the fixed opponents affect this small modeled result.

A matched replay isolates the shield policy in the model. Switching the
reactive opponent from `revealed_matchup_preserve` to
`revealed_matchup_protect`, with all other policy fields, builds and seeds
fixed, scored **73.75%** (72.50% win weight and 2.50% tie weight). The
21.25-point difference is a model sensitivity for this panel. It
provides no estimate of how often people hold shields.

The [Fire Blast matchup study](OWNER_FIRE_BLAST_MATCHUPS_2026-12-01.md)
traces the two reported losses and checks replacement builds across both
panels. The [behavior range](OPPONENT_BEHAVIOR_RANGE.md) expands the matched
policy comparison.

| Date | Written order | Main policy score |
| --- | --- | ---: |
| Nov 20 | Melmetal / Xerneas / Primal Kyogre | 100% |
| Nov 20 | Mega Gardevoir / Ho-Oh / Zarude | 0% |
| Nov 20 | Mewtwo Y / Ho-Oh / Palkia | 0% |
| Nov 20 | Mega Gyarados / Ho-Oh / Palkia | 0% |
| Nov 20 | Melmetal / Reshiram / Mega Garchomp | 0% |
| Nov 22 | Dusk Mane / Primal Kyogre / Annihilape | 100% |
| Nov 22 | Ho-Oh / Zacian / Mewtwo Y | 100% |
| Nov 22 | Kyurem White / Mewtwo Y / Zacian | 100% |
| Nov 22 | Zekrom / Yveltal / Primal Groudon | 100% |
| Nov 22 | Lunala / Mega Garchomp / Zacian | 100% |
| Nov 22 | Mewtwo Y / Zekrom / Zacian | 50% |
| Nov 22 | Zacian / Mewtwo Y / Palkia | 100% |
| Nov 22 | Dusk Mane / Sacred Sword Keldeo / Ho-Oh | 100% |
| Nov 22 | Mewtwo X / Zacian / Primal Kyogre | Excluded |
| Nov 22 | Zacian / Primal Kyogre / Kyurem Black | 50% |
| Nov 22 | Zamazenta / Lugia / Mega Rayquaza | 100% |
| Nov 22 | Zacian / Kyogre / Mewtwo X | 50% |
| Nov 22 | Mewtwo Y / Palkia / Xerneas | 100% |
| Nov 22 | Palkia / Primal Kyogre / Zacian | 100% |
| Nov 22 | Mega Garchomp / Dialga Origin / unknown | Excluded |
| Nov 22 | Kingambit / Palkia / Mewtwo Y | 0% |
| Nov 22 | Kyurem Black / Mewtwo Y / Togekiss | 100% |

Each 50% row reflects a difference across form branches with the modeled
outcome repeated at all three seeds. The tested team lost both November 20
Fire Blast matchups with or without Fire Blast. The prior isolated damage
check shows why the alternate move can still matter in a different
position. These full-team scenarios do not replay the reported live loss.
[Fire Blast damage check](OWNER_BATTLE_NOTES_2026-12-01.md#controlled-engine-checks)
