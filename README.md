# Countercurrent

**An evidence-first competitive intelligence engine for Pokémon GO PvP.**

Countercurrent aims to build consistently effective teams from verified mechanics, observed player decisions, full 3v3 simulations, and the owner's Pokémon collection. Popularity and PvPoke rank are **not** species exclusion rules. Novelty is not a goal in itself: uncommon moves and Pokémon must demonstrate value against realistic counterplay.

**Status:** Research and data infrastructure is functional; **human-behavior calibration and production-grade team optimization are not completed**. Nothing in the current repository establishes a dependable ladder win-rate prediction or an automatically optimal team.

## What works today

- Complete imported PvPoke source snapshot dated October 4, 2026: 1,751 Pokémon/form records and 352 moves, including released and unreleased source entries.
- Fast, fail-closed source validation, provenance audit, signed-off review boundary for updates, versioned diff reports. The scheduled checker also detects changes to PvPoke's `Pokemon.js` implementation supplying the separately pinned CPM table; this is a **review signal only**, not a confirmed CPM or live Niantic change.
- Move-pool enumeration preserving source Elite, legacy, form-change, and special-extra-move distinctions.
- Exact-IV stat/CP arithmetic using pinned CP multipliers and level bounds; scan every allowed IV spread, *without assuming the owner's IVs*.
- JSONL battle-evidence model preserving unknown opponents and separating format, rating band, dates and source kinds.
- Migrated research battle simulator plus CI tests. Code parity for every special mechanic and empirical policy accuracy remains unproven.
- Configured GitHub CI and scheduled Game Master checks that generate audit artifacts and review issues.

## Experimental team-coaching contracts (not optimization yet)

A source-only API now accepts **open discovery**, building around an explicitly
locked Pokémon/core (including exact moves), or a complete submitted 3v3
team for review. It enumerates alternative fast moves, charged moves,
single-slot species replacements and lead/team orders. It never silently
fills unknown equipped moves, changes a locked slot, or treats source pool
access as live legality. Edits are **unranked hypotheses**, not suggestions
shown as improvements.

The [team coaching and feedback design](docs/TEAM_COACHING_AND_LEARNING.md)
explains how a future independently validated evaluator must compare changes
using identical opponent scenarios, seeds and counterstrategies, report
uncertainty, and distinguish observational outcome feedback from causal proof.
The [source precomputation inventory](countercurrent/precomputation_contracts.py)
audits every source form, all 4,096 IV spreads/form and source-declared ordinary
move-slot possibilities. **This is an exhaustive work plan, not completed
precomputation or simulated rankings.** Full contingent 3v3 human battle trees
cannot be promised as exhaustively precomputed. No team submission or private
result is stored or transmitted by these pure APIs; model training still
requires explicit consent and independent evidence validation.

See [comparative audit and objective validation targets](docs/COMPETITOR_REVIEW_2026_10_09.md) for a feature-level review of established PvP team builders and outstanding superiority benchmarks.

## Search Pokémon by objective traits, not rank cutoffs

Countercurrent now offers a **roster-blind, source-only trait facet index**
covering all pinned Pokémon/forms. It distinguishes **species/form traits**
(defensive weaknesses, resistances and explicitly labeled reference-IV bulk)
from **exact-moveset traits** (Fast Attack energy pacing, Charged Attack
timing/power, coverage, stage effects, self-debuffs and source Elite flags).

A Pokémon can have different trait tags with different Fast/Charged Attack
combinations. Queries can require/exclude traits or allow a limited number
of explicitly reported **near-misses** to find related alternatives. Searches
are paginated over source-declared one/two Charged Attack loadouts, including
unreleased source forms and uncommon choices; **no usage/top-100 rank cutoff**.

~~~bash
python -m countercurrent.trait_index --definitions
python -m countercurrent.trait_index --request /your/private/trait-query.json
~~~

See [the taxonomy and exact query recipes](docs/TRAIT_TAXONOMY.md). This does
**not** assign team-context tags such as safe switch, closer, anti-meta or
counter-lure without independently validated full 3v3 and human-play evidence.
It neither supplies live legality nor produces strategic rankings or build
recommendations.

## Play today: locally record battles without overfitting

A **basic local-only battle tracker** is now available even though
Countercurrent does not yet have a calibrated, validated 3v3 team optimizer.
Keep the lead-first current team unchanged as a reference, and record only
opponents actually seen (one to three), with W/L/T. For example:

