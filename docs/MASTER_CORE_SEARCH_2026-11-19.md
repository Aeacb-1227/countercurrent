# Mega Master core search — 19 November 2026

Status: **completed bounded search**. [Final 600-opponent results, exact kits, every core’s alternatives, and proof](MASTER_CORE_RESULTS_2026-11-19.md). Earlier provisional files are historical checkpoints.

The earlier multi-day estimate covered 7,254 kit/order/Best Buddy configurations, 150 draws and both CMP orientations, followed by a much larger conditional second stage. It was a brute-force workload estimate, not a lower bound on finding useful Master League teams. The requested practical core comparison can be completed with a smaller, explicitly bounded search.

## Executed plan

- Dated meta and 21-core/61-trio menu: [source report](MEGA_MASTER_CORE_MENU_2026-11-19.md).
- All 403 declared joint kit products enter three lead choices (1,209 configurations). Native screen on first 8 draws of the fixed seed-0 sample. Optimistic remaining-win bounds may stop a configuration proved unable to enter the advancing top two, using the identical score and tie ordering as full scoring.
- Two screened configurations per trio enter 150 draws (122 configurations), again with safe bounds when a configuration cannot beat its fully scored same-trio incumbent.
- One selected configuration per trio enters all 600 draws (61 configurations); all 21 cores retain multiple third-member alternatives.
- Own `shield_tree_lookahead`; experienced opponent only; seed 0; shield depth 1; charge lookahead 8; no changes to battle decisions in the search runner.
- Native battle loop avoids unused policy-view construction. [Fail-before/pass-after regression and 16-cell complete-output parity](LAZY_BATTLE_VIEWS_2026-11-19.md).
- Hundo level-50 reference builds, one level-51 buddy per side. Own buddy is Origin Palkia, else Origin Dialga, else Crowned Zacian, else alphabetical first form. Opponent buddy is Origin Palkia if present, else its reported lead. Other buddy placements are untested.
- Ordinary charged moves both unlocked. Source-declared automatic third Mega+ move and Mega Level 4 retained where supported. Master Super Max does not add levels; see [the corrected stat-level issue](MASTER_SUPERMAX_FIX_2026-11-19.md).
- Bench order alphabetical; three leads, not all six permutations. CMP ties favor side a only. Opposite tie orientation untested.

This is a heuristic search and changes the original exhaustive coverage requirement. Kits discarded after screening are not disproved; each final team's kit is selected jointly before its 600-draw scoring. Other kits are not exhaustively rechecked on all 600 draws. No claim of a global optimum is permitted.

## Commands and printed preflight

```bash
python3 -m py_compile scripts/run_master_core_beam_20261119.py
python3 -u scripts/run_master_core_beam_20261119.py --output-dir /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --rankings /workspace/scratch/115934d528eb/cc_work/rankings.json --workers 8 > /workspace/scratch/115934d528eb/cc_work/core-beam.log 2>&1
```

The first unbounded scheduling attempt was intentionally interrupted (exit 130) after 2,653 native cells had been cached, to install the safe screen bounds. The resumed run reuses those exact cells:

```bash
python3 -m unittest tests.test_master_core_beam_runner
python3 -u scripts/run_master_core_beam_20261119.py --output-dir /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --rankings /workspace/scratch/115934d528eb/cc_work/rankings.json --workers 8 --resume > /workspace/scratch/115934d528eb/cc_work/core-beam.log 2>&1
```

```text
Ran 3 tests in 0.258s
OK
```

The tests compare advancing configurations against exhaustive fixture scoring for 12 outcome matrices, both top-one and top-two advancement, including draws, repeated opponents, and exact tie ordering. The bounds preserve the screening winners; the original heuristic screening itself can still discard a configuration that would do better on the larger battery. The 30,961-cell estimate above predates safe bounds and is an upper estimate before their savings. Final 600-draw teams are not pruned.

The ranking input is the exact PvPoke Mega ML pin `d02018eb6bfc4a041cca69d7bc9de0d5179a8365`:

```bash
curl --fail --location https://raw.githubusercontent.com/pvpoke/pvpoke/d02018eb6bfc4a041cca69d7bc9de0d5179a8365/src/data/rankings/mega/overall/rankings-10000.json --output /workspace/scratch/115934d528eb/cc_work/rankings.json
```

The actual local download used Python urllib; curl above is an equivalent reproduction command, not an executed-command claim. SHA256 is checked by the runner against the committed kit provenance.

```text
BOUNDED_SEARCH_PLANNED_COUNTS {"joint_kit_products": 403, "lead_choices": 3, "initial_configurations": 1209, "screen_draws": 8, "screen_native_max": 9672, "stage_A_configurations": 122, "stage_A_draws": 150, "stage_A_native_max": 13908, "stage_B_configurations": 61, "stage_B_draws": 600, "stage_B_native_max": 15311, "total_native_without_cache_reuse_max": 38891, "expected_new_native_with_cross_stage_reuse": 30961}
ETA_MINUTES_AT_MEASURED_5_4_CELLS_SEC 95.55864197530863; allow 90..180 minutes for matchup variability; no optimum claim
STAGE_PLAN {"stage": "screen8", "configurations": 1209, "draws": 8, "distinct_opponents": 8, "logical_battles": 9672, "missing_native_cells": 9672, "cached_cells": 0, "estimated_minutes_at_5_4_cells_sec": 29.85185185185185}
```

The 600 draw IDs hash to `538baedd73f9cfd05e49a552b28ad7411df03d7e2179d5c0c5741e7aaf9e6c7c`. There are 251 distinct opponent scenarios; repeat draws reuse native cells and retain their occurrence counts as scoring weight. No double weighting by source probabilities.

One explicit data mismatch affects 3/600 draws: the pinned engine lacks current Shadow Magnezone's Magnet Bomb recommendation. Those draws use the declared legal hypothesis Volt Switch / Wild Charge / Mirror Shot. The runner records this exception and never silently runs a one-charge build.

The ML opponent mixture is a separately declared 50% current rotation / 25% earlier rotation / 25% published season party-table hypothesis. The repo's Great League weighted-evidence battery is not relabeled as Master League evidence. Source equipment/IVs and party order remain modeled assumptions where the observations omit them.

## Continuation

To resume this exact request in the same workspace, repeat the search command with `--resume`. The SQLite cache validates payload hashes and dependency identity. If a native cell is unsupported or capped, the run stops without assigning it a win rate; progress and completed phases remain outside Git. On a new machine, reproduce inputs and run with new outside-repository paths; committed files contain no private battle records.

Final limitations will also include the engine's unverified game-parity gate, uncalibrated human-policy assumptions, and absence of a validated general pivot policy. Reserve slots cannot be certified as safe swap or closer roles. Conditional best-of-three estimates use `3p² − 2p³` and assume independent identical games; they are not live GBL set predictions.

## Execution-session cutoff

The first resumed execution lost its process session during Stage A, opponent 69 of 114 unique scenarios. The saved log has no terminating error; the cause is unknown. Its cache retained 19,160 resolved native cells, with 61 configurations fully scored on 150 draws. `results.json` did not exist. The same command with `--resume` was run again from the retained cache.

## Completed final continuation

```text
SEARCH_COMPLETE {"status": "completed", "native_executed_this_invocation": 10552, "seconds": 2014.5807712390001, "configurations_600": 61}
```

The completed cache holds 29712 distinct resolved native cells. The final continuation executed 10552 new cells and reused the retained 19,160. All 61 selected trios have complete 600-draw results; the independent audit reloaded all 15,311 distinct final cells. This completes the declared bounded method, not the original exhaustive kit/order/Best Buddy search.
