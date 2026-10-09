# Local evidence, personal roster, and the strategic-ranking gate

## User-selected data policy

Use both private battle recordings and externally available battle evidence where
access and reuse are permitted. The user controls retention, analysis, model
training and export decisions for copies stored in Countercurrent's local vault.

**Current implementation:** local copy/metadata registry, explicit review and
training/export permission flags, expiration and cascading deletion.
There is **no recording/video parser, automatic GitHub sync, cloud vault or
external battle scraper** at this stage. The local registry is **not encrypted**.
Use an encrypted local disk and secure backups for sensitive recordings.

### Where data belongs

The GitHub repository contains general code, tests and public reference data.
**Do not push private recordings, personalized rosters, reviewed decisions, or
private vault metadata into GitHub**, even though this repo is private.
The local CLI requires private roster outputs and the vault to be outside the
source checkout. Git ignore patterns are a secondary safety measure, not
protection against all mistakes or explicit `git add -f` operations.

Personal recording copies default to 30 days; annotations and references to
90 days. New entries start **unreviewed**, with no training or export consent.
Marking an entry reviewed permits analysis only if analysis remains enabled.
Training and exporting require separate opt-in decisions; imported external
material also requires separately confirmed reuse rights.

The permission model follows parent-child links: disabling a recording
invalidates training and export permissions inherited by its derived
annotations. Purging an entry deletes its *vault-managed local copy* and all
registered descendants, and scrubs source labels and URLs from its registry.

**Limitations:** Deletion cannot erase an original video that remains elsewhere,
third-party copies, model artifacts created outside this vault, or copies
explicitly exported earlier. There is no automatic secure SSD erasure.
Retention expires when `vault-expire` is run: there is no background service
yet. Do not treat the mere existence of the vault as proof every analysis
program enforces it; the actual video ingestion/train pipeline must check
permissions before reading any registered evidence.

## Use local recording controls

After cloning Countercurrent locally with Python 3.12+, choose a vault outside
your repository, for example `$HOME/.countercurrent-vault`:

```bash
python -m countercurrent.private_cli vault-add \
  --vault "$HOME/.countercurrent-vault" \
  --input /path/to/my-gbl-recording.mp4 --kind personal_video \
  --provenance human_gbl
python -m countercurrent.private_cli vault-list \
  --vault "$HOME/.countercurrent-vault"
python -m countercurrent.private_cli vault-set \
  --vault "$HOME/.countercurrent-vault" --id RECORD_ID \
  --status reviewed --training deny --export deny
python -m countercurrent.private_cli vault-expire \
  --vault "$HOME/.countercurrent-vault" --yes
python -m countercurrent.private_cli vault-purge \
  --vault "$HOME/.countercurrent-vault" --id RECORD_ID --yes
```

External material can be registered as an HTTPS source reference (no download),
but must have confirmed source rights **before** training or export permissions
become effective.

## Personal roster and verified Elite/legacy moves

The user has an existing positive roster-flag CSV, with separately identified
regional/Shadow forms and unresolved form notes. **Don't invent negative
ownership**: a Pokémon omitted from the file is simply unknown. More than one
individual may be owned per species/form. Each specimen independently stores
its equipped fast move and 0–2 charged moves, confirmed-vs-unknown move evidence,
IVs, CP, built state, and Best Buddy status. Missing fields stay unknown.

```bash
python -m countercurrent.private_cli roster-import \
  --input /path/to/GBL_OWNED_ROSTER_FLAGS_V2.csv \
  --output "$HOME/private-countercurrent-roster.json"
python -m countercurrent.private_cli roster-add-specimen \
  --roster "$HOME/private-countercurrent-roster.json" \
  --species melmetal --id melmetal-dib \
  --fast THUNDER_SHOCK --charged DOUBLE_IRON_BASH \
  --charged DYNAMIC_PUNCH --evidence user_confirmed \
  --built yes --output "$HOME/private-countercurrent-roster-v2.json"
python -m countercurrent.private_cli roster-audit \
  --roster "$HOME/private-countercurrent-roster-v2.json"
```

The last example records an **owner claim**, not automatic video verification.
PvPoke marking DOUBLE_IRON_BASH as an Elite move is different from the owner
having it on the exact selected specimen. When a move is equipped and
owner-confirmed, no speculative Elite TM requirement is assigned.

The tool does not currently track reliable current TM quantities, acquisition
path or dust/candy costs, nor does a source Elite flag establish a way to obtain
the move today.

## No strategic ranks or build priorities yet

The full-team simulator and optimizer are **not finished or independently
validated**. Therefore Countercurrent **must not** publish ranked Pokémon,
ranked teams, objective scores, or a numbered build-priority list based on
unverified performance.

There is a useful intermediate feature: **unranked moveset inspection**.

```json
{"species_id":"cramorant","fast_move":"PECK","charged_moves":["DIVE","FLY"],"format_id":"great-mega"}
{"species_id":"melmetal","fast_move":"THUNDER_SHOCK","charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],"format_id":"great-mega"}
```

Save those two lines as `unranked-sets.jsonl` (these are examples, not advice),
then inspect the local roster against them:

```bash
python -m countercurrent.private_cli inspect-movesets \
  --roster "$HOME/private-countercurrent-roster-v2.json" \
  --candidates unranked-sets.jsonl --format-id great-mega
```

The output lists checks **alphabetically**, with ownership, equipped/unknown
moves, Elite source flags and missing verification tasks. It explicitly sets
`ranking_available=false`, `strategic_rankings=[]`, and
`build_priorities=[]`. Any input that includes a ranking or a score is
rejected. The roster **cannot bias an objective rank that doesn't exist**.

### Later strategic/build priority acceptance gate

Only after full 3v3 battle-state parity, active rules/legality checks,
representative meta data, policy calibration, and out-of-sample optimizer
validation can the project create an independent strategic ranking. After
that ranking is frozen, local roster/resource information may annotate
feasibility and acquisition effort, without changing the underlying
strategic order. Source meta rankings alone are never sufficient.
