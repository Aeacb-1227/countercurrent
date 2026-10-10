# Auditable manual adjudication and held-out mechanics footage controls

**Status:** Local research tooling, not an independent evidence authentication
system, and not a validated 2026 game engine or team optimizer.

## Why both are necessary

The paired observation comparator identifies which of two declared reviewers'
claims about the same video disagree. It does **not** adjudicate a disputed
move, automatically intersect HP estimates, or prove video authenticity.
Separately, a future mechanics benchmark may reuse the exact same battle in
several clips, transcodes or different creators' posts: random train/test
splits at the JSON observation level would leak the same fight into both.

This milestone adds two independently usable Python 3.12 modules:

- `research_engine/reviewer_adjudication.py`: manual disposition audit
  bound to the unchanged input annotation bytes *after canonical JSON
  parsing*. No unrequested, invisible consensus is generated.
- `research_engine/heldout_evidence_audit.py`: fail-closed, conservative
  audit of source families, creator/uploader relationships, derivative media
  SHA256 links, chronological splits and future evaluation exposure.

Both tools accept **only local JSON files outside the Git checkout**, never
upload data, and keep all real-media / creator consent claims unverified.
Do not commit original recordings, annotation files, case metadata, account
inventory, or proprietary sources to this private or any public repository.

## 1. Resolve differences without overwriting source testimony

An optional pending-only checklist generator prints the exact SHA256
references for all detected differences without filling in video proof or
choosing either reviewer. It is read-only and starts every decision as
`unresolved`. Supply `--review-a`, `--review-b`,
`--prepare-unresolved-template`, `--reviewer-a`, `--reviewer-b`,
`--adjudicator-id` and `--adjudicated-on` to
`python -m reviewer_adjudication`. Save the output as a separate local
JSON file outside Git, inspect the actual video, edit the decisions, and
then run the audited adjudication command below. An unresolved template
does not certify any observations.

Run the existing paired-review CLI with `--review-a`, `--review-b`,
the two reviewers' declared IDs and a **fixed 250ms frame tolerance**.
It returns a canonical digest of each review and `unresolved_findings`.
This example is schematic: hashes and references must come from the actual
local review comparator, not placeholders.

~~~json
{
  "schema_version": 1,
  "case_id": "example-source-case",
  "adjudicated_on": "2026-10-10",
  "reviewer_a": "claimed-reviewer-a",
  "reviewer_b": "claimed-reviewer-b",
  "adjudicator_id": "separate-claimed-adjudicator",
  "frame_tolerance_ms": 250,
  "review_a_sha256": "64 lowercase hex digits from reviewer file",
  "review_b_sha256": "64 lowercase hex digits from reviewer file",
  "resolutions": [
    {
      "finding_sha256": "SHA256 of complete discrepancy object",
      "decision": "unresolved",
      "evidence_frame_time_ms": null,
      "reason": "The video frame does not support a reliable decision"
    }
  ]
}
~~~

The placeholders shown here are not valid SHA256 digests; they illustrate
where the **real calculated values** belong. For a real disposition,
`finding_sha256` is the canonical SHA256 of each full discrepancy object
from the paired-reconciliation report. The program requires exactly one
decision for **every** difference including tolerated timing offsets,
overlapping but nonidentical HP/energy ranges, direct conflicts and
unpaired observations; it refuses an incomplete or truncated list.

Valid decisions:

- `unresolved`: leave the disputed claim open.
- `exclude_as_unobservable`: record why the video cannot support it.
- `select_review_a` or `select_review_b`: manually prefer that **present**
  reviewer's original annotation, with a specific video frame time and a
  meaningful written explanation. A cast cannot be selected from the
  review that never annotated it.

A third, separately named claimed adjudicator records the decisions.
The code rejects a reviewer adjudicating their own claims, bound review
digests that no longer match, changed frame tolerance, invented dispute
digests, duplicate or omitted decisions, and decisions without adequate
frame/rationale. The code cannot verify that a described person actually
reviewed that frame or was independent. **It never creates an agreed
observation file, rewrites either input, changes an experimental trace,
or declares mechanics parity.**

Run (from `research_engine/`):

