# Countercurrent prediction validation — design and acceptance criteria

## Objective

Estimate what an opponent is **likely** to do given the information they have,
rather than automatically choosing the theoretical strongest action. The long
term objective is an adaptive distribution over legal battle actions, with a
well-tested default for unknown opponents and an explicit abstention policy.

**A model is NOT accurate because its output includes a numerical probability.**
Accuracy requires enough real human decisions, independent holdout data, and
calibration against choices the model did not train on.

## Current first prototype: shielding

`ShieldEvent` records a player decision *only when the defender could shield*.
It includes source, battle and event identity, date, cup, league, player role,
defender and attacker species, shield availability, observed prior charged moves,
and rating when reliably known.

- Do not label a player forced to take damage at zero shields as a voluntary no-shield.
- Do not use the hidden identity of the incoming charged attack as a feature. It is
  revealed to the player **after** the shield choice, not beforehand.
- Do not infer the unseen second/third Pokémon or unrevealed charged moves.
- Observed backlines, move sightings, prior shield prompts, revealed opponents
  and charge histories must be real JSON arrays, not strings. Parsers reject
  scalar or malformed nested values rather than misreading their characters
  as multiple independently observed Pokémon or moves. Direct Python evidence
  records use immutable tuples after validation.
- Do not merge decisions across cups, leagues, source types, or player roles.
- Do not train and evaluate on separate decisions from the same battle.
- Exact duplicate shield event IDs are counted once, and contradictory records
  with the same identity are rejected by both direct model construction and
  held-out evaluation. This does **not** identify reuploads of the same battle
  under different source IDs; cross-uploader deduplication is still pending.
- The shield predictor and held-out evaluator reject non-integer or fewer-than-two
  battle-support thresholds rather than allowing caller overrides to remove
  minimum evidence checks. Real-world calibration requires substantially more
  evidence than this basic software-integrity floor.
- The current model is a **basic smoothed frequency estimator**, not a neural
  player simulator. It backs off from specific revealed-pair contexts to
  shield-count or source baseline contexts, and refuses to predict if too few
  distinct battles are available.

## Out-of-sample benchmark

`evaluate_temporally` splits by battle identity and chronology. It computes
Brier score and log loss on held-out decisions against a source-wide baseline.
Results must disclose train/test battle counts and fallback levels. A positive
score difference alone is not evidence of real-world generalization.

**Strict calendar-date boundaries:** Input events provide dates, not exact
timestamps. Whole battles from the same date must stay in the same partition,
and every evaluation date must be strictly later than every training date.
Otherwise same-day ordering of arbitrary IDs falsely resembles a forward
holdout. If all events occur on one date, shield/action/cast evaluation now
abstains with `no_strictly_later_holdout_date`. Different-date splits still
require sufficient distinct battles and independently permissioned evidence;
they do not fix creator overlap, repeated uploads or real-world sampling bias.

Future validation must add:
- held-out splits by player/creator and battle event to reduce duplicated-footage leakage;
- reliability diagrams and coverage/error by probability bin;
- opponent skill/rating and format stratification, with source inclusion bias;
- sensitivity to previously disclosed surprise moves and hidden move beliefs;
- contextual features based on legal turn/energy/shield states rather than only
  species and shields;
- measured performance against trivial baselines, deterministic PvPoke policies,
  and diverse adversarial policy models;
- evaluation over entire 3v3 battle outcomes, not isolated shield probabilities.

**Thresholds are not tuned on the test data.** Create a separate validation
window when actual data volume permits.

## Data provenance and why source origin matters

| Source type | Appropriate use | Inappropriate use |
| --- | --- | --- |
| Explicitly reviewed human battle recording | Extract observed actions with timestamps and source evidence | Assume unseen team, shield thought process, hidden charge identity |
| Owner recollection/CSV | Identify possible meta patterns and retrieve relevant footage | Treat recollection as frame-level truth or quantitative shield training |
| Tournament footage | Understand high-skill visible decisions and deliberate team structures | Extrapolate tournament S6P3 directly to blind GBL 3v3 |
| Crowdsourced GBL logs | Scoped empirical meta candidates with bias-aware estimation | Assert a population-wide unbiased usage distribution |
| PvPoke Training Battle analysis | Generate candidate hypotheses and stress-test policies | Treat mixed player/bot simulator samples as pure human GBL telemetry |

PvPoke's own Training Battle analysis webpage describes sampling from both
players and bots on Elite/Champion training settings, and the currently found
public Open GL analysis snapshot is dated August 26, 2026. Treat its results as
simulation/training-derived historical evidence, NOT current live-human GBL
opponent action frequencies.

Useful sources:
- https://pvpoke.com/train/analysis/
- https://github.com/pvpoke/pvpoke/blob/master/src/data/training/analysis/all/1500.json

No permissioned, comprehensive public real-human action dataset has yet been
verified or connected to Countercurrent.

## Examples

Convert reviewed owner CSV to a *self-reported* observation file:

```bash
python -m countercurrent.cli import-owner-log \
  --input GBL_BATTLE_LOG.csv \
  --cup "Mega Edition" \
  --format-id great-mega \
  --output observations/owner-great-mega.jsonl
```

This conversion preserves missing information and does not itself produce
shield-action training data.

With a properly reviewed shield-event JSONL:

```bash
python -m countercurrent.cli evaluate-shields \
  --input evidence/shields.jsonl --format-id great-mega \
  --league great --source-kind firsthand --role opponent \
  --as-of 2026-10-09 --rating-min 1900 --rating-max 2300
```

When evidence is missing, Countercurrent must return `insufficient_evidence`,
not made-up shield, bait or switch probabilities.

## Future component boundaries

`behavior/shield`, `behavior/charge_choice`, `behavior/switch_choice`,
`beliefs/hidden_team`, `optimizer/sequence_search`, `calibration/oos` are
planned conceptual modules; the implementation currently only covers the first
basic observed shield predictor. Accurate deception estimates must condition
on what opponents reasonably believe and on whether the surprising move has
already been revealed.


## Oracle action boundaries (October 2026)

Two experimental `run_battle` intent policies are categorically **not**
observational human decision models. `lethal` shields inspect an unrevealed
incoming charged move, and `catch` switching inspects the opponent's actual
throw choice. These cannot be used to assign human move-prediction accuracy,
human frequencies, or an ordinary ladder win rate. The solver now requires
explicit `allow_oracle_policies=True` to test these adversarial policies,
and labels every resulting `BattleRecord.oracle_assumptions` (including
incomplete records). Actual human shield/catch forecasts must use
past-only public information and independently held-out recordings.
