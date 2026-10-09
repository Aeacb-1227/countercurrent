# Personal roster, move verification and objective build priorities

Countercurrent's optimization must be **roster-blind at discovery time**. Owned
Pokémon are not inherently better strategic candidates; a Pokémon that is not
listed in the owner's collection is **unknown**, not unowned.

The roster is an **optional downstream overlay**. It only becomes relevant
*after* a separate evidence-backed optimizer ranks candidate species, movesets
and team compositions.

## Begin with no owned Pokémon

The project must initialize to **zero confirmed ownership records**. Past
collection lists, Elite TM inventories, favorites and previous builds are not
loaded or treated as current facts.

```bash
python -m countercurrent.private_cli roster-init \
  --output /your/private-data/roster.private.json
```

This produces empty `flags` and `specimens` arrays; all exact species and
forms remain `ownership_unknown`. This roster is downstream of the independent
evaluation, not an optimizer input. Importing an older CSV remains technically
possible, but is **explicit opt-in only**, after review and fresh verification:

```bash
# Optional only when the owner approves a reviewed source:
python -m countercurrent.private_cli roster-import \
  --input /your/imports/reviewed-owner-list.csv \
  --output /your/private-data/reviewed-roster.private.json
```

Neither command uploads personal collection data to GitHub.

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

## Unranked moveset inspection — rankings are NOT available yet

The battle simulator and meta-aware team optimizer have not been independently
validated. Countercurrent therefore does **not** assign strategic ranks or
build-priority numbers. A hypothetical #1 or PvPoke position is not accepted as
a Countercurrent strategic ranking.

To compare current equipped moves against an unranked set you're researching,
prepare a JSONL file:

```json
{"species_id":"cramorant","fast_move":"PECK","charged_moves":["FLY","DIVE"],"format_id":"great-mega"}
```

```bash
python -m countercurrent.private_cli inspect-movesets \
  --roster /your/private-data/roster-v2.private.json \
  --candidates /your/private-data/unranked-sets.jsonl \
  --format-id great-mega \
  --output /your/private-data/readiness.private.json
```

Output is **alphabetical** and contains readiness checks, not rankings.
`ranking_available=false`, `strategic_rankings=[]`, and
`build_priorities=[]`. The parser rejects `rank`, `score`, and other
unexpected ranking fields.

Readiness statuses distinguish:
- A confirmed owned specimen with equipped moves vs still-unknown build status;
- Owned but differing or unverified moves (including possible Elite requirements);
- An unresolved exact regional, Shadow, or special form;
- **Unknown ownership — investigate rather than assuming missing**;
- Explicitly confirmed unavailable ownership (only when positively stated).

Eventually, priority builds will reflect evidence-backed, validated team
performance first, then a separate feasibility analysis based on the roster.
No ownership, scarcity or popularity field is allowed to influence the
initial strategic rankings once they exist.

## Privacy

Keep `roster.private.json`, roster screenshots, resources, specimen IDs, and
battle footage in **your own private storage outside the repository**. The
regular GitHub `main` branch should contain application code and permitted,
de-identified model results—not personal collection data by default.

This is an initial **CLI**, not yet a phone-friendly roster editor or automatic
screen-reading feature. It intentionally does not claim to import data from
your Pokémon GO account automatically.
