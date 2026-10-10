# Real-recording partial replay acceptance — experimental infrastructure

## What is now implemented

\`research_engine/replay_evidence.py\` compares a **manually annotated, independently sourced observation fixture** with one experimental full-state 3v3 trace. It is designed around the fact that **ordinary Pokémon GO recordings do not display exact raw HP, energy, stat stages, or switch-clock ticks**. The source of each observation and its uncertainty must be explicit rather than fabricated.

The existing \`compare_phase_traces()\` remains useful for complete synthetic and external-simulator traces. **That is different from live game footage**: if a screen shows only shields and a Pokémon's name, all other internal state is unknown, not automatically equal to the simulator.

Each evidence fixture requires:
- A fixture ID, recording/reference ID, date of the event, reviewer and review date, format, declared permission basis, and a **declared** source kind
- One or more mechanic tags, selected from the currently reviewed set, such as CMP, charge priority, post-charge zero-turn swap, 1–5-turn fast timings and special-form transitions
- Explicit checkpoints with experimental **trace index, turn and phase** (the phase alignment is a *reviewer hypothesis*, not directly visible in Pokémon GO)
- One or more assertions per checkpoint, each with source footage time locator (\`0:00:01.250\`), state path, and evidence basis
- A raw observation \`basis="visible"\` **only** for shields, active team-slot mapping and currently active species identification. Exact source footage cannot directly assert 47 energy or +2 Defense stages
- Any numerical HP, energy, stage or cooldown reconstruction labeled \`basis="derived"\`, with the actual extraction method and **lower and upper uncertainty bounds**

A successful comparison means **only** that the explicitly supplied assertions match the submitted experimental trace. It never establishes recording authenticity, viewing permission, full-state parity, a player win rate, or a reliable strategic ranking.

## Local use

Example **hypothetical** recording-derived fixture, using first checkpoint from a locally prepared trace:

~~~json
{
  "schema_version": 1,
  "fixture_id": "example-private-reviewed-001",
  "provenance": {
    "source_kind": "reviewed_real_game_recording",
    "source_ref": "owner-controlled-private-recording-001",
    "recorded_date": "2026-10-10",
    "reviewed_date": "2026-10-10",
    "format_id": "great-mega",
    "reviewer_alias": "local-reviewer",
    "rights_basis": "self_recorded"
  },
  "mechanic_tags": ["shield_priority"],
  "checkpoints": [
    {
      "trace_index": 0,
      "turn": 0,
      "phase": "ready",
      "observations": [
        {
          "path": "a.shields",
          "basis": "visible",
          "locator": "0:00:01.000",
          "expected": 2
        },
        {
          "path": "a.members[0].energy",
          "basis": "derived",
          "locator": "0:00:01.000",
          "method": "manually counted fully resolved Fast Attacks from known initial energy",
          "lower": 0,
          "upper": 10
        }
      ]
    }
  ]
}
~~~

**This example is not a real certified recording.** It illustrates input shape and does not assert any actual battle occurred with these state values.

To obtain a model trace, instrument an explicit test battle with the existing \`run_battle(phase_observer=...)\` and serialize all captured \`capture_phase(...)\` checkpoints as JSON. Preserve the source revision, team/IV/moveset assumptions and model policy separately. Inputs must be local JSON files **outside the git checkout**:

~~~bash
cd research_engine
python -m replay_evidence \
  --fixture /your/private/reviewed-evidence.json \
  --trace /your/private/experimental-trace.json
~~~

The output identifies the exact field, trace checkpoint and source footage locator for any discrepancy; both fixture and trace content get SHA256 fingerprints. It does **not** upload the recording or its contents.

## Validation protocol: what remains to be done

1. Record or obtain **licensed and permissioned** October 2026 real battles covering full 3v3, rather than just isolated 1v1 mechanics.
2. Have an independent reviewer document which public facts are directly seen versus derived, with timestamped evidence and explicit uncertainty for estimated energy/HP.
3. Reconstruct known team moves, IV assumptions and starting conditions; mark unobserved IVs and opponent moves as **unknown** instead of confidently assigning PvPoke reference defaults.
4. Align each evidence point to experimental resolution phases, documenting alignment uncertainties. Use *negative controls*, such as intentionally incorrect shield totals, that **must** generate mismatches.
5. Add cases for simultaneous CMP, shield/buff/fast priority, all 1–5-turn Fast Attacks, charge-vs-fast KO, regular/forced/post-charge swaps, and exceptional forms.
6. Compare independently reviewed test recordings against the engine **and** against external simulator implementations. Their common PvPoke ancestry means simulator agreement cannot be treated as independent game proof.
7. Specify acceptance thresholds and independent reviewer signoff **before** evaluating a held-out group of recordings. Keep strategic rankings disabled until both the mechanics and human-decision models pass their separate gates.

See [issue #29](https://github.com/Aeacb-1227/countercurrent/issues/29) for complete 2026 mechanics parity and [issue #33](https://github.com/Aeacb-1227/countercurrent/issues/33) for human-policy and team-optimization validation.

## Important honesty and privacy safeguards

- \`source_kind="reviewed_real_game_recording"\` is supplied by the author and **not independently authenticated by the code**. It never sets \`independently_certified_2026_game_parity\` to true.
- A non-active Pokémon cannot be claimed directly visible in a selected frame. Prior revealed members belong to a separate decision-time information set, not an invented simultaneously visible lineup.
- No previous account ownership, personal battle history, private files, source rankings or simulated human observations are automatically imported.
- A one-field passing fixture must **never** count as evidence that the entire team battle was reproduced accurately.
- Programmatic exact raw game telemetry or automatic Pokémon GO client interception is neither available nor claimed here.
- Private footage should remain local unless the owner explicitly grants use and appropriate rights are verified.

This closes a *data ingestion and mismatch reporting subtask*, **not** the parent full-game parity acceptance blocker.
