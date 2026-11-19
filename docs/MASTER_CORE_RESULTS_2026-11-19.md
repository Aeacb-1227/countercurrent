# Mega Master core results — 19 November 2026

**Completed bounded native search: 61 trios across 21 cores. These are best-tested configurations, not an exhaustive optimum or calibrated live win probabilities.**

Every final team uses the identical fixed seed-0 600-draw sample (251 distinct opponent scenarios). Evaluated coverage: 30 candidate forms and 52 sampled opponent forms; other eligible forms remain unsearched. Repeated draws retain occurrence weight and reuse cells. All 15,311 final native cell payloads were independently reloaded, integrity/protocol checked and used to recompute the table.

Format: `mega_master_uncapped_v1`. Own `shield_tree_lookahead`; opponent `experienced`; chance seed 0; CMP ties a; shield-tree depth 1; charge horizon 8; cap 900; repository default shield-error hypotheses 5% on both sides. Hundo L50 reference builds with one L51 Best Buddy, marked **[BB]**. Source Super Max Mega extra moves and Mega Level 4 retained where applicable. **Reserve positions are not validated safe swap or closer roles: the stay switch policies still permit native outcome-tree catches and do not validate general pivot roles.**

Win rate below means weighted win-equivalent rate `(wins + ties/2)/600`; the exact W/L/T is included. Estimated best-of-three uses `3p²−2p³`, treating ties as half a win and assuming independent identical games. **✓ means this conditional BO3 estimate reaches 60%; it does not establish a live 60% set rate.**

## Top ten on all 600 draws

| Rank | Lead → reserve 1 → reserve 2 | W/L/T | Win-equivalent | Estimated BO3 | ≥60% BO3 |
|---:|---|---:|---:|---:|:---:|
| 1 | Kyogre (Primal) / Dialga (Origin) [BB] / Zekrom | 464/135/1 | 77.42% | 87.00% | ✓ |
| 2 | Dialga (Origin) / Kyogre (Primal) / Palkia (Origin) [BB] | 445/155/0 | 74.17% | 83.43% | ✓ |
| 3 | Dialga (Origin) [BB] / Metagross (Mega) / Zacian (Crowned Sword) | 423/176/1 | 70.58% | 79.13% | ✓ |
| 4 | Zekrom / Gyarados (Mega) [BB] / Ho-Oh | 421/179/0 | 70.17% | 78.61% | ✓ |
| 5 | Metagross (Mega) / Palkia (Origin) [BB] / Zacian (Crowned Sword) | 415/184/1 | 69.25% | 77.45% | ✓ |
| 6 | Kyogre (Primal) / Zacian (Crowned Sword) [BB] / Zekrom | 410/180/10 | 69.17% | 77.34% | ✓ |
| 7 | Palkia (Origin) [BB] / Kyogre (Primal) / Zacian (Crowned Sword) | 404/188/8 | 68.00% | 75.83% | ✓ |
| 8 | Zekrom / Metagross (Mega) / Palkia (Origin) [BB] | 406/192/2 | 67.83% | 75.62% | ✓ |
| 9 | Kyogre (Primal) / Dialga (Origin) [BB] / Zacian (Crowned Sword) | 403/189/8 | 67.83% | 75.62% | ✓ |
| 10 | Palkia (Origin) [BB] / Metagross (Mega) / Zygarde (Complete Forme) | 401/199/0 | 66.83% | 74.30% | ✓ |

### Exact top-ten kits

