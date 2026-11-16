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

## All-cup pool acceptance

The fast acceptance check builds the complete eligible pool for **every** JSON
cup in `data/cups`, without battle scoring or pool overrides:

```
python scripts/review_r6_pool_build.py
```

Actual output (November 15, 2026):

```json
{
  "cups": [
    {
      "cannot_fit_under_cp": 0,
      "cup": "2026-go-laic",
      "eligible_species": 1397,
      "pooled_loadouts": 55839,
      "pooled_species": 1397,
      "special_unscored_by_reason": {},
      "special_unscored_species": 0,
      "unsupported_damage_method_species": []
    },
    {
      "cannot_fit_under_cp": 2,
      "cup": "open-great-league",
      "eligible_species": 2042,
      "pooled_loadouts": 85689,
      "pooled_species": 2037,
      "special_unscored_by_reason": {
        "form_change_not_scored_by_the_ordinary_duel": 3
      },
      "special_unscored_species": 3,
      "unsupported_damage_method_species": []
    }
  ],
  "cups_completed": 2,
  "species_cup_entries": 3439
}
```

All 3,439 species/cup entries completed without exceptions. Pooled counts are
loadout construction coverage, **not battle coverage**. Unscored reason counts
are pool-builder records; the separate species count deduplicates species IDs.
Neither cup has an unsupported damageMethod species in this pin. The two open
Great League CP-floor exclusions and three unsupported form handlers remain
explicit exclusions, rather than pooled species.

Regression command:

```
python -m unittest discover -s tests -p test_review_r6_all_cup_pools.py
```

Before adding the verifier: `Ran 1 test`; `FAILED (errors=1)` with
`ModuleNotFoundError: No module named 'scripts.review_r6_pool_build'`.
After: `Ran 1 test in 194.330s`; `OK`. The regression checks the configured
cup list, independently recomputes eligible counts, and accounts for every
eligible species as pooled, special-unscored, or unable to fit under the CP cap.

## End-of-project full run (not acceptance)

Keep this command for the owner's final end-of-project battle run:

```
python scripts/review_r6_all_cups.py --output-dir /tmp/cc-r6-final --workers 4
```

It performs full exhaustive battle scoring and is **not** the R6 acceptance
check. It was not run for this validation. Pool acceptance does not establish
crash-free full-search completion or any scored battle result.