```bash
python -m countercurrent.today_log --file "$HOME/.countercurrent/battles.jsonl" add \
  --format great-mega --team "cramorant,melmetal,altaria" \
  --opponents "stunfisk,quagsire" --result L --rating 2050 \
  --moves "Peck|Surf|Fly;Thunder Shock|Rock Slide|Super Power;Dragon Breath|Sky Attack|Dragon Pulse"
python -m countercurrent.today_log --file "$HOME/.countercurrent/battles.jsonl" report \
  --format great-mega --team "cramorant,melmetal,altaria"
```

These names are *user text*, not independently resolved canonical species or
confirmed owned Pokémon. The reporter never silently invents unseen thirds or
moves, and never infers that two Stunfisk sightings among two battles imply a
100% meta frequency. With fewer than 20 battles it displays **raw counts
only**, not estimated percentages. With 20+ it may display personal observed
shares, but it **never converts them directly to GBL-population meta weights**,
automatically changes a team, trains on battle records, or declares strategy
improvements. Date, opponent and team data stay in the explicitly selected
local path outside the Git repository. Reported human matchup outcomes are
still observational, and two teams with different opponents cannot support
an uncontaminated causal conclusion.

With `--moves`, a battle stores all three exact fast/charged movesets,
as **player-reported information** rather than automatically confirmed
in-game move access. Reports now distinguish changes in either members
or movesets: they cannot assign a pooled single-team win share to a
mixture of builds. The `report` command also accepts the same `--moves`
snapshot as an optional exact filter. Existing older local JSONL records
without a move snapshot are still readable and marked as unspecified.

On a phone without Python, note the same structure in chat:
`My lead / swap / closer | Opp lead / seen 2nd / seen 3rd | W or L`.
Unknown opponents are omitted, not invented. This chat note is not
automatically synchronized into the local file or a trained project model.

## Reusable 4,096-IV stat precomputation (actual cache)

Countercurrent now has a **resumable SQLite-backed stat precomputer**.
For each pinned source species/form and a specified CP cap, it computes
every one of the 16×16×16 IV triples, retaining a record even for an
ineligible spread. It uses a source-form / CPM / algorithm checksum,
verifies 4,096 distinct cells and payload integrity on cache reuse, and
invalidates data when the formula's relevant dependencies change.

```bash
# Compute one complete 4,096-IV partition as a first trial:
python -m countercurrent.stat_precompute --species cramorant --cap 1500

# Compute the full pinned source catalog, resumably (offline batch):
python -m countercurrent.stat_precompute --cap 1500

# Audit which forms are ready versus missing/stale (no computation):
python -m countercurrent.stat_precompute --cap 1500 --audit-only
```

Default cache: `~/.cache/countercurrent/source_stats.sqlite3`.
Choose another path using `--db`. Changing the CP cap (e.g. to
2500) or maximum level creates a **separate verified partition**.
If interrupted, rerunning reuses completed partitions.

The existing IV discovery and static breakpoint/CMP tools can now
**reuse the same verified partitions** instead of redoing every binary level
search when repeatedly comparing the same species:

```bash
python -m countercurrent.cli ivs cramorant --top 10 \
  --stats-cache "$HOME/.cache/countercurrent/source_stats.sqlite3"
python -m countercurrent.cli compare-ivs cramorant --opponent melmetal \
  --stats-cache "$HOME/.cache/countercurrent/source_stats.sqlite3"
```

If a requested form/CP cap/level combination is not cached yet, it computes
the exhaustive partition once; subsequent calls re-read its verified data.
Source-version changes invalidate the affected species' partition. Both the
cached and uncached paths are checked for identical IV and matchup output.
This is speedup of a **static numerical comparison**, not a 3v3 win-rate
calculation.

This is **actual exhaustive precomputation of CP/Attack/Defense/HP
level-optimized IV input cells, not all possible 3v3 battles**.
Completeness can only be claimed after the audit finds every source
form's partition, not after computing a demonstration species.
The numerical formula depends on a version-pinned third-party CP
source and still needs independent parity verification. Stat product
cannot certify competitive performance, and no generated cells assert
live-format legality or actual owned Pokémon. No personal collection,
movesets, or battle results are sent or stored by the stat precomputer.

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

Audit the **entire unranked source candidate universe**, including source-unreleased
species/forms and both one- and two-charge-slot sets, without consulting any
personal collection, live usage ranks or assumed game release:

```bash
python -m countercurrent.cli candidate-universe --summary-only
python -m countercurrent.cli candidate-universe --species beedrill_mega --list-sets
```