1. Kyogre (Primal): Waterfall | Surf + Thunder; Dialga (Origin) [BB]: Dragon Breath | Iron Head + Roar of Time; Zekrom: Dragon Breath | Fusion Bolt + Outrage
2. Dialga (Origin): Dragon Breath | Iron Head + Roar of Time; Kyogre (Primal): Waterfall | Avalanche + Origin Pulse; Palkia (Origin) [BB]: Dragon Breath | Aqua Tail + Spacial Rend
3. Dialga (Origin) [BB]: Dragon Breath | Iron Head + Roar of Time; Metagross (Mega): Shadow Claw | Earthquake + Meteor Mash; Zacian (Crowned Sword): Metal Claw | Behemoth Blade + Close Combat
4. Zekrom: Dragon Breath | Fusion Bolt + Outrage; Gyarados (Mega) [BB]: Dragon Breath | Aqua Tail + Crunch; Ho-Oh: Incinerate | Brave Bird + Sacred Fire
5. Metagross (Mega): Shadow Claw | Earthquake + Meteor Mash; Palkia (Origin) [BB]: Dragon Breath | Aqua Tail + Spacial Rend; Zacian (Crowned Sword): Metal Claw | Behemoth Blade + Play Rough
6. Kyogre (Primal): Waterfall | Avalanche + Thunder; Zacian (Crowned Sword) [BB]: Metal Claw | Behemoth Blade + Close Combat; Zekrom: Dragon Breath | Fusion Bolt + Outrage
7. Palkia (Origin) [BB]: Dragon Breath | Aqua Tail + Spacial Rend; Kyogre (Primal): Waterfall | Avalanche + Thunder; Zacian (Crowned Sword): Metal Claw | Behemoth Blade + Play Rough
8. Zekrom: Dragon Breath | Fusion Bolt + Outrage; Metagross (Mega): Shadow Claw | Earthquake + Meteor Mash; Palkia (Origin) [BB]: Dragon Breath | Aqua Tail + Spacial Rend
9. Kyogre (Primal): Waterfall | Surf + Thunder; Dialga (Origin) [BB]: Dragon Breath | Iron Head + Roar of Time; Zacian (Crowned Sword): Metal Claw | Behemoth Blade + Close Combat
10. Palkia (Origin) [BB]: Dragon Breath | Aqua Tail + Spacial Rend; Metagross (Mega): Shadow Claw | Earthquake + Meteor Mash; Zygarde (Complete Forme): Dragon Tail | Bulldoze + Crunch

## Alternatives for every tested core

Every listed third member was actually scored on the same 600 draws with its complete selected team kit. Numbers refer to full-trio rank in the companion CSV; that file contains all exact moves and tested lead orders.

