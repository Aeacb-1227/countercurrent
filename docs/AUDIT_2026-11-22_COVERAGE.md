# Audit coverage list, 22 November 2026

Every file tracked on branch `audit/pre-season-2026-12` (471 files,
including the new test). Generated from `git ls-files`, the combined coverage
data of both test suites, and the audit notes in
`docs/AUDIT_2026-11-22_PRE_SEASON.md`.

How to read the "Review" column, honestly:

- **read in full** (12 files): every line read by hand.
- **targeted read** (17 files): the named part read by hand.
- **automated checks only** (442 files): not read line by line. Covered by
  the checks in the "Checks" column and by running both test suites
  (830 + 345 tests, all passing) and `scripts/offline_smoke.py`.

So every file was checked, but not every line was read by a person. The
repository has about 44,000 lines of Python.

Line coverage across both suites: 90% overall.

| File | Kind | Checks | Review | Status |
| --- | --- | --- | --- | --- |
| `.github/workflows/battle-coverage.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/ci.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/elapsed-clock-regression.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/halloween-oct28-symmetry-audit.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/high-end-research.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/loadout-atlas.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/mega-halloween-holdout.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/mega-halloween-research.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/monitor.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/public-counterplay-regression.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.github/workflows/public-shield-regression.yml` | CI config | YAML parses; every module and script it runs exists; not modified (another branch owns workflows) | automated checks only | no issue found |
| `.gitignore` | config | present | automated checks only | no issue found |
| `AGENTS.md` | doc | relative links resolve; backtick paths checked | read in full | changed in PR #149 |
| `README.md` | doc | relative links resolve; backtick paths checked | targeted read: commands | no issue found |
| `START_HERE_COUNTERCURRENT.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `countercurrent/__init__.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `countercurrent/__main__.py` | module | compiles; ruff F/E9/B/PLE; line coverage 0% | automated checks only | no issue found; not covered by tests |
| `countercurrent/action_evidence.py` | module | compiles; ruff F/E9/B/PLE; line coverage 88% | automated checks only | no issue found |
| `countercurrent/action_model.py` | module | compiles; ruff F/E9/B/PLE; line coverage 94% | automated checks only | no issue found |
| `countercurrent/adaptive_search.py` | module | compiles; ruff F/E9/B/PLE; line coverage 89% | automated checks only | no issue found |
| `countercurrent/alert_report.py` | module | compiles; ruff F/E9/B/PLE; line coverage 77% | automated checks only | no issue found |
| `countercurrent/app.py` | module | compiles; ruff F/E9/B/PLE; line coverage 83% | automated checks only | changed in PR #149 |
| `countercurrent/backline_evidence.py` | module | compiles; ruff F/E9/B/PLE; line coverage 93% | automated checks only | no issue found |
| `countercurrent/battle_catalog.py` | module | compiles; ruff F/E9/B/PLE; line coverage 96% | read in full | no issue found |
| `countercurrent/battle_coverage.py` | module | compiles; ruff F/E9/B/PLE; line coverage 79% | targeted read: CLI for checklist | no issue found |
| `countercurrent/battle_evaluation.py` | module | compiles; ruff F/E9/B/PLE; line coverage 87% | automated checks only | no issue found |
| `countercurrent/benchmark.py` | module | compiles; ruff F/E9/B/PLE; line coverage 91% | automated checks only | no issue found |
| `countercurrent/build_priorities.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `countercurrent/candidate_pipeline.py` | module | compiles; ruff F/E9/B/PLE; line coverage 42% | automated checks only | no issue found |
| `countercurrent/candidate_universe.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `countercurrent/catalog.py` | module | compiles; ruff F/E9/B/PLE; line coverage 93% | targeted read: battle stats, stat product | changed in PR #149 |
| `countercurrent/charge_strategy.py` | module | compiles; ruff F/E9/B/PLE; line coverage 96% | automated checks only | changed in PR #149 |
| `countercurrent/cli.py` | module | compiles; ruff F/E9/B/PLE; line coverage 91% | automated checks only | changed in PR #149 |
| `countercurrent/competitive_pipeline.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `countercurrent/coverage_history.py` | module | compiles; ruff F/E9/B/PLE; line coverage 93% | automated checks only | no issue found |
| `countercurrent/cpm_source_monitor.py` | module | compiles; ruff F/E9/B/PLE; line coverage 78% | automated checks only | no issue found |
| `countercurrent/cup_config.py` | module | compiles; ruff F/E9/B/PLE; line coverage 85% | read in full | changed in PR #149 |
| `countercurrent/decision_evidence.py` | module | compiles; ruff F/E9/B/PLE; line coverage 91% | automated checks only | no issue found |
| `countercurrent/decision_timeline.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `countercurrent/engine_contract.py` | module | compiles; ruff F/E9/B/PLE; line coverage 95% | automated checks only | changed in PR #149 |
| `countercurrent/evidence_schema.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `countercurrent/evidence_vault.py` | module | compiles; ruff F/E9/B/PLE; line coverage 87% | automated checks only | no issue found |
| `countercurrent/execution_sensitivity.py` | module | compiles; ruff F/E9/B/PLE; line coverage 92% | automated checks only | no issue found |
| `countercurrent/exhaustive_search.py` | module | compiles; ruff F/E9/B/PLE; line coverage 81% | read in full | changed in PR #149 |
| `countercurrent/experiment_cache.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | targeted read: engine_fingerprint, cache keys | no issue found |
| `countercurrent/experiments.py` | module | compiles; ruff F/E9/B/PLE; line coverage 91% | automated checks only | changed in PR #149 |
| `countercurrent/guided_search.py` | module | compiles; ruff F/E9/B/PLE; line coverage 95% | automated checks only | no issue found |
| `countercurrent/iv_analysis.py` | module | compiles; ruff F/E9/B/PLE; line coverage 93% | targeted read: IV ranking | no issue found |
| `countercurrent/job_history.py` | module | compiles; ruff F/E9/B/PLE; line coverage 89% | automated checks only | no issue found |
| `countercurrent/learning_report.py` | module | compiles; ruff F/E9/B/PLE; line coverage 62% | automated checks only | no issue found |
| `countercurrent/legality.py` | module | compiles; ruff F/E9/B/PLE; line coverage 93% | automated checks only | no issue found |
| `countercurrent/loadout_atlas.py` | module | compiles; ruff F/E9/B/PLE; line coverage 82% | targeted read: version and partition ids | changed in PR #149 |
| `countercurrent/loadout_tradeoffs.py` | module | compiles; ruff F/E9/B/PLE; line coverage 80% | targeted read: CLI for checklist | no issue found |
| `countercurrent/matchup_ivs.py` | module | compiles; ruff F/E9/B/PLE; line coverage 91% | automated checks only | changed in PR #149 |
| `countercurrent/meta_distribution.py` | module | compiles; ruff F/E9/B/PLE; line coverage 0% | automated checks only | not imported yet; owner: keep and use for usage weighting |
| `countercurrent/meta_opponent_log.py` | module | compiles; ruff F/E9/B/PLE; line coverage 92% | automated checks only | no issue found |
| `countercurrent/move_cast_evidence.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `countercurrent/move_cast_model.py` | module | compiles; ruff F/E9/B/PLE; line coverage 93% | automated checks only | no issue found |
| `countercurrent/moveset_dominance.py` | module | compiles; ruff F/E9/B/PLE; line coverage 85% | read in full | no issue found |
| `countercurrent/moveset_search.py` | module | compiles; ruff F/E9/B/PLE; line coverage 83% | automated checks only | no issue found |
| `countercurrent/observations.py` | module | compiles; ruff F/E9/B/PLE; line coverage 89% | automated checks only | changed in PR #149 |
| `countercurrent/official_formats.py` | module | compiles; ruff F/E9/B/PLE; line coverage 88% | automated checks only | changed in PR #149 |
| `countercurrent/opponent_scenario.py` | module | compiles; ruff F/E9/B/PLE; line coverage 87% | automated checks only | no issue found |
| `countercurrent/optimization_runner.py` | module | compiles; ruff F/E9/B/PLE; line coverage 80% | automated checks only | no issue found |
| `countercurrent/order_search.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `countercurrent/owner_log_adapter.py` | module | compiles; ruff F/E9/B/PLE; line coverage 85% | automated checks only | no issue found |
| `countercurrent/policy_evaluator.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `countercurrent/precomputation_contracts.py` | module | compiles; ruff F/E9/B/PLE; line coverage 92% | automated checks only | no issue found |
| `countercurrent/private_cli.py` | module | compiles; ruff F/E9/B/PLE; line coverage 91% | automated checks only | changed in PR #149 |
| `countercurrent/public_knowledge.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `countercurrent/public_meta_intake.py` | module | compiles; ruff F/E9/B/PLE; line coverage 75% | automated checks only | no issue found |
| `countercurrent/ready_collection.py` | module | compiles; ruff F/E9/B/PLE; line coverage 88% | automated checks only | changed in PR #149 |
| `countercurrent/recommendation_feedback.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `countercurrent/roster.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | changed in PR #149 |
| `countercurrent/rulesets.py` | module | compiles; ruff F/E9/B/PLE; line coverage 95% | automated checks only | no issue found |
| `countercurrent/run_search.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `countercurrent/scenario_ensemble.py` | module | compiles; ruff F/E9/B/PLE; line coverage 85% | automated checks only | no issue found |
| `countercurrent/search_pipeline.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `countercurrent/search_proposals.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `countercurrent/search_quality.py` | module | compiles; ruff F/E9/B/PLE; line coverage 96% | automated checks only | no issue found |
| `countercurrent/shield_duel.py` | module | compiles; ruff F/E9/B/PLE; line coverage 95% | read in full | no issue found |
| `countercurrent/shield_model.py` | module | compiles; ruff F/E9/B/PLE; line coverage 97% | automated checks only | no issue found |
| `countercurrent/source_audit.py` | module | compiles; ruff F/E9/B/PLE; line coverage 76% | automated checks only | changed in PR #149 |
| `countercurrent/source_cup_filters.py` | module | compiles; ruff F/E9/B/PLE; line coverage 85% | automated checks only | no issue found |
| `countercurrent/source_distinctiveness.py` | module | compiles; ruff F/E9/B/PLE; line coverage 84% | targeted read: CLI for checklist | changed in PR #149 |
| `countercurrent/source_monitor.py` | module | compiles; ruff F/E9/B/PLE; line coverage 79% | targeted read: CLI for checklist | no issue found |
| `countercurrent/special_adapters.py` | module | compiles; ruff F/E9/B/PLE; line coverage 96% | automated checks only | no issue found |
| `countercurrent/stat_precompute.py` | module | compiles; ruff F/E9/B/PLE; line coverage 81% | targeted read: partition digest | no issue found |
| `countercurrent/strategy_intelligence.py` | module | compiles; ruff F/E9/B/PLE; line coverage 94% | automated checks only | no issue found |
| `countercurrent/strategy_space.py` | module | compiles; ruff F/E9/B/PLE; line coverage 94% | automated checks only | no issue found |
| `countercurrent/team_characteristics.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `countercurrent/team_coaching_contracts.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `countercurrent/team_optimizer.py` | module | compiles; ruff F/E9/B/PLE; line coverage 96% | automated checks only | no issue found |
| `countercurrent/team_pressure_audit.py` | module | compiles; ruff F/E9/B/PLE; line coverage 88% | automated checks only | no issue found |
| `countercurrent/team_roster_overlay.py` | module | compiles; ruff F/E9/B/PLE; line coverage 97% | automated checks only | no issue found |
| `countercurrent/team_search.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | targeted read: team scoring path | changed in PR #149 |
| `countercurrent/today_log.py` | module | compiles; ruff F/E9/B/PLE; line coverage 89% | automated checks only | no issue found |
| `countercurrent/trait_index.py` | module | compiles; ruff F/E9/B/PLE; line coverage 93% | targeted read: CLI for checklist | changed in PR #149 |
| `countercurrent/validation.py` | module | compiles; ruff F/E9/B/PLE; line coverage 83% | automated checks only | no issue found |
| `countercurrent/web/app.css` | dashboard/script (JS) | present | automated checks only | no issue found |
| `countercurrent/web/app.js` | dashboard/script (JS) | node --check | automated checks only | no issue found |
| `countercurrent/web/index.html` | dashboard/script (JS) | present | automated checks only | no issue found |
| `countercurrent/workspace_state.py` | module | compiles; ruff F/E9/B/PLE; line coverage 91% | automated checks only | no issue found |
| `data/battle_logs/2026-10-10-reported-session.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-10-reported-source.json` | data | parses | automated checks only | no issue found |
| `data/battle_logs/2026-10-10-reported-transcribed.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/battle_logs/2026-10-10-reported.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-11-reported-session.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-11-reported-source.json` | data | parses | automated checks only | no issue found |
| `data/battle_logs/2026-10-11-reported-transcribed.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/battle_logs/2026-10-11-reported.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-12-reported-session.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-12-reported-source.json` | data | parses | automated checks only | no issue found |
| `data/battle_logs/2026-10-12-reported.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-12-reported.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/battle_logs/2026-10-13-reported-session.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-13-reported-source.json` | data | parses | automated checks only | no issue found |
| `data/battle_logs/2026-10-13-reported.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-13-reported.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/battle_logs/2026-10-28-reported-halloween-session.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-28-reported-halloween-source.json` | data | parses | automated checks only | no issue found |
| `data/battle_logs/2026-10-28-reported-halloween.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-28-reported-halloween.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/battle_logs/2026-10-29-reported-halloween-session.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-29-reported-halloween-source.json` | data | parses | automated checks only | no issue found |
| `data/battle_logs/2026-10-29-reported-halloween.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-10-29-reported-halloween.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/battle_logs/2026-11-04-reported-session.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-11-04-reported-source.json` | data | parses | automated checks only | no issue found |
| `data/battle_logs/2026-11-04-reported.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-11-04-reported.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/battle_logs/2026-11-06-received-session.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-11-06-received.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-11-06-received.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/battle_logs/2026-11-06-recovered-set-summaries.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/battle_logs/2026-11-06-recovered-set-summaries.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/battle_logs/HISTORICAL_IMPORT_2026-11-06.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `data/battle_logs/README.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `data/cups/2026-go-laic.json` | data | parses; loads under stricter rule validation | automated checks only | no issue found |
| `data/cups/open-great-league.json` | data | parses; loads under stricter rule validation | automated checks only | no issue found |
| `data/meta/2026-10-10-reported-opponents.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/meta/2026-10-11-reported-opponents.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/meta/2026-10-12-reported-opponents.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/meta/2026-10-13-reported-opponents.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/meta/2026-10-28-reported-halloween-opponents.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/meta/2026-10-29-reported-halloween-opponents.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/meta/2026-11-04-reported-opponents.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/meta/2026-11-06-public-usage-snapshot.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/meta/2026-11-06-public-usage-snapshot.txt` | data | read by tests/loaders | automated checks only | no issue found |
| `data/meta/2026-11-06-received-opponents.csv` | data | no ragged rows | automated checks only | no issue found |
| `data/meta/README.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `data/pvpoke/gamemaster.json` | data | parses | automated checks only | no issue found |
| `data/pvpoke/review-2026-10-12.json` | data | parses | automated checks only | no issue found |
| `data/pvpoke/review-2026-10-31.json` | data | parses | automated checks only | no issue found |
| `data/reference/cpms_pvpoke.json` | data | parses | read in full | no issue found |
| `data/reference/historical_access.json` | data | parses | automated checks only | no issue found |
| `data/reference/pvpoke_parity_2026-11-22.json` | data | parses | automated checks only | changed in PR #149 |
| `data/research/review-2026-10-13.json` | data | parses | automated checks only | no issue found |
| `docs/2026_TURN_MECHANICS_PARITY.md` | doc | relative links resolve; backtick paths checked | targeted read: post-charge decision | no issue found |
| `docs/ACTIONS_BUDGET.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/ACTION_AND_BACKLINE_EVIDENCE.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/ADAPTIVE_SEARCH.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/ADJUDICATION_AND_HOLDOUT_GATES.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/ANDROID.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/APP_PRODUCT_CONCEPT.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/AUDIT_2026-10-09.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/AUDIT_2026-10-10.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/AUDIT_2026-10-11.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/AUDIT_2026-11-22_COVERAGE.md` | doc | relative links resolve; backtick paths checked | automated checks only | changed in PR #149 |
| `docs/AUDIT_2026-11-22_PRE_SEASON.md` | doc | relative links resolve; backtick paths checked | automated checks only | changed in PR #149 |
| `docs/AUDIT_OBJECTIVE_CHAIN_DISCRETE_STATE_2026-10-10.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/AUDIT_OBJECTIVE_CHAIN_FOLLOWUP_2026-10-10.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/AUDIT_SOURCE_FACT_CHAIN_2026-10-31.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/BATTLE_RESULT_INTEGRITY.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/BUG_REVIEW_2026-10-12.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/CATCH_GUARD_2026-10-30.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/CHARGE_STRATEGIES.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/CHATGPT_RUNBOOK.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/COMPETITOR_REVIEW_2026_10_09.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/COMPLETION_CHECKPOINT_2026-10-12.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/COMPLETION_PLAN.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/COVERAGE_BANKING.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/CURRENT_PLAN.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/DATA_PROVENANCE.md` | doc | relative links resolve; backtick paths checked | targeted read: review chain | no issue found |
| `docs/DELIVERY_STATUS.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/DURABLE_JOBS.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/DURABLE_WORKSPACE.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/DYNAMIC_ENTRIES_2026-11-05.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/ELAPSED_SWITCH_CLOCK_2026-11-06.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/ENGINE_API.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/ENGINE_DESIGN.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/EXECUTION_SENSITIVITY.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/EXHAUSTIVE_SEARCH.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/EXPERIMENTAL_GREAT_MEGA_STRESS_2026_10_10.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/FINISHING_STATUS.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/GROUNDED_AND_MODELED.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/HINDSIGHT_FREE_COACH.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/HISTORICAL_BATTLE_COVERAGE_2026-11-05.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/HUMAN_STUDY_SOURCES.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/ISSUE_STATUS_2026-10-12.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/IV_SCOUTING_AND_PUBLIC_FOOTAGE.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/JOINT_CHARGE_SEARCH.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/LAIC_2026_EXHAUSTIVE_TOP.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/LITTLE_CUP_RESEARCH_2026-10-13.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/LITTLE_CUP_SHADOW_TORCHIC_RESULTS_2026-10-13.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/LOADOUT_ATLAS_2026-11-05.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/LOADOUT_TRADEOFFS.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/LOCAL_EVIDENCE_AND_ROSTER.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/MEGA_FORMAT_SUPPORT.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/MEGA_HALLOWEEN_2026.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/MEGA_HALLOWEEN_FINALISTS_2026-10-27.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/MEGA_INTEGRATION_2026-10-30.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/MEGA_PROFILE_COVERAGE_2026-11-05.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/MOVESET_ROLE_ATLAS_IMPLEMENTATION_PLAN_2026-11-04.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/OBJECTIVE_DATA_COMPLETION_HANDOFF.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/OBSERVABLE_POLICIES.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/OFFICIAL_FORMAT_GATE.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/OPPONENT_ENSEMBLES.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/PAIRED_REVIEWER_VALIDATION.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/PHASE_TRACE_PARITY.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/PRACTICAL_GBL_ENGINE_PLAN_2026-11-04.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/PREDICTION_VALIDATION.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/PRIVATE_EVIDENCE_POLICY.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/PUBLIC_CMP_COUNTERPLAY_2026-11-06.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/PUBLIC_COUNTERPLAY_2026-11-06.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/PUBLIC_ENERGY_ENDGAME_2026-10-30.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/PUBLIC_NUKE_SHIELD_2026-11-06.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/READY_COLLECTION.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/RECORDED_ACTION_REPLAY.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/RELEASE_LEGALITY.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/REPLAY_INITIAL_STATE_ENSEMBLE.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/RESUME_AUDIT_2026-10-30.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/REVEALED_COUNTER_SWITCH_2026-11-06.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/ROSTER_AND_BUILD_PRIORITIES.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/RULESET_PREFLIGHT.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/RUNNING_COUNTERCURRENT.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/SEARCH_QUALITY.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/SOURCE_DISTINCTIVENESS.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/SOURCE_REVIEW_2026-10-12.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/SOURCE_REVIEW_2026-10-31.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/SPECIAL_AND_MULTILEAGUE_2026-10-13.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/STRATEGY_INTELLIGENCE_2026-11-05.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/SURVIVAL_CHOICES_2026-11-01.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/TEAMWIDE_SHIELD_RESERVE_2026-11-06.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/TEAM_COACHING_AND_LEARNING.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/TEAM_PRESSURE_AUDIT.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/TIMED_BANKING_2026-11-06.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/TODO_FOR_AGENTS.md` | doc | relative links resolve; backtick paths checked | read in full | changed in PR #149 |
| `docs/TRAIT_TAXONOMY.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/VIDEO_OBSERVATION_PARITY.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/research/2026-10-27-mega-halloween-anti-meta-forecast.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/research/2026-10-28-mega-halloween-reassessment.md` | doc | relative links resolve; backtick paths checked | automated checks only | no issue found |
| `docs/schemas/team-builder-request-v1.schema.json` | data/config | parses | automated checks only | no issue found |
| `examples/agent-core.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/agent-open.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/agent-survival-open.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/agent-unusual-loadout.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/atlas-team-search-hypothesis.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/charge-strategy-hypothesis.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/core-search.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/coverage-bank-hypothesis.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/empty-human-evidence.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/execution-hypothesis.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/fictional-ready-roster.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/high-end-gl-mega-20261010.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/holdout.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/joint-charge-review.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/little-cup-preparation.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/little-cup-shadow-torchic-hundo.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/mega-halloween-20261027.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/mega-halloween-anti-meta-forecast-20261027.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/mega-halloween-anti-meta-holdout-20261027.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/mega-halloween-holdout-20261027.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/mega-halloween-oct28-mirror-calibration.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/mega-halloween-oct28-quick.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/mega-halloween-oct28-reassessment.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/mega-halloween.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/opponent-evidence-hypothesis.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/optimize.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/public-counterplay-adversarial.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/public-endgame-review.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/public-shield-counterplay-hypothesis.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/ready-collection-hypothesis.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/review.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/search-quality-core.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/survival-review.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `examples/team-reserve-counterplay-hypothesis.json` | data | parses; species/moves vs Game Master (new test) | automated checks only | no issue found |
| `research_engine/__init__.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `research_engine/battle_state_core.py` | module | compiles; ruff F/E9/B/PLE; line coverage 95% | targeted read: damage, CMP, imports | changed in PR #149 |
| `research_engine/charge_phases.py` | module | compiles; ruff F/E9/B/PLE; line coverage 82% | automated checks only | no issue found |
| `research_engine/contextual_battle_features.py` | module | compiles; ruff F/E9/B/PLE; line coverage 39% | automated checks only | no issue found |
| `research_engine/elapsed_clock.py` | module | compiles; ruff F/E9/B/PLE; line coverage 94% | automated checks only | no issue found |
| `research_engine/execution_inputs.py` | module | compiles; ruff F/E9/B/PLE; line coverage 98% | automated checks only | no issue found |
| `research_engine/gamemaster_settings.py` | module | compiles; ruff F/E9/B/PLE; line coverage 89% | automated checks only | no issue found |
| `research_engine/heldout_evidence_audit.py` | module | compiles; ruff F/E9/B/PLE; line coverage 96% | automated checks only | no issue found |
| `research_engine/live_battle_data_adapter.py` | module | compiles; ruff F/E9/B/PLE; line coverage 89% | automated checks only | changed in PR #149 |
| `research_engine/meta_response_model.py` | module | compiles; ruff F/E9/B/PLE; line coverage 44% | automated checks only | changed in PR #149 |
| `research_engine/observable_policy.py` | module | compiles; ruff F/E9/B/PLE; line coverage 96% | automated checks only | no issue found |
| `research_engine/observational_parity.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `research_engine/ordinary_team_battle.py` | module | compiles; ruff F/E9/B/PLE; line coverage 93% | targeted read: run_battle stay policy (parity rerun) | changed in PR #149 |
| `research_engine/phase_trace_parity.py` | module | compiles; ruff F/E9/B/PLE; line coverage 83% | automated checks only | no issue found |
| `research_engine/pinned_pvpoke_scalars.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | read in full | no issue found |
| `research_engine/public_battle_history.py` | module | compiles; ruff F/E9/B/PLE; line coverage 92% | automated checks only | no issue found |
| `research_engine/public_combat.py` | module | compiles; ruff F/E9/B/PLE; line coverage 90% | automated checks only | no issue found |
| `research_engine/public_counterplay.py` | module | compiles; ruff F/E9/B/PLE; line coverage 94% | automated checks only | changed in PR #149 |
| `research_engine/public_endgame.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `research_engine/public_energy.py` | module | compiles; ruff F/E9/B/PLE; line coverage 98% | automated checks only | no issue found |
| `research_engine/public_shield_threat.py` | module | compiles; ruff F/E9/B/PLE; line coverage 92% | automated checks only | changed in PR #149 |
| `research_engine/public_survival.py` | module | compiles; ruff F/E9/B/PLE; line coverage 96% | automated checks only | no issue found |
| `research_engine/public_team_shield.py` | module | compiles; ruff F/E9/B/PLE; line coverage 91% | automated checks only | no issue found |
| `research_engine/recorded_action_replay.py` | module | compiles; ruff F/E9/B/PLE; line coverage 89% | automated checks only | no issue found |
| `research_engine/replay_initial_state_ensemble.py` | module | compiles; ruff F/E9/B/PLE; line coverage 86% | automated checks only | no issue found |
| `research_engine/reviewer_adjudication.py` | module | compiles; ruff F/E9/B/PLE; line coverage 87% | automated checks only | changed in PR #149 |
| `research_engine/reviewer_reconciliation.py` | module | compiles; ruff F/E9/B/PLE; line coverage 95% | automated checks only | changed in PR #149 |
| `research_engine/scenario_policy_battery.py` | module | compiles; ruff F/E9/B/PLE; line coverage 98% | automated checks only | changed in PR #149 |
| `research_engine/source_fact_chain.py` | module | compiles; ruff F/E9/B/PLE; line coverage 93% | automated checks only | no issue found |
| `research_engine/special_mechanics_state.py` | module | compiles; ruff F/E9/B/PLE; line coverage 95% | automated checks only | changed in PR #149 |
| `research_engine/test_2026_source_turn_boundaries.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_2026_turn_order_evidence.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_banked_coverage_policy.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `research_engine/test_battle_state_core.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | changed in PR #149 |
| `research_engine/test_charge_allowlists.py` | module | compiles; ruff F/E9/B/PLE; line coverage 98% | automated checks only | no issue found |
| `research_engine/test_charge_phases.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_elapsed_clock.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_evidence_governance.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `research_engine/test_execution_inputs.py` | module | compiles; ruff F/E9/B/PLE; line coverage 94% | automated checks only | no issue found |
| `research_engine/test_live_battle_data_adapter.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | changed in PR #149 |
| `research_engine/test_objective_chain_state_integrity.py` | module | compiles; ruff F/E9/B/PLE; line coverage 97% | automated checks only | no issue found |
| `research_engine/test_observable_policy.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_observational_parity.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | changed in PR #149 |
| `research_engine/test_ordinary_team_battle.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `research_engine/test_phase_trace_parity.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_public_battle_history.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_public_counterplay.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_public_endgame.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_public_shield_threat.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_public_survival.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `research_engine/test_recorded_action_integration.py` | module | compiles; ruff F/E9/B/PLE; line coverage 98% | automated checks only | changed in PR #149 |
| `research_engine/test_recorded_action_replay.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | changed in PR #149 |
| `research_engine/test_replay_initial_state_ensemble.py` | module | compiles; ruff F/E9/B/PLE; line coverage 98% | automated checks only | changed in PR #149 |
| `research_engine/test_revealed_matchup_policy.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `research_engine/test_reviewer_reconciliation.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_scenario_policy_battery.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_source_fact_chain.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | changed in PR #149 |
| `research_engine/test_special_mechanics_state.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | automated checks only | no issue found |
| `research_engine/test_team_shield_reserve.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_timed_banking.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/test_wrong_charge_inputs.py` | module | compiles; ruff F/E9/B/PLE; line coverage 99% | automated checks only | no issue found |
| `research_engine/type_chart.py` | module | compiles; ruff F/E9/B/PLE; line coverage 100% | read in full | no issue found |
| `scripts/high_end_discovery_20261010.py` | script | compiles; ruff F/E9/B/PLE; line coverage 0% | automated checks only | changed in PR #149; not covered by tests |
| `scripts/offline_smoke.py` | script | compiles; ruff F/E9/B/PLE; line coverage 0% | automated checks only | no issue found; run by hand: pass |
| `scripts/pvpoke_parity/README.md` | doc | relative links resolve; backtick paths checked | automated checks only | changed in PR #149 |
| `scripts/pvpoke_parity/harness.js` | dashboard/script (JS) | node --check | automated checks only | changed in PR #149 |
| `scripts/pvpoke_parity/parity.py` | script | compiles; ruff F/E9/B/PLE; not executed by tests | automated checks only | changed in PR #149 |
| `scripts/pvpoke_parity/run_pvpoke.js` | dashboard/script (JS) | node --check | automated checks only | changed in PR #149 |
| `scripts/start-android.sh` | config | bash -n | automated checks only | no issue found |
| `tests/dashboard.test.cjs` | test | node --check; node --test pass | automated checks only | no issue found |
| `tests/test_action_evidence.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_adaptive_search.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_alert_report.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_app.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_audit_regressions.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_backline_evidence.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_banked_policy_workflows.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_battle_evaluation.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_battle_result_integrity.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_benchmark.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_build_priorities.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_candidate_pipeline.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_candidate_universe.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_catalog.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_catch_guard_workflows.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_cell_retention.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_charge_strategy.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_cli.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_committed_owner_log.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_competitive_pipeline.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_composition_boundaries.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_coverage_history.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_cpm_source_monitor.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_cup_config.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | read in full | changed in PR #149 |
| `tests/test_decision_evidence.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_decision_timeline.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_durable_jobs.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_dynamic_form_entries.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_elapsed_clock_integration.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_engine_adapters.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_engine_contract.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_engine_input_snapshots.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_evidence_schema_shapes.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_evidence_scope_integrity.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_evidence_search_workflow.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_evidence_vault.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_example_movesets.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_execution_sensitivity.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_exhaustive_search.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | read in full | changed in PR #149 |
| `tests/test_experiments.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_explicit_build_levels.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_frozen_validation.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_gamemaster_grounding.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_guided_search.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_high_end_team_lab.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_historical_battle_coverage.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_input_boundaries.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_iv_analysis.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_iv_scout_cli.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_job_history.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_joint_charge_search.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_joint_charge_workflows.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_legality.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_loadout_atlas.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_loadout_tradeoffs.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_matchup_ivs.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_mega_charge_strategies.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_mega_halloween.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_mega_profile_coverage.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_mega_rulesets.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_meta_opponent_log.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_move_cast_evidence.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_moveset_dominance.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_multileague.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_observations.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_official_formats.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_optimization_runner.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_owner_log_adapter.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_policy_and_scenarios.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_private_cli.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_public_combat_knowledge.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_public_counterplay_integration.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_public_endgame_workflows.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_public_meta_intake.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_public_shield_policy_integration.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_public_usage_snapshot.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_pvpoke_parity.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | targeted read: new | changed in PR #149 |
| `tests/test_ready_collection.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_recommendation_feedback.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_refinement.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_revealed_policy_integration.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_reviewed_source_2026_10_31.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_reviewed_zoroark_source.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_roster.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_ruleset_preflight.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_run_search.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_scenario_ensemble.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_search_pipeline.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_search_primitive_boundaries.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_search_proposals.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_search_quality.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_shadow_iv_defaults.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_shield_duel.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_shield_phase_commitments.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_source_cup_filters.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_source_distinctiveness.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_source_monitor.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_special_adapters.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_species_coverage.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_stat_cache_numeric_boundaries.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_stat_precompute.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | changed in PR #149 |
| `tests/test_stat_trait_input_boundaries.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_strategy_intelligence.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_survival_workflows.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_team_characteristics.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_team_coaching_contracts.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_team_optimizer.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_team_pressure_audit.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_team_roster_overlay.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_third_adversarial_battery.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_today_log.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_trait_index.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `tests/test_workspace_state.py` | test | compiles; ruff F/E9/B/PLE; run: pass; assertion scan | automated checks only | no issue found |
| `third_party/PVPOKE_LICENSE.txt` | data | present | automated checks only | no issue found |
