# Two-stage team search

`countercurrent/two_stage_team_search.py` ranks 3-member teams from a declared pool against a fixed, ordered draw battery.

- **Stage A** scores every 3-member team from the pool in all six lead orders, with every moveset combination listed in the pool, against the first `--stage-a-draws` draws (default 150). Each (team, order) keeps its best moveset combination.
- **Stage B** rescores the top `--top` (team, order) configurations (default 25) against every draw, and re-checks every moveset combination for them.

Nothing is pruned. `report.json` holds every Stage A configuration score (`stage_a_all`), the movesets considered for each member (`movesets_considered`) and the planned counts (`plan`). The run fails if any configuration is left unscored.

Draws are weighted by occurrence, and each distinct opponent is battled once per configuration. Score is W + 0.5·T; ties on score break by W, then by configuration key. Unresolved and rejected cells are counted as neither win nor loss and are reported. Exact Attack ties resolve the PvPoke way. Any POLICIES id is selectable, including the opt-in `public_rollout_switch`.

Outputs and the cell cache (`cells.jsonl`, keyed by the full battle inputs) must sit outside the repository. Re-running the same command resumes from the cache.

## Inputs

Pool file (any league):

```json
{"ruleset": {"format_id": "master-mega", "ruleset_id": "mega_master_uncapped_v1"},
 "members": [{"species_id": "kyurem_white", "ivs": [15, 15, 15], "level": 50.0,
              "movesets": [{"fast_move": "DRAGON_BREATH", "charged_moves": ["FUSION_FLARE", "ICE_BURN"]}]}]}
```

Draws file: `{"draws": [{"id": "...", "team": [three member rows]}, ...]}`, in draw order. To get the frozen 2026-11-19 Mega Master seed-0 600-draw battery:

```bash
python -m countercurrent.two_stage_team_search export-ml-draws /workspace/search/ml600.json
```

## Run

```bash
python -m countercurrent.two_stage_team_search search \
  --pool /workspace/search/pool.json --draws /workspace/search/ml600.json \
  --out-dir /workspace/search/out --own-policy whole_battle --opponent-policy protect_cheap \
  --stage-a-draws 150 --top 25 --workers 8
```

Results are written to `out/summary.md` and `out/report.json`.

Cost: Stage A runs (pool C 3) × 6 × (moveset combinations) × (distinct opponents in the prefix) battles. Print the `PLAN` line first with a small `--stage-a-draws` if unsure. `whole_battle` cells can take seconds each, while fixed policies take milliseconds.

Limits: one fixed draw battery per run; the selection is exact for the declared pool, movesets and battery; no claim beyond them.
