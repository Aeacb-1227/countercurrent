# Private recordings, external evidence, and personal roster

## Privacy contract

Countercurrent supports two **separate, explicitly permissioned evidence sources**:

1. **Your own GBL recordings** — treated as private footage. Not uploaded to
   GitHub, GitHub Actions, third-party model services, or community datasets by
   these commands. Stored locally outside the repository.
2. **External battle evidence** — stored only after the operator confirms a
   legitimate rights basis and records an HTTPS source URL and provenance type.
   Tournament footage, human GBL observations, and mixed human/bot training
   simulations **must not be silently combined**.

The private local vault is *not* a hosted recording platform, a real-time
video parser, or encrypted-at-rest storage. Use disk encryption for sensitive
recordings. A Git ignore rule is a precaution, not a guarantee against
someone force-adding private files. Never commit any personal video, roster
export, evidence index, or full private battle log.

The local default is
`~/.local/share/countercurrent-private/` (override with
`COUNTERCURRENT_VAULT`). Directory mode is 0700; files are 0600. The
software refuses to put the vault inside the Git checkout.

### Retention and removal

- Private recordings: **30 days by default**.
- Derived evidence: **365 days by default**.
- Licensed/permissioned external snapshots: **30 days by default**.
- Choose `--days N` per asset, or explicitly choose `--forever`.
- Expiry is recorded, but files are removed only when you invoke
  `vault-prune` (or a future separately configured cleanup job).
- `vault-delete` removes one local asset and its locally registered
  descendants. You can also delete individual derived assets.
- Deleting local files does **not** erase other downloads, backups,
  cloud sync, third-party archives, conversation attachments, Git history
  from accidental earlier commits, or securely overwrite flash storage.

No external platform or source receives your videos through these commands.

### Local evidence commands

```bash
python -m countercurrent.personal_cli vault-add \
  --file /path/to/my-battle.mp4 --kind recording \
  --origin private_human --rights user_provided_with_rights --consent
python -m countercurrent.personal_cli vault-list
python -m countercurrent.personal_cli vault-delete --id ASSET_ID --confirm
python -m countercurrent.personal_cli vault-prune --confirm
```

Licensed external source example **only when redistribution/cache rights
are independently confirmed**:

```bash
python -m countercurrent.personal_cli vault-add \
  --file /path/to/permissioned-extract.jsonl --kind external \
  --origin human_community --rights source_license \
  --url https://example.org/appropriate-source --days 14 --consent
```

The vault stores exactly the supplied local file and metadata; it does
**not** fetch URLs, parse battle video, train on recordings automatically,
or independently check licenses. Such capabilities require later
implementation and user authorization.

## Roster design: discovering first, checking ownership second

**Unbiased competitive discovery:** the future optimizer evaluates all
game-eligible species/forms and candidate movesets independent of the
owner's inventory.

**Personal overlay after ranking:** `build_priorities` then overlays the
separate roster, preserving the original independent score and order:

- `ready_verified` — exact form and build confirmed, all requested moves
  explicitly attested for the particular specimen.
- `owned_needs_verification_or_build` — exact-form ownership confirmed but
  moves, built status, or specimen capabilities need more evidence.
- `acquisition_confirmed_missing` — the user **explicitly** marked that
  species/form as unowned.
- `verify_exact_form` — ownership of a form family is reported, but the
  precise eligible form is unresolved.
- `ownership_unknown` — not listed; do not call it unowned.

**No automatic priority penalties for unavailable, rare, or expensive
Pokémon.** Independent competitive value is recorded untouched.
Cost/readiness is a separate build-planning question, and every unknown
should remain visible. Scores must originate from a documented independent
candidate evaluator; the current unfinished team optimizer does **not**
yet generate trustworthy scores by itself.

### Import historical ownership

Countercurrent can import your already compiled
`GBL_OWNED_ROSTER_FLAGS_V2.csv`, preserving exact IDs and ambiguous
regional/form flags. It does not invent IVs, built status, or moves:

```bash
python -m countercurrent.personal_cli roster-import \
  --csv /path/to/GBL_OWNED_ROSTER_FLAGS_V2.csv
python -m countercurrent.personal_cli roster-list
```

Roster defaults to the private vault directory. You can instead point
`--roster /outside/git/roster.json` at an existing private roster. The
historical flags represent *confirmed species ownership reports*, **not**
a comprehensive inventory of each physical duplicate specimen.

### Confirm an existing Pokémon and its Elite attack

Example for a Melmetal you have explicitly inspected in-game:

```bash
python -m countercurrent.personal_cli roster-set \
  --specimen-id my-melmetal-1 --species melmetal \
  --ownership owned_confirmed --build built_confirmed \
  --fast THUNDER_SHOCK \
  --charged DOUBLE_IRON_BASH --charged DYNAMIC_PUNCH \
  --confirmed-equipped THUNDER_SHOCK \
  --confirmed-equipped DOUBLE_IRON_BASH \
  --confirmed-equipped DYNAMIC_PUNCH \
  --evidence user_confirmed
python -m countercurrent.personal_cli roster-audit \
  --specimen-id my-melmetal-1
```

This reports whether your confirmed equipped moves appear in the pinned
PvPoke learnset and whether the source labels them Elite or legacy.
It does **not** magically verify the in-game screen: your confirmation is
user attestation unless we actually inspect the visual proof.

For screenshot/export evidence use
`--evidence in_game_screenshot --evidence-ref "private/file-id#frame"`.
The reference is required, but automatically verifying the screenshot
and current availability is **not yet implemented**.

You can mark an exact form as
`--ownership confirmed_unowned` only if you actually checked. Otherwise
leave it `unknown`; do not treat the historical roster as exhaustive.

To remove a single local entry:

```bash
python -m countercurrent.personal_cli roster-delete \
  --specimen-id my-melmetal-1 --confirm
```

### View build priorities *without roster bias*

When the future unbiased search produces a candidate-score JSON list:

```json
[
  {
    "species_id": "cramorant",
    "fast_move": "PECK",
    "charged_moves": ["FLY", "DIVE"],
    "competitive_score": 0.90,
    "evidence_ref": "example-only-independent-search",
    "score_kind": "research_hypothesis"
  }
]
```

The number above is **illustrative, not a measured win rate**.

```bash
python -m countercurrent.personal_cli wishlist \
  --candidates /path/to/independent-scored-candidates.json
```

The output is sorted solely by upstream competitive score. Owned/missing
statuses are added **afterward**. It highlights potential build projects,
moves needing confirmation, form questions, Elite access labels and ready
specimens without modifying the original ranking.

## Remaining work

- Real GUI/mobile-friendly personal roster manager.
- Permissioned cloud storage with per-recording controls and automatic
  removal; no cloud service is connected yet.
- Reliable video parsing, opponent action review, and evidence labeling.
- Independent move availability/Elite TM legality validation.
- Verified current-league team search producing meaningful independent
  scores and actual **priority builds** based on measured competitive impact,
  resources and account-specific access.
- Optional private encrypted backup and export with owner-managed keys.

This is a privacy-preserving research foundation, **not a finished
autonomous recording ingestion service or recommendation system**.
