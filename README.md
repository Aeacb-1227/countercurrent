# Countercurrent

**An evidence-first competitive intelligence engine for Pokémon GO PvP.**

Countercurrent aims to build consistently effective teams from verified mechanics, observed player decisions, full 3v3 simulations, and the owner's Pokémon collection. Popularity and PvPoke rank are **not** species exclusion rules. Novelty is not a goal in itself: uncommon moves and Pokémon must demonstrate value against realistic counterplay.

**Status:** Research and data infrastructure is functional; **human-behavior calibration and production-grade team optimization are not completed**. Nothing in the current repository establishes a dependable ladder win-rate prediction or an automatically optimal team.

## What works today

- Complete imported PvPoke source snapshot dated October 4, 2026: 1,751 Pokémon/form records and 352 moves, including released and unreleased source entries.
- Fast, fail-closed source validation, provenance audit, signed-off review boundary for updates, versioned diff reports.
- Move-pool enumeration preserving source Elite, legacy, form-change, and special-extra-move distinctions.
- Exact-IV stat/CP arithmetic using pinned CP multipliers and level bounds; scan every allowed IV spread, *without assuming the owner's IVs*.
- JSONL battle-evidence model preserving unknown opponents and separating format, rating band, dates and source kinds.
- Migrated research battle simulator plus CI tests. Code parity for every special mechanic and empirical policy accuracy remains unproven.
- Configured GitHub CI and scheduled Game Master checks that generate audit artifacts and review issues.

## Run locally

Requirements: Python 3.12+; the core tools use the Python standard library.

```bash
python -m unittest discover -s tests -v
(cd research_engine && python -m unittest discover -p 'test_*.py' -v)
```

Inspect explicit IVs and your level-bound options:

```bash
python -m countercurrent.cli stats quagsire --ivs 6/14/13
python -m countercurrent.cli ivs cramorant --top 5
python -m countercurrent.cli ivs cramorant --min-ivs 10/10/10 --top 5
```

Inspect **all source-declared** move combinations and access flags, without meta rank filtering:

```bash
python -m countercurrent.cli moves melmetal
python -m countercurrent.cli moves cramorant --list-sets
```

Analyze observational lead data without inventing unobserved backline moves (requires a separately collected evidence file):

```bash
python -m countercurrent.cli meta --input observations.jsonl --format-id great-league-mega --league great --source-kind firsthand --as-of 2026-10-09 --rating-min 1900 --rating-max 2300
```

Fetch a new public source snapshot and produce a comparison against the pinned version (internet required):

```bash
python -m countercurrent.source_monitor --output build/source-monitor
python -m countercurrent.alert_report --diff build/source-monitor/diff.json --manifest build/source-monitor/current-manifest.json
```

## Design and evidence safeguards

- [Engine research specification](docs/ENGINE_DESIGN.md)
- [Source provenance and limitations](docs/DATA_PROVENANCE.md)
- [Pinned PvPoke MIT license](third_party/PVPOKE_LICENSE.txt)
- [Original owner GBL mechanical research](research_engine/)

The owner has a **positive ownership overlay**: items not listed are unknown, not unowned. Individual IV/specimen data and resource constraints must not bias initial candidate discovery. A third-party `released` flag never independently establishes game availability. Source-detected mechanics changes require review, not blind promotion.

## Experimental observed-decision prediction

The first predictive research layer is available on the development branch:

- `countercurrent/decision_evidence.py` tracks **observed** opponent shield decisions and preserves the conditions visible at the time.
- `countercurrent/shield_model.py` estimates cautious shield probabilities, backs off when contexts are sparse, and refuses to guess if evidence is insufficient.
- It uses a **chronological, battle-group-separated test split** and reports Brier score and log loss against a source baseline.
- `countercurrent/owner_log_adapter.py` imports reviewed historical CSV as **self-reported** observations, without fabricating hidden Pokémon, moves, or frame-level decisions.

### Import owner battle history

```bash
python -m countercurrent.cli import-owner-log --input GBL_BATTLE_LOG.csv --cup "Mega Edition" --format-id great-mega --output observations/owner-great-mega.jsonl
```

### Evaluate observed shield decisions

```bash
python -m countercurrent.cli evaluate-shields --input evidence/shields.jsonl --format-id great-mega --league great --source-kind firsthand --role opponent --as-of 2026-10-09
```

**No held-out results from real human shield decisions are established yet.** The model is currently supported by unit fixtures, and must not claim live win rates or calibrated opponent responses until real data and validation are available. See [prediction validation criteria](docs/PREDICTION_VALIDATION.md).

## Experimental opponent action and hidden-team evidence

Countercurrent also accepts manually reviewed *legal decision opportunities* for charge timing (`throw`/`hold`), switching (`switch`/`stay`), and individual **observed** charged attack casts. Each requires a traceable evidence reference and is scoped by date, rating, league, format, and source type.

```bash
python -m countercurrent.cli evaluate-actions --input evidence/opportunities.jsonl --kind charge_timing --format-id great-mega --league great --source-kind firsthand --role opponent --as-of 2026-10-09
python -m countercurrent.cli evaluate-casts --input evidence/casts.jsonl --species cramorant --format-id great-mega --league great --source-kind firsthand --role opponent --as-of 2026-10-09
python -m countercurrent.cli observed-backlines --input evidence/teams.jsonl --format-id great-mega --league great --source-kind firsthand --lead morpeko --as-of 2026-10-09
```

