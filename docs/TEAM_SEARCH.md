# Two-stage team search

`countercurrent/two_stage_team_search.py` ranks 3-member teams from a declared pool against a fixed, ordered draw battery.

- **Stage A** scores every 3-member team from the pool with each of its 3 leads, with every moveset combination listed in the pool, against the first `--stage-a-draws` draws (default 150). Each (team, lead) keeps its best moveset combination.
- **Stage B** rescores the top `--top` (team, lead) configurations (default 25) against every draw, and re-checks every moveset combination for them.

## Back line: chosen per battle from public information

After each own faint, the engine picks a remaining member to bring in (`--replacement`, default `public_rollout`). When a rollout is possible, it plays out each candidate against the fixed stay opponent policy across the specimen scenarios and possible Fast Attack queues. It compares each candidate's worst outcome by win utility (win 1, tie 0.5, loss 0), then by own minus opponent remaining HP. Exact ties go to the earlier pool member.

The opponent model uses only what is visible or already public:
- a fully revealed living roster, with observed attacks and a sample of legal specimens;
- HP at the middle of the visible bar;
- energy at the top of the estimate from moves seen;
- stat stages from the middle of the public stage range;
- shields left;
- the earliest switch time allowed by observed cooldowns;
- the remaining-Pokémon count and possible active Fast Attack queues.

Each living member needs an observed Fast Attack and at least one observed Charged Attack. When the active could be mid-attack, the planner evaluates each possible time to completion alongside the ready case. Missing roster, move, or source data leads to visible-matchup replacement or staying in for voluntary decisions.

For each unknown-IV opponent, rank all legal IV triples from 0 through 15 by
descending Attack × Defense × HP at their highest legal half-level under the
ruleset's CP cap and level limit. Use the ruleset maximum level in uncapped
formats. Break ties by higher level, then higher Attack, Defense, and Stamina
IV in that order. The band includes every spread with a stat product at least
98% of rank 1's, including rank 1. This cutoff is a modeling assumption
independent of usage data and population averages.

Use rank 1 alone when the own matchup member is unavailable. For Altaria in
`great-hypothesis`, that is 0/14/15 at level 29 and 1,497 CP. Otherwise, use the
actual own Pokémon that stays in or enters for each rollout. Keep rank 1 plus
the highest-ranked in-band spread across each reachable line from rank 1.
CMP uses underlying Attack and keeps each reachable higher, equal and
lower Attack outcome. Breakpoints use the floored damage of each
observed opposing attack, and bulkpoints use how many hits of each own move
the opponent survives. Both use the forecast's current HP and stat stages.
Deduplicate by Attack, Defense, and maximum HP. Each rollout action is
scored by its worst outcome across sampled roster combinations and possible
Fast Attack queues.

Master League reports can record the legacy public usage prior (`--prior-k`, default 3) with `used_for_public_forecast: false`. Use `--prior-k 0` to omit this provenance and for leagues without the prior's data.

Inside the rollouts, our later replacements use the public `typed_pressure` chooser. Ordinary quick swaps spend a turn in the action resolver. End-of-charge swaps use the zero-turn transition. `--replacement first` restores fixed slot order (lead, then the back two in pool order). Voluntary switching still follows the own policy.

`report.json` holds every Stage A configuration's result (`stage_a_all`), the movesets considered for each member (`movesets_considered`), the planned counts (`plan`) and the effective policies. A configuration needs at least one resolved battle to enter a ranking. If every battle is unresolved or rejected, the CLI saves diagnostics and exits with an error.

Draws are weighted by occurrence, and each distinct opponent contributes one scored cell per configuration. Score is W + 0.5·T. Ties on score break by W, then by configuration key. Unresolved and rejected cells are counted as neither win nor loss and are reported. Exact Attack ties resolve the PvPoke way.

Outputs and the cell cache (`cells.jsonl`) must sit outside the repository. Cache keys include the loaded catalog and CPMs, engine fingerprint, effective rules, policies, and both source files used by an optional prior. Re-running with matching dependencies resumes completed cells. A single writer owns the journal. The reader recovers a torn final JSON record and reports corruption in earlier records.

