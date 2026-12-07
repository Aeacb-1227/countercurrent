# Season 29 Mega Master calibration

The comparison starts at PR #169 head `5e4d4cf`. The November 19 frozen
opponent panel is Season 28 and the November 20/22 owner stress rows are
from different owner lineups. These panels are comparison inputs. The
owner's reported Season 29 results are aggregate checks. No Season 29
battle-level trace for the target lineup is present in these files.

Use the Daydream Destinations rules data for the Season 29 comparison.
Keep the November inputs and original policy defaults reproducible.

## Comparison design

The candidate uses `public_threat_pressure` as the opposing policy. It can
switch after a Fast Attack reveal and shields when public energy and damage
bounds allow a lethal hit. That models observable decisions illustrated in the
November owner notes with one existing policy. There are no measured decision
frequencies. Keep `protect_cheap` as the control. The comparison retains all
three requested player policies, level-51 Mega Metagross, and first surviving
forced entry as used by the owner stress script. The assumed player kits are
Dragon Breath / Aqua Tail / Spacial Rend, Geomancy / Close Combat / Moonblast,
and Shadow Claw / Earthquake / Meteor Mash.

The 600 draws have 251 unique ordered scenarios and reflect the original
source and recency mix. Opponent builds use the historical reference kits,
15/15/15, and the historical level and Mega profiles. The separate stress
panel gives equal mass to each of 20 modelable November encounters and splits
each row across form and kit interpretations. It includes a paired Fire Blast
probe for two reported rows. The data do not establish current opponent
loadout rates, bracket frequencies, or which teams the reported Season 29
outcomes came from. [Frozen provenance](../data/meta/2026-11-19-ml-provenance.json)
· [November owner notes](OWNER_BATTLE_NOTES_2026-12-01.md)

Before inspecting the Season 29 comparison, the earlier Kyurem White /
Mega Metagross / Palkia Origin lineup provides a small cross-check. Across
the 15 modelable November 22 encounters, the owner reported 10 wins (66.67%).
At seed 0 with the historical data and the owner on `public_counterplay`,
the control scores 83.33%, revealed matchup plus unconditional protection
scores 78.33%, and the public-threat candidate scores 73.33%. Holding every
shield scores 93.33%. This is a separate earlier lineup and includes reported
execution problems. It provides a direction check with uncertain opponent
builds and decisions. [November battle rows](../data/battle_logs/2026-12-01-owner-mega-master.csv)

The clock test reuses the existing 45-second elapsed-time model with
8,000 hypothetical extra milliseconds per resolved Charged Attack. The
engine preserves banked energy across a switch and clears stages. The
available records do not timestamp Fast Attacks or charge animations, so
they cannot establish a bank-and-dip rate, validate energy at a particular
decision, or fit an animation duration. [Elapsed switch-clock model](ELAPSED_SWITCH_CLOCK_2026-11-06.md)

Run the paired study with seed 0 and the three most frequently drawn ordered
opponent trios as comparison teams.

```bash
python scripts/season29_mega_master_calibration.py \
  --season daydream-destinations --variant baseline --variant threat \
  --out /tmp/mega-master-paired.json
```

Use `--variant typed --variant switch --variant hold --variant clock --variant bank`
for the component checks. Use `--variant switch --threat-loadouts --comparison-teams 0`
for the three legal equipment probes. Omit `--season` for the historical rules
control. The JSON includes strict win mass, ties, unresolved mass, and
half-tie score bounds. Real records report wins and losses.

### Equipment sensitivity

With the opponent on revealed matchup and unconditional protection, keeping
the draws and seeds matched gives these mean half-tie scores across the three
player policies. Cohorts can overlap.

| Opponent present | Draws | Reference | One changed slot | Alternate |
| --- | ---: | ---: | --- | ---: |
| Mega Gyarados | 76 | 47.81% | Dragon Breath → Dragon Tail | 60.96% |
| Xerneas | 63 | 59.79% | Close Combat → Thunder | 62.43% |
| Primal Groudon | 25 | 69.33% | Dragon Tail → Mud Shot | 24.00% |

Mud Shot is a substantial matchup lever and lands near the reported 1–3 in
this branch. That observation cannot identify the actual Fast Attack. The
tested Gyarados and Xerneas alternatives move away from the reported matchup
rates. Both Fire Blast replacements on the two recalled Palkia encounters
leave the target lineup's aggregate result unchanged for this policy. Those
encounters came from a different owner lineup. In a separate test with the
opponent using survival-aware charge timing, Fire Blast lowers the two-row
score from 33.33% to 16.67%. The reversal depends on policy and alignment.