| Core | Third-member alternatives, highest tested score first |
|---|---|
| Mewtwo (Mega Y) + Zacian (Crowned Sword) | #25 Palkia (Origin) (59.92%; BO3 64.68%; ✓); #29 Dialga (Origin) (57.58%; BO3 61.29%; ✓); #31 Yveltal (57.00%; BO3 60.43%; ✓); #43 Kyurem (Black) (50.83%; BO3 51.25%); #44 Zekrom (50.33%; BO3 50.50%); #48 Kyurem (White) (48.50%; BO3 47.75%) |
| Kyogre (Primal) + Zacian (Crowned Sword) | #6 Zekrom (69.17%; BO3 77.34%; ✓); #7 Palkia (Origin) (68.00%; BO3 75.83%; ✓); #9 Dialga (Origin) (67.83%; BO3 75.62%; ✓); #11 Kyurem (Black) (66.83%; BO3 74.30%; ✓); #20 Yveltal (61.42%; BO3 66.83%; ✓); #35 Xerneas (55.75%; BO3 58.59%) |
| Dialga (Origin) + Zacian (Crowned Sword) | #3 Metagross (Mega) (70.58%; BO3 79.13%; ✓); #9 Kyogre (Primal) (67.83%; BO3 75.62%; ✓); #29 Mewtwo (Mega Y) (57.58%; BO3 61.29%; ✓); #45 Mewtwo (Mega X) (50.00%; BO3 50.00%) |
| Dialga (Origin) + Kyogre (Primal) | #1 Zekrom (77.42%; BO3 87.00%; ✓); #2 Palkia (Origin) (74.17%; BO3 83.43%; ✓); #9 Zacian (Crowned Sword) (67.83%; BO3 75.62%; ✓); #14 Lunala (65.00%; BO3 71.82%; ✓) |
| Gyarados (Mega) + Ho-Oh | #4 Zekrom (70.17%; BO3 78.61%; ✓); #30 Zacian (Crowned Sword) (57.58%; BO3 61.29%; ✓); #37 Reshiram (54.67%; BO3 56.98%); #55 Lugia (44.33%; BO3 41.54%) |
| Palkia (Origin) + Zacian (Crowned Sword) | #5 Metagross (Mega) (69.25%; BO3 77.45%; ✓); #7 Kyogre (Primal) (68.00%; BO3 75.83%; ✓); #16 Mewtwo (Mega X) (62.58%; BO3 68.48%; ✓); #18 Gyarados (Mega) (62.17%; BO3 67.89%; ✓); #25 Mewtwo (Mega Y) (59.92%; BO3 64.68%; ✓); #58 Dragonite (Mega) (39.50%; BO3 34.48%) |
| Gyarados (Mega) + Zacian (Crowned Sword) | #15 Zekrom (64.83%; BO3 71.60%; ✓); #18 Palkia (Origin) (62.17%; BO3 67.89%; ✓); #30 Ho-Oh (57.58%; BO3 61.29%; ✓); #33 Zygarde (Complete Forme) (56.33%; BO3 59.45%); #38 Kyurem (Black) (54.17%; BO3 56.24%); #41 Xerneas (52.33%; BO3 53.50%) |
| Dialga (Origin) + Mewtwo (Mega Y) | #22 Yveltal (60.50%; BO3 65.52%; ✓); #28 Ho-Oh (58.08%; BO3 62.02%; ✓); #29 Zacian (Crowned Sword) (57.58%; BO3 61.29%; ✓); #50 Xerneas (47.17%; BO3 45.75%) |
| Zacian (Crowned Sword) + Zekrom | #6 Kyogre (Primal) (69.17%; BO3 77.34%; ✓); #15 Gyarados (Mega) (64.83%; BO3 71.60%; ✓); #39 Tyranitar (Mega) (53.58%; BO3 55.37%); #44 Mewtwo (Mega Y) (50.33%; BO3 50.50%); #52 Garchomp (Mega) (46.50%; BO3 44.76%) |
| Yveltal + Zacian (Crowned Sword) | #20 Kyogre (Primal) (61.42%; BO3 66.83%; ✓); #31 Mewtwo (Mega Y) (57.00%; BO3 60.43%; ✓); #34 Mewtwo (Mega X) (56.17%; BO3 59.20%); #51 Salamence (Mega) (46.92%; BO3 45.38%) |
| Mewtwo (Mega Y) + Yveltal | #22 Dialga (Origin) (60.50%; BO3 65.52%; ✓); #24 Xerneas (60.25%; BO3 65.16%; ✓); #26 Reshiram (59.50%; BO3 64.08%; ✓); #31 Zacian (Crowned Sword) (57.00%; BO3 60.43%; ✓) |
| Mewtwo (Mega X) + Zacian (Crowned Sword) | #16 Palkia (Origin) (62.58%; BO3 68.48%; ✓); #34 Yveltal (56.17%; BO3 59.20%); #45 Dialga (Origin) (50.00%; BO3 50.00%); #56 Zamazenta (Crowned Shield) (43.50%; BO3 40.30%) |
| Kyurem (Black) + Zacian (Crowned Sword) | #11 Kyogre (Primal) (66.83%; BO3 74.30%; ✓); #38 Gyarados (Mega) (54.17%; BO3 56.24%); #43 Mewtwo (Mega Y) (50.83%; BO3 51.25%); #53 Garchomp (Mega) (44.67%; BO3 42.03%) |
| Kyogre (Primal) + Xerneas | #27 Reshiram (59.25%; BO3 63.72%; ✓); #32 Zekrom (56.83%; BO3 60.19%; ✓); #35 Zacian (Crowned Sword) (55.75%; BO3 58.59%); #40 Zygarde (Complete Forme) (53.50%; BO3 55.24%) |
| Kyurem (White) + Mewtwo (Mega Y) | #36 Zamazenta (Crowned Shield) (55.17%; BO3 57.72%); #46 Reshiram (49.83%; BO3 49.75%); #48 Zacian (Crowned Sword) (48.50%; BO3 47.75%); #57 Tyranitar (40.83%; BO3 36.40%) |
| Garchomp (Mega) + Zacian (Crowned Sword) | #42 Kyogre (51.17%; BO3 51.75%); #47 Lunala (49.67%; BO3 49.50%); #52 Zekrom (46.50%; BO3 44.76%); #53 Kyurem (Black) (44.67%; BO3 42.03%) |
| Ho-Oh + Rayquaza (Mega) | #49 Zekrom (47.33%; BO3 46.00%); #59 Yveltal (38.17%; BO3 32.58%) |
| Dragonite (Mega) + Zacian (Crowned Sword) | #54 Ho-Oh (44.33%; BO3 41.54%); #58 Palkia (Origin) (39.50%; BO3 34.48%); #60 Rhyperior (Shadow) (32.67%; BO3 25.04%); #61 Chandelure (20.50%; BO3 10.88%) |
| Dialga (Origin) + Groudon (Primal) | #12 Necrozma (Dusk Mane) (66.08%; BO3 73.29%; ✓); #13 Reshiram (65.25%; BO3 72.17%; ✓); #17 Palkia (Origin) (62.25%; BO3 68.01%; ✓); #21 Kyurem (White) (60.67%; BO3 65.76%; ✓) |
| Tyranitar (Mega) + Zacian (Crowned Sword) | #19 Kyogre (62.08%; BO3 67.77%; ✓); #39 Zekrom (53.58%; BO3 55.37%) |
| Metagross (Mega) + Palkia (Origin) | #5 Zacian (Crowned Sword) (69.25%; BO3 77.45%; ✓); #8 Zekrom (67.83%; BO3 75.62%; ✓); #10 Zygarde (Complete Forme) (66.83%; BO3 74.30%; ✓); #23 Lugia (60.33%; BO3 65.28%; ✓) |

