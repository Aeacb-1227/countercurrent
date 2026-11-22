# To-do for agents

Read this before starting new engine work. The owner wants these items done
in the order below. Finish one item, commit it, and remove it from this list.
Do not start Ultra League work. It stays here on purpose.

Current order: classification for the 2026 GO LAIC Cup, then open Great League,
then the team-builder accuracy fixes (including the shield model), then a LAIC
meta prediction. Ultra League classification and Ultra League search stay listed
and are not part of that order.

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
If the change is announced but not shipped, record it (as PR #147 does) and
do not pin it until the data ships. A data
update is not finished until every step passes or its failure is reported to
the owner. Do not edit a test's expected value to make it pass unless the new
value is checked against its source and the commit message says so.

**Game data inputs** (any change here is a data update):

| File | What it is | Read by |
| --- | --- | --- |
| `data/pvpoke/gamemaster.json` | the pinned PvPoke Game Master | `countercurrent/catalog.py` (`Catalog.pinned`), `countercurrent/exhaustive_search.py`, `research_engine/gamemaster_settings.py`, `research_engine/source_fact_chain.py`, `scripts/pvpoke_parity/` |
| `data/pvpoke/review-*.json` | the promotion record (sha256, upstream commit, timestamp) for the pin | `research_engine/source_fact_chain.py`, `tests/test_reviewed_source_2026_10_31.py`, `tests/test_reviewed_zoroark_source.py`, `research_engine/test_source_fact_chain.py` |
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
   commit message. If PR #147's `countercurrent.season_update` checker is on
   `main`, run it against the candidate and require exit 0.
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
   `data/reference/pvpoke_parity_2026-11-22.json` with a new dated fixture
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

### Collapse purified duplicates in search output

**What.** In exhaustive-search team lists, show a purified form as its own row
only when it has Return or its IVs differ from the matching normal form.
Otherwise fold it into the normal form.

**Why.** The LAIC top list repeated the same core as normal, Shadow, and
Purified. Purified copies without Return are the same Pokémon with the same
stats. They crowded out other teams.

**Where.** `countercurrent/exhaustive_search.py` (`Loadout.purified`,
`build_teams`) and `countercurrent/battle_catalog.py` (where purified forms
and Return are added).

**Done when.** A team report does not list a purified twin that lacks Return
and uses the same IVs as the normal form. A purified form with Return, or with
different IVs, still appears and is labeled. A test covers both cases.

### CMP: higher Attack first, exact ties unverified

**What.** Charged-move priority must follow higher Attack. An exact Attack tie
is not decided by species-id spelling. Record the tie as unverified or random.

**Why.** The real game gives CMP to the higher Attack. The exhaustive duel in
`countercurrent/shield_duel.py` already does that, then breaks a remaining tie
by alphabetical species id (`species_id >`). That spelling rule is not a game
rule. The ordinary battle core already refuses a silent tie
(`research_engine/battle_state_core.py`, `cmp_order`).

**Where.** `countercurrent/shield_duel.py` (the `a.attack > b.attack` line)
and `research_engine/battle_state_core.py` (`cmp_order`).

**Done when.** Higher Attack always throws first. Equal Attack does not pick a
winner from the species id. The result says the tie is unverified or uses an
explicit random branch. A test covers a higher-Attack win and an exact tie.

### Apply sub-100% move effects as a labeled model

**What.** Moves whose buff chance is below 100% currently never change stats
in the exhaustive duel. Model them, either as an expected value or as a
labeled sample. Say in the report that this is a model.

**Why.** The Game Master stores chances such as 0.5 and 0.1. Ignoring them
makes debuff and boost moves look like plain damage.

**Where.** `countercurrent/shield_duel.py` (`_apply_stages`,
`chance_effects_ignored`) and `research_engine/battle_state_core.py`
(`effect_probability`, `resolve_charged_move`).

**Done when.** A chance below 1 changes the duel in a documented way. The
report calls that a model, not a measured proc rate. Guaranteed effects (chance
1) and moves with no effect stay exact. A test covers 100%, 0%, and a middle
chance.

### Score more than one moveset per opponent species

**What.** The opponent panel is one moveset per species, chosen by a static
damage/energy score. Use several viable, non-dominated movesets per species.

**Why.** One moveset hides coverage and bait that a real opponent can bring.
Popularity must not decide which sets are kept.

**Where.** `countercurrent/exhaustive_search.py` (`choose_panel`) and
`countercurrent/moveset_dominance.py` (`static_panel_score`).

**Done when.** Each species can contribute more than one panel moveset. The
rule that picks them is written down and does not use usage. A test shows two
kept sets for a species that has two non-dominated options.

### Replace the crude shield and bait model

**What.** Stop shielding the earliest Charged Attacks and always throwing the
cheapest move while shields remain. Shield from the threat's damage against
remaining HP, how many shields are left, and whether a bait is plausible.
Use shield or bait behavior from `data/meta` or `data/battle_logs/` when a row
actually contains it. Otherwise label the rule as a model.

**Why.** Spending every shield on the first throws, and always baiting, is not
how counted games play. Those rows usually do not record shields or moves, so
do not invent frequencies from species names.

**Where.** `countercurrent/shield_duel.py` (`_choose` and the shield branch in
`duel`). Notes on what the logs contain: `data/meta/README.md`.

**Done when.** A big hit into low HP is shielded when a shield remains, and a
small hit is not always shielded. The report names the rule and whether any
log row supplied a rate. A test covers a lethal hit and a cheap bait.

### Refresh the pinned Game Master and check moves

**What.** The battle data is the PvPoke snapshot dated 2026-10-29
(`data/pvpoke/gamemaster.json`). Add a way to download a newer snapshot, diff
move power, energy, turns, and buffs, and leave the pin unchanged until a
person accepts the diff.

**Why.** Move balance changes. A silent pin makes later searches stale. The
monitor already refuses to update the pin by itself.

**Where.** `countercurrent/source_monitor.py` (`UPSTREAM`, `fetch_json`) and
`docs/DATA_PROVENANCE.md`.

**Done when.** A command writes a review of move-field changes against the
current pin and does not replace `gamemaster.json` on its own. A test uses a
tiny fixture diff, not a live network call.

### Plan the two unscored LAIC form-change species

**What.** The LAIC run left two species unscored because they change form:
`cramorant` and `minior_core` (`form_change_not_scored_by_the_ordinary_duel`).
Name any other form-change species the cup still excludes for the same reason,
and write what a later sim has to handle. Do not give them a fake ordinary score.

**Why.** Cramorant (Gulp Missile) and Minior (Meteor/Core) do not play like a
normal fast-move duel. Scoring them as ordinary would be a wrong number.

**Where.** `countercurrent/exhaustive_search.py` (the `formChange` skip) and
`countercurrent/special_adapters.py`. The LAIC sample is in
`docs/LAIC_2026_EXHAUSTIVE_TOP.md`.

**Done when.** A short note lists `cramorant` and `minior_core`, the Game
Master trigger for each, and the smallest next step that would score them
without pretending the ordinary duel already does.

### Run exhaustive search for open Great League

**What.** Run `python -m countercurrent.exhaustive_search` on
`data/cups/open-great-league.json` and commit the top-teams summary the same
way as the LAIC summary.

**Why.** LAIC bans change the field. Open Great League is a separate question.
The LAIC list must not be reused as the open-league answer.

**Where.** `data/cups/open-great-league.json`,
`countercurrent/exhaustive_search.py`, and a new doc next to
`docs/LAIC_2026_EXHAUSTIVE_TOP.md`.

**Done when.** A committed summary lists the cup, the moveset count, the top
teams with moves and IVs, and the same honesty note the LAIC file uses.

### Write the formula sheet

**What.** Add `docs/FORMULAS.md`. Every formula the engine uses for CP, stats,
damage, energy, buff stages, timing, and stat product. Each line names the
source file and the Game Master field or PvPoke file it comes from, plus the
test that locks it.

**Why.** Agents keep re-deriving numbers. One page should be enough to see
where a number comes from and which test would fail if it drifted.

**Where.** Formulas live in `countercurrent/catalog.py` (`battle_stats`),
`research_engine/battle_state_core.py` (`ordinary_damage`, `stage_multiplier`),
`research_engine/pinned_pvpoke_scalars.py`, and
`research_engine/gamemaster_settings.py`. Tests:
`tests/test_gamemaster_grounding.py` and
`research_engine/test_source_fact_chain.py`.

**Done when.** The doc covers those formulas, each with a file and a test
name, and a person can match a formula in the doc to the code without guessing.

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
