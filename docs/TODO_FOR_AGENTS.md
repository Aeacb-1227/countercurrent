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

### Wire Cramorant and Minior into the shield duel

**What.** The 2026-11-12 pin still has exactly two LAIC-legal form-change
species: `cramorant` and `minior_core`. The exhaustive shield duel skips both
(`form_change_not_scored_by_the_ordinary_duel`). Do not give either an
ordinary score.

Cramorant, from the Game Master: `formChange` type `set`, trigger
`charged_move`, move ids `DIVE` and `SURF`, `alternativeFormId` `variable`,
`resetOnSwitch` true. After Dive or Surf, HP still above half becomes
`cramorant_gulping`; otherwise `cramorant_gorging`. The next opposing
Charged Attack that is not shielded fires `GULP_MISSILE_ARROKUDA` (15% of
the attacker's max HP, plus one, and −1 defense) or `GULP_MISSILE_PIKACHU`
(same damage, −2 attack). Both missiles are instant and ignore faint. A
shielded Charged Attack does not fire the missile. Switching Cramorant out
returns it to base. The ordinary team battle already does this in
`CramorantHandler` (`research_engine/special_mechanics_state.py`, called from
`research_engine/ordinary_team_battle.py`). The shield duel and `fight_three`
do not. The smallest next step is to call that handler from `shield_duel.throw`
and add a test for high-HP Dive, low-HP Dive, a shielded incoming charge,
and an unshielded incoming charge. Then the Froslass / Cramorant / Rillaboom
team can be scored. Until then it stays skipped.

Minior, from the Game Master: `minior_core` switches to `minior_meteor` at
battle start. `minior_meteor` switches back to core at half HP, with
`animationTime` 5000. Stats differ by form. `MiniorHandler` exists in the
same state file. The shield duel does not call it. Do not score Minior as a
single static form.

**Why.** Scoring either species with the ordinary damage loop would invent a
result the form change is there to prevent.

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
