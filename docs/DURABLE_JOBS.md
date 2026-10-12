# Durable asynchronous job history and recovery

The local API now saves job inputs, dispatch kind, dependency hashes, progress,
cancellation state and completed results in `jobs.sqlite3` inside its explicit
private data directory. A restart retains access to completed and failed jobs.
The 12-job in-memory cache is only a working cache; evicted history remains on
disk until explicitly deleted. No historical roster, media or journal is imported.

The database is versioned and each saved record has a canonical payload checksum
and strict state/shape checks. Local raw rows with invalid checksums/schema are
isolated from listings with diagnostics, not deleted or repaired automatically.
A matching checksum is an integrity check, not authentication of battle evidence.
Storage stays outside Git with private file permissions.

## API operations

Existing authenticated `/api/jobs/<job_id>` polling still works. New operations:

| Operation | Behavior |
| --- | --- |
| `GET /api/jobs` | Saved history summaries, without copying full results or parent inputs into every listing; corrupt-row diagnostics included |
| `POST /api/job-resume` with `{"job_id": "..."}` | Create a new linked attempt from an interrupted/cancelled/failed job's exact saved operation; preserve the original attempt |
| `POST /api/cancel` | Persist cancellation, cancel a queued future where possible, or signal a running engine; completed cache cells remain |
| `POST /api/job-delete` | Explicitly delete one terminal history entry; reject active-job deletion; no battle-cache deletion |

Normal requests, optimizer/guided requests, frozen holdouts and execution
sensitivity use the same durable lifecycle. `/api/holdout`,
`/api/guided-holdout` and `/api/execution-sensitivity` accept either a full
`discovery` object or a `discovery_job_id` plus `request`. Exactly one parent
selector is required. Referencing a saved completed discovery avoids uploading
its large report again. The worker still performs normal frozen dependency and
policy validation; a saved ID does not bypass evidence gates.

## Restart and cancellation semantics

A writer lease prevents two servers from using the same job data directory at
once. It uses OS file locking and releases on normal exit or process termination.
Use the existing server or a distinct data directory for another instance.
Linux process-death recovery was exercised; Windows locking is implemented but
physical Windows/Android validation remains separate.

On restart, saved queued/running entries become `interrupted`, or `cancelled` if
a cancellation was already recorded. They retain their exact inputs and latest
saved progress. They are **not automatically restarted**. Completed jobs remain
completed and their reports remain historical results under their saved hashes.
A new session uses a new HTTP authentication token.

New submissions also reject engine/data changes since server startup, and a
queued job checks its saved versions before executing. Changed Python source
requires a fresh server process; cached imports cannot stamp old behavior as
a newly deployed engine.

Explicit resume checks the saved catalog, CPM and engine fingerprints. If any
changed, prepare a new request/discovery rather than silently interpreting the
old attempt under new assumptions. Matched resume replays the deterministic
saved operation from its beginning while reusing dependency-bound completed
cache cells. This is not an instruction-pointer or partial-simulation checkpoint.
The new ID records `resume_of`; the original record stays intact.

Shutdown stops new submissions, records queued cancellation, signals running
jobs and waits for the worker to stop. Submission after shutdown fails before
creating an orphan job. Inputs are deep-copied before queueing, and public result
objects are copied so caller mutation cannot change queued work or saved results.
Progress is persisted periodically and at completion, rather than writing on
every battle cell. A late cancellation cannot erase an already completed report.

If storage fails, an error identifies the storage problem. Prepared inputs or
cache cells may remain recoverable, but an unwritten result is not presented as
durable. API storage errors return an HTTP error rather than disconnecting the
request. Unsupported future database versions fail without a guessed migration.
A corrupt entire database needs explicit backup/repair or a separate data directory.

## Read/export without a running server

```bash
python -m countercurrent.job_history --data-dir /your/private/countercurrent
python -m countercurrent.job_history --data-dir /your/private/countercurrent --job <job_id>
python -m countercurrent.job_history --data-dir /your/private/countercurrent --job <job_id> --export-dir /tmp/countercurrent-job-export-001
```

These use read-only SQLite snapshots and can read while the server owns the
writer lease. Export creates a new private directory, preserving `job.json`,
`request.json`, optional parent `discovery.json` and a completed `report.json`.
Existing directories are never overwritten. `request.json` is the saved operation
body; consult `job.json.operation` for its dispatch kind. Holdout or execution
requests need their corresponding evaluator and parent, not an ordinary search
invocation. Saved/exported reports retain their original evidence limitations.

This completes an initial durable job/history/resume/export/delete path. It does
not add collection persistence, selected-team management, cross-version automatic
migration, resumable per-action simulation or a refreshed browser history screen.
