# To-do for agents

Read this before starting new engine work. The owner wants these items done
in the order below. Finish one item, commit it, and remove it from this list.
Do not start Ultra League work. It stays here on purpose.

Current order: classification for the 2026 GO LAIC Cup, then open Great League,
then the team-builder accuracy fixes (including the shield model), then a LAIC
meta prediction. Ultra League classification and Ultra League search stay listed
and are not part of that order.

## Still to do

### Apply the Season 29 move update when it ships

**What.** Promote the PvPoke Game Master that contains the Season 29 changes
announced at LAIC on 2026-11-21.

**Why.** The stream gave power values but only directions for energy. The
engine must not run Season 29 from guesses.

**Where.** `data/announcements/gbl-season29-2026-12.json`,
`countercurrent/season_update.py`, `scripts/season29_probe.py`,
[docs/SEASON29_MOVE_UPDATE.md](SEASON29_MOVE_UPDATE.md).

**Done when.** `python -m countercurrent.season_update --candidate <file>`
exits 0, the probe matches the doc's table, every `UNANNOUNCED` line is
reviewed, and the snapshot is promoted with a review record and updated pin
tests.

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
