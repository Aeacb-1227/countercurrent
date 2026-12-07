# Async optimizer core test timeout

The baseline is main commit `c01e61d6cabe76224cfb6cf3adb8cfd2a6f2ebdb`.
The test `test_multiround_optimizer_uses_real_async_route` passed in isolation
in 1.453 seconds. With 12 concurrent two-stage simulations pinned to the same
CPU as the test, the job still reported `running` with zero completed cells
when the test's ten-second polling deadline expired.

The worker profile includes catalog snapshots and validation, three full
opponent IV searches (12,288 legal-level calls), battle evaluation and cache
writes. The two-round request caps the candidate count, while the omitted
opponent IVs still require rank-one reference builds. The test checks terminal
job status, both optimization rounds, and the strategic-ranking flag. It has
no latency assertion apart from the deadline it uses to observe completion.

The concurrent load comes from the `public_counterplay` command in
[the protected fixture](PERF_BASELINE.md), without cProfile. Run 12 independent
copies with one worker and fresh output directories, and pin each copy and the
test process to the same allowed CPU. Use
`python -m unittest discover -s tests -v` for the broad core run or
`PYTHONPATH=tests python -m unittest -v test_app.LocalAppTests.test_multiround_optimizer_uses_real_async_route`
for the targeted run.

## Fix and result verification

The test submits the same request to `/api/optimize`, checks the queued
response, waits for the submitted worker with a 60-second hang guard, and
checks the terminal result through `/api/jobs/<id>`. The worker future
signals after the application records the terminal status. The test keeps
the completion, two-round, and strategic-ranking assertions.

The full `result` returned by the optimizer job has SHA-256
`08a95a4f300984640a6a4cb047f4dee5a852f5a7839ba5b36f33508348947ea6`
on both the baseline and the fix, using sorted compact JSON. The two
protected Great League fixtures each produced 218 cells. Both raw reports,
summaries, and ordered cell journals were byte-identical across revisions.

| Policy | Raw report SHA-256 | Scored report SHA-256 |
| --- | --- | --- |
| `public_counterplay` | `e28787ea34dea3ba453029ed1a59b420459f2fc7f40cb9383ae80bf9980cfc48` | `b38cf8ca304043442094f08d93dff37d7e4c02702c87f0e0581f80ad8d551d1f` |
| `public_rollout_switch` | `0574b52747854e75400cd1918508901cf45887227a768a93d508ee5795a2e597` | `9a92c2fb30b5aeb1c75552437afda1778c942e8aed1392d66e9c185c0e79cdca` |

The fixed test passed a standalone stress run in 37.566 seconds, including
server setup and teardown. In broad core discovery, the optimizer test
failed on main and passed on the fix. Each broad run had 12 simulation
workers sharing the test's CPU at the optimizer test. The workers were
paused during part of the preceding tests and stopped after the optimizer
test to keep the rest of discovery independent of the stress workload.

Both broad runs finished all 942 tests. Main had one failure, the async
optimizer test, with the job still running at one completed cell out of
three planned visits. The fix at
`5fea252b8b9bcdd585e421352a5fc30bd3314800` passed all 942 tests.