## Best tested team: heaviest losing opponent teams

Ordered source variants are grouped by the same unordered opponent trio. Loss weight is lost draw occurrences divided by 600; it is not a species counterfactual attribution.

| Opponent trio | Loss draws / total draws against that trio | Lost share of full sample |
|---|---:|---:|
| Dialga (Origin) / Kyogre (Primal) / Zacian (Crowned Sword) | 17/23 | 2.83% |
| Dialga (Origin) / Mewtwo (Mega Y) / Xerneas | 10/10 | 1.67% |
| Kyurem (White) / Mewtwo (Mega Y) / Zacian (Crowned Sword) | 8/17 | 1.33% |
| Keldeo (Resolute) / Metagross (Mega) / Reshiram | 7/7 | 1.17% |
| Dialga (Origin) / Groudon (Primal) / Kyurem (White) | 6/6 | 1.00% |
| Gyarados (Mega) / Ho-Oh / Reshiram | 6/6 | 1.00% |
| Kyogre (Primal) / Xerneas / Zygarde (Complete Forme) | 6/6 | 1.00% |
| Dialga (Origin) / Metagross / Mewtwo (Mega X) | 4/4 | 0.67% |
| Excadrill / Gyarados (Mega) / Metagross | 4/4 | 0.67% |
| Gyarados (Mega) / Ho-Oh / Lugia | 4/4 | 0.67% |

## Selected kits differing from PvPoke

These kits won their joint-team screening/150-draw comparisons among the advancing candidates. The move types, costs and energy pacing below come from the pinned engine data and explain the coverage/tempo alternatives tested. Other kits were not exhaustively rechecked on all 600, so these are not isolated move-effect or globally best-moveset claims.

