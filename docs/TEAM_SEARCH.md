# Two-stage team search

`countercurrent/two_stage_team_search.py` ranks 3-member teams from a declared pool against a fixed, ordered draw battery.

- **Stage A** scores every 3-member team from the pool with each of its 3 leads, with every moveset combination listed in the pool, against the first `--stage-a-draws` draws (default 150). Each (team, lead) keeps its best moveset combination.
- **Stage B** rescores the top `--top` (team, lead) configurations (default 25) against every draw, and re-checks every moveset combination for them.

## Back line: chosen per battle from public information

There is no fixed back-line order. After each own faint, the engine picks which of the remaining members comes in (`--replacement`, default `public_rollout`). For each candidate it plays out the rest of the battle with fixed policies against a public model of the opponent, under two public opponent models (a fixed stay model and a revealed-type switch responder). It keeps the candidate's worst result on the whole-battle objective (win > own value > opponent value > fewer turns); the best candidate comes in, and exact ties go to the earlier pool member.

The opponent model uses only what is visible or already public:
- opponent members seen so far and still alive, with their known build/moveset;
- HP at the middle of the visible bar;
- energy at the top of the estimate from moves seen;
- stat stages from the middle of the public stage range;
- shields left;
- the active's in-progress fast move;
- the remaining-Pokémon count.

Never-seen opponent members are full-HP, 0-energy stand-ins copied from the active (or, after a double knockout, the last seen) member; their real species, moves and IVs are not used.

Inside those play-outs our own later replacements use the cheap public `typed_pressure` chooser, so play-outs never nest. If no public opponent model exists, the earlier pool member comes in. `--replacement first` restores fixed slot order (lead, then the back two in pool order). Voluntary switching still follows the own policy (for example `public_rollout_switch`).

Nothing is pruned. `report.json` holds every Stage A configuration score (`stage_a_all`), the movesets considered for each member (`movesets_considered`) and the planned counts (`plan`). The run fails if any configuration is left unscored. The report also records the effective policy fields (`own_policy_fields`, `opponent_policy_fields`, `own_replacement`).

Draws are weighted by occurrence, and each distinct opponent is battled once per configuration. Score is W + 0.5·T; ties on score break by W, then by configuration key. Unresolved and rejected cells are counted as neither win nor loss and are reported. Exact Attack ties resolve the PvPoke way. Any POLICIES id is selectable, including the opt-in `public_rollout_switch`.

Outputs and the cell cache (`cells.jsonl`, keyed by the full battle inputs including every policy field and the replacement) must sit outside the repository. Re-running the same command resumes from the cache.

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

Cost: Stage A runs (pool C 3) × 3 leads × (moveset combinations) × (distinct opponents in the prefix) battles. Print the `PLAN` line first with a small `--stage-a-draws` if unsure. There are half as many configurations as with 6 fixed orders, but each `public_rollout` replacement plays out the battle per candidate and model. On a 4-member Mega Master demo with fixed policies, a full run took 15 s against 2 s with `--replacement first`. `whole_battle` cells can take seconds each.

Limits: one fixed draw battery per run; the selection is exact for the declared pool, movesets and battery; no claim beyond them.
