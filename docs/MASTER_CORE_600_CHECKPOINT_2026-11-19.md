# First five complete 600-opponent results — 19 November 2026

**Historical checkpoint, superseded by the [completed 600-opponent comparison](MASTER_CORE_RESULTS_2026-11-19.md).**

**Checkpoint only: five of the 61 planned trios had complete 600-draw scores at this retained cache prefix. This is not the final top five or the completed 61-team ranking.**

| Rank among these five | Lead → reserve 1 → reserve 2 | W/L/T | Win-equivalent rate | Estimated BO3 |
|---:|---|---:|---:|---:|
| 1 | Kyogre (Primal) / Dialga (Origin) [BB51] / Zekrom | 464/135/1 | 77.4167% | 87.0033% |
| 2 | Dialga (Origin) [BB51] / Metagross (Mega) / Zacian (Crowned Sword) | 423/176/1 | 70.5833% | 79.1309% |
| 3 | Metagross (Mega) / Palkia (Origin) [BB51] / Zacian (Crowned Sword) | 415/184/1 | 69.2500% | 77.4483% |
| 4 | Palkia (Origin) [BB51] / Kyogre (Primal) / Zacian (Crowned Sword) | 404/188/8 | 68.0000% | 75.8336% |
| 5 | Dialga (Origin) [BB51] / Kyogre (Primal) / Lunala | 388/208/4 | 65.0000% | 71.8250% |

All use hundo L50 references, with one L51 Best Buddy marked. Estimated BO3 is `3p²−2p³`; it assumes independent identical games and is not a calibrated live GBL probability. The engine retains `eligible_for_strategic_ranking=False`. The switch policy is stay with native tree catch attempts; reserve roles are not certified safe swap or closer roles.

## Exact tested kits

1. Kyogre (Primal): Waterfall / Surf + Thunder; Dialga (Origin) [BB51]: Dragon Breath / Iron Head + Roar of Time; Zekrom: Dragon Breath / Fusion Bolt + Outrage
2. Dialga (Origin) [BB51]: Dragon Breath / Iron Head + Roar of Time; Metagross (Mega): Shadow Claw / Earthquake + Meteor Mash; Zacian (Crowned Sword): Metal Claw / Behemoth Blade + Close Combat
3. Metagross (Mega): Shadow Claw / Earthquake + Meteor Mash; Palkia (Origin) [BB51]: Dragon Breath / Aqua Tail + Spacial Rend; Zacian (Crowned Sword): Metal Claw / Behemoth Blade + Play Rough
4. Palkia (Origin) [BB51]: Dragon Breath / Aqua Tail + Spacial Rend; Kyogre (Primal): Waterfall / Avalanche + Thunder; Zacian (Crowned Sword): Metal Claw / Behemoth Blade + Play Rough
5. Dialga (Origin) [BB51]: Dragon Breath / Iron Head + Roar of Time; Kyogre (Primal): Waterfall / Avalanche + Thunder; Lunala: Shadow Claw / Moonblast + Shadow Ball

## Exact reproduction and output

The read-only extractor verifies native payload hashes and scores only complete configurations. The SQLite rowid ceiling freezes this historical checkpoint even after the live cache grows.

```bash
python3 scripts/read_master_core_progress_20261119.py --source /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --draws 600 --max-rowid 22040 --output-dir /workspace/scratch/115934d528eb/cc_work/verified600five
```

