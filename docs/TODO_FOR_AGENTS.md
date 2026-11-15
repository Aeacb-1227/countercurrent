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

Review-fix continuation: [draft PR #141](https://github.com/Aeacb-1227/countercurrent/pull/141)
contains the verified commits and exact test evidence. Unmarked items still
listed here are **NOT DONE** because this pass did not reach them before its
capacity checkpoint. Continue with High R9 and R10 on `fix/review-findings`;
do not recreate the branch or start Medium/Low ahead of the remaining High
work. R5 is partial and R26/R27 have source questions below.

### Review findings, 2026-11-13

These came from `docs/REVIEW_2026-11-13.md`. Each one still needs a fix.
Do not drop a Low item. Details and reproductions are in that review.

### R1. Keep the charge-turn Fast Attack; test the KO cancel and the fresh pairing

**Severity.** Low. Corrected from High. The landing itself matches David and
PvPoke.

**Where.** `countercurrent/shield_duel.py` charge-turn block, and the check
that fast damage runs only while both HP values are above zero.
`fight_three` starts each pairing with no Fast Attack in progress.

**Fix.** Do not stop a 1-turn Fast Attack from landing on a charge turn. Add
a test that a Charged Attack which KOs the other side grants no fast damage
and no energy. Separately, decide whether the survivor of a faint should keep
fast-move progress into the next pairing instead of starting from zero.

### R2. Document that a timeout uses whole-team HP, including Pokémon that never fought

**Severity.** Low. Corrected from High. This matches David and PvPoke.
Do not strip unsent HP.

**Where.** `countercurrent/shield_duel.py` `fight_three`, the sums of every
slot's HP. `docs/LAIC_2026_LEAD_ORDER_TONIGHT.md` does not say this.

**Fix.** Write that a turn-cap win is the higher fraction of team HP, and
that a benched Pokémon counts at full HP. Show both percentages. Leave the
comparison in place.

### R4. Stop using Random(0) for every CMP tie

**Severity.** Medium. Verified.

**Where.** `countercurrent/shield_duel.py`, `tie_rng = Random(0)` inside `duel`.

**Fix.** Give each duel its own seed. A test with two equal-Attack duels must
be able to see both winners, or the result must record that the tie was the
fixed seed and not a fresh draw.

### R5. Do not treat a 1-turn Charged Attack as the whole animation

**Status. PARTIAL.** Duel results, forced-sequence results, exhaustive
confidence, and field reports now carry an explicit unmeasured animation
boundary. Source `turns` are not reported as a measured live animation.
The actual measured-duration lock is **NOT DONE**: no independently measured
current-game charge duration/interval evidence was supplied or found in the
reviewed source. Game Master `turns`/`cooldown` and PvPoke display timing do
not supply that evidence. No duration or extra opponent action was guessed.
Question for the evidence work: what recorded, timestamped charge sequences
establish the durations and lock/fast-completion ordering for issue #119?
Regression: `tests/test_review_timing_boundary.py`. Do not mark R5 done.

**Severity.** High. Verified in this duel. Issue #119.

**Where.** `countercurrent/shield_duel.py`, `busy` is set only when
`spent > 1`.

**Fix.** Keep the missing real duration visible on every timing result. When
a measured duration exists, lock the attacker for it. Do not claim throw-then-farm
counts from this duel are GBL timing.

### R8. Do not farm a Fast Attack KO into the opponent's Fast Attack KO

**Severity.** Medium. The chooser branch is verified. A full duel was not run.

**Where.** `countercurrent/shield_duel.py` `_choose_bank`, the
`our_fast >= opp_hp and not opp_ko` return.

**Fix.** If the opponent's Fast Attack damage is at least our HP, throw the
KO charge when we win CMP. Add that case as a test.

### R9. Stop double-counting the best 1v1 inside the team score

**Severity.** High. Verified.

**Where.** `countercurrent/cup_config.py` `DEFAULT_TEAM_MODEL` weights, and
`countercurrent/exhaustive_search.py` `_team_score`.

**Fix.** Drop the extra `best_answer` weight, or stop adding it on top of the
lead, switch, and closer terms. Share one shield pool across the three
Pokémon. A test with a great lead and two helpless partners must not outrank
a balanced team by that 0.50 term alone.

### R10. Give the two comeback numbers different names

**Severity.** High. Verified.

**Where.** `countercurrent/laic_field.py` `ranking_score` and the closer list
`other["members"][2]`. `countercurrent/shield_duel.py` `fight_three`
`"comeback"`.

**Fix.** Rename one to worst closer damage share and the other to wins after
the lead faints. State that the third slot is not an observed closer. Revisit
the 0.40 target and the 250 weight with real games before using them to order
a shortlist.

### R11. Use one coverage penalty, not two

**Severity.** Medium. Verified.

**Where.** `countercurrent/exhaustive_search.py` `_team_score`
`shared_weakness_penalty`, and `countercurrent/laic_field.py` `ranking_score`
synergy term.

**Fix.** Delete one of the two. Show the shared-weakness count beside the score.

### R12. Remove the switch-timing bonus until a switch exists

**Severity.** Medium. Verified.

**Where.** `countercurrent/exhaustive_search.py` `_team_score`, the
`charge_turns <= lead_focus.turns` block.

**Fix.** Stop adding `timing_weight * timing` to the published score. Keep the
fraction only as a labeled diagnostic.

### R13. Label every saved ranking with greedy or bank

**Severity.** Medium. Verified.

**Where.** `countercurrent/laic_field.py` `score_field` default `greedy`.
`docs/LAIC_2026_META_PREDICTION.md` versus `docs/LAIC_2026_SECOND_MOVES.md`.

**Fix.** Put the policy name in the first paragraph of each ranking doc.
Do not compare those scores to each other. After R1 and R9, publish one list.

### R14. Say the search is the top 36 by 1v1, not every team

**Severity.** Medium. Verified.

**Where.** `countercurrent/cup_config.py` `strong_pool_size`, and
`distinct_by_dex` in `countercurrent/exhaustive_search.py`.

**Fix.** Print "top 36 species by 1v1" on every shortlist. Do not drop the
owner's normal form just because a shadow won the 1v1 by a hair.

### R7. Report no-proc and full-proc next to the fractional buff

**Severity.** Medium. Verified.

**Where.** `countercurrent/shield_duel.py` `_apply_stages`.

**Fix.** Keep the expected-value path if a search needs one number, and also
store the result with the effect forced off and forced on for any team that
is shown to a person.

### R16. Do not invent Hydro Pump when Hydro Cannon is on the species

**Severity.** Medium. Verified in `docs/LAIC_2026_LEAD_ORDER_TONIGHT.md`.

**Where.** `countercurrent/laic_lead_order.py` `assume_member`.

**Fix.** For a species missing from the field, prefer a charged pair that
includes the strongest same-type move the species actually has (Hydro Cannon
on Blastoise and Feraligatr). Print "assumed" beside each of those wins.
Altaria stays labeled as cup-banned.

### R17. Run execution sensitivity before a shortlist is called the team to build

**Severity.** Medium. Verified by absence.

**Where.** `countercurrent/execution_sensitivity.py` is not called by the LAIC
ranking scripts.

**Fix.** Run it on the final shortlist. Keep the clean result and the
disturbed result. Do not hide mis-taps, lag, or a wrong charge.

### R18. Reject a build whose CP is over the cup cap

**Severity.** Low. Verified by reading `build_member`.

**Where.** `countercurrent/laic_field.py` around the `battle_stats` call when
IVs and level are supplied.

**Fix.** Raise if CP exceeds `cup.cp_cap`. Test level 50 with high IVs.

### R19. Treat an unmarked Mega extra move as a Mega move

**Severity.** Low. Verified in the 2026-11-12 pin.

**Where.** `MOONBLAST_PLUS` on `clefable_mega` has no `isMegaMove` flag.
`research_engine/test_source_fact_chain.py` records it as a non-mega extra.

**Fix.** If the only learners are Mega `extraChargedMoves`, count the move as
a Mega move, and note that the source omitted the flag.

### R20. Let the Android launcher use python3

**Severity.** Low. Verified.

**Where.** `scripts/start-android.sh` lines 6-11.

**Fix.** Fall back to `python3` when `python` is missing. Keep the 3.12 check.

### R21. Do not let greatLeagueIneligible look enforced

**Severity.** Low. Verified.

**Where.** `countercurrent/legality.py` around the unused-field note.

**Fix.** The open Great League cup file already says the list is unused.
Keep it unused until it is a real ban. Do not imply the November removal of
the two primals changed Great League eligibility.

### R22. Do not bank a coverage move that is one point better than the nuke

**Severity.** Medium. Verified by reading `_bank_target`.

**Where.** `countercurrent/shield_duel.py` the coverage loop inside
`_bank_target`.

**Fix.** Switch to the coverage move only when it changes a KO or beats the
nuke by a stated margin. Test a one-point gap and expect the nuke to stay.

### R23. Simulate unequal shield counts

**Severity.** Medium. Verified.

**Where.** `countercurrent/cup_config.py` `DEFAULT_SHIELDS` and
`countercurrent/laic_lead_order.py` `SHIELDS`. Only (0, 0), (1, 1), (2, 2).

**Fix.** Also run 2-1, 2-0, and 1-0. A closer who needs the opponent to be
out of shields is currently scored as if both still have the same number.

### R24. Carry the survivor's Fast Attack countdown across a faint

**Severity.** Low. Verified by reading `fight_three`.

**Where.** `countercurrent/shield_duel.py` `fight_three`. Each pairing calls
`duel`, which starts `pending` at 0.

**Fix.** Pass the survivor's remaining fast-move turns into the next duel.
Test a 2-turn fast with one turn left when the opponent faints.

### R25. CMP and stages or Shadow — withdrawn, do not "fix"

**Severity.** Withdrawn. The code matches Niantic and PvPoke.

**Where.** `research_engine/battle_state_core.py` `cmp_order` and the
other raw-Attack CMP checks.

**Fix.** Do not add stages or the Shadow multiplier to CMP. Niantic's
11 December 2019 note defines CMP as the Attack stat. PvPoke's CMP chart
says the Shadow bonus and stat stages do not affect it. `Battle.js`
compares `stats.atk`, not `getEffectiveStat`. The exact-tie bug stays R4.

### R26. A shield blocks opponent-targeted stat changes only

**Status. NOT DONE — conflicting source evidence.** The requested
suppression is not independently verified here. PvPoke `Battle.js` at
`426e5e9f39d3a027849698fb2f5edd9df6056cbf` initializes the shield buff
modifier to zero (line 1049), assigns zero again after shielding (1232),
then applies opponent effect vectors (1425–1468). Niantic's reviewed 2026
battle-system notices do not establish a change to shielded debuffs.
Question: what independent current primary evidence or timestamped Icy
Wind/Acid Spray shield recording establishes that the opponent vector must
be suppressed? The mechanic is unchanged pending reconciliation. The
original verified label below is the review's claim, not a verified live
rule established by this fix pass. Do not mark R26 done.

**Severity.** High. Verified against the live game.

**Where.** `countercurrent/shield_duel.py` `_apply_stages` inside `throw`,
and `research_engine/battle_state_core.py` `resolve_charged_move`.

**Fix.** On a shield, apply the self vector and skip the opponent vector.
Test shielded Icy Wind (1 damage, no Attack drop) and shielded Wild Charge
(the attacker's Defense still drops).

### R27. Disguise must block the move's debuff

**Status. NOT DONE — conflicting source evidence.** PvPoke `Battle.js`
at `426e5e9f39d3a027849698fb2f5edd9df6056cbf` sets damage to 1 in the
Disguise branch (1280–1309) and still applies the move's effect vectors
(1389–1468). Thus its executable behavior does not support the review's
requested suppression. Icy Wind's pinned vector lowers Attack; the
Disguise Defense drop is a separate effect. Neither source conformance
nor the review's assertion establishes independent current live behavior.
Question: what timestamped Icy Wind/Acid Spray into intact Disguise
recording establishes whether the opponent vector is blocked and how the
permanent Defense drop orders/clamps? The mechanic is unchanged pending
that evidence. Do not mark R27 done.

**Severity.** High when Disguise pops. Verified by reading the charge path.

**Where.** `research_engine/ordinary_team_battle.py`, the Mimikyu block
after `resolve_charged_move`.

**Fix.** On a pop, set damage to 1, drop Defense by one from the bust, and
do not also apply the move's opponent debuff. Keep the attacker's self
change. Test Icy Wind into an intact Disguise.

### R28. Battle a Best Buddy spread and a CMP spread

**Severity.** Medium. Verified.

**Where.** `countercurrent/exhaustive_search.py` `build_pool` (`top_n=1`,
`top_stat_product`), `countercurrent/laic_field.py` `build_member`, and
`max_level: 50` in `data/cups/2026-go-laic.json` and
`data/cups/open-great-league.json`.

**Fix.** Also battle the highest-Attack legal spread. Allow one Best Buddy
at level 51 per team in Great League. Label that member. Do not silently
treat level 50 as the only build.

### R30. Do not score Transform as a one-damage Fast Attack

**Severity.** Low. Verified. Default cups skip Ditto because it is unreleased.

**Where.** `research_engine/battle_state_core.py` `Move.is_fast`, and
Ditto's Transform in the Game Master.

**Fix.** Reject Transform in the ordinary duel. Do not apply the +1 damage
floor to it.

### R31. Read Gulp Missile from the move instead of hardcoded 15%

**Severity.** Low. Verified. The hardcoded numbers match this pin.

**Where.** `research_engine/special_mechanics_state.py`
`CramorantHandler.on_incoming_charged`.

**Fix.** Use the move's power, `percentMaxHP`, and buff vector. Keep the
100 HP to 16 damage test.

### R32. Label Smeargle pairs; do not delete the broad allowlist

**Severity.** Low. Downgraded from High. David and the sources agree that
a blocked Sketch is replaced by a random move, so a pair need not exist
on one species.

**Where.** `countercurrent/catalog.py` `move_sets` and
`countercurrent/battle_catalog.py` (`copyAcquisition`).

**Fix.** Do not restrict Smeargle to `derive_smeargle_copy_pairs`. Keep
one charged slot. Label a set as a direct photobomb copy or as a pair
that depends on a random replacement. Bulbapedia and the Pokémon GO Wiki
both describe that replacement.

### R33. Stages on switch — withdrawn, do not "fix"

**Severity.** Withdrawn. Clearing stages on the Pokémon who leaves is the
live rule.

**Where.** `research_engine/ordinary_team_battle.py` `SideState.swap`.

**Fix.** Do not keep ordinary stages across a switch. Niantic's
11 December 2019 note says a switch clears that Pokémon's Attack and
Defense changes. David confirmed this, with the Mimikyu exception.
`SideState.swap` already clears ordinary stages and restores
`MimikyuState.native_defense_stage`. Leave that path in place.

### R34. Accept switch_timing in the behavior report

**Severity.** Medium. Verified.

**Where.** `countercurrent/learning_report.py` `behavior_report`, the
branch `kind in {"charge_timing", "switch"}`. `action_evidence.CHOICES`
has `switch_timing`, not `switch`.

**Fix.** Pass `switch_timing`. Test that kind.

### R35. Do not let the last panel moveset replace the best one

**Severity.** Medium. Verified by reading the dict.

**Where.** `countercurrent/exhaustive_search.py`, `panel_by_species`.

**Fix.** Battle every kept panel moveset, or keep the first on purpose
and key results by loadout id.

### R36. Do not index an empty refinement parent

**Severity.** Low. Verified.

**Where.** `countercurrent/coverage_history.py` `refinement_request`,
the `previous["results"][0]` read.

**Fix.** If `results` is empty, raise a clear error.

### R37. Use movesets and dex in candidate generation

**Severity.** Medium. Verified.

**Where.** `countercurrent/candidate_pipeline.py`
`generate_candidate_teams`. `BuildSpace.movesets` is never read.
Same-dex ids such as a Shadow and its normal form are not rejected.

**Fix.** Expand declared movesets. Reject two members with the same dex.

### R38. Stop varying a CMP tie the battle ignores

**Severity.** Low. Verified.

**Where.** `research_engine/ordinary_team_battle.py`, `tie_breaker=policy_a.cmp_tie`.
`scenario_policy_battery.policies` also sets `cmp_tie` on the opponent.

**Fix.** Use one tie input for the battle. Do not pretend the opponent
policy's value changes the order.

### R39. Fix the stale focused species ids in the October script

**Severity.** Low. Verified. `dragalge_shadow` and `gourgeist` are not
in the pinned catalog.

**Where.** `scripts/high_end_discovery_20261010.py` `FOCUSED_IDS`, and
the holdout total that adds `0 if ... else 0`.

**Fix.** Use the real Gourgeist size ids. Remove the dead zero branch.

### R40. Collect the optimization-runner test

**Severity.** Medium. Verified. `unittest discover -s tests -p
test_optimization_runner.py` reports 0 tests.

**Where.** `tests/test_optimization_runner.py`. CI is
`python -m unittest discover -s tests` in `.github/workflows/ci.yml`.

**Fix.** Subclass `unittest.TestCase`. Discover must report the test.

### R41. Make the four sibling test imports load from the repo root

**Severity.** Low. Verified. Discover from `tests/` passes.
`python -m unittest tests.test_mega_rulesets` does not.

**Where.** `from test_experiments import ...` in
`tests/test_mega_rulesets.py`, `tests/test_ruleset_preflight.py`,
`tests/test_shield_phase_commitments.py`, and
`tests/test_workspace_state.py`.

**Fix.** Import `tests.test_experiments`. Re-run discover from `tests/`.

### R42. Correct the grounded bank and CMP sentences

**Severity.** Medium. Verified.

**Where.** `docs/GROUNDED_AND_MODELED.md`, the bank row and the CMP row.

**Fix.** Match the bank sentence to R8. Say Niantic's tie is random, and
that the shield duel still uses the fixed seed in R4.

### R43. Take Cramorant off the skipped list

**Severity.** Low. Verified.

**Where.** `docs/LAIC_2026_LEAD_ORDER_TONIGHT.md` lines 17–18, versus the
later Froslass / Cramorant / Rillaboom section.

**Fix.** Delete the skipped bullet. The scored section is the current
result.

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

### Review findings, 2026-11-14 (Game Master data)

These came from the species-by-species pass in `docs/REVIEW_2026-11-13.md`.
Bulk tables are in `docs/GM_REVIEW_2026-11-14_LISTS.md`. Do not drop a
Low item. Do not treat a PvPoke-identical pin as already correct when
official disagrees.

### R44. Put Sacred Sword, not Secret Sword, on Keldeo Resolute

**Severity.** High.

**What.** `keldeo_resolute` should use official `SACRED_SWORD` (power 60,
energy 35) as a regular charged move, the same as `keldeo_ordinary`.
Remove `SECRET_SWORD` from that species.

**Why.** Official Resolute learns Sacred Sword only. Secret Sword (power
70) exists as a combat record with no official learner. The pin gives
Resolute a stronger Fighting charge and marks it elite.

**Where.** `data/pvpoke/gamemaster.json` `keldeo_resolute` and move
`SECRET_SWORD` / `SACRED_SWORD`. Official `V0647_POKEMON_KELDEO_RESOLUTE`.

**Fix.** Swap the charged/elite lists as above and test both Keldeo
forms against official Sacred Sword at power 60.

**Done when.** Resolute's selectable Fighting charge is Sacred Sword at
60/35, not Secret Sword, and a test fails if that changes.

### R45. Give Mega Clefable the official Fairy/Flying typing

**Severity.** Medium. The form is still `released` false.

**What.** Set `clefable_mega` types to `["fairy", "flying"]`.

**Why.** Official Mega `typeOverride2` is Flying. The pin is Fairy only.

**Where.** `data/pvpoke/gamemaster.json` `clefable_mega`. Official
`V0036_POKEMON_CLEFABLE` `tempEvoOverrides`.

**Fix.** Correct the types and test Mega type overrides against official
`typeOverride1` / `typeOverride2`.

**Done when.** `clefable_mega` is Fairy/Flying and a test locks Mega type
overrides.

### R46. Add Mega Manectric's official special charged move

**Severity.** Medium.

**What.** Give `manectric_mega` the official special move: Electric,
power 50, energy 35, no buff, in `extraChargedMoves`.

**Why.** Official names `specialMove`
`TEMP_EVOLUTION_MEGA_V0310_POKEMON_MANECTRIC`. Other released Megas in
this pin already have a matching extra move.

**Where.** `data/pvpoke/gamemaster.json` `manectric_mega` and the moves
array. Official combat
`COMBAT_VM_MOVE_TEMP_EVOLUTION_MEGA_V0310_POKEMON_MANECTRIC`.

**Fix.** Add the move record and the extra-charged pointer, then test it.

**Done when.** Mega Manectric's extra move matches official 50/35
Electric and a test fails if it is dropped.

### R47. Tag Genesect Shock's Techno Blast as elite

**Severity.** Medium.

**What.** Add `TECHNO_BLAST_SHOCK` to `genesect_shock` `eliteMoves`.

**Why.** Official lists it only as `eliteCinematicMove`. The other
Genesect drives in this pin already tag their Techno Blast.

**Where.** `data/pvpoke/gamemaster.json` `genesect_shock`. Official
`V0649_POKEMON_GENESECT_SHOCK`.

**Fix.** Add the elite tag and test every Genesect drive.

**Done when.** All five drives mark Techno Blast elite.

### R48. Stop marking Seed Flare and Body Slam as elite

**Severity.** Medium.

**What.** Remove `SEED_FLARE` from `shaymin_land` and `shaymin_sky`
`eliteMoves`, and `BODY_SLAM` from `audino` and `audino_mega`
`eliteMoves`. Keep the moves in `chargedMoves`.

**Why.** Official lists both as regular `cinematicMoves`.

**Where.** `data/pvpoke/gamemaster.json`. Official `V0492_POKEMON_SHAYMIN_*`
and `V0531_POKEMON_AUDINO`.

**Fix.** Drop the elite tags and test official cinematic vs elite fields.

**Done when.** Those three species no longer list those moves as elite,
and a test locks official elite flags for them.

### R49. Give Flying Pikachu Present

**Severity.** Medium.

**What.** Add `PRESENT` to `pikachu_flying` `fastMoves` and `eliteMoves`.

**Why.** Official flying costumes `PIKACHU_FLYING_01`–`_04` and
`FLYING_5TH_ANNIV` have Present as an elite fast move.
`pikachu_5th_anniversary` already does.

**Where.** `data/pvpoke/gamemaster.json` `pikachu_flying`.

**Fix.** Add Present as elite and test it.

**Done when.** `pikachu_flying` can use Present, tagged elite.

### R50. Fix the Morelull Shadow typo and add the missing form

**Severity.** Medium.

**What.** Replace `morellul` with `morelull` in `shadowPokemon`, tag
`morelull` `shadoweligible`, and add `morelull_shadow`.

**Why.** Official Morelull is Shadow-eligible. The typo is not a species
id, so the Shadow and purified lines are missing. Shiinotic is already
correct.

**Where.** `data/pvpoke/gamemaster.json` `shadowPokemon` and the pokemon
array.

**Fix.** Correct the id, add the Shadow record, and test that every
official `shadow` species has a `_shadow` entry and every
`shadowPokemon` id exists.

**Done when.** `morelull_shadow` exists, the typo is gone, and that test
passes.

### R51. Confirm Muddy Water's charged duration

**Severity.** Low. Suspected.

**What.** Check the live PvP length of Muddy Water. The pin has `turns`
2. Official combat has no `durationTurns`, like every other charged move.

**Why.** If the pin is wrong, the duel uniquely locks the user because
R5 only sets `busy` when `turns > 1`.

**Where.** `data/pvpoke/gamemaster.json` `MUDDY_WATER`. Official
`COMBAT_V0316_MOVE_MUDDY_WATER`. `tests/test_gamemaster_grounding.py`.

**Fix.** If live is one charge turn, set `turns` 1 and `cooldown` 500.
If it is two, keep the pin and document the official omission.

**Done when.** A short note in the Game Master review or provenance file
says which length was confirmed and the pin matches it.

### R52. Clean the shadow list: no Megas, no duplicate ids

**Severity.** Low.

**What.** Leave only base species ids in `shadowPokemon`, drop the five
duplicate ids, and remove `shadoweligible` from `kadabra_shadow` and
`sharpedo_shadow`.

**Why.** Mega ids in that list have no `*_mega_shadow` form. `meowth`,
`persian`, `gardevoir_mega`, `salamence_mega`, and `exeggutor_alolan`
are listed twice.

**Where.** `data/pvpoke/gamemaster.json` `shadowPokemon` and those two
Shadow species' `tags`.

**Fix.** Rewrite the list as a unique set of base ids and fix the tags.

**Done when.** The list has no Mega ids, no typo, no duplicates, and no
Shadow species tagged `shadoweligible`.

### R53. Replace unreleased stub movepools with official ones

**Severity.** Low.

**What.** For the unreleased forms in `docs/GM_REVIEW_2026-11-14_LISTS.md`,
copy official fast, charged, and elite pools, or clearly mark a stub.

**Why.** Cyclizar is missing Trailblaze, Eternamax is missing Dynamax
Cannon, and several legendaries still use Splash/Struggle.

**Where.** `data/pvpoke/gamemaster.json` for those species ids.

**Fix.** Align each listed form with official, keep `released` false
until there is a separate availability review.

**Done when.** The list file's species match official movepools or are
explicitly labeled stubs.

### R54. Remove unused Springtide Storm, or document it as a placeholder

**Severity.** Low.

**What.** Drop move `SPRINGTIDE_STORM` unless official adds a combat
entry and a learner.

**Why.** No official combat move and no pin species uses it. Official
Enamorus does not have it.

**Where.** `data/pvpoke/gamemaster.json` `moves`.

**Fix.** Remove it, or add a comment in provenance that it is unused.

**Done when.** The move is gone, or provenance says why it stays.

### R55. Point data provenance at the Nov 12 PvPoke commit

**Severity.** Low.

**What.** Update `docs/DATA_PROVENANCE.md` so the upstream commit and
blob match this pin (PvPoke `426e5e9f39d3`, timestamp 2026-11-12
03:17:57). Keep the existing SHA-256.

**Why.** The doc still links `647722667091` from 2026-10-29.

**Where.** `docs/DATA_PROVENANCE.md`.

**Fix.** Replace the commit link and observed blob for the live pin.

**Done when.** The provenance table names the Nov 12 commit and still
checksums the live file.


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


