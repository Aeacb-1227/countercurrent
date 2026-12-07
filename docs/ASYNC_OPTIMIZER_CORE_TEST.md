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
