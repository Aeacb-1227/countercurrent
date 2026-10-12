# Durable roster and selected-team workspace

The local dashboard now restores explicitly saved roster facts and selected
teams on refresh/server restart. Adding/removing/importing/clearing a roster
saves a validated private snapshot after a successful storage response; failures
leave the displayed prior facts intact. An empty workspace does not infer any
ownership. Global discovery still does not consume this roster automatically.

Each team result offers **Save this team locally**. Selections retain the exact
team, optional IV/effective level, policy, charged-move commitment and declared
source/run provenance. The My roster tab lists selections and exports them;
removal is explicit. Historical source/move IDs remain readable/exportable after
catalog changes. Saving a new selection validates it against the current
catalog. A saved dependency claim is not authentication or a fresh evaluation.

Storage is `workspace.sqlite3` in the application's existing private data
directory, with restrictive permissions, schema version 1, per-section checksums
and monotonically increasing revisions. Each write validates the prior stored
record inside a SQLite transaction and checks the caller's expected revision.
Two tabs/processes cannot silently overwrite one another: reload and retry a
conflicting edit. The dashboard prevents overlapping local saves. Roster and
selected-team sections are independent; corruption of one payload does not
hide the other. Invalid payloads are never silently replaced with empty facts.
Whole database failures remain explicit storage errors.

## Shared Python and CLI

`WorkspaceStore` supplies `read`, `read_all` and `save(..., expected_revision=...)`.
The authenticated local API exposes `GET /api/workspace` and
`POST /api/workspace-save`. Session/loopback/origin protection is unchanged.

```bash
python -m countercurrent.workspace_state --data-dir /your/private/countercurrent
python -m countercurrent.workspace_state --data-dir /your/private/countercurrent --kind roster --import-file /your/private/roster.json
python -m countercurrent.workspace_state --data-dir /your/private/countercurrent --kind roster --output /your/private/roster-backup.json
python -m countercurrent.workspace_state --data-dir /your/private/countercurrent --kind teams --output /your/private/team-selections.json
```

A section export is raw import-compatible JSON. Omit `--output` to inspect its
revision/timestamp envelope. `--kind roster --clear` and `--kind teams --clear`
explicitly save an empty section without deleting the other section, journal,
job history or battle cache. Import is a replacement, with an optimistic revision
check; exported backups remain separate files. No data go to GitHub or training.

Future/unknown storage versions fail closed and remain intact. Automatic
cross-version migration, future investment/resource planning, and physical
Android/browser validation remain open. `scripts/offline_smoke.py` exercises a
fictional roster export/import roundtrip without credentials or personal files.
