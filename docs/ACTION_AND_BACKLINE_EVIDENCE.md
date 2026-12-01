# Action and hidden-team prediction research

This stage extends Countercurrent's *empirical evidence*, not its theoretical simulator. It measures real-world choices only where the relevant alternatives were mechanically available and the evidence can be traced back to a recorded event.

## 1. Decisions eligible for training

Two types of opportunity can currently be recorded:

- **charge_timing:** `throw` vs `hold`; both require that at least one charged attack was demonstrably affordable at the decision point. Evidence must support `charged_attack_ready_by_move_count`.
- **switch_timing:** `switch` vs `stay`; both require an unlocked switch timer and a living reserve Pokémon. Evidence must support `timer_unlocked_and_bench_available`.

A player tapping a fast move while energy is unknown is **not evidence of choosing to hold**. A player continuing to fight while switch-locked is **not evidence of choosing to stay**. The observer must supply a traceable `evidence_ref` (e.g. `battle123.mp4#00:38.5`). These proof labels are assertions that should be audited against footage; they aren't verified automatically by the schema.

Example JSONL action (hypothetical annotation, not a real battle):

```json
{"source":"reviewed-video-source","battle_id":"demo-001","event_id":"charge-01","date":"2026-10-09","format_id":"great-mega","league":"great","source_kind":"firsthand","role":"opponent","kind":"charge_timing","actor_species":"melmetal","opposing_species":"cramorant","action":"hold","eligibility_proof":"charged_attack_ready_by_move_count","actor_shields":1,"opposing_shields":2,"evidence_ref":"demo-001.mp4#00:40","rating":2050,"publicly_revealed_opponent":[]}
```

The record must not contain the player's unrevealed Pokémon or the incoming attack's hidden identity as predictive features.

### Evaluate future decisions

```bash
python -m countercurrent.cli evaluate-actions \
  --input evidence/charge-opportunities.jsonl \
  --kind charge_timing --format-id great-mega --league great \
  --source-kind firsthand --role opponent --as-of 2026-10-09
```

Switch behavior uses `--kind switch_timing` and the same evidence structure. The evaluator:

1. Filters a single format/league/source-kind/role/decision type.
2. Deduplicates and rejects conflicting labels.
3. Splits training from evaluation by **entire battle** and chronology.
4. Gives each battle equal total evaluation weight, even if it contains many events.
5. Compares a smoothed conditional baseline against a simple source baseline using held-out Brier and log loss.
6. Returns `insufficient_evidence` if there are too few battles or it must abstain.

The action and observed-cast models require support gates expressed as integers
of **at least two distinct battles**, including caller-supplied training and
held-out evaluation minimums. Boolean, fractional, zero, negative, or otherwise
invalid overrides are rejected instead of silently weakening these guards.
These are software-integrity minimums, **not** sufficient sample sizes for
real-world calibration; the stricter default gates and independent evidence
requirements still apply.

No field accuracy is established by unit tests built from synthetic examples.

### Not yet modeled

- Which of two charged moves a player chooses, including conscious nuke/bait decisions.
- The identity of a Pokémon selected on switching.
- Fine-grained frame timing, pending fast attack registration, or actual energy if not recorded.
- Conditional belief updates about your unrevealed moveset.
- Player-identifiable behavior, calibrated skill conditioning or probability distributions validated on real matches.

These need actual traceable event data, careful move/turn accounting, and source policies.

## 2. Hidden-team observations

`observed-backlines` uses the existing team-observation JSONL; never guessed complete teams. It can condition on a given lead and optional *positively revealed* backline members.

```bash
python -m countercurrent.cli observed-backlines \
  --input evidence/teams.jsonl \
  --format-id great-mega --league great \
  --source-kind firsthand --lead morpeko \
  --as-of 2026-10-09 --rating-min 1900 --rating-max 2300
```