The Daydream overlay changes four attacks already equipped in the frozen
draws: Brutal Swing, Psystrike, Rock Slide and Sandsear Storm. It also
changes source-visible choices beyond the opponents' selected kits. That
matters to policies which consider public possibilities. [Reviewed season
overlay](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md)

## Paired results

Seed 0, Daydream overlay, 600 frozen draws, equal weight across the three
player policies. Win rate counts only wins. The score gives ties half credit.
All reported cells resolved.

| Candidate team, lead first | Control win rate | Public-threat win rate | Control score | Public-threat score |
| --- | ---: | ---: | ---: | ---: |
| Origin Palkia / Xerneas / Mega Metagross | 71.39% | 56.44% | 71.56% | 57.00% |
| Mega Mewtwo Y / Yveltal / Crowned Zacian | 59.89% | 40.44% | 60.44% | 40.56% |
| Origin Dialga / Lunala / Primal Kyogre | 84.94% | 83.00% | 84.97% | 83.19% |
| Crowned Zacian / Mega Mewtwo Y / Zekrom | 49.50% | 39.61% | 50.03% | 39.72% |

| Target player policy | Control score | Public-threat score |
| --- | ---: | ---: |
| `typed_pressure_protect` | 54.17% | 47.75% |
| `revealed_matchup_protect` | 83.17% | 54.58% |
| `public_counterplay` | 77.33% | 68.67% |

The reported 26–18 is 59.09%. The matched candidate is 2.65 points below
that strict win rate. The control is 12.30 points above. The user supplied
a separate 52.8% mean and 58.7% under `typed_pressure_protect` without the
original run's full inputs. This experiment did not reproduce that baseline.
The owner's overall 63–37 spans the counted session and is a separate
denominator from the target lineup. The common-team comparisons have no
verified live win rates.

| Opponent present anywhere | Reported wins / losses | Control win rate | Public-threat win rate |
| --- | ---: | ---: | ---: |
| Mega Gyarados | 5 / 8 | 74.12% | 33.77% |
| Xerneas | about 1 / 5 | 85.71% | 56.08% |
| Primal Groudon | 1 / 3 | 42.67% | 46.67% |

The candidate improves the Mega Gyarados comparison and still overstates
the Xerneas result. Primal Groudon moves in the wrong direction with the
reference kit. The equipment probe above shows why the Groudon moveset
should be recorded in future samples. The aggregate alone cannot identify
which simulation decisions caused any specific loss.

## What changed the modeled result

Target lineup, Daydream overlay, seed 0, frozen panel. These comparisons
measure sensitivity of the simulator. Opponent action-level evidence is
insufficient to fit policy frequencies to ranked play.

| Opponent comparison | Mean score | What varies |
| --- | ---: | --- |
| First-shield control | 71.56% | Cheap ready throws, no voluntary swaps, first surviving replacement |
| Typed pressure | 69.83% | Typed charge selection and typed forced replacement |
| Revealed matchup | 66.78% | Reactive voluntary swaps and a revealed-Fast-Attack replacement heuristic relative to typed pressure |
| Revealed matchup, call all | 85.69% | Shield decisions only relative to revealed matchup |
| Revealed matchup, public threat | 57.00% | Shield decisions only relative to revealed matchup |
| Revealed matchup, elapsed clock | 61.56% | Hypothetical charge animation advances the switch timer relative to revealed matchup |
| Bank for coverage | 64.97% | Charge choice and banking relative to typed pressure |
| Survival-aware charging | 53.72% | Charge choice, farming and survival assessment relative to typed pressure |
| Public counterplay | 39.83% | Bounded public charge, shield and switch decisions together |

Shield choice is the largest isolated behavior effect in these comparisons.
The public-threat policy can call an early cheap throw when no source-possible
lethal move is affordable. A cheap throw under shields is not by itself a
verified bait. The coverage-banking option still prefers the cheaper move
while a shield remains. Its change measures waiting for unshielded coverage,
not a human bait rate. The switches comparison also changes forced replacement,
so its full difference cannot be assigned to voluntary switching alone.

Using only the historical encounter rows reweights the same treatment from
71.56% → 57.00% to 81.67% → 62.08% in mean scores. The difference is a
panel sensitivity. The Season 29 overlay itself moves the matched frozen
control from 70.83% to 71.56%. Switching the chance seed to 1 moves strict
wins from 71.28% to 56.39% in the same paired owner comparison. The data
support keeping the public-threat comparison opt-in with both panels visible.
There is no basis to assign live weights to the policies, movesets or
elapsed timing variants.

## Verification

All 377 research-engine tests passed, along with 28 targeted owner-stress,
elapsed-clock integration and two-stage search tests. A broad core attempt
overlapped an engine edit and was stopped. A fresh fail-fast run reached the
app optimizer's 10-second limit while the simulations were running. That
app test passed in isolation. A complete core pass was not established.