All three commands **abstain or return explicitly observational evidence** when source data is inadequate. Missing backliners are censored, not guessed. Cast attack frequencies do not establish which two moves a player equipped; `hold` and `stay` require proof of a legal alternative. Predictions here remain **unvalidated on actual human opponent decisions**.

See [action and hidden-team evidence](docs/ACTION_AND_BACKLINE_EVIDENCE.md) for event formats, confidence gates, and validation limits.

## Privacy-controlled recordings and unbiased roster priorities

Countercurrent now includes **local-only, owner-controlled** modules. Neither
module pushes private data to GitHub, connects to a cloud training service,
or pretends a live-data feed exists.

### Private evidence vault

```bash
# Choose a local path OUTSIDE the repository.
python -m countercurrent.private_cli vault-add \
  --vault ~/countercurrent-private/evidence \
  --input ~/Videos/my-match.mp4 \
  --kind personal_video --provenance human_gbl

python -m countercurrent.private_cli vault-list \
  --vault ~/countercurrent-private/evidence
```

Raw videos start unreviewed with **training and export disabled**. Retention
defaults to 30 days for videos and 90 days for annotations/references;
review, consent, expiry and cascading purge are controlled through
`vault-set`, `vault-expire` and `vault-purge`. Local files are **not
automatically encrypted or securely wiped from backups**. Read
[private evidence policy](docs/PRIVATE_EVIDENCE_POLICY.md) for details and
external-source rights limitations.

### Personal roster and Elite move checks

```bash
python -m countercurrent.private_cli roster-import \
  --input GBL_OWNED_ROSTER_FLAGS_V2.csv \
  --output ~/countercurrent-private/roster.private.json

python -m countercurrent.private_cli roster-add-specimen \
  --roster ~/countercurrent-private/roster.private.json \
  --species melmetal --id owned-melmetal-1 \
  --fast THUNDER_SHOCK --charged DOUBLE_IRON_BASH \
  --charged DYNAMIC_PUNCH --evidence user_confirmed \
  --built yes --output ~/countercurrent-private/roster-v2.private.json

python -m countercurrent.private_cli roster-audit \
  --roster ~/countercurrent-private/roster-v2.private.json
```

Moves are verified against the pinned reference learnset, with Elite and
legacy flags and explicit evidence status. User-verified equipped moves
are separate from Elite TM inventory. No IV, CP or form is invented.

### Unranked build-readiness checks (no strategic ranks yet)

The engine is **not complete enough to rank Pokémon strategically**. Until
independent full-team optimization and real-world validation pass, no species
receives a strategy rank, score, "best next build" priority or recommendation
to spend resources. A readiness checklist can still inspect user-confirmed
moves, Elite/legacy flags, build completion and ownership unknowns.

```bash
python -m countercurrent.private_cli build-gaps \
  --roster ~/countercurrent-private/roster-v2.private.json \
  --candidates ~/countercurrent-private/unranked-candidate-checks.jsonl \
  --format-id great-mega
```

Candidate inputs must be **unranked**. Older files containing
`objective_rank` or a strategic score are rejected. The output lists
`candidate_checks`, `requires_attention` and `confirmed_ready` in
alphabetical order, explicitly **not** strength order. Unknown ownership is
never interpreted as missing.

See [roster and readiness policy](docs/ROSTER_AND_BUILD_PRIORITIES.md) for
supported fields and validation limits.

## Matchup-aware IV scouting

Countercurrent now evaluates **all CP-feasible IV spreads** against the
mirror and other specifically selected Pokémon, not merely stat-product
rankings. It reports static Fast Move breakpoints, defensive bulkpoints,
HP survival-hit thresholds, and full-precision conditional CMP, using
multiple opponent IV scenarios and optionally specific opponent IVs.

```bash
python -m countercurrent.cli compare-ivs cramorant --focal-fast PECK --opponent melmetal --opponent altaria
python -m countercurrent.cli compare-ivs cramorant --ivs 6/14/13 --opponent altaria --opponent-ivs altaria:15/15/15
```

Core high-Attack, high-Defense, high-HP, high-bulk and stat-product spreads
always appear even when additional niche profiles are truncated.

**These numbers are isolated move/hit comparisons, not predicted battle
win rates.** The existing **private roster and unranked readiness commands above**
remain the canonical account system. Candidate movesets are researched without using roster status; the roster
then checks Elite/legacy move claims and readiness. Strategic ranks remain disabled. Unknown ownership remains unknown.

For public battle evidence, prefer URL-only references instead of
downloading high-volume footage and choose high-skill recordings using
dated Elo or competitive credentials, visible context and quality checks.
See [IV scouting and footage standards](docs/IV_SCOUTING_AND_PUBLIC_FOOTAGE.md).

## Planned progression

1. Complete automated independent source checks, source-revision gates and current rules/availability verification.
2. Independently validate ordinary and advanced 3v3 simulation against upstream trajectories.
3. Connect permissioned observed meta sources, with dates, rating bands, censoring and sample-bias handling.
4. Calibrate realistic shield, charged-move and switch policies on held-out player evidence.
5. Develop adversarial full-team optimization, lineup execution playbooks and evidence-based rotation triggers.
6. Add the owner's actual built/specimen roster as a *separate* finalist overlay and deliver a usable interface.

GitHub scheduled workflows must be merged to the default branch before automatic schedules run. They can run late or be skipped. This is a maintained software project, not continuous processing inside a ChatGPT conversation.

Source data and reference material from [PvPoke](https://github.com/pvpoke/pvpoke), copyright its contributors under the MIT license. See `third_party/PVPOKE_LICENSE.txt`.
