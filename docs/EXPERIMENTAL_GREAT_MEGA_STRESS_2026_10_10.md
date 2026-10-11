# Exploratory Great League Mega Edition stress test — October 10, 2026

**Executed research, not a validated competitive recommendation.**

The [successful GitHub Actions run](https://github.com/Aeacb-1227/countercurrent/actions/runs/38104655389) includes a [downloadable research artifact](https://github.com/Aeacb-1227/countercurrent/actions/runs/38104655389/artifacts/11689400526) (14-day artifact retention). Run locally from the repository root with the command PYTHONPATH=. python scripts/high_end_discovery_20261010.py.

## Scope and protocol

- Pinned October 4 PvPoke source: 1,751 forms, 1,015 modeled Pokédex groups, and 916 source-labeled released groups with modelable ordinary two-Charged-Attack builds. Source release flags are NOT current live legality verification.
- **240 team evaluations**, consisting of 119 seeded source-wide candidates and one original benchmark, plus 95 focused random candidates, 24 human-curated structural contrasts, and the same benchmark. These are *not* an exhaustive or fully random sample of all move combinations.
- Each candidate faced the same eight complete **hypothetical** discovery opponent teams, two own and two opposing policy hypotheses, one seed, and both CMP branches: **15,360 discovery battle cells**.
- The top ten new discovery candidates and previous benchmark were then tested against **eight different** hypothetical holdout opponent teams, three opposing policies, two different seeds and both CMP branches. Own policy was frozen from discovery and never reselected.
- Two batches each tested the benchmark once: **1,152 holdout simulation cells executed**, 1,056 of them unique after deduplicating the repeated benchmark. All final contenders' reported cells resolved.
- Cramorant and other unsupported special-state routes are excluded with an explicit mechanics limitation, not treated as losing candidates. All user ownership remains outside discovery.

## Results

Discovery gave three lineups identical 93.75% modeled utility / 87.5% worst opposing-policy lower bound: Feraligatr / Corviknight / Clodsire; Sableye / Empoleon / Typhlosion; and the previous champion Clodsire / Jellicent / Melmetal.

| Exact lead / switch / closer order | Discovery modeled utility | Frozen-policy holdout utility |
| --- | ---: | ---: |
| Talonflame / Azumarill / Clodsire | 90.625% | **75.000%** |
| Magcargo / Gligar / Melmetal | 75.000% | 72.917% |
| Sableye / Empoleon / Typhlosion | 93.750% | 70.833% |
| Feraligatr / Tinkaton / Mandibuzz | 84.375% | 66.667% |
| Clodsire / Jellicent / Melmetal (prior benchmark) | 93.750% | 62.500% |
| Feraligatr / Corviknight / Clodsire (discovery leader) | 93.750% | 54.167% |

**The new exploratory holdout leader is Talonflame / Azumarill / Clodsire.**
Exact modeled loadouts, in order: Talonflame (Incinerate / Flame Charge / Fly), Azumarill (Bubble / Ice Beam / Play Rough), Clodsire (Poison Sting / Earthquake / Stone Edge).

Talonflame's Incinerate is source-listed as an Elite Fast move. Availability and ownership have not been confirmed; replacing it with Fire Spin would be a different, untested team.

The large drop by the discovery leader, from 93.75% to 54.17%, demonstrates finite-battery sensitivity and why discovery scores cannot be used as calibrated GBL win probabilities.

## Scientific and practical limits

These are eight author-selected complete hypothetical opponents in each battery, not empirical live-GBL usage distributions. A model policy's test utility is **not** a player win-rate forecast, independent 2026 mechanics parity proof, current cup legality confirmation, or demonstrated performance superiority over PvPoke. Human shielding, switching and bait decisions remain uncalibrated. Every result remains ineligible for certified strategic ranking.

Because the exploratory holdout scores were inspected to choose Talonflame / Azumarill / Clodsire, a *third untouched battery* is necessary to validate that choice out of sample. The long-term test requires human-reviewed, dated complete GBL observations and independent mechanics parity.

The scripted reproducible test and exact opponent scenarios are in [scripts/high_end_discovery_20261010.py](../scripts/high_end_discovery_20261010.py). Prior smaller comparison: [example fixture](../examples/high-end-gl-mega-20261010.json).