```text
VERIFIED_CHECKPOINT {"status": "checkpoint_only", "draws": 600, "fully_scored_configurations": 5, "entered_configurations": 61, "retained_native_cells": 22040, "max_rowid": 22040}
CHECKPOINT_TEAM {"rank": 1, "team": [{"species_id": "kyogre_primal", "fast_move": "WATERFALL", "charged_moves": ["SURF", "THUNDER"], "ivs": [15, 15, 15], "level": 50.0}, {"species_id": "dialga_origin", "fast_move": "DRAGON_BREATH", "charged_moves": ["IRON_HEAD", "ROAR_OF_TIME"], "ivs": [15, 15, 15], "level": 51.0}, {"species_id": "zekrom", "fast_move": "DRAGON_BREATH", "charged_moves": ["FUSION_BOLT", "OUTRAGE"], "ivs": [15, 15, 15], "level": 50.0}], "W": 464, "L": 135, "T": 1, "draws": 600, "score": 0.7741666666666667, "estimated_bo3": 0.870033230324074}
CHECKPOINT_TEAM {"rank": 2, "team": [{"species_id": "dialga_origin", "fast_move": "DRAGON_BREATH", "charged_moves": ["IRON_HEAD", "ROAR_OF_TIME"], "ivs": [15, 15, 15], "level": 51.0}, {"species_id": "metagross_mega", "fast_move": "SHADOW_CLAW", "charged_moves": ["EARTHQUAKE", "METEOR_MASH"], "ivs": [15, 15, 15], "level": 50.0}, {"species_id": "zacian_crowned_sword", "fast_move": "METAL_CLAW", "charged_moves": ["BEHEMOTH_BLADE", "CLOSE_COMBAT"], "ivs": [15, 15, 15], "level": 50.0}], "W": 423, "L": 176, "T": 1, "draws": 600, "score": 0.7058333333333333, "estimated_bo3": 0.7913087696759258}
CHECKPOINT_TEAM {"rank": 3, "team": [{"species_id": "metagross_mega", "fast_move": "SHADOW_CLAW", "charged_moves": ["EARTHQUAKE", "METEOR_MASH"], "ivs": [15, 15, 15], "level": 50.0}, {"species_id": "palkia_origin", "fast_move": "DRAGON_BREATH", "charged_moves": ["AQUA_TAIL", "SPACIAL_REND"], "ivs": [15, 15, 15], "level": 51.0}, {"species_id": "zacian_crowned_sword", "fast_move": "METAL_CLAW", "charged_moves": ["BEHEMOTH_BLADE", "PLAY_ROUGH"], "ivs": [15, 15, 15], "level": 50.0}], "W": 415, "L": 184, "T": 1, "draws": 600, "score": 0.6925, "estimated_bo3": 0.7744833437500002}
CHECKPOINT_TEAM {"rank": 4, "team": [{"species_id": "palkia_origin", "fast_move": "DRAGON_BREATH", "charged_moves": ["AQUA_TAIL", "SPACIAL_REND"], "ivs": [15, 15, 15], "level": 51.0}, {"species_id": "kyogre_primal", "fast_move": "WATERFALL", "charged_moves": ["AVALANCHE", "THUNDER"], "ivs": [15, 15, 15], "level": 50.0}, {"species_id": "zacian_crowned_sword", "fast_move": "METAL_CLAW", "charged_moves": ["BEHEMOTH_BLADE", "PLAY_ROUGH"], "ivs": [15, 15, 15], "level": 50.0}], "W": 404, "L": 188, "T": 8, "draws": 600, "score": 0.68, "estimated_bo3": 0.758336}
CHECKPOINT_TEAM {"rank": 5, "team": [{"species_id": "dialga_origin", "fast_move": "DRAGON_BREATH", "charged_moves": ["IRON_HEAD", "ROAR_OF_TIME"], "ivs": [15, 15, 15], "level": 51.0}, {"species_id": "kyogre_primal", "fast_move": "WATERFALL", "charged_moves": ["AVALANCHE", "THUNDER"], "ivs": [15, 15, 15], "level": 50.0}, {"species_id": "lunala", "fast_move": "SHADOW_CLAW", "charged_moves": ["MOONBLAST", "SHADOW_BALL"], "ivs": [15, 15, 15], "level": 50.0}], "W": 388, "L": 208, "T": 4, "draws": 600, "score": 0.65, "estimated_bo3": 0.7182499999999999}
```