This is a *source-declared* census, not a current-format legal candidate set
or a competitive team search. Form changes, dynamic moves, third-party release
flags, Elite/legacy access and active cup rules remain separate review gates.
No strategic rankings or personal build priorities are emitted.

Inspect pinned PvPoke **source cup filter hypotheses** (not verified active
league rules). This applies declared include/exclude filters but explicitly
leaves obtainability, CP/level constraints, source overrides, and current
format status unverified:

```bash
python -m countercurrent.cli source-cup-filters --cup colormega --cap 1500 --summary-only
python -m countercurrent.cli source-cup-filters --cup colormega --cap 1500 --species typhlosion
```

No third-party cup entry independently proves that a format is active today.

Inspect **all source-declared** two-charge-slot move combinations and access flags,
without meta rank filtering:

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
- [2026 turn-resolution evidence and unresolved 3v3 parity](docs/2026_TURN_MECHANICS_PARITY.md)
- [Open mechanics-validation blocker](https://github.com/Aeacb-1227/countercurrent/issues/29)

The owner has an **optional, initially empty, positive ownership overlay**: every
species/form remains unknown until freshly confirmed; prior collection notes are
not project inputs. Items not listed are unknown, not unowned. Individual IV/specimen data and resource constraints must not bias initial candidate discovery. A third-party `released` flag never independently establishes game availability. Source-detected mechanics changes require review, not blind promotion.

## Experimental observed-decision prediction

The first predictive research layer is implemented in the current repository,
but **not calibrated against independent real-world human battle outcomes**:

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

### Private roster starts completely blank

No historical collection, favorite Pokémon, build, Elite TM count, or
specimen is loaded by default. Every Pokémon/form starts with ownership
**unknown**. Initialize an empty local roster:

```bash
python -m countercurrent.private_cli roster-init \
  --output ~/countercurrent-private/roster.private.json
python -m countercurrent.private_cli roster-audit \
  --roster ~/countercurrent-private/roster.private.json
```

The previous ownership CSV is **not imported automatically**. Owners may
explicitly verify and enter individual specimens later, without changing
independent strategic candidate discovery or rankings.

Moves are verified against the pinned reference learnset, with Elite and
legacy flags and explicit evidence status. User-verified equipped moves
are separate from Elite TM inventory. No IV, CP or form is invented.

### Unranked moveset readiness (no strategic ranks yet)

Countercurrent's strategic optimizer **has not been completed or validated**.
Therefore it does **not** assign Pokémon a strategic rank, give numerical
strategy scores, or publish priority builds. Those would be premature.

You can still verify owned builds against movesets you're researching. Write
unranked candidate movesets as JSONL, e.g.:

```json
{"species_id":"cramorant","fast_move":"PECK","charged_moves":["FLY","DIVE"],"format_id":"great-mega"}
```

```bash
python -m countercurrent.private_cli inspect-movesets \
  --roster ~/countercurrent-private/roster.private.json \
  --candidates ~/countercurrent-private/unranked-movesets.jsonl \
  --format-id great-mega
```

The result is alphabetical and **not ordered by strength, ownership, or
purchase priority**. It reports equipped-move evidence, incomplete builds,
unresolved forms and unknown ownership. Ranked input fields are rejected.
When a *future* independently validated strategic optimizer exists, its
rankings can be annotated afterward without changing its competitive results.

See [roster and move verification](docs/ROSTER_AND_BUILD_PRIORITIES.md) and
[local evidence/roster policy](docs/LOCAL_EVIDENCE_AND_ROSTER.md).

## Planned progression

1. Complete automated independent source checks, source-revision gates and current rules/availability verification.
2. Independently validate ordinary and advanced 3v3 simulation against upstream trajectories.
3. Connect permissioned observed meta sources, with dates, rating bands, censoring and sample-bias handling.
4. Calibrate realistic shield, charged-move and switch policies on held-out player evidence.
5. Develop adversarial full-team optimization, lineup execution playbooks and evidence-based rotation triggers.
6. Add the owner's actual built/specimen roster as a *separate* finalist overlay and deliver a usable interface.

GitHub scheduled workflows must be merged to the default branch before automatic schedules run. They can run late or be skipped. This is a maintained software project, not continuous processing inside a ChatGPT conversation.

Source data and reference material from [PvPoke](https://github.com/pvpoke/pvpoke), copyright its contributors under the MIT license. See `third_party/PVPOKE_LICENSE.txt`.
