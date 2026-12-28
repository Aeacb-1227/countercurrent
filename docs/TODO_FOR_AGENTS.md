# To-do for agents

Read this before starting new engine work. Finish one item, commit it, and
remove it from this list. The [2026 GO LAIC Cup eligibility census](LAIC_2026_ELIGIBILITY.md)
logs the completed source-backed classification. The remaining work is listed
below. Ultra League classification and search are outside this round.

## Standing rule: every data update re-verifies what depends on it

This is not a one-time task. Do it every time any file below changes, and
also every time the game itself gets a GBL addition or a move change, even
when no file has changed yet:

- a Pokémon or form is released, or becomes eligible at any league's CP cap
  (Little 500, Great 1,500, Ultra 2,500, Master) or in any cup;
- a new move is added, or a species gains or loses a move (including elite,
  Community Day, event and legacy moves);
- any move's power, energy, energy gain, turns, type, buffs or buff chance
  changes.

For a game change, step 1 starts by getting a Game Master that contains it.
Record announced changes and wait for the data to ship before pinning them. A data
update is not finished until every step passes or its failure is reported to
the owner. Do not edit a test's expected value to make it pass unless the new
value is checked against its source and the commit message says so.

**Game data inputs** (any change here is a data update):

| File | What it is | Read by |
| --- | --- | --- |
| `data/pvpoke/gamemaster.json` | the pinned PvPoke Game Master | `countercurrent/catalog.py` (`Catalog.pinned`), `countercurrent/exhaustive_search.py`, `research_engine/gamemaster_settings.py`, `research_engine/source_fact_chain.py`, `scripts/pvpoke_parity/` |
| `data/pvpoke/review-*.json` | the promotion record (sha256, upstream commit, timestamp) for the pin | `research_engine/source_fact_chain.py`, `tests/test_reviewed_source_2026_10_31.py`, `tests/test_reviewed_zoroark_source.py`, `research_engine/test_source_fact_chain.py` |
| `data/pvpoke/daydream-destinations-2026-12-01.json` | dated, manually reviewed move and learnset overlay for the November pin | `Catalog.pinned(season="daydream-destinations")` and its CLI entry points |
| `data/reference/cpms_pvpoke.json` | CP multipliers | `countercurrent/catalog.py`, `countercurrent/experiment_cache.py`, `countercurrent/cpm_source_monitor.py`, `research_engine/source_fact_chain.py` |
| `data/reference/historical_access.json` | reviewed supplement (Return/Frustration, purified forms, released-form overrides, retained moves) | `countercurrent/battle_catalog.py`, `countercurrent/experiment_cache.py` (engine fingerprint) |
| `research_engine/pinned_pvpoke_scalars.py`, `research_engine/type_chart.py` | damage constants and type chart from PvPoke `DamageCalculator.js` | every damage calculation |
| `data/cups/*.json` | cup rules, CP cap, bans, shield scenarios, team model | `countercurrent/cup_config.py`, `countercurrent/exhaustive_search.py` |

**Checklist, in order:**