After seeing one backliner, pass e.g. `--revealed altaria`. Use identifiers consistently and resolve forms before interpreting results; the current module does not automatically normalize display names from historical self-report logs.

It reports:
- **battles_with_lead**: relevant, positively observed leads;
- **positive_reveal_matches**: cases where all specified revealed members were actually seen;
- **complete_backlines** and **censored_matched_backlines**: information quality;
- **partial_cases_excluded_as_unknown**: incomplete cases with enough unobserved slots to contain all the requested but not-yet-seen Pokémon; these remain uncertain;
- **observations_incompatible_with_reveal**: observed members leave too few unobserved slots for the full requested reveal (includes completely revealed contradictions). These are logically excluded from the *query*, not evidence of a population-wide absence;
- **candidate_cooccurrences**: observed unordered pairs only, with descriptive identification bounds that are *not* calibrated win probabilities or posterior odds. Each candidate has its own `compatible_censored_battles` and `incompatible_censored_battles`: only a partial observation whose *already seen* members can fit the proposed complete pair contributes to that pair's upper bound. A third, incompatible observed member cannot be wished away as an unknown slot, while entirely unseen slots remain uncertain.

The gate requires substantial counts and a sufficiently high complete-reveal fraction. **Even when it passes**, completing a battle and revealing a third Pokémon is a nonrandom event: team frequencies may be heavily affected by opponent surrender, alignment and battle duration. The apparent proportions of fully revealed teams are therefore not necessarily frequencies in matchmaking.

## 3. Which charged attack was actually thrown

The *observed cast* experiment differs from charge timing:

- It records the charged move **after** the game reveals it.
- The predictor receives a separate `CastContext` object containing only public information available beforehand, with no `cast_move` label.
- It compares those recorded casts to the species' source-declared charged move pool. Unknown or exceptional attacks are rejected until mechanics verification catches up.
- **Equipped-slot consistency:** Each observed cast history and the combined
  positive casts for the same source/battle/side/species must fit at most
  two ordinary equipped Charged Attacks. Three distinct moves can all exist
  in a species' source learnset without being simultaneously legal on one
  specimen. Such contradictory footage labels fail before fitting/evaluation.
  Super Max extra/third Charged Attacks require a separately verified schema,
  not an exception silently guessed from ordinary evidence.
- When both ordinary moves are publicly revealed, the predictor and its
  held-out comparator normalize their probabilities over those two attacks.
  One revealed move leaves the other source moves possible.
- It counts multiple casts within one battle with total weight **one battle**, so spammed footage cannot dominate purely through more event rows.
- It abstains when too few independent battles exist and compares held-out log loss to a simple source baseline.

Example JSONL (hypothetical, not actual player data):

```json
{"source":"video-reviews","battle_id":"example-1","event_id":"cast-1","date":"2026-10-09","context":{"format_id":"great-mega","league":"great","source_kind":"firsthand","role":"opponent","actor_species":"cramorant","facing_species":"melmetal","actor_shields":1,"opposing_shields":1,"previously_revealed_casts":[]},"cast_move":"FLY","evidence_ref":"example.mp4#00:40","rating":2050}
```

```bash
python -m countercurrent.cli evaluate-casts \
  --input evidence/recorded-casts.jsonl \
  --species cramorant --format-id great-mega --league great \
  --source-kind firsthand --role opponent --as-of 2026-10-09
```

**Critical:** The output estimates the observed *mix of cast attacks* by that species in a filtered sample, **not** its actual equipped two-charge set, the likelihood of one attack being stored, the opponent's intentions, or a reliable bait probability. Teammates, shield pressure, earned energy and unobserved alternate moves can all distort simple cast frequencies.

## 4. What the next stage needs

Real decision recordings with reviewed action windows and reliable dates/rating bands. We should then test policy estimates on held-out recordings (separating uploaders and seasons), validate move/energy/turn mechanics against those same events, and only afterwards allow action predictions to influence team optimization.

**No data is fabricated or labeled live merely because code accepts the schema.**
