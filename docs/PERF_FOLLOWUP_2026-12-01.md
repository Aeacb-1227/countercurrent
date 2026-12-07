# December 1 performance follow-up

Profiled the two protected Great League fixtures from
[PERF_BASELINE.md](PERF_BASELINE.md) on CPython 3.12.14, one worker, cold
journals and `PYTHONHASHSEED=0`. The pre-change source is `fef50fe`.
The optimized source is `4ace69c`.

Before the change, the switching policy spent 103.8 seconds in its public
switch forecasts, including 97.3 seconds in individual nested battles.
The counterplay profile spent 21.7 seconds evaluating continuations. It also
constructed the same shield assessment for the action and the event trace.

| Policy | Profiled operation | Before calls | After calls | Reduction |
| --- | --- | ---: | ---: | ---: |
| `public_counterplay` | Worst continuation | 207,216 | 177,573 | 14.3% |
| `public_counterplay` | Shield assessment | 3,594 | 1,797 | 50.0% |
| `public_rollout_switch` | Nested battle rollout | 6,553 | 3,651 | 44.3% |
| `public_rollout_switch` | Worst continuation | 180,777 | 151,533 | 16.2% |

- `65c294a` stops a later switch or replacement candidate once an
  evaluated reply puts its worst result at or below the incumbent's.
  Its minimum can only stay the same or fall as replies are added.
  Existing candidate order still breaks ties. Missing source models still
  use the existing fallback.
- `c5b74b8` reuses the public shield assessment for the decision and its
  trace, including when a replay override supplies the executed action.
- `4ace69c` memoizes the continuation result within its immutable public
  context by complete abstract position and horizon. A cache hit charges
  the original logical branch count and enforces the same limit.

Each before/after pair resolved all 218 cells. Ordered cell outcomes and
summary text matched byte-for-byte. After removing only the engine
fingerprint from the scored reports, both hashes matched the published
baseline.

- `public_counterplay` `b38cf8ca304043442094f08d93dff37d7e4c02702c87f0e0581f80ad8d551d1f`
- `public_rollout_switch` `9a92c2fb30b5aeb1c75552437afda1778c942e8aed1392d66e9c185c0e79cdca`

## Isolated wall-clock comparison

The optimized profiles ran alongside local tests. For timing, reran both
revisions sequentially in the same workspace after the suites finished.
Each run started with a fresh journal and used one worker, without profiler
instrumentation. These are individual wall-clock measurements for the
protected fixture.

| Own policy | Before | After | Wall-time reduction |
| --- | ---: | ---: | ---: |
| `public_counterplay` | 17.42 s | 17.12 s | 1.7% |
| `public_rollout_switch` | 48.19 s | 34.33 s | 28.8% |

The timed runs also reproduced the profiled scored reports and summaries
byte-for-byte. All 939 core tests, 377 research tests, 22 dashboard tests,
JavaScript syntax validation and 15 offline smoke workflows passed on the
optimized source.
