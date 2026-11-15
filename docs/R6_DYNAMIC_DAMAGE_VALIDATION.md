# R6 dynamic damage guard validation — November 15

The pool builder now reports a species whose full public charged pool contains
an unsupported `damageMethod`, including the exact move and method, rather than
constructing ordinary public damage bounds for it. The full report retains
`special_unscored`; the existing first-30 sample remains available. The battle
constructors still reject unsupported dynamic damage rather than approximating it.

Regression command:

```
python -m unittest discover -s tests -p test_review_r6_dynamic_pool.py
```

Before: `Ran 2 tests`; `FAILED (errors=2)`. The errors were
`ValueError: public damage bounds require supported charged moves` and
`KeyError: 'special_unscored'`. After: `Ran 2 tests`; `OK`.
These use deliberately modified source fixtures: the pinned source's two
`percentMaxHP` moves (`GULP_MISSILE_ARROKUDA`, `GULP_MISSILE_PIKACHU`) are not
in any species' declared charged pool.

Full configured-cup search command (no pool or scenario overrides):

```
python scripts/review_r6_all_cups.py --output-dir /tmp/cc-r6-all-cups-001 --workers 4
```

**Acceptance remains incomplete.** Two cup files are configured:
`2026-go-laic` has 1,397 eligible species; `open-great-league` has 2,042.
These are eligibility counts, not completed battle coverage. The launched run
started LAIC with 55,839 loadouts and was still scoring at this checkpoint.
No all-cup completion, final unsupported-species list, or crash-free whole-search
claim is established. Private progress is in `/tmp/cc-r6-all-cups-001.log`;
completed scores remain in its output directory's SQLite cache. The script
writes `all-cups-summary.json` only after every full search returns, with each
cup's eligible species count, scored loadouts, and complete unsupported list.