~~~bash
python -m reviewer_adjudication \
  --review-a /private/review-a.json \
  --review-b /private/review-b.json \
  --adjudication /private/decisions.json \
  --media-file /private/original-video.mp4
~~~

`--media-file` is optional; it hashes the local video and checks the
original review's declared digest, but cannot authenticate legal usage,
authorship, independence or footage origin.

## 2. Prevent shared-source and post-hoc tuning leakage

Create an **explicit** local case inventory before evaluating the holdout.
Do not assign cases by randomly sampling individual observations. All
identities are caller-declared and treated as unverified, not proof that two
similarly named cases came from different actual battles.

~~~json
{
  "schema_version": 1,
  "cases": [
    {
      "case_id": "synthetic-example-train",
      "observed_date": "2026-09-01",
      "split": "training",
      "source_kind": "synthetic",
      "rights_claim": "synthetic_test",
      "original_recording_id": "test-battle-1",
      "original_media_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "media_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "creator_id": "simulator-creator-one",
      "uploader_id": "simulator-uploader-one",
      "source_reference": "test-only-one",
      "parent_media_sha256s": [],
      "used_for_mechanics_tuning": true
    },
    {
      "case_id": "synthetic-example-holdout",
      "observed_date": "2026-10-01",
      "split": "holdout",
      "source_kind": "synthetic",
      "rights_claim": "synthetic_test",
      "original_recording_id": "test-battle-2",
      "original_media_sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
      "media_sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
      "creator_id": "simulator-creator-two",
      "uploader_id": "simulator-uploader-two",
      "source_reference": "test-only-two",
      "parent_media_sha256s": [],
      "used_for_mechanics_tuning": false
    }
  ]
}
~~~

**These are invented synthetic test identities and dummy hashes; they
are not evidence from live gameplay.**

The checker conservatively links the following into transitive source
families: the same original recording ID, original bytes SHA256, clip
bytes SHA256, declared parent bytes SHA256, creator, uploader, or source
reference. All members of a connected family must remain in **one**
split. This conservatively forbids reusing the same creator across split
boundaries, even for genuinely distinct games, until the study defines
and justifies less restrictive leakage controls.

The three allowed partitions are `training`, optional `validation`,
and `holdout`. At least one training and one holdout case are required.
**Every** training date must precede **every** validation date (when
present), which must precede **every** holdout date. Same-day guessing
is forbidden. Any holdout case already exposed during mechanics tuning
is rejected; duplicate case IDs and contradictory raw hashes for one
claimed original ID also trigger rejection.

~~~bash
python -m heldout_evidence_audit --manifest /private/splits.json
~~~

Exit 0 means **only** that no leak was found in the *declared fields*;
exit 2 means the partition is rejected, with specific diagnostic
findings. Real-human and synthetic samples both receive the same
structural checks, but synthetic data cannot validate real-game
mechanics. No successful partition alone establishes authenticated
consent, correctly attributed original media, no undeclared near-copies,
that the heldout set was never used for model decisions, or a measured
win-rate advantage. Those fields always remain explicitly false or
unknown.

## 3. Evidence and release gates still missing

Before comparing against real Niantic gameplay for acceptance:

1. Secure consent/licensing, stable original recordings and **independent**
   validation of identities, original source lineage and frame annotations.
2. Freeze the training, validation and future holdout source inventory and
   engine version **before inspecting the holdout**. Store immutable
   hashes and audit versioned changes; this CLI cannot enforce that
   process by itself.
3. Resolve review disagreements from original frames. Keep original
   reviews, conflict logs, adjudication notes and any manually curated
   new annotations versioned and separate. Never use optimizer output to
   decide what a reviewer was supposed to have seen.
4. Run negative controls, diverse cases covering 1–5-turn Fast Attacks,
   CMP, charge-vs-fast priority, forced and voluntary switches, special
   state changes, and 3v3 game terminal states.
5. Compare to separately implemented simulations and inspected live
   recordings; agreement of synthetic engines is not sufficient.

The source evidence and holdout checks are **preparatory gates** for
[issue #29](https://github.com/Aeacb-1227/countercurrent/issues/29),
not a declaration that #29 is complete. Human-policy/strategy accuracy
and full team optimization remain independently blocked by
[issue #33](https://github.com/Aeacb-1227/countercurrent/issues/33).
