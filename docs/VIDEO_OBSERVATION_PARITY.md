# Video-observation vs experimental full-team replay — milestone #29

**Current review:** this observation harness exists; independent source/annotation
acceptance remains open. Follow [CURRENT_PLAN](CURRENT_PLAN.md) and the
[objective-data assignment](OBJECTIVE_DATA_COMPLETION_HANDOFF.md). Preserve
unknown/ranged opponent state and real frame timestamps; never invent hidden
facts, recording rights or independent reviewer identities to satisfy a schema.

## Why we need a second comparator

Countercurrent's existing \`phase_trace_parity.compare_phase_traces\`
requires **complete internal state for all six Pokémon**. A real live
GO Battle League recording cannot normally reveal the opponent's
hidden bench, IVs, exact HP, unseen Charged Attacks or energy count.
Demanding an "independent full-state trace" from ordinary public footage
would encourage fabricated information.

This new \`research_engine/observational_parity.py\` is an evidence-first
bridge. Reviewers annotate **only what actually appears in the video**,
or explicitly mark ranges inferred from displayed information and counted
Fast Attacks. The comparator checks those facts against simulator
checkpoints. Unobserved fields remain unobserved.

This follows the official 2026 battle-resolution rules:
https://pokemongo.com/news/pvp-updates2026
- Fast Attack damage/energy resolve at end of each turn.
- Ordinary swaps resolve before damage and cost one turn.
- End-of-Charged-Attack and forced swaps cost zero turns.
- Charged effects resolve before Fast Attacks that finish during the
  Charged Attack sequence.

**The experimental simulator is not yet independently verified to
implement every one of those effects.** Our harness is designed to
find failures, not rationalize agreement.

## What can be annotated

A reviewed fixture records date, exact league/format, mechanical case,
declared video reference, declared raw-media SHA256, declared use rights
and two reviewer IDs for human footage, plus a chronology of observations
and the corresponding selected *experimental* checkpoint.

Observation types:

| Kind | Evidence allowed | Compare against |
| --- | --- | --- |
| \`active_species\` | Direct visible Pokémon | Active simulated species ID |
| \`public_shields\` | On-screen public shield count | Shared side shield count |
| \`active_hp_range\` | A *range* estimated from an HP bar | Active HP within bounds |
| \`energy_range\` (side a) | Bar estimate or counted Fast Attacks | Own energy within bounds |
| \`energy_range\` (side b) | Explicitly **inferred** from Fast Attack counting | Opponent energy within bounds |
| `revealed_fast_move` | Directly observed attack start | Recorded Fast Attack start at `after_fast_resolution`, not merely an equipped move |
| `revealed_charged_move` | Directly observed Charged Attack | Actual resolved cast at `after_charged`, not merely an equipped move |

Side **a** is always the player's recording viewpoint; side **b** is
the opposing trainer. Hidden opponent energy is never accepted as
\`direct_frame\`. Bench Pokémon, exact IVs, hidden moves, unrevealed
energy and guessed win rates are not valid observation kinds.

**Move-use evidence is mandatory for both revealed-move dimensions.** An
equipped attack is not proof it was used. Pass a separate
`action_uses={(checkpoint_index, side, kind): exact_move_id}` mapping to
`compare_video_observations`. Without the corresponding recorded action,
the observed move fails as `executed_move_not_proven_at_checkpoint`.
Resolved Charged Attacks must be tied to `after_charged`, and Fast Attack
starts to `after_fast_resolution`. The recorded-action scheduler emits
these checkpoint-bound events through its `action_observer`. Casts
canceled by a prior CMP knockout are never emitted. User-supplied events
are still not independently authenticated live-game evidence.

Manual alignment to a checkpoint ordinal, PvP turn and phase **is a
reviewer assertion**. The comparator detects mismatched ordinals, turns,
phases, source move identities and provided ranges; it does not
authenticate the footage or prove that the chosen phase is correctly
aligned in real time.

### Format

Create a local JSON file **outside** the Git repository:

~~~json
{
  "schema_version": 1,
  "case_id": "private-session-battle-001",
  "mechanic_case": "post_charge_zero_turn_swap",
  "observed_date": "2026-10-10",
  "format_id": "great-mega",
  "source": {
    "kind": "human_gbl_recording",
    "reference": "my-offline-video-file-001",
    "media_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "permission_scope": "private_owner_consent",
    "reviewer_ids": ["independent-reviewer-one", "independent-reviewer-two"],
    "review_status": "annotated_claim_unverified"
  },
  "observations": [
    {
      "checkpoint_index": 0,
      "turn": 0,
      "phase": "ready",
      "frame_time_ms": 3500,
      "side": "a",
      "kind": "active_species",
      "value": "cradily",
      "basis": "direct_frame"
    }
  ]
}
~~~

This is a **schema illustration**, not real reviewed footage. The
64-digit media digest shown above is an example placeholder and should
be replaced by the actual local video file SHA256; a caller-supplied
digest is **not cryptographic proof of reviewer identity or consent**.

An experimental \`capture_phase\` trace is a separate local JSON array,
as described in [PHASE_TRACE_PARITY](PHASE_TRACE_PARITY.md).

~~~bash
cd research_engine
python -m observational_parity \
  --evidence /private/local-annotated-video.json \
  --trace /private/local-engine-phase-trace.json \
  --media-file /private/actual-original-video.mp4
~~~

For a fixture that annotates a **move actually used**, provide a local
checkpoint-bound companion file (no changes to the video evidence schema):

~~~json
{
  "schema_version": 1,
  "events": [
    {"checkpoint_index": 1, "side": "a",
     "kind": "revealed_charged_move", "move_id": "CHARGE_MOVE_ID"}
  ]
}
~~~

This is a **synthetic illustration**, not a documented live attack.
The index must refer to an emitted `after_charged` checkpoint;
`revealed_fast_move` must refer to `after_fast_resolution`. Exact
executed events can be exported from the existing
`recorded_action_replay.run_recorded_actions` `action_observer` callback,
then reviewed before use. Do not infer use from equipped moves or unknown
turns. The CLI accepts it separately:

~~~bash
python -m observational_parity --evidence /private/annotations.json \
  --trace /private/replayed-phases.json \
  --action-events /private/recorded-move-events.json
~~~

Without `--action-events`, direct move-use observations cannot pass
merely because an attack appears in a Pokémon's legal moveset. The
manifest parser rejects duplicates, malformed indices, fabricated
dimensions and non-local file paths. It does not authenticate declared
actions or prove real-game mechanics parity.

All paths must be regular files outside the checkout. The CLI only
**reads**, never uploads, caches or rewrites recordings and annotations.
The optional `--media-file` checks the **local media bytes SHA256**
against the submitted evidence digest and rejects a mismatch. The file
is processed in a streaming hash, never sent anywhere. Omit that argument
if the media isn't held locally; in that case the digest remains an
unchecked claim. Even a matching digest authenticates bytes only,
**not** player identity, reviewer independence, consent or live-game
mechanical parity.
The output includes matched/failed counts by visible observation kind,
source frame times and exact mismatched values. It always contains
\`independently_certified_real_game_parity=false\`,
\`whole_three_vs_three_state_compared=false\` and
\`eligible_for_strategic_ranking=false\`.

A synthetic test that matches all its fake observations demonstrates
only that comparison plumbing works. A claimant who writes
\`"kind": "human_gbl_recording"\` is not authenticated by this library:
even two declared reviewer IDs are just text. The system **never**
upgrades that claim to independent acceptance.

## Two-reviewer disagreement gate (now implemented)

`python -m reviewer_reconciliation` accepts two independently prepared
manifests using **this same evidence schema**, checks that they claim
the same original recording, and reports exact agreements, frame-tolerated
agreements, incompatible facts, overlapping-but-different HP/energy
estimates, and observations supplied by only one reviewer. No consensus
manifest is auto-generated and no matching report authenticates reviewer
identities. Optionally both reviewers are tested separately against the
same experimental trace and executed-move companion manifest, without
changing this comparator. See
[PAIRED_REVIEWER_VALIDATION](PAIRED_REVIEWER_VALIDATION.md).

## Acceptance matrix and meaningful negatives

The pure \`mechanics_coverage_ledger\` lays out fifteen unresolved
mechanics families, with distinct statuses for no cases, synthetic or
external-simulator-only cases, and human-labeled but unverified cases:

- 1–5-turn Fast Attacks (five separate families)
- CMP
- shield + stat stage timing
- zero-turn post-Charged-Attack switch
- forced swap
- charge vs Fast Attack KO
- Fast Attack leak
- Fast Attack sneak
- ordinary quick swap/catch
- full three-versus-three battle
- exceptional form state

The ledger **will never** self-certify complete parity based on these
reports. That requires an independent external authenticity/annotation
review process, validated initial states and separate test acceptance
thresholds. Positive control checks alone are insufficient; a useful
case must also include deliberately mismatched HP/energy/turn/switch
negative controls that the comparator reliably detects.

Regression tests include:
- Genuine six-member synthetic trace snapshots connected to observed
  species, shields, HP ranges and revealed moves.
- A wrong post-charge swap target causing a named observed mismatch.
- Wrong turn/phase alignment and missing checkpoints causing failure.
- HP ranges measured from displays rather than invented exact values.
- Rejection of claimed direct visibility of opponent energy/hidden bench.
- No certification when a **synthetic** trace is falsely labeled "human".
- Strict chronology, no incompatible source permissions or bogus digest.
- Safe, read-only outside-repository file inputs.

## Next steps requiring external evidence

1. Obtain **permissioned, dated real footage** showing enough turns and
   both players' relevant public actions for a targeted mechanics case.
   Ideally use two independent reviewers and record annotation disagreements.
2. Supply source-backed initial team/build states as separate verified
   assumptions. For opponent-hidden IV/energy/bench, do not impute unique
   values—enumerate plausible states or compare only observable ranges.
3. Match the video to a reproducible explicit-action engine run. The
   `recorded_action_replay` module **now** accepts complete explicit turn
   actions and sends checkpoint-bound executed move uses to this
   comparator; its actual rule fidelity is still unverified.
4. Run the observation comparator for each case, review **mismatches**,
   adjust the simulator and rerun old regression controls.
5. Add source-backed cases to the matrix, an independent reviewer audit,
   and held-out observational validation. Only after **all** required
   2026 mechanic pathways are validated should the strategy-ranking gate
   be reconsidered (and human-opponent model validation remains separate).

This milestone is a necessary **real-world observational acceptance
interface**, not a claim of already completed real-world validation.
No user roster or previously recorded battles have been imported.
