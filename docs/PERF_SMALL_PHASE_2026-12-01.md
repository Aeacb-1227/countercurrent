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

## Exhaustive cup search

In the zero-shield cup profile, the ordinary duel turn resolver was the
largest CPU cost. It ran 177,710 times. Its self time fell from 1.355 s to
0.807 s with the same call count. A turn without a charge now reuses the
immutable stage, shield and spent-charge tuples and skips CMP setup.
The charge resolver still handles every queued charge in its original order.

The cold two-scenario fixture scored 150 allowed movesets at both 0–0 and
1–1 shields with four chance samples and seed 0. Each timing starts with
an empty SQLite cache and includes pool construction, scoring, team ranking
and report writes.

| Measured run | Before | After |
| --- | ---: | ---: |
| 1 | 12.408 s | 12.209 s |
| 2 | 12.708 s | 11.748 s |
| 3 | 12.961 s | 12.740 s |
| Median | **12.708 s** | **12.209 s** |

The median fell **3.9%**. On the shorter zero-shield timing fixture the
medians were 2.258 s and 2.277 s. The end-to-end gain depends on how much
time is spent simulating turns.

Both fixtures reproduced their JSON reports, Markdown summaries and
ordered SQLite score rows byte-for-byte. The cache's engine fingerprint
still changes when source code changes. The full Open Great League cache
was untouched. The benchmark is a bounded cup and gives no full-cup
completion time.

To reproduce the two-scenario fixture, derive it from the Open Great
League configuration and use the same path for both revisions.

```bash
mkdir -p /tmp/cc-perf/meta
python - <<'PY'
import json
from pathlib import Path

config = json.loads(Path("data/cups/open-great-league.json").read_text())
config.update(
    cup_id="perf-cup-0-and-1",
    title="Bounded Great League performance fixture, two shield scenarios",
    allow_shadows=False,
    rules=[{"op": "allow_species_ids", "ids": ["venusaur", "blastoise", "charizard"]}],
    observed_format_ids=[], usage_cups=[], team_model={"strong_pool_size": 3},
    shield_scenarios=[[0, 0], [1, 1]],
)
Path("/tmp/cc-perf/cup.json").write_text(json.dumps(config) + "\n")
PY
TIMEFORMAT='wall=%3R user=%3U sys=%3S'
time PYTHONHASHSEED=0 python -m countercurrent.exhaustive_search \
  --cup /tmp/cc-perf/cup.json --output-dir /tmp/cc-perf/new-run \
  --chance-samples 4 --chance-seed 0 --workers 1 --meta-dir /tmp/cc-perf/meta
```
