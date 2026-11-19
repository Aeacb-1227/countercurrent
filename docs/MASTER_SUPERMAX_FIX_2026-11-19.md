# Master League Super Max correction — 19 November 2026

Base: `7308a06408b5f72b46b6d41786aabe7ef9580dfa` on
`cursor/laic-meta-prediction-e0b0`. Work branch:
`results/mega-master-cores-20261119`. Main was not checked out or changed.

The owner authorized correcting battle logic after this defect was reproduced.

## Finding and correction

[Niantic's Twilight Trails rules](https://pokemongo.com/news/go-battle-league-twilight-trails)
state that Super Max Mega Level grants no increased CP bonus in Master League.
The native adapter nevertheless added two effective Pokemon levels: an explicitly
level-50 Super Max Mega Mewtwo received level-52 stats; a level-51 buddy received
level-53 stats. The public opponent combat envelope also extended to level 53.
This can change damage, bulk, charge priority and planning against these forms.

`countercurrent/experiments.py` now applies the existing modeled two-level bonus
only outside Master League. `countercurrent/public_knowledge.py` applies the same
Master cap to source-wide threat bounds while preserving the full Mega move
power range. `countercurrent/rulesets.py` discloses a zero Master stat-level bonus.
The extra Charged Attack and its Mega Level 4 multiplier are retained.
Capped-league scaling remains the existing explicitly unverified model.

No source data was changed. The fix changes engine dependency hashes, so old
battle cells are not interchangeable with corrected results.

## Regression evidence

The first two tests below were added before changing the implementation.
The before run failed in all four native form/level cases and the public bound.
A third test checks preserved extra-move power and capped-format metadata.

Exact command, before and after:

```bash
python3 -m unittest discover -s tests -p test_master_supermax_levels.py
```

Before (exit 1):

```text
mewtwo_mega_y public maximum expected_atk=361.78840804100037 actual_atk=366.0684039592739
Fmewtwo_mega_x input_level=50 MegaLevel=4 expected_atk=347.88420975208254 actual_atk=352.024205803871 expected_hp=204 actual_hp=206
Fmewtwo_mega_x input_level=51 MegaLevel=4 expected_atk=349.954207777977 actual_atk=354.094203829765 expected_hp=205 actual_hp=207
Fmewtwo_mega_y input_level=50 MegaLevel=4 expected_atk=359.6484100818631 actual_atk=363.92840600013716 expected_hp=204 actual_hp=206
Fmewtwo_mega_y input_level=51 MegaLevel=4 expected_atk=361.78840804100037 actual_atk=366.0684039592739 expected_hp=205 actual_hp=207
F
======================================================================
FAIL: test_public_threat_envelope_stops_at_the_master_buddy_cap (test_master_supermax_levels.MasterSuperMaxLevelReproduction.test_public_threat_envelope_stops_at_the_master_buddy_cap)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/workspace/scratch/115934d528eb/countercurrent/tests/test_master_supermax_levels.py", line 59, in test_public_threat_envelope_stops_at_the_master_buddy_cap
    self.assertLessEqual(actual.attack_range[1], expected.attack,
AssertionError: 366.0684039592739 not less than or equal to 361.78840804100037 : Public Master bounds must not include level 53

======================================================================
FAIL: test_supermax_preserves_the_declared_master_level (test_master_supermax_levels.MasterSuperMaxLevelReproduction.test_supermax_preserves_the_declared_master_level) (species_id='mewtwo_mega_x', level=50)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/workspace/scratch/115934d528eb/countercurrent/tests/test_master_supermax_levels.py", line 47, in test_supermax_preserves_the_declared_master_level
    self.assertEqual(
AssertionError: Tuples differ: (352.024205803871, 195.56900322437275, 206) != (347.88420975208254, 193.26900541782365, 204)

First differing element 0:
352.024205803871
347.88420975208254

- (352.024205803871, 195.56900322437275, 206)
+ (347.88420975208254, 193.26900541782365, 204) : Master Super Max must not add Pokemon levels

======================================================================
FAIL: test_supermax_preserves_the_declared_master_level (test_master_supermax_levels.MasterSuperMaxLevelReproduction.test_supermax_preserves_the_declared_master_level) (species_id='mewtwo_mega_x', level=51)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/workspace/scratch/115934d528eb/countercurrent/tests/test_master_supermax_levels.py", line 47, in test_supermax_preserves_the_declared_master_level
    self.assertEqual(
AssertionError: Tuples differ: (354.094203829765, 196.7190021276472, 207) != (349.954207777977, 194.41900432109833, 205)

First differing element 0:
354.094203829765
349.954207777977

- (354.094203829765, 196.7190021276472, 207)
+ (349.954207777977, 194.41900432109833, 205) : Master Super Max must not add Pokemon levels

======================================================================
FAIL: test_supermax_preserves_the_declared_master_level (test_master_supermax_levels.MasterSuperMaxLevelReproduction.test_supermax_preserves_the_declared_master_level) (species_id='mewtwo_mega_y', level=50)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/workspace/scratch/115934d528eb/countercurrent/tests/test_master_supermax_levels.py", line 47, in test_supermax_preserves_the_declared_master_level
    self.assertEqual(
AssertionError: Tuples differ: (363.92840600013716, 202.37140333652485, 206) != (359.6484100818631, 199.99140560626967, 204)

First differing element 0:
363.92840600013716
359.6484100818631

- (363.92840600013716, 202.37140333652485, 206)
+ (359.6484100818631, 199.99140560626967, 204) : Master Super Max must not add Pokemon levels

======================================================================
FAIL: test_supermax_preserves_the_declared_master_level (test_master_supermax_levels.MasterSuperMaxLevelReproduction.test_supermax_preserves_the_declared_master_level) (species_id='mewtwo_mega_y', level=51)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/workspace/scratch/115934d528eb/countercurrent/tests/test_master_supermax_levels.py", line 47, in test_supermax_preserves_the_declared_master_level
    self.assertEqual(
AssertionError: Tuples differ: (366.0684039592739, 203.56140220165233, 207) != (361.78840804100037, 201.1814044713974, 205)

First differing element 0:
366.0684039592739
361.78840804100037

- (366.0684039592739, 203.56140220165233, 207)
+ (361.78840804100037, 201.1814044713974, 205) : Master Super Max must not add Pokemon levels

----------------------------------------------------------------------
Ran 2 tests in 0.168s

FAILED (failures=5)
```

After (exit 0):

```text
.mewtwo_mega_y public maximum expected_atk=361.78840804100037 actual_atk=361.78840804100037
.mewtwo_mega_x input_level=50 MegaLevel=4 expected_atk=347.88420975208254 actual_atk=347.88420975208254 expected_hp=204 actual_hp=204
mewtwo_mega_x input_level=51 MegaLevel=4 expected_atk=349.954207777977 actual_atk=349.954207777977 expected_hp=205 actual_hp=205
mewtwo_mega_y input_level=50 MegaLevel=4 expected_atk=359.6484100818631 actual_atk=359.6484100818631 expected_hp=204 actual_hp=204
mewtwo_mega_y input_level=51 MegaLevel=4 expected_atk=361.78840804100037 actual_atk=361.78840804100037 expected_hp=205 actual_hp=205
.
----------------------------------------------------------------------
Ran 3 tests in 0.171s

OK
```

## Related validation

The seven targeted modules cover 41 distinct tests: the new regressions,
Mega rulesets/profile coverage/charge strategies, public combat knowledge,
ruleset preflight and the versioned engine contract. The first combined run
passed 39 and errored on two engine-contract tests because two unchanged
example fixtures had not yet been materialized in this sparse checkout.
The exact upstream `examples/review.json` and `examples/core-search.json`
were retrieved, then all six engine-contract tests passed. This was an
environment/fixture issue; neither example was edited.

Combined invocation:

```bash
python3 - <<'PYTEST'
import unittest,sys
sys.path.insert(0,'tests')
patterns=['test_master_supermax_levels.py','test_mega_rulesets.py','test_mega_profile_coverage.py','test_mega_charge_strategies.py','test_public_combat_knowledge.py','test_ruleset_preflight.py','test_engine_contract.py']
loader=unittest.TestLoader();suite=unittest.TestSuite(loader.discover('tests',pattern=p) for p in patterns)
result=unittest.TextTestRunner(verbosity=1).run(suite)
raise SystemExit(not result.wasSuccessful())
PYTEST
```

The rerun of the affected module:

```bash
python3 -m unittest discover -s tests -p test_engine_contract.py
```

```text
......
----------------------------------------------------------------------
Ran 6 tests in 4.522s

OK
```

Full repository suites and independent live-game replay validation are not
claimed by these targeted checks. Team rankings require a subsequent corrected
engine run; the regression measurements are not team-win estimates.
