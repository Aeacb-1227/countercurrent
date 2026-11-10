# To-do for agents

Read this before starting new engine work. The owner wants these items done
in the order below. Finish one item, commit it, and remove it from this list.
Do not start Ultra League work. It stays here on purpose.

LAIC and open Great League classification are in the classification tables.
The team builder now folds purified copies that lack Return, gives CMP to the
higher Attack, models sub-100% effects and shields, keeps more than one
moveset per opponent, and reads the classification tables. The LAIC shortlist
is in `docs/LAIC_2026_META_PREDICTION.md`. The shield duel used to ignore
those move roles. `greedy` still does. `bank` reads bait, nuke, coverage, and
debuff from `charged_move_roles`. Ultra League stays listed and is not part
of that order.

## Still to do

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
