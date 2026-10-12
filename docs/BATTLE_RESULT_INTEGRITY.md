# Battle-result consistency and captured run inputs

A matching-checksum cell with utility 9 previously produced team bounds
[9.0, 9.0]. Every scoring consumer now validates cached and fresh cell semantics
separately from byte integrity: the 0/0.5/1 scale, terminal reason/winner/HP
consistency, bounded integer turns, three nonnegative integer HP entries per
side, string event arrays and the current false strategic-eligibility gate.
Incomplete and unsupported trajectories remain unscored. Bad JSON, nonfinite
constants and invalid SQLite row types fail explicitly. Invalid records are
preserved; use a new private cache and output directory for recovery.

A separate progress-callback reproduction mutated the caller's source.
The report guard failed, but cells already saved under the earlier source key
remained inconsistent after source restoration: cached bounds [0.5, 1.0] with
one resolved cell versus fresh [0.5, 0.5] with two. Returned request objects
also retained mutable caller aliases.

Scoring entries now capture independent validated catalogs and input copies.
Lookup indexes are rebuilt from authoritative copied catalog.raw. Outer
multiround/guided/benchmark/continuation contexts, ready preparation, frozen
parents, holdout requests and execution profiles remain isolated too.
Caller edits need a new run; they cannot change an active run's source or a
completed report's request provenance. Direct execution sensitivity rejects
loaded-code/disk drift before any battle. Disk edits still require restarting
Python; do not change repository code/reference files during a run.

The callback/restore regression now matches initial, cached and fresh results:
[0.5, 0.5], two resolved cells, two cache hits. Seven cell-integrity and eight
input/source snapshot regressions passed locally, alongside the existing
complete suites. CI verifies the recovered repository version.

These checks establish internal consistency, not source authenticity,
authentication of plausible fabricated cells, independent game parity,
current legality or human calibration. Those gates remain open.
