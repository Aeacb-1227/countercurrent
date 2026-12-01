# Counterplay and cup performance

Baseline `4b8c1e3`. Measurements use Python 3.12.14, one worker,
`PYTHONHASHSEED=0`, new output directories and the same workspace.
The timing runs omit profiler instrumentation.

## Public counterplay

The cold [protected fixture](PERF_BASELINE.md) profile spent 13.52 seconds
in 1,075,911 generic dataclass replacements. Projecting an opposing action
accounted for 9.77 seconds including its callees. The utility function ran
569,690 times and walked the same revealed bench for each projection.

The change constructs opponent-action positions directly and computes
the fixed bench terms once per public context. It still adds each term
in observation order. A counter-switch creates a fresh context so the
bench terms use the changed lineup and retained resources.

| Measured run | Before | After |
| --- | ---: | ---: |
| 1 | 16.812 s | 14.632 s |
| 2 | 14.960 s | 15.208 s |
| 3 | 16.564 s | 15.382 s |
| Median | **16.564 s** | **15.208 s** |

The median fell **8.2%**. One pair was slower. An earlier exploratory
pair overlapped the larger cup profile and is excluded from this timing
table. All measured reports, including that exploratory pair, matched
the published `public_counterplay` scored-report hash. The separately
checked `public_rollout_switch` hash matched too. Each result had 218
identical ordered outcome payloads and a byte-identical summary.
The scored-report comparison omits only the engine fingerprint.