1. **Diff before you pin.** Run `python -m countercurrent.source_monitor --output build/source-monitor`
   and read `build/source-monitor/diff.json` (species, moves, sections) and
   `cpm-source-review.json`. List every changed move field (power, energy,
   energyGain, cooldown, turns, buffs, buffTarget, buffApplyChance,
   buffsSelf, buffsOpponent, type) and every species change (baseStats, types,
   move pools, eliteMoves, legacyMoves, released, tags, levelFloor) in the
   commit message. When reviewing a Season 29 candidate, run
   `python -m countercurrent.season_update --candidate <file>`. Require exit 0
   for the announcement check and review every `UNANNOUNCED` entry. Exit 0
   permits those entries. [Season 29 checker and exit codes](SEASON29_MOVE_UPDATE.md#checking-a-candidate-and-reviewing-promotion)
2. **Write the promotion record.** Add a new `data/pvpoke/review-YYYY-MM-DD.json`
   with the new sha256, upstream commit and timestamp. Update
   `research_engine/source_fact_chain.py` (`REVIEW_PATH`,
   `PREDECESSOR_REVIEW_PATH`) and `docs/DATA_PROVENANCE.md`.
3. **Check the reviewed supplement.** `Catalog.pinned()` raises
   "Reviewed supplemental move changed" or "Reviewed battle-source field
   changed" when the new pin touches a reviewed entry. Re-review that entry in
   `data/reference/historical_access.json`; drop a `released_form_overrides`
   entry once the source itself says `released: true`.
4. **Re-check the damage constants and type chart** against PvPoke
   `src/js/battle/DamageCalculator.js` at the new upstream commit, and the CPM
   table against the `cpms` array in `src/js/pokemon/Pokemon.js`.
5. **Run every suite** (all must pass; `python` must exist, use a shim to
   `python3` if needed):
   - `python -m unittest discover -s tests`
   - `cd research_engine && python -m unittest discover -p 'test_*.py'`
   - `node --check countercurrent/web/app.js` and `node --test tests/dashboard.test.cjs`
   - `python scripts/offline_smoke.py`
   Tests that are expected to fail on a new pin until updated on purpose:
   the review/promotion tests in step 2, `tests/test_pvpoke_parity.py`
   (step 6), and any test naming a specific move or stat that changed.
   `tests/test_example_movesets.py` fails if an example uses a move that no
   longer exists; fix the example, do not delete the check.
6. **Re-run PvPoke parity.** Follow `scripts/pvpoke_parity/README.md` with the
   new pin and a PvPoke checkout at the matching commit. Replace
   the active dated fixture named in `tests/test_pvpoke_parity.py` with a new fixture
   (same seed and settings), update `FIXTURE` and the floors in
   `tests/test_pvpoke_parity.py` only if agreement did not drop, and record
   the counts in the commit message.
7. **Coverage ledgers, for every ruleset** in `countercurrent/rulesets.py`
   (`ordinary_great_1500_v1`, `ordinary_little_500_v1`,
   `ordinary_ultra_2500_v1`, `ordinary_master_uncapped_v1`,
   `mega_great_1500_v1`, `mega_ultra_2500_v1`, `mega_master_uncapped_v1`,
   `mega_halloween_1500_v1`):
   `python -m countercurrent.battle_coverage --ruleset-id <id> --exercise-entries --require-no-model-gaps`
   must report every form classified and every modelable entry exercised.
8. **Rebuild local caches.** They are keyed by data and refuse or rebuild on
   a mismatch, but a stale file must never be reused by copying it:
   - Stat cache (`~/.cache/countercurrent/source_stats.sqlite3`, keyed by base
     stats, level floor and CPMs): `python -m countercurrent.stat_precompute --cap <cap> --max-level <level>`.
   - Loadout atlas (`~/.cache/countercurrent/loadout_atlas.sqlite3`, keyed by
     catalog, CPM and engine hash): `python -m countercurrent.loadout_atlas --ruleset-id <id> build`
     and require `all_forms_accounted` and `missing_forms == 0`.
   - Experiment cache (`countercurrent/experiment_cache.py`, keyed by catalog,
     CPM and engine hash) and the exhaustive-search `scores.sqlite` (keyed by
     cup, every fighter's numbers and the engine hash): use a new output
     directory; never copy an old cache into a new run.
9. **Regenerate committed results that quote game data.** Each one names the
   Game Master it used. Re-run it or mark it superseded at the top:
   - `docs/LAIC_2026_EXHAUSTIVE_TOP.md` (and any later exhaustive summary):
     `python -m countercurrent.exhaustive_search --cup <cup file> --output-dir <new dir>`.
   - Docs that quote source counts or a source hash: re-run the named
     command and update the numbers.
     `docs/TRAIT_TAXONOMY.md` (`python -m countercurrent.trait_index`),
     `docs/SOURCE_DISTINCTIVENESS.md` (`python -m countercurrent.source_distinctiveness`),
     `docs/LOADOUT_TRADEOFFS.md` (`python -m countercurrent.loadout_tradeoffs`),
     `docs/LOADOUT_ATLAS_2026-11-05.md` (`python -m countercurrent.loadout_atlas`),
     `docs/HISTORICAL_BATTLE_COVERAGE_2026-11-05.md` (`python -m countercurrent.battle_coverage`),
     `docs/SOURCE_REVIEW_*.md` (write a new dated review for the new pin).
     `docs/MEGA_PROFILE_COVERAGE_2026-11-05.md` names no command; its claims
     are checked by `tests/test_mega_profile_coverage.py` in step 5.
   - Dated research reports (`docs/MEGA_HALLOWEEN_*`, `docs/LITTLE_CUP_*`,
     `docs/EXPERIMENTAL_*`, `examples/*` result batteries) stay as history.
     Do not present them as current; a new recommendation needs a new run.
10. **Recheck data that names species.** `data/meta/*.csv`, `data/battle_logs/`
    and `data/cups/*.json` refer to species by name or id. Run the exhaustive
    search for each cup file and confirm `observed_opponents.unresolved` in
    its `report.json` has no new names; `load_cup` fails on an unknown banned
    id. `tests/test_public_usage_snapshot.py` checks the usage snapshot. Check each cup file's `sources` against the current
    official season page and update `retrieved`.
11. **Saved selections are history.** Teams saved with
    `countercurrent.workspace_state` must be re-evaluated on the new data
    before being recommended again.
12. **Report.** The commit or PR lists: the diff from step 1, every test
    whose expected value changed and why, the parity counts, the coverage
    results, and every regenerated or superseded document.

## Still to do

### Review the remaining changes in PvPoke's December snapshot

The December 1 move and learnset changes are available through the reviewed
`daydream-destinations` overlay. The December 28 review added the shipped
Pyukumuku release, Mega Glalie Ice Beam+, Mega Manectric Discharge+ and
Shaymin metadata. Unreleased preview rows (Mega Froslass, Silvally,
Armor Cannon, Bitter Blade) stay out until they ship. Keep the November pin
reproducible for historical results. A full pin promotion still needs its
own reviewed diff.
[Daydream data review](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md) ·
[Season 29 checker results](SEASON29_MOVE_UPDATE.md#checking-a-candidate-and-reviewing-promotion)

### Verify exact Attack ties in live play

Both engines apply higher underlying Attack priority. The native and exhaustive
defaults resolve both Charged Attacks on an exact tie, matching the pinned PvPoke
model and the regression fixtures. Check exact ties independently in live play
before claiming that this default reproduces the game. The [live evidence
review](LIVE_CMP_AND_SHIELD_EVIDENCE_2026-12-01.md#exact-attack-ties) records
the available sources and a mirror setup that distinguishes the outcomes.

### Calibrate shield and bait decisions against game observations

The whole-battle planner already chooses whether to shield each incoming charge
and can wait, bait, or use a stronger attack. The fixed protect opponent still
spends its earliest shields and uses its configured charge policy. Keep this
baseline available for controlled comparisons.

Use dated shield and throw observations from the battle logs only when the
recorded actions support the comparison. Track threat, remaining HP and shields,
and credible bait energy. Name the tested policy and describe the evidence
behind its decisions. The [December 1 evidence review](LIVE_CMP_AND_SHIELD_EVIDENCE_2026-12-01.md#shield-and-bait-calibration)
found zero qualifying observations and records the comparison to run
when eligible observations are available. [Public tournament examples
and observed lead/team counts](PUBLIC_PLAYER_EVIDENCE_2026-12-01.md) support
testing these behaviors as hypotheses. Calibrated rates still need reviewed,
format-matched actions, including eligible decisions where the player did
not shield, bait or switch.

[David's Mega Master notes](OWNER_BATTLE_NOTES_2026-12-01.md) add separate
panel coverage evidence and prompts for controlled replay. They supply no
action timestamps, measured timer, or outcome weights for ranking.
The [supplemental stress panel](OWNER_MEGA_MASTER_STRESS_2026-12-01.md)
keeps the observed opponent orders and alternate loadouts outside default
rankings. The [opponent behavior range](OPPONENT_BEHAVIOR_RANGE.md) exposes
matched sensitivity alongside the original score while empirical calibration
remains open. [Rating and decision audit](AUDIT_REALISM_AND_PLAYER_DECISIONS_2026-12-01.md)

### Run exhaustive search for open Great League

**What.** Run `python -m countercurrent.exhaustive_search` on
`data/cups/open-great-league.json` and commit the top-teams summary the same
way as the LAIC summary. The [preflight and resume record](OPEN_GREAT_LEAGUE_EXHAUSTIVE_STATUS.md)
records the 85,775 candidate movesets and sampled runtime. The full run
needs a dedicated machine. The shared workspace run stopped after saving
ten complete loadouts. The full ranking is pending.

**Why.** LAIC bans change the field. Open Great League is a separate question.
The LAIC list must not be reused as the open-league answer.

**Where.** `data/cups/open-great-league.json`,
`countercurrent/exhaustive_search.py`, and a new doc next to
`docs/LAIC_2026_EXHAUSTIVE_TOP.md`.

**Done when.** A committed summary lists the cup, the moveset count, the top
teams with moves and IVs, and the same honesty note the LAIC file uses.

### Validate a LAIC meta forecast

The [retrospective usage baseline](LAIC_2026_META_BACKTEST.md) predicts seven
of the second window's ten most-used forms and six of the top ten leads in
the same provider's sample. The switch table shows who appeared in that role
without the timing or battle state needed to validate a switch policy.
A forward or team-level forecast still needs dated, format-matched team
observations and a reserved later sample.

### Profile repeated forecast work before the next speed pass

The [counterplay and cup benchmark](PERF_SMALL_PHASE_2026-12-01.md) records
the current timings, fixture and output checks.

- In the ordinary cup duel, profile repeated expected-stage planner states
  across chance trajectories for the same fighters and shield start. Test a
  bounded shared cache whose keys retain the complete state and horizon.
  Each trajectory still needs independent execution RNG and trace. Compare
  per-seed outcomes, cold and resumed reports, and ordered score rows.
- In public counterplay, measure the per-turn cost of rebuilding source
  projections from immutable teams and move metadata. Reuse validated
  static facts where a public reveal leaves them unchanged. Keep HP, energy,
  stages, switch state and known information in the live projection.
  Verify both protected hashes and summaries.

## Not this round

### Ultra League classification and Ultra League search

**What.** Do not classify Ultra League and do not run an Ultra League
exhaustive search yet.

**Why.** The owner said Ultra League is not a priority. Leaving it here is the
reminder, not permission to start it.

**Where.** A future cup file would follow `data/cups/`, and the search entry
point is `countercurrent/exhaustive_search.py`.

**Done when.** Someone later runs both on purpose, with a 2,500 CP cup file,
and commits the summary. Until then, leave this item in the list.
