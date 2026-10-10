# Paired reviewer reconciliation for real-video parity evidence

**Status:** Implemented *local comparison workflow*, not independently authenticated
reviewers, not verified footage, not 2026 game mechanics parity, and not a
team-ranking feature.

## Why this is necessary

A single person's selected screenshot times, phase alignments, attack labels
and HP-bar estimates can agree with an experimental simulator for the wrong
reasons. The existing `observational_parity.py` validates one declared
observation manifest against an engine phase trace. It does not detect two
reviewers who disagree about what appears in the SAME underlying video.

`research_engine/reviewer_reconciliation.py` now compares two separately
prepared manifests using the existing [video observation schema]
(VIDEO_OBSERVATION_PARITY.md). It never constructs an artificial "consensus"
manifest or pretends the identity/consent declarations are authenticated.

## Private review procedure

1. Obtain a recording with actual review/use permission. Keep the original
   media file and annotations **outside the repository**; do not upload them
   to CI or public GitHub issues.
2. Two human reviewers should label observations **separately**, without
   sharing a proposed simulator outcome or other reviewer's annotations.
   Each creates a standalone `schema_version: 1` evidence JSON manifest.
   They must use the same case/date/format/source reference/media SHA256
   and explicitly declared distinct reviewer identities. The program
   checks the declarations; it cannot prove the people are independent.
3. Annotate only visible species/shields/moves and labeled HP/energy ranges.
   Enter explicit checkpoint, PvP turn, phase and video frame milliseconds;
   hidden opponent energy remains a counted-action estimate, never a
   supposedly directly visible exact value.
4. Check the two annotation files for conflicts **before** changing the
   simulator. Checkpoint/turn/phase/side/kind form an exact observation key;
   different checkpoint interpretations are reported as unpaired rather
   than shifted or quietly guessed. Compare frame times within an
   explicitly configured tolerance (default 250 ms).
5. Reconcile conflicts by returning to the footage. Preserve the original
   files, their canonical annotation digests and explicit notes about every
   disagreement. Do **not** mechanically replace two partially overlapping
   HP ranges with an unsupported narrower value.
6. Only then optionally compare **each** original reviewer manifest to the
   same recorded-action experimental phase trace, with an accompanying
   recorded **actually used** move-event manifest. Both individually matching
   is necessary but not sufficient for independent real-game parity.
7. Supply multiple mechanic cases plus deliberate negative controls and
   independent historical holdouts before revisiting acceptance issue #29.

## Local-only command

Run from `research_engine/`, with explicit private paths:

~~~bash
python -m reviewer_reconciliation \
  --review-a /private/reviewer-a-observations.json \
  --review-b /private/reviewer-b-observations.json \
  --reviewer-a "reviewer-a" --reviewer-b "reviewer-b" \
  --frame-tolerance-ms 250 \
  --trace /private/experimental-phase-trace.json \
  --action-events /private/actually-executed-moves.json \
  --media-file /private/original-recording.mp4
~~~

`--trace`, `--action-events` and `--media-file` are optional, but
action events require a trace. The CLI only reads files, and requires
regular, nonsymlink inputs outside the repository. The `--media-file`
argument verifies the actual bytes against the *declared* recording
SHA256 locally; byte equality cannot authenticate provenance, consent,
human identities or reviewer independence.

No new annotation schema or private collection model is introduced.
Use `docs/VIDEO_OBSERVATION_PARITY.md` for both evidence JSON files and
the optional local action-events companion.

## What the report distinguishes

- **Exact agreement:** identical values, basis and video frame time.
- **Same value within tolerance:** identical visible fact, permissible
  explicitly reported frame time offset.
- **Compatible but different HP/energy ranges:** review difference requiring
  human adjudication; no auto-intersection or false precision.
- **Conflict:** incompatible visible species/moves/shields, disjoint
  HP/energy ranges, conflicting evidence basis, or excessive frame drift.
- **Unpaired:** one reviewer provided an observation that the other did not,
  including different checkpoint/phase alignment.
- **Experimental trace check (optional):** each original review is
  independently compared against the SAME trace and action-use events;
  an equipped move without a witnessed execution still fails.

The output provides counts, bounded detailed differences, canonical
JSON-annotation digests and both reviewers' trace mismatches.
`both_claimed_reviews_consistent_with_experimental_trace_only=true`
requires zero conflicts, zero unpaired observations, zero unresolved
range differences, and both original annotation sets matching the trace.
Its truth is **not a probability, validation threshold, authenticated
agreement, or a certified real-game replay result.**

No source label or apparently perfect match can ever set
`reviewer_independence_authenticated`,
`independently_certified_real_game_parity`, or
`eligible_for_strategic_ranking` to true. Synthetic unit tests use
intentionally fake human-labeled metadata to ensure this cannot happen.
They do not supply genuine licensed footage.

## Manual adjudication and leakage prevention are now separate workflows

The [adjudication and heldout integrity gates](ADJUDICATION_AND_HOLDOUT_GATES.md)
add a strict third-reviewer disposition audit and a transitive recording
family / chronological split audit. They use existing paired-review
discrepancies, retain originals, and refuse to turn overlapping ranges or
declared reviewer identities into authenticated video facts. There is
still no automatically generated consensus annotation and no independent
proof of 2026 battle-mechanics parity.

## Incomplete real-world acceptance requirements

- Obtain and externally validate reviewed actual 2026 match footage,
  the right to use it, independently conducted annotations and repeatable
  timing/action schedules. The code does not perform identity verification,
  upload recordings or extract frames.
- Independently validate suspected mechanic discrepancies against Niantic
  gameplay, alternative simulators and diverse 1–5-turn, CMP, switch and
  exceptional-move cases, without silently shifting uncertain phases.
- Add explicit review-adjudication provenance and *held-out* case-level
  leakage checks before claiming meaningful out-of-sample parity metrics.
  The current pair validator deliberately returns **no merged annotations**.
- Human-opponent distributions and verified end-to-end team outcomes are
  separate [optimizer issue #33]
  (https://github.com/Aeacb-1227/countercurrent/issues/33).

See [mechanics issue #29]
(https://github.com/Aeacb-1227/countercurrent/issues/29).
