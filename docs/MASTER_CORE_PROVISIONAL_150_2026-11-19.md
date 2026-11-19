# Provisional 150-opponent results — 19 November 2026

**Historical checkpoint, superseded by the [completed 600-opponent comparison](MASTER_CORE_RESULTS_2026-11-19.md).**

**Partial output only. The execution session stopped during Stage A at opponent 69 of 114 distinct scenarios. Its old process handle is unavailable and its log contains no error explaining the stop. No 600-opponent final leaderboard had been produced.**

The cache retained 19,160 resolved native cells. Exactly 61 configurations had complete scores against the first 150 draws of the fixed sample. Their challengers were still being evaluated; these are not the completed Stage A winners. The search has been resumed from the cache.

[All 61 complete provisional configurations and exact kits](MASTER_CORE_PROVISIONAL_150_2026-11-19.csv). These use hundo L50 reference builds, with the single L51 Best Buddy marked below. Reserve positions are not validated safe-swap or closer roles. The stay switch policy still permits native outcome-tree catch attempts.

| Provisional rank | Lead → reserve 1 → reserve 2 | W/L/T | Win-equivalent rate |
|---:|---|---:|---:|
| 1 | Dialga (Origin) [BB51] / Metagross (Mega) / Zacian (Crowned Sword) | 113/37/0 | 75.333333333333% |
| 2 | Dialga (Origin) [BB51] / Kyogre (Primal) / Lunala | 104/46/0 | 69.333333333333% |
| 3 | Dialga (Origin) / Kyogre (Primal) / Palkia (Origin) [BB51] | 103/47/0 | 68.666666666667% |
| 4 | Palkia (Origin) [BB51] / Lugia / Metagross (Mega) | 102/48/0 | 68.000000000000% |
| 5 | Zacian (Crowned Sword) [BB51] / Gyarados (Mega) / Zekrom | 101/48/1 | 67.666666666667% |
| 6 | Zekrom / Gyarados (Mega) [BB51] / Ho-Oh | 101/49/0 | 67.333333333333% |
| 7 | Palkia (Origin) [BB51] / Metagross (Mega) / Zygarde (Complete Forme) | 101/49/0 | 67.333333333333% |
| 8 | Kyogre (Primal) / Zacian (Crowned Sword) [BB51] / Zekrom | 98/47/5 | 67.000000000000% |
| 9 | Dialga (Origin) [BB51] / Groudon (Primal) / Reshiram | 100/50/0 | 66.666666666667% |
| 10 | Groudon (Primal) / Dialga (Origin) [BB51] / Necrozma (Dusk Mane) | 99/51/0 | 66.000000000000% |

## Exact top-ten tested kits

1. Dialga (Origin) [BB51]: Dragon Breath / Iron Head + Roar of Time; Metagross (Mega): Shadow Claw / Earthquake + Meteor Mash; Zacian (Crowned Sword): Metal Claw / Behemoth Blade + Close Combat
2. Dialga (Origin) [BB51]: Dragon Breath / Iron Head + Roar of Time; Kyogre (Primal): Waterfall / Avalanche + Thunder; Lunala: Shadow Claw / Moonblast + Shadow Ball
3. Dialga (Origin): Dragon Breath / Iron Head + Roar of Time; Kyogre (Primal): Waterfall / Avalanche + Origin Pulse; Palkia (Origin) [BB51]: Dragon Breath / Aqua Tail + Spacial Rend
4. Palkia (Origin) [BB51]: Dragon Breath / Aqua Tail + Spacial Rend; Lugia: Dragon Tail / Aeroblast + Earth Power; Metagross (Mega): Shadow Claw / Earthquake + Meteor Mash
5. Zacian (Crowned Sword) [BB51]: Metal Claw / Behemoth Blade + Play Rough; Gyarados (Mega): Waterfall / Aqua Tail + Crunch; Zekrom: Dragon Breath / Fusion Bolt + Outrage
6. Zekrom: Dragon Breath / Fusion Bolt + Outrage; Gyarados (Mega) [BB51]: Dragon Breath / Aqua Tail + Crunch; Ho-Oh: Incinerate / Brave Bird + Sacred Fire
7. Palkia (Origin) [BB51]: Dragon Breath / Aqua Tail + Spacial Rend; Metagross (Mega): Shadow Claw / Earthquake + Meteor Mash; Zygarde (Complete Forme): Dragon Tail / Bulldoze + Crunch
8. Kyogre (Primal): Waterfall / Avalanche + Thunder; Zacian (Crowned Sword) [BB51]: Metal Claw / Behemoth Blade + Close Combat; Zekrom: Dragon Breath / Fusion Bolt + Outrage
9. Dialga (Origin) [BB51]: Dragon Breath / Iron Head + Roar of Time; Groudon (Primal): Dragon Tail / Fire Punch + Precipice Blades; Reshiram: Dragon Breath / Draco Meteor + Fusion Flare
10. Groudon (Primal): Dragon Tail / Fire Punch + Precipice Blades; Dialga (Origin) [BB51]: Dragon Breath / Iron Head + Roar of Time; Necrozma (Dusk Mane): Shadow Claw / Dark Pulse + Sunsteel Strike

## Proof

The cache extraction checked every distinct opponent cell for each candidate and only included configurations with all 114 distinct cell results present, covering all 150 draw occurrences. The scores above are native output summaries, not PvPoke rank scores.

```text
PROVISIONAL_ONLY {"complete_150_configurations": 61, "retained_native_cells": 19160, "final_600_results_available": false}
```

The original search and continuation command are preserved in [the method and continuation report](MASTER_CORE_SEARCH_2026-11-19.md). The seed-0 sample ID sequence SHA256 is `538baedd73f9cfd05e49a552b28ad7411df03d7e2179d5c0c5741e7aaf9e6c7c`. Native cache and event records remain outside Git. No real-world win-rate or optimality claim is made.

The cutoff snapshot was independently reproduced with a read-only cache prefix:

```bash
python3 scripts/read_master_core_progress_20261119.py --source /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --draws 150 --max-rowid 19160 --output-dir /workspace/scratch/115934d528eb/cc_work/verified150cutoff
```

```text
VERIFIED_CHECKPOINT {"status": "checkpoint_only", "draws": 150, "fully_scored_configurations": 61, "entered_configurations": 122, "retained_native_cells": 19160, "max_rowid": 19160}
```

[First five subsequently completed 600-opponent scores](MASTER_CORE_600_CHECKPOINT_2026-11-19.md).
