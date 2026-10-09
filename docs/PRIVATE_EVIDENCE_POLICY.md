# Private recordings and external battle evidence — data policy

Countercurrent uses **both** the owner's personal GBL recordings and
**permissioned** external battle evidence. The sources remain separately
labeled. The owner determines retention, ability to analyze, model-training
consent, and any export. Nothing in this branch uploads a recording, transmits
evidence to GitHub, scrapes a remote video, or transfers files to a training
provider.

## Storage defaults and boundaries

- Raw personal videos: **30 days**, local-only; can be changed per recording.
- External video copies: **30 days**, local-only; source rights must be
  reviewed independently before model training/export.
- Annotation records: **90 days** by default; require a parent source ID.
- External URL references: **90 days**; they are *metadata only* and this
  project does not download the referenced content.
- Imported files start `unreviewed` and **cannot be analyzed or trained on**
  until reviewed. Analysis is available once manually reviewed; **training and
  export remain denied** unless the owner explicitly opts in.
- Derived annotations inherit every restriction **and original source
  provenance classification** from their parent. Omitted/default
  `--provenance unknown` on an annotation inherits the root's source kind.
  A derived record cannot label mixed-human/bot or unknown footage as
  `human_gbl`; contradictory annotations (including previously stored ones)
  are denied analysis/training/export by the effective-permission gate and
  flagged by the integrity audit. Recording classification is not the
  annotation reviewer's confidence or extraction method; these require
  separate evidence fields. Disabling or deleting the recording removes
  descendant permissions, and purging deletes vault-managed derived files.
- There is **no automatic uploading** to GitHub or outside storage. Private
  files are ignored by the Git repository when common video or private names
  are used; additionally the vault refuses a path inside the repository.
- The local registry is regular JSON and bytes on disk (not encrypted by this
  code). Use encrypted storage/OS permissions for sensitive recordings.
- If you explicitly export evidence elsewhere, revoke or delete it from that
  destination separately. Purging local copies cannot reach raw chat uploads,
  external original files, backups, SSD snapshots, third-party public videos,
  or earlier exports.
- Automatic expiry purge is available as a command. **It is not yet scheduled
  continuously on the owner's computer**; schedule it locally if desired.
- Before an approved source or annotation is made available through the
  `require_access` gate, its local bytes and each file ancestor must still
  match the imported SHA-256 digest. A reviewed or opted-in record with
  missing/changed bytes is not usable. External URL references are metadata
  only; this cannot establish whether the remote video or owner is authentic.
- A **read-only** `vault-audit` command reports verified, changed,
  missing/unsafe, invalid ancestry, metadata-only and purged states by local
  opaque evidence ID. It does not open or download any external URLs and does
  not export private media. The digest check is not tamper-proof against an
  attacker able to modify both files and registry, or an actively racing
  malicious local process.

## Privacy model

An evidence entry has two independent classifications:

1. `kind`: `personal_video`, `external_video`, `annotation`, or
   `external_reference`;
2. `provenance`: `human_gbl`, `tournament`, `mixed_human_bot`,
   `self_report`, `unknown`.

`mixed_human_bot` may inform simulator experiments but **must not** silently
count toward verified human GBL policy frequencies. Opponent identities and
private unrelated notifications captured on screen should be redacted in future
frame-processing stages; current code does not yet perform redaction.

`allow_training` is consent for *the Countercurrent project*, not consent to
use the footage in any provider's unrelated training or to redistribute it.
External references must have separately confirmed rights before training
or export permission becomes effective.

### Commands (local computer)

Choose a vault **outside** the cloned Git repository, such as
`~/countercurrent-private/evidence`.

```bash
# Import a personal battle clip locally; review, training and export remain off.
python -m countercurrent.private_cli vault-add \
  --vault ~/countercurrent-private/evidence \
  --input ~/Videos/my-gbl-match.mp4 \
  --kind personal_video --provenance human_gbl

# List records and effective consent states.
python -m countercurrent.private_cli vault-list \
  --vault ~/countercurrent-private/evidence

# Audit stored video/annotation hashes and ancestor integrity without uploading.
python -m countercurrent.private_cli vault-audit \
  --vault ~/countercurrent-private/evidence

# The add command prints the record ID. Review it before granting analysis.
python -m countercurrent.private_cli vault-set \
  --vault ~/countercurrent-private/evidence --id YOUR_ID \
  --status reviewed

# Opt in to model training for that selected recording only.
python -m countercurrent.private_cli vault-set \
  --vault ~/countercurrent-private/evidence --id YOUR_ID \
  --training allow

# Revoke consent later; this also disables descendant permissions.
python -m countercurrent.private_cli vault-set \
  --vault ~/countercurrent-private/evidence --id YOUR_ID \
  --training deny

# Purge the local recording and derived annotations by ID.
python -m countercurrent.private_cli vault-purge \
  --vault ~/countercurrent-private/evidence --id YOUR_ID --yes

# Purge records past their selected expiration dates.
python -m countercurrent.private_cli vault-expire \
  --vault ~/countercurrent-private/evidence --yes
```

External references may be recorded without scraping or downloading:

```bash
python -m countercurrent.private_cli vault-add-reference \
  --vault ~/countercurrent-private/evidence \
  --url https://example.org/permitted-clip \
  --provenance human_gbl
```

Only the owner can confirm that a source is usable under its applicable terms
and privacy requirements. An open/public video is **not** automatically
license-permitted for redistribution or model training.

## Engineering next steps

1. Provide a user-friendly graphical vault manager and retention settings.
2. Build a reviewed, redacted video-to-event annotation pipeline; capture
   source time offsets, model confidence, legal decision opportunities and
   explicit unknowns. No automatic frame-level extraction exists yet.
3. Require the vault's *effective* consent and source rights on every data
   export and training call once such workflows exist. No trainer is connected
   now, so there is no uncontrolled training path in this release.
4. Detect cross-platform duplicate clips, uploader identity overlaps, and
   nonrepresentative source sampling before claiming population frequencies.
5. Connect a roster-overlay stage only after objective strategic team search.
   The owner's collection must never bias candidate species discovery.

The CLI implements the initial controls. It is not yet an Android app, a
hosted vault, an encrypted cloud sync, or a background recording service.
