# Lazy battle decision views — 19 November 2026

Performance change only: reuse direct member fast-move lookup and defer unused policy views until a replacement, affordable charge, or view-dependent switch decision. Validate all configured members once at battle entry. Catch, survival and counterplay bookkeeping retains eager views.

Regression command (before and after):

```bash
python3 -m unittest research_engine.test_lazy_policy_views
```

Before:

```text
F
======================================================================
FAIL: test_no_decision_only_validates_initial_views (research_engine.test_lazy_policy_views.LazyPolicyViewTests.test_no_decision_only_validates_initial_views)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/workspace/scratch/115934d528eb/countercurrent/research_engine/test_lazy_policy_views.py", line 21, in test_no_decision_only_validates_initial_views
    self.assertEqual(views.call_count, 2)
AssertionError: 6 != 2

----------------------------------------------------------------------
Ran 1 test in 0.002s

FAILED (failures=1)
```

After:

```text
.
----------------------------------------------------------------------
Ran 1 test in 0.001s

OK
```

Matched runtime commands:

```bash
python3 -u scripts/plan_master_cores_20261119.py --output-dir /workspace/scratch/115934d528eb/cc_work/before-views --runtime-pilot --workers 8
python3 -u scripts/plan_master_cores_20261119.py --output-dir /workspace/scratch/115934d528eb/cc_work/after-views --runtime-pilot --workers 8
```

| Measurement | Before | After |
|---|---:|---:|
| Native cells | 16 | 16 |
| Wall seconds | 4.053334792 | 2.951224586 |
| Cells/second | 3.947367001 | 5.421478283 |

Wall reduction: 27.19%. This tiny pilot is a measurement of these cells, not a universal speedup guarantee or full-search ETA. Complete cached payloads (winner, HP, turn, events, eligibility, status) match for all 16 cells, including both CMP orientations.

Verification command:

```python
import json, sqlite3
from pathlib import Path
p = Path('/workspace/scratch/115934d528eb/cc_work')
a = [json.loads(r[0]) for r in sqlite3.connect(p/'before-views/pilot.sqlite3').execute('select payload from experiments order by rowid')]
b = [json.loads(r[0]) for r in sqlite3.connect(p/'after-views/pilot.sqlite3').execute('select payload from experiments order by rowid')]
print('Complete native payload parity:', len(a), len(b), a == b)
assert len(a) == 16 and a == b
```

```text
Complete native payload parity: 16 16 True
```

Broader verification:

```bash
python3 -m unittest discover -s research_engine -p 'test_*.py'
```

Initial result: 369 tests in 93.030s; one error from the sparse checkout lacking the unchanged tracked `data/pvpoke/gamemaster-2026-10-29.json`. It was restored byte-exact from the requested base, SHA256 `2ab858404ba403a8555cf16aab3e1a426b2688d4e911b8bd1b7531cef6ec7c5a`. The other 368 tests passed.

```bash
python3 -m unittest discover -s research_engine -p 'test_source_fact_chain.py'
```

```text
Ran 12 tests in 0.145s
OK
```

After fixture restoration, the complete research suite was rerun:

```text
Ran 369 tests in 180.827s
OK
```

The longer wall time includes concurrent native-search workers. No rankings or win rates are asserted by this performance checkpoint.
