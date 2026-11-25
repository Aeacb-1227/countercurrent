# Two-stage team search

`countercurrent/two_stage_team_search.py` ranks 3-member teams from a declared pool against a fixed, ordered draw battery.

- **Stage A** scores every 3-member team from the pool with each of its 3 leads, with every moveset combination listed in the pool, against the first `--stage-a-draws` draws (default 150). Each (team, lead) keeps its best moveset combination.
- **Stage B** rescores the top `--top` (team, lead) configurations (default 25) against every draw, and re-checks every moveset combination for them.

## Back line: chosen per battle from public information

There is no fixed back-line order. After each own faint, the engine picks which of the remaining members comes in (`--replacement`, default `public_rollout`). For each candidate it plays out the rest of the battle with fixed policies under the fixed stay opponent model. Forced replacements do not use the worst-of-two rule; that stays for voluntary switching only. It does this against each of the top-k weighted public completions of the opponent (`--prior-k`, default 3). A candidate scores its expected win utility (win 1, tie 0.5, loss 0), then its expected own minus opponent remaining HP. The best candidate comes in; exact ties go to the earlier pool member.

The opponent model uses only what is visible or already public:
- living revealed species, with public source reference stats and a source-declared kit consistent with observed attacks;
- HP at the middle of the visible bar;
- energy at the top of the estimate from moves seen;
- stat stages from the middle of the public stage range;
- shields left;
- the earliest switch time allowed by observed cooldowns;
- the remaining-Pokémon count.

**Unseen members** come from a public usage prior (`countercurrent/reserve_prior.py`).
- Source: the GO Battle Log aggregate captured 2026-11-06, `data/meta/2026-11-06-public-usage-snapshot.csv`, using the `meta` species counts and `top_cores` pair counts at rating floor 0.
- That source is separate from the 2026-11-19 600-draw battery and never reads the battery files. Both come from the same site, and their underlying windows overlap on 2026-11-03..11-06.
- Completion weight is the product of the species counts times (1 + core count / smaller species count) for each core pair it forms. Seen species are excluded, at most one Mega is allowed, and builds are the PvPoke recommended moveset at 15/15/15 level 50.
- Only Master League (Mega) has both a snapshot and public builds in the repo; other leagues must use `--prior-k 0`, which falls back to copy-of-active stand-ins.
- The prior sees only the seen species and the unseen count, never the opponent's real team.

Inside the play-outs, our own later replacements use the public `typed_pressure` chooser. Missing public build profiles use visible-matchup replacement or stay. The forecast uses reference moves for unrevealed slots and assumes the opposing fast queue begins ready. Ordinary quick swaps spend a turn in the action resolver. End-of-charge swaps use the zero-turn transition. `--replacement first` restores fixed slot order (lead, then the back two in pool order). Voluntary switching still follows the own policy.

`report.json` holds every Stage A configuration's result (`stage_a_all`), the movesets considered for each member (`movesets_considered`), the planned counts (`plan`) and the effective policies. A configuration needs at least one resolved battle to enter a ranking. If every battle is unresolved or rejected, the CLI saves diagnostics and exits with an error.

Draws are weighted by occurrence, and each distinct opponent is battled once per configuration. Score is W + 0.5·T; ties on score break by W, then by configuration key. Unresolved and rejected cells are counted as neither win nor loss and are reported. Exact Attack ties resolve the PvPoke way. Any POLICIES id is selectable, including the opt-in `public_rollout_switch`.

Outputs and the cell cache (`cells.jsonl`) must sit outside the repository. Cache keys include the loaded catalog and CPMs, engine fingerprint, effective rules, policies, and both source files used by an optional prior. Re-running with matching dependencies resumes completed cells. A single writer owns the journal. The reader recovers a torn final JSON record and reports corruption in earlier records.

## Inputs

Pool file (any league):

```json
{"ruleset": {"format_id": "master-mega", "ruleset_id": "mega_master_uncapped_v1"},
 "members": [{"species_id": "kyurem_white", "ivs": [15, 15, 15], "level": 50.0,
              "movesets": [{"fast_move": "DRAGON_BREATH", "charged_moves": ["FUSION_FLARE", "ICE_BURN"]}]}]}
```

Draws supply IDs and teams in draw order. When present, the draw file's ruleset must match the pool. The report records the effective rules, draw source metadata, and any mapping exceptions supplied in the input. Both sides use source-released forms by default. Set the pool ruleset's `eligibility_mode` to `source_all` for explicit source-wide research.

To get the frozen 2026-11-19 Mega Master seed-0 600-draw battery:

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

Cost: Stage A runs (pool C 3) × 3 leads × (moveset combinations) × (distinct opponents in the prefix) battles. Print the `PLAN` line first with a small `--stage-a-draws` if unsure. There are half as many configurations as with 6 fixed orders, but each `public_rollout` replacement plays out the battle per candidate and model. Each forced replacement with two candidates now costs 2 × k play-outs (k = 3 by default). On the 4-member Mega Master demo (12 setups × 251 opponents, fixed policies, 8 workers) the battles took about 16 s. `whole_battle` cells can take seconds each.

Limits: one fixed draw battery per run; the selection is exact for the declared pool, movesets and battery; no claim beyond them.