## What happens when a switch is declined?

With `--own-policy public_rollout_switch`, the two-window counterplay
planner can propose switching while a Charged Attack is ready. The
whole-battle rollout can prefer staying or lack the observations to score
the swap. In either case the planner compares the allowed attacks again
with switching disabled. It spends energy only if a charge scores better
than the Fast Attack. The alternative `public_rollout_switch_reconciled`
prefers a charge on an exact tie. Both keep the usual charge-first tie
rule outside this fallback.

An accepted switch uses the rollout's target. The planner makes this
decision before execution errors are sampled. A missed switch or missed
throw gives no second attempt on that turn.

In the [Kingambit regression](../tests/test_public_counterplay_integration.py),
Kingambit has 50 HP, Groudon has 125 HP and their team has no shields.
Solgaleo is the last opponent and has one shield. Its charged moves have
yet to be observed. Under the standard rollout policy against
`protect_cheap`, Kingambit now draws that shield with Foul Play on turn 11.
Groudon enters on turn 12 and wins with Precipice Blades on turn 28.
Previously Kingambit fainted with the energy unspent and the team lost on
turn 30. This is a fixed simulator scenario under the Mega Master rules.

## Forced replacement policies

For a bounded public alternative to full-battle rollouts, use
`--own-policy public_counterplay_forced --replacement counterplay` in
two-stage search. The explicit replacement flag overrides the search's
`public_rollout` default. In an experiment request, select the named policy
`public_counterplay_forced` directly.

The two-window planner compares our living reserves when the opponent's
entire surviving lineup has been revealed and has supported public combat
bounds. It uses the revealed-matchup fallback with incomplete evidence, and
blind slot order after a simultaneous knockout. After a projected opposing
knockout, the planner tests every eligible revealed entry and takes the worst
continuation, carrying forward public HP and energy bounds and projected
shield usage. Unknown opposing entries end the projection at the current
resource estimate. Forced entries consume no decision window or switch
cooldown. The planner's utility is experimental and uncalibrated.

## Inputs

Pool file (any league):

```json
{"ruleset": {"format_id": "master-mega", "ruleset_id": "mega_master_uncapped_v1"},
 "members": [{"species_id": "kyurem_white", "ivs": [15, 15, 15], "level": 50.0,
              "movesets": [{"fast_move": "DRAGON_BREATH", "charged_moves": ["FUSION_FLARE", "ICE_BURN"]}]}]}
```

Draws supply IDs and teams in draw order. When present, the draw file's ruleset must match the pool. The report records the effective rules, draw source metadata, and any mapping exceptions supplied in the input. Both sides use source-released forms by default. Set the pool ruleset's `eligibility_mode` to `source_all` for explicit source-wide research.

By default, each CP-capped opponent with omitted IVs uses one specimen at
rank 1 of the public forecast's 98% stat-product band. This rank-1 choice
is a modeling assumption independent of usage data and population averages.

Pass `--opponent-iv-band` to add the highest-ranked specimen across each
reachable CMP, move-damage, or hits-survived line from rank 1 against each
of the three actual candidate members. Selection uses their starting stats
and equipped moves at full HP and neutral stages. The search tests the
rank-1 lineup and changes one omitted-IV slot at a time. Explicit specimens
and uncapped opponent builds keep their original stats. Each tested lineup
uses the same policies and seed. The cell takes the worst result for the
candidate team. A loss ends the cell early, and an unresolved simulation
leaves the cell unresolved unless another tested lineup yields a loss.
The report and cell cache identify when this option is enabled.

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

Stage A runs (pool C 3) × 3 leads × (moveset combinations) × (distinct opponents in the prefix) cells. Each cell runs one battle by default and can run more with `--opponent-iv-band`. Print the `PLAN` line first with a small `--stage-a-draws` if unsure. When the full roster is revealed, each `public_rollout` replacement plays out the battle per candidate, specimen combination, and possible active Fast Attack queue. `whole_battle` cells can take seconds each.

Limits: one fixed draw battery per run; the selection is exact for the declared pool, movesets and battery; no claim beyond them.