| Pokémon and selected kit | PvPoke recommended kit | Coverage/tempo change from pinned move data | Full-trio ranks |
|---|---|---|---|
| Garchomp (Mega): Mud Shot / Earth Power + Twister | Dragon Tail / Earth Power + Twister | Ground fast damage; energy/turn 9/2 versus 12/3 on Dragon Tail | #52, #53 |
| Groudon (Primal): Mud Shot / Fire Punch + Precipice Blades | Dragon Tail / Fire Punch + Precipice Blades | Ground fast damage; energy/turn 9/2 versus 12/3 on Dragon Tail | #17 |
| Gyarados (Mega): Waterfall / Aqua Tail + Crunch | Dragon Breath / Aqua Tail + Crunch | Water fast damage; energy/turn 10/3 versus 4/1 on Dragon Breath | #15 |
| Ho-Oh: Incinerate / Brave Bird + Earthquake | Incinerate / Brave Bird + Sacred Fire | Adds Earthquake (Ground coverage, 65 energy) instead of Sacred Fire (Fire STAB, 65 energy) | #37 |
| Kyogre (Primal): Waterfall / Avalanche + Origin Pulse | Waterfall / Avalanche + Thunder | Adds Origin Pulse (Water STAB, 60 energy) instead of Thunder (Electric coverage, 60 energy) | #2, #40 |
| Kyogre (Primal): Waterfall / Surf + Thunder | Waterfall / Avalanche + Thunder | Adds Surf (Water STAB, 45 energy) instead of Avalanche (Ice coverage, 45 energy) | #1, #9, #20, #27, #32, #35 |
| Kyurem (Black): Shadow Claw / Freeze Shock + Fusion Bolt | Dragon Tail / Freeze Shock + Fusion Bolt | Ghost fast damage; energy/turn 8/2 versus 12/3 on Dragon Tail | #11, #53 |
| Metagross (Mega): Bullet Punch / Earthquake + Meteor Mash | Shadow Claw / Earthquake + Meteor Mash | Steel fast damage; energy/turn 7/2 versus 8/2 on Shadow Claw | #23 |
| Mewtwo (Mega X): Psycho Cut / Flamethrower + Psystrike | Psycho Cut / Psystrike + Thunderbolt | Adds Flamethrower (Fire coverage, 55 energy) instead of Thunderbolt (Electric coverage, 55 energy) | #56 |
| Mewtwo (Mega X): Psycho Cut / Psystrike + Shadow Ball | Psycho Cut / Psystrike + Thunderbolt | Adds Shadow Ball (Ghost coverage, 50 energy) instead of Thunderbolt (Electric coverage, 55 energy) | #16 |
| Mewtwo (Mega Y): Psycho Cut / Flamethrower + Psystrike | Psycho Cut / Psystrike + Thunderbolt | Adds Flamethrower (Fire coverage, 55 energy) instead of Thunderbolt (Electric coverage, 55 energy) | #31 |
| Mewtwo (Mega Y): Psycho Cut / Psystrike + Shadow Ball | Psycho Cut / Psystrike + Thunderbolt | Adds Shadow Ball (Ghost coverage, 50 energy) instead of Thunderbolt (Electric coverage, 55 energy) | #25, #26, #44 |
| Tyranitar (Mega): Bite / Brutal Swing + Stone Edge | Dragon Breath / Brutal Swing + Stone Edge | Dark fast damage; energy/turn 4/1 versus 4/1 on Dragon Breath | #39 |
| Yveltal: Snarl / Dark Pulse + Oblivion Wing | Sucker Punch / Dark Pulse + Oblivion Wing | Dark fast damage; energy/turn 13/3 versus 7/2 on Sucker Punch | #20 |
| Yveltal: Sucker Punch / Dark Pulse + Focus Blast | Sucker Punch / Dark Pulse + Oblivion Wing | Adds Focus Blast (Fighting coverage, 75 energy) instead of Oblivion Wing (Flying STAB, 50 energy) | #24, #31, #51, #59 |
| Zacian (Crowned Sword): Metal Claw / Behemoth Blade + Play Rough | Metal Claw / Behemoth Blade + Close Combat | Adds Play Rough (Fairy STAB, 60 energy) instead of Close Combat (Fighting coverage, 45 energy) | #5, #7, #11, #15, #16, #18, #19, #20, #29, #30, #31, #33, #34, #35, #38, #39, #41, #43, #45, #51, #53, #56, #60 |
| Zamazenta (Crowned Shield): Metal Claw / Behemoth Bash + Close Combat | Ice Fang / Behemoth Bash + Close Combat | Steel fast damage; energy/turn 7/2 versus 6/2 on Ice Fang | #36, #56 |
| Zygarde (Complete Forme): Dragon Tail / Crunch + Earthquake | Dragon Tail / Bulldoze + Crunch | Adds Earthquake (Ground STAB, 65 energy) instead of Bulldoze (Ground STAB, 55 energy) | #40 |

## Coverage, data issue, and limits

The original exhaustive multi-day estimate was not a minimum for finding useful ML teams. This bounded run starts all 403 joint kit products with three leads (1,209 configurations), keeps the exact top two per trio on 8 draws using safe upper bounds, then the exact top one of those two on 150 draws, then scores all 61 survivors on all 600 draws. Bounds save work without changing screening winners; initial heuristic screening can still eliminate a team that would do better on the larger sample.

