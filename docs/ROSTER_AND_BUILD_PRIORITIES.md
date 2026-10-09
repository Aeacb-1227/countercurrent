# Personal roster, move verification and objective build priorities

Countercurrent's optimization must be **roster-blind at discovery time**. Owned
Pokémon are not inherently better strategic candidates; a Pokémon that is not
listed in the owner's collection is **unknown**, not unowned.

The roster is an **optional downstream overlay**. It only becomes relevant
*after* a separate evidence-backed optimizer ranks candidate species, movesets
and team compositions.

## Import a prior ownership list, privately

The owner's prior `GBL_OWNED_ROSTER_FLAGS_V2.csv` is accepted directly,
including the `canonical_species_id`, `ownership_state`, form-unresolved
flags, and existing provenance notes. Countercurrent **does not** commit that
CSV or its generated private roster to GitHub.

```bash
python -m countercurrent.private_cli roster-import \
  --input /your/imports/GBL_OWNED_ROSTER_FLAGS_V2.csv \
  --output /your/private-data/roster.private.json
```

Fields omitted from your collection cannot be interpreted as negative. A
confirmed owned species with no specimen/move details remains "owned; moves
unverified", not "battle-ready".

### Add exact built Pokémon

Create a private JSONL file listing only actual owned specimens and verified
details. A single line example (illustrative, **not** a claim about a real CP
or IV spread):

```json
{"specimen_id":"example-melmetal-01","species_id":"melmetal","fast_move":"THUNDER_SHOCK","charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],"move_evidence":"user_confirmed","build_ready":true,"cp":1485}
```

```bash
python -m countercurrent.private_cli roster-add-specimens \
  --roster /your/private-data/roster.private.json \
  --input /your/imports/specimens.jsonl \
  --output /your/private-data/roster-v2.private.json
```

The script creates a new file rather than overwriting the old roster. This
supports gradual updates, including screenshot/video verification later.

Accepted move evidence levels:

| Label | Meaning |
| --- | --- |
| `unknown` | Moves are only reported or inferred, not confirmed. |
| `user_confirmed` | Owner explicitly checked the moves in-game. |
| `recording_verified` | Reviewer verified the equipped moves and linked a `source_ref`. |

The source file maps exact species/form IDs. For example, Galarian Corsola is
`corsola_galarian`, **not** `galarian_corsola` in the pinned dataset. Do
not guess regional forms; keep them unresolved until individually established.

### Audit exact and Elite moves

```bash
python -m countercurrent.private_cli roster-audit \
  --roster /your/private-data/roster-v2.private.json
```

The audit checks any **stated moves** against the pinned species learnset.
It highlights `eliteMoves` and `legacyMoves` flags separately. This never
assumes a Pokémon knows an Elite move simply because that move is present in
the Game Master, or that an Elite TM would currently teach the move.

An Elite move held on an actual specimen (e.g. Double Iron Bash on Melmetal)
is different from an *available Elite TM item*. Resource counts, available
TM acquisition methods, and move access should be separately verified when a
finalist is considered.

## Check build readiness without strategic ranking

**Strategic ranking is disabled.** Countercurrent is still validating complete
battle mechanics, observed human opponent policies, usage data and the
team-search evaluator. It is not permitted to assign Pokémon a strategic
rank, score, priority number or recommendation to invest resources.

What we *can* already do is inspect an **unranked collection of candidate
movesets**, without presuming any has greater competitive value than another.

Example input in `candidate-checks.jsonl` (hypothetical inspection, not
a recommendation):

```json
{"species_id":"cramorant","fast_move":"PECK","charged_moves":["FLY","DIVE"],"format_id":"great-mega","evidence_quality":"unverified","rules_verified":false}
```

```bash
python -m countercurrent.private_cli build-gaps \
  --roster /your/private-data/roster-v2.private.json \
  --candidates /your/private-data/candidate-checks.jsonl \
  --format-id great-mega \
  --output /your/private-data/readiness.private.json
```

This command is named `build-gaps` for continuity, but it is **not**
a build-priority engine. Its output is:
- `candidate_checks`: alphabetically ordered move access and ownership checks;
- `requires_attention`: cases where a ready build is not confirmed;
- `confirmed_ready`: moveset-and-CP-checked specimens, not a declaration of cup legality;
- `strategy_ranking_status: disabled_pending_validated_optimizer`.

Legacy files containing `objective_rank`, `strategic_rank` or a strategic
score are rejected instead of being silently displayed as validated results.

Relevant questions the readiness checklist *can* answer:
- Have you confirmed this specific Pokémon or form?
- Are its Elite/legacy moves actually reported equipped?
- Are existing moves different from the proposed inspection set?
- Do we need to check CP, dust, TMs, move legality or species availability?
- Are ownership and exact form still unresolved?

These are practical **verification tasks**, not advice to build or spend.
Unlisted Pokémon remain **unknown**, not unowned.

Only after the independent full-team optimizer is validated against real
matchups, complete 3v3 states and held-out human data should strategic
rankings or prioritized investments be switched on. Until then, even
hypothesis-grade candidates remain unranked.

## Privacy

Keep `roster.private.json`, roster screenshots, resources, specimen IDs, and
battle footage in **your own private storage outside the repository**. The
regular GitHub `main` branch should contain application code and permitted,
de-identified model results—not personal collection data by default.

This is an initial **CLI**, not yet a phone-friendly roster editor or automatic
screen-reading feature. It intentionally does not claim to import data from
your Pokémon GO account automatically.