This changes the original exhaustive request: no exhaustive 600-draw recheck of every kit, no other buddy placements, no alternative bench ordering, and no opposite-CMP sensitivity. Unsearched choices remain unknown. The 600 draws include the screening prefixes, so this is not an independent holdout and selection optimism remains. The companion CSV includes all four observed third options where the menu has four, rather than dropping every core to one globally popular lineup.

Public meta refresh includes Primal Kyogre and the broader Mega field. The 50% current-rotation / 25% earlier-rotation / 25% published season-party mixture is a disclosed recency/source hypothesis; the public samples are selective and possibly overlap. Opponent equipment, IVs, Best Buddy and party-order assumptions are modeled rather than inferred as observed facts. The GL `weighted_evidence` loader has no ML battery; this is the separate frozen ML battery documented in the source report.

**Known data issue:** current Shadow Magnezone recommends Magnet Bomb, which is absent from the pinned engine catalog. Its one scenario occurs in 3/600 draws and explicitly uses Volt Switch / Wild Charge / Mirror Shot. No one-charge build is used. For a fixed final team, changing the result of all affected draws can change its sample score by at most 0.5 percentage points; candidate selection can also change.

**Engine issue fixed before this run:** Master Super Max previously incorrectly added two stat levels. L50/L51 now remain L50/L51; the charged Mega multiplier remains. Regression failure/pass output is in `MASTER_SUPERMAX_FIX_2026-11-19.md`.

**Model limitations:** every native result retains `eligible_for_strategic_ranking=False`. Independent live-game parity is unverified; bounded shield rollouts include perfect-state/equipment assumptions and uncalibrated error rates. The switch policy is stay; the outcome tree can attempt catches at incoming-charge boundaries, but a general skilled pivot policy is not validated. No live rating or build-readiness guarantee is made.

Native event audit for the best tested team: own catch attempts appear in 369/600 draw occurrences, and opponent attempts in 388/600. These are attempts recorded by the engine, not verified human timing. The switch clock uses the owner's MEASURED, non-official 10.0-second charge animation (9.6–10.6-second range) and 3.5-second form animation (3.1–3.9-second range). No duration-sensitivity run was performed.

## Actual execution proof

The first scheduling attempt was deliberately interrupted with exit 130 after 2,653 native payloads were retained, to install exact screening bounds; any uncached in-flight work is not counted. The first resumed execution later stopped mid-Stage A, at opponent 69 of 114 distinct scenarios, with 19,160 native cells retained. Its process handle became unavailable and the saved log contains no error explaining why. At that cutoff 61 configurations had complete 150-draw scores and no 600-draw results existed; the provisional checkpoint was committed. The same resume command was then executed again from that retained cache. All output/cache paths were outside the repo.

```bash
python3 -u scripts/run_master_core_beam_20261119.py --output-dir /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --rankings /workspace/scratch/115934d528eb/cc_work/rankings.json --workers 8
python3 -u scripts/run_master_core_beam_20261119.py --output-dir /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --rankings /workspace/scratch/115934d528eb/cc_work/rankings.json --workers 8 --resume
```

Retained distinct native payloads: **29712**; executed and retained in the final resumed invocation: **10552**; final resumed invocation wall seconds: **2014.580771**. This is not total wall time across the interrupted attempts. All 61 final configurations have complete 600-draw results. Initial no-bound plan was 30,961 new distinct cells; the actual cache count above includes bound savings.

Key stdout below is copied verbatim from the run log; complete public aggregate stdout is in `MASTER_CORE_RUN_2026-11-19.txt`.

```text
BOUNDED_SEARCH_PLANNED_COUNTS {"joint_kit_products": 403, "lead_choices": 3, "initial_configurations": 1209, "screen_draws": 8, "screen_native_max": 9672, "stage_A_configurations": 122, "stage_A_draws": 150, "stage_A_native_max": 13908, "stage_B_configurations": 61, "stage_B_draws": 600, "stage_B_native_max": 15311, "total_native_without_cache_reuse_max": 38891, "expected_new_native_with_cross_stage_reuse": 30961}
ETA_MINUTES_AT_MEASURED_5_4_CELLS_SEC 95.55864197530863; allow 90..180 minutes for matchup variability; no optimum claim
RACE_PLAN {"stage": "screen8", "configurations": 1209, "draws": 8, "distinct_opponents": 8, "keep_per_trio": 2, "cached_cells": 9004, "additional_native_upper_bound": 668}
RACE_COMPLETE {"stage": "screen8", "configurations_entered": 1209, "configurations_fully_scored": 933, "proven_nonadvancing": 276, "native_done_total": 0, "best_tested_score": 1.0}
RACE_PLAN {"stage": "stage_A150", "configurations": 122, "draws": 150, "distinct_opponents": 114, "keep_per_trio": 1, "cached_cells": 11132, "additional_native_upper_bound": 2776}
RACE_COMPLETE {"stage": "stage_A150", "configurations_entered": 122, "configurations_fully_scored": 93, "proven_nonadvancing": 29, "native_done_total": 2195, "best_tested_score": 0.7866666666666666}
STAGE_PLAN {"stage": "stage_B600", "configurations": 61, "draws": 600, "distinct_opponents": 251, "logical_battles": 36600, "missing_native_cells": 8357, "cached_cells": 6954, "estimated_minutes_at_5_4_cells_sec": 25.793209876543205}
STAGE_COMPLETE {"stage": "stage_B600", "configurations": 61, "resolved_logical_battles": 36600, "native_done_total": 10552, "best_tested_score": 0.7741666666666667}
SEARCH_COMPLETE {"status": "completed", "native_executed_this_invocation": 10552, "seconds": 2014.5807712390001, "configurations_600": 61}
```

Final dependency fingerprints:

```json
{
  "catalog_sha256": "4ab230c35a933dd82331507ab4dc6c8c8c81fb4fedb3dc22d4ed38ed1f023649",
  "cpm_sha256": "4182d2ee3e7469712b01355f0ee413800df9f89809b6980fe9d4ee6a051d1ecb",
  "engine_sha256": "66844a29e5c672e3e0c9e59a90ea2f5a7b0e34aae7cb9fa410de8d142b784b7d"
}
```

Sample ID sequence SHA256: `538baedd73f9cfd05e49a552b28ad7411df03d7e2179d5c0c5741e7aaf9e6c7c`. Full native event/cache records remain outside Git. Committed CSV/Markdown/log contain only public aggregate scenarios, complete tested kits and summaries.

Audit command:

```bash
python3 scripts/render_master_core_results_20261119.py --source /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --output-dir /workspace/scratch/115934d528eb/cc_work/rendered-final
```

```text
AUDIT_OK {"teams": 61, "native_final_cells": 15311, "scored_draws_per_team": 600, "sample_id_sha256": "538baedd73f9cfd05e49a552b28ad7411df03d7e2179d5c0c5741e7aaf9e6c7c"}
```

## Verification evidence

[Battle-loop fail-before/pass-after regression and complete 16-cell parity](LAZY_BATTLE_VIEWS_2026-11-19.md); [Super Max level fix regression](MASTER_SUPERMAX_FIX_2026-11-19.md); [full method, preflight, and resume history](MASTER_CORE_SEARCH_2026-11-19.md).

```text
AUDIT_OK {"teams": 61, "native_final_cells": 15311, "scored_draws_per_team": 600, "sample_id_sha256": "538baedd73f9cfd05e49a552b28ad7411df03d7e2179d5c0c5741e7aaf9e6c7c"}
NATIVE_CATCH_AUDIT {"best_team_draws_with_attempt": {"a": 369, "b": 388}, "draws": 600}
RENDERED_RESULTS {"top10": 10, "core_groups": 21, "csv_rows": 61, "output_dir": "/workspace/scratch/115934d528eb/cc_work/rendered-final"}
```

Validation commands also executed:

```bash
python3 -m unittest discover -s research_engine -p 'test_*.py'
python3 -m unittest tests.test_master_core_beam_runner
```

```text
Ran 369 tests in 180.827s
OK
Ran 3 tests in 0.258s
OK
```
