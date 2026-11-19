# Mega Master League meta and search checkpoint — 19 November 2026

**Historical preflight checkpoint. The subsequent bounded search is completed: [final 600-opponent results](MASTER_CORE_RESULTS_2026-11-19.md). The exhaustive work counts below describe the original unexecuted plan.**

The user redirected the original open Great League task to today’s Mega Master League and requested several alternatives for every leading core. The earlier Great League pool was abandoned. The branch starts at `7308a06408b5f72b46b6d41786aabe7ef9580dfa` on `cursor/laic-meta-prediction-e0b0`; main was not used. Work branch: `results/mega-master-cores-20261119`.

## What the refreshed evidence says

The current-rotation GO Battle Log slice contains 97 opponent records, including 88 complete teams. Primal Kyogre occurs in 27 of the 97 records, including sightings in partially known teams. Its inclusion is supported by encounter records, independently of its current first place in PvPoke’s Mega Master individual rankings. Source ranks are not team win probabilities.

Current-rotation encounter counts (known members; denominator 97 records):

| Pokemon | Records containing it |
| --- | ---: |
| Zacian (Crowned Sword) | 50 |
| Mewtwo (Mega Y) | 28 |
| Kyogre (Primal) | 27 |
| Dialga (Origin) | 15 |
| Ho-Oh | 14 |
| Gyarados (Mega) | 12 |
| Xerneas | 12 |
| Palkia (Origin) | 11 |
| Metagross (Mega) | 9 |
| Reshiram | 8 |
| Zekrom | 8 |
| Garchomp (Mega) | 7 |
| Kyurem (Black) | 7 |
| Kyurem (White) | 7 |
| Yveltal | 5 |
| Zygarde (Complete Forme) | 5 |
| Kyogre | 4 |
| Lugia | 4 |
| Lunala | 4 |
| Mewtwo (Mega X) | 4 |

The window begins November 18 at 4 p.m. America/New_York and ends at the newest returned record, November 19 at 3:15 a.m. ET. These are self-selected public records, not population usage estimates. Unknown opponents remain unknown.

## Opponent battery and source mixture

| Input | Records or published team observations | Declared mass |
| --- | ---: | ---: |
| GO Battle Log, current rotation | 97 records; 88 complete | 50% |
| GO Battle Log, November 3 to rotation start | 323 records; 294 complete after exclusions | 25% |
| PokeSHIORI season-28 Mega Master party table | 284 legal rows representing 1,390 published party observations | 25% |

The original fetched GO Battle Log file contains 1,027 Mega Master records across a longer date window; only the dated slices above enter this battery. PokeSHIORI initially supplied 285 party rows; one two-Mega row, count two, was excluded. Four two-Mega GO Battle Log records were also excluded. Partially known teams contribute species observations but no invented complete teams.

Sources: [GO Battle Log](https://gobattlelog.com/), [PokeSHIORI Mega Master party table](https://www.poke-shiori.com/usage-ranking/party?season=28&league=master_mega&term=all), [new-rotation PokeSHIORI species](https://www.poke-shiori.com/usage-ranking?season=28&league=master_mega&term=term11), and [GBL Note encounter meta](https://gblnote.com/en/gbl/meta/master_mega). The latter two are corroboration only and receive no extra mass. PokeSHIORI merges normal/Shadow party sightings, and its display order is not independently established lead order. The published party table omits many singleton parties. Publisher samples may overlap; their counts are not summed as independent battles.

The 50/25/25 mixture is an explicitly chosen recency/source hypothesis, not fitted ladder probabilities. It produces 538 distinct ordered species scenarios. A fixed probability-proportional, seed-0 draw contains 600 occurrences, 251 distinct scenarios; its first 150 contain 114 distinct scenarios. Every future candidate must use this identical frozen draw. Each occurrence has equal scoring mass; multiplying source weight again would incorrectly square the sampling distribution.

The repository’s existing `weighted_evidence` loader is Great-League-only. This dated Master input is separate and must not be described as the unchanged Great League battery.

## Core menu for the proposed comparison

The first 15 pairs are the highest weighted observed cores in the declared mixture. Their third-slot alternatives are ordered by observed support, **not simulated success**. The additional six pairs cover the other members of the current PvPoke top-ten Mega/Primal list. Two sparse additional pairs have only two observed alternatives. These entries describe possible complete teams, not an inferred ownership roster, safe-swap ranking or proven best lineup.

| Core | Observed third-slot alternatives |
| --- | --- |
| Mewtwo (Mega Y) + Zacian (Crowned Sword) | Dialga (Origin); Kyurem (White); Zekrom; Yveltal |
| Kyogre (Primal) + Zacian (Crowned Sword) | Dialga (Origin); Palkia (Origin); Zekrom; Xerneas |
| Dialga (Origin) + Zacian (Crowned Sword) | Kyogre (Primal); Mewtwo (Mega Y); Metagross (Mega); Mewtwo (Mega X) |
| Dialga (Origin) + Kyogre (Primal) | Zacian (Crowned Sword); Lunala; Palkia (Origin); Zekrom |
| Gyarados (Mega) + Ho-Oh | Zacian (Crowned Sword); Reshiram; Zekrom; Lugia |
| Palkia (Origin) + Zacian (Crowned Sword) | Mewtwo (Mega Y); Kyogre (Primal); Gyarados (Mega); Metagross (Mega) |
| Gyarados (Mega) + Zacian (Crowned Sword) | Ho-Oh; Palkia (Origin); Zygarde (Complete Forme); Xerneas |
| Dialga (Origin) + Mewtwo (Mega Y) | Zacian (Crowned Sword); Xerneas; Ho-Oh; Yveltal |
| Zacian (Crowned Sword) + Zekrom | Mewtwo (Mega Y); Kyogre (Primal); Garchomp (Mega); Gyarados (Mega) |
| Yveltal + Zacian (Crowned Sword) | Mewtwo (Mega Y); Mewtwo (Mega X); Kyogre (Primal); Salamence (Mega) |
| Mewtwo (Mega Y) + Yveltal | Zacian (Crowned Sword); Reshiram; Dialga (Origin); Xerneas |
| Mewtwo (Mega X) + Zacian (Crowned Sword) | Yveltal; Zamazenta (Crowned Shield); Dialga (Origin); Palkia (Origin) |
| Kyurem (Black) + Zacian (Crowned Sword) | Mewtwo (Mega Y); Kyogre (Primal); Garchomp (Mega); Gyarados (Mega) |
| Kyogre (Primal) + Xerneas | Zekrom; Zacian (Crowned Sword); Zygarde (Complete Forme); Reshiram |
| Kyurem (White) + Mewtwo (Mega Y) | Zacian (Crowned Sword); Reshiram; Tyranitar; Zamazenta (Crowned Shield) |
| Garchomp (Mega) + Zacian (Crowned Sword) (additional Mega option) | Zekrom; Kyurem (Black); Kyogre; Lunala |
| Ho-Oh + Rayquaza (Mega) (additional Mega option) | Zekrom; Yveltal |
| Dragonite (Mega) + Zacian (Crowned Sword) (additional Mega option) | Chandelure; Rhyperior (Shadow); Palkia (Origin); Ho-Oh |
| Dialga (Origin) + Groudon (Primal) (additional Mega option) | Kyurem (White); Reshiram; Necrozma (Dusk Mane); Palkia (Origin) |
| Tyranitar (Mega) + Zacian (Crowned Sword) (additional Mega option) | Kyogre; Zekrom |
| Metagross (Mega) + Palkia (Origin) (additional Mega option) | Zacian (Crowned Sword); Lugia; Zygarde (Complete Forme); Zekrom |

The overlapping menu contains 61 distinct three-form teams and 30 forms. This is a declared practical candidate pool, not every possible Master League team. No present-day build readiness or exact owned IV spread was inferred.

## Equipment prepared before scoring

All proposed builds have two ordinary Charged Attacks. Current PvPoke recommended kits are included; reported exact-kit use and explicitly declared coverage/tempo alternatives produce 56 total kits. Every team’s equipment must be chosen jointly from this fixed pool during scoring. No kit has yet been selected by team performance. Below are **source baseline kits**, not simulator recommendations. Automatic Mega extra attacks remain additional to the two unlocked ordinary slots. Hundo L50 builds plus each legal single L51 Best Buddy assignment are reference hypotheses, not the user’s confirmed specimens.

| Form | Baseline fast | Baseline ordinary charged pair | Prepared kits |
| --- | --- | --- | ---: |
| Chandelure | Incinerate | Energy Ball / Shadow Ball | 2 |
| Dialga (Origin) | Dragon Breath | Iron Head / Roar of Time | 1 |
| Dragonite (Mega) | Dragon Breath | Superpower / Thunder Punch | 1 |
| Garchomp (Mega) | Dragon Tail | Earth Power / Twister | 2 |
| Groudon (Primal) | Dragon Tail | Fire Punch / Precipice Blades | 2 |
| Gyarados (Mega) | Dragon Breath | Aqua Tail / Crunch | 2 |
| Ho-Oh | Incinerate | Brave Bird / Sacred Fire | 2 |
| Kyogre | Waterfall | Avalanche / Origin Pulse | 3 |
| Kyogre (Primal) | Waterfall | Avalanche / Thunder | 3 |
| Kyurem (Black) | Dragon Tail | Freeze Shock / Fusion Bolt | 2 |
| Kyurem (White) | Dragon Breath | Fusion Flare / Ice Burn | 2 |
| Lugia | Dragon Tail | Aeroblast / Earth Power | 1 |
| Lunala | Shadow Claw | Moonblast / Shadow Ball | 1 |
| Metagross (Mega) | Shadow Claw | Earthquake / Meteor Mash | 2 |
| Mewtwo (Mega X) | Psycho Cut | Psystrike / Thunderbolt | 3 |
| Mewtwo (Mega Y) | Psycho Cut | Psystrike / Thunderbolt | 3 |
| Necrozma (Dusk Mane) | Shadow Claw | Dark Pulse / Sunsteel Strike | 2 |
| Palkia (Origin) | Dragon Breath | Aqua Tail / Spacial Rend | 1 |
| Rayquaza (Mega) | Dragon Tail | Breaking Swipe / Dragon Ascent | 1 |
| Reshiram | Dragon Breath | Draco Meteor / Fusion Flare | 1 |
| Rhyperior (Shadow) | Mud Slap | Drill Run / Rock Wrecker | 1 |
| Salamence (Mega) | Dragon Tail | Brutal Swing / Fly | 1 |
| Tyranitar | Dragon Breath | Brutal Swing / Stone Edge | 3 |
| Tyranitar (Mega) | Dragon Breath | Brutal Swing / Stone Edge | 3 |
| Xerneas | Geomancy | Close Combat / Moonblast | 1 |
| Yveltal | Sucker Punch | Dark Pulse / Oblivion Wing | 3 |
| Zacian (Crowned Sword) | Metal Claw | Behemoth Blade / Close Combat | 2 |
| Zamazenta (Crowned Shield) | Ice Fang | Behemoth Bash / Close Combat | 2 |
| Zekrom | Dragon Breath | Fusion Bolt / Outrage | 1 |
| Zygarde (Complete Forme) | Dragon Tail | Bulldoze / Crunch | 2 |

PvPoke reference: commit `d02018eb6bfc4a041cca69d7bc9de0d5179a8365`, fetched November 19; the pinned Mega and ordinary Master rankings and the selected species/move fields were checked. Of all 70 forms in the opponent battery, Magnezone and Shadow Magnezone have current charged/Elite learnset differences from this repository’s pin. A full run still needs an explicit equipment-sensitivity/fallback disclosure for these two forms; an incompatible current recommendation must not silently become a one-charge build. Mega recommendations listing an automatic third attack must be normalized to two ordinary attacks plus that native extra, as the pilot does.

## Super Max issue and fix

Fix commit: [`73979392514201e5922379afa4bbf0c69dff61a9`](https://github.com/Aeacb-1227/countercurrent/commit/73979392514201e5922379afa4bbf0c69dff61a9). See [the complete finding, exact commands, failing regression output and passing output](MASTER_SUPERMAX_FIX_2026-11-19.md).

The original adapter incorrectly gave L50/L51 Super Max Mega Mewtwo L52/L53 stats in Master League, and public threat bounds extended to L53. The corrected Master path keeps the declared level and the Mega charged-move multiplier. The owner authorized this change after the failure was reported. The regression failed before and passed after; 41 distinct related tests passed by module. Full repository suites and independent live-game calibration are not claimed.

## Exact work counts and runtime evidence

| Quantity | Planned count |
| --- | ---: |
| Core groups | 21 |
| Distinct trios | 61 |
| Member kits | 56 |
| Joint kit/order/Best Buddy configurations | 7,254 |
| Stage A logical battles, including both CMP orientations | 2,176,200 |
| Stage A distinct cached cells at most | 1,653,912 |
| Stage B lower bound for any 25 trios | 1,728,000 |
| Stage B upper bound if all menu teams survive the per-core union | 8,704,800 |

Stage B must retain the top 25 overall **and** enough per-core finalists to preserve up to three alternatives for each requested core. Its exact union and combination count can only be known after Stage A. Both stages recheck every declared kit product, all six team orders and all three single-Best-Buddy placements for each included trio. Logical draw occurrences are not the same as distinct native cells: duplicate sampled opponents share cached results.

Policy/trajectory settings: own `shield_tree_lookahead`, opponent `experienced` only, chance seed 0, both CMP orientations, shield-tree depth 1, charge horizon 8 turns, native cap 900, and current default shield-error assumptions. The ordinary switch policy is `stay`, while the outcome tree can attempt catches at incoming-charge boundaries; slot two is not thereby established as a skilled human safe swap.

A 16-cell, eight-opponent runtime pilot was executed with both CMP orientations using the corrected engine. CPython and PyPy produced exactly equal complete results for all 16 cells. This pilot only measures runtime and basic integration. It is not candidate coverage or a team leaderboard.

| Runtime probe | Native cells | Wall seconds | Cells/sec | Naive Stage A extrapolation |
| --- | ---: | ---: | ---: | ---: |
| CPython, 8 workers | 16 | 4.931348 | 3.244549 | 141.60 hours |
| PyPy 3.12, 8 workers | 16 | 5.774179 | 2.770957 | 165.80 hours |

These tiny cold-start samples are not reliable full-run ETA estimates; JIT warmup and matchup/kit variation matter. An earlier repeatedly warmed fixture gave an optimistic ~32-hour Stage A estimate. Even that is longer than the requested same-day result, with Stage B additional. No shortened search has been represented as exhaustive.

## Commands and actual output

All plan, pilot and cache paths below are outside the repository. The planner refuses an in-repository output path. The report and anonymized aggregate input tables are the source-controlled exception requested by the owner.

From the checkout root:

```bash
python3 scripts/plan_master_cores_20261119.py --output-dir /tmp/cc_ml_20261119/reproduced-plan
```

```text
PLANNED_COUNTS {"core_groups": 21, "forms": 30, "distinct_trios": 61, "kits": 56, "ordered_kits_and_buddy_configurations": 7254, "stage_A_logical_battles": 2176200, "stage_A_distinct_cells_max": 1653912, "stage_B_min_25_logical_battles": 1728000, "stage_B_max_all_core_finalists_logical_battles": 8704800, "first150_distinct_scenarios": 114, "all600_distinct_scenarios": 251, "sample_id_sequence_sha256": "538baedd73f9cfd05e49a552b28ad7411df03d7e2179d5c0c5741e7aaf9e6c7c"}
PRELIMINARY_STAGE_A_ETA_HOURS [31.585125000000005, 91.884] from earlier per-cell timing; Stage B additional and conditional
PLAN_ONLY: no battles executed
```

Corrected-engine native pilot:

```bash
python3 -u scripts/plan_master_cores_20261119.py --output-dir /tmp/cc_ml_20261119/cpython-runtime-pilot --runtime-pilot --workers 8 --rankings /tmp/cc_ml_20261119/rankings-mega-10000.json
```

```text
PLANNED_COUNTS {"core_groups": 21, "forms": 30, "distinct_trios": 61, "kits": 56, "ordered_kits_and_buddy_configurations": 7254, "stage_A_logical_battles": 2176200, "stage_A_distinct_cells_max": 1653912, "stage_B_min_25_logical_battles": 1728000, "stage_B_max_all_core_finalists_logical_battles": 8704800, "first150_distinct_scenarios": 114, "all600_distinct_scenarios": 251, "sample_id_sequence_sha256": "538baedd73f9cfd05e49a552b28ad7411df03d7e2179d5c0c5741e7aaf9e6c7c"}
PRELIMINARY_STAGE_A_ETA_HOURS [31.585125000000005, 91.884] from earlier per-cell timing; Stage B additional and conditional
RUNTIME_PILOT planned_native_cells=16 workers=8 approximate_startup_and_execution=5..60s; no candidate ranking
{"pilot_completed": 1, "pilot_total": 16, "seconds": 1.198519978999684, "status": "resolved", "turns": 56}
{"pilot_completed": 2, "pilot_total": 16, "seconds": 1.865004264000163, "status": "resolved", "turns": 56}
{"pilot_completed": 3, "pilot_total": 16, "seconds": 2.1791449409997767, "status": "resolved", "turns": 86}
{"pilot_completed": 4, "pilot_total": 16, "seconds": 2.2066251910000574, "status": "resolved", "turns": 86}
{"pilot_completed": 5, "pilot_total": 16, "seconds": 3.2823787550000816, "status": "resolved", "turns": 86}
{"pilot_completed": 6, "pilot_total": 16, "seconds": 3.2856738569998925, "status": "resolved", "turns": 86}
{"pilot_completed": 7, "pilot_total": 16, "seconds": 2.006694099000015, "status": "resolved", "turns": 100}
{"pilot_completed": 8, "pilot_total": 16, "seconds": 3.162988564999978, "status": "resolved", "turns": 100}
{"pilot_completed": 9, "pilot_total": 16, "seconds": 0.8955249440000443, "status": "resolved", "turns": 106}
{"pilot_completed": 10, "pilot_total": 16, "seconds": 2.7571164910000334, "status": "resolved", "turns": 103}
{"pilot_completed": 11, "pilot_total": 16, "seconds": 1.3854442779997953, "status": "resolved", "turns": 100}
{"pilot_completed": 12, "pilot_total": 16, "seconds": 1.786269796000397, "status": "resolved", "turns": 100}
{"pilot_completed": 13, "pilot_total": 16, "seconds": 2.080970983000043, "status": "resolved", "turns": 95}
{"pilot_completed": 14, "pilot_total": 16, "seconds": 2.0663014200004, "status": "resolved", "turns": 95}
{"pilot_completed": 15, "pilot_total": 16, "seconds": 1.0872264140002699, "status": "resolved", "turns": 62}
{"pilot_completed": 16, "pilot_total": 16, "seconds": 0.5214840280000317, "status": "resolved", "turns": 62}
RUNTIME_PILOT_RESULT {"native_cells": 16, "wall_seconds": 4.931347908000134, "cells_per_second": 3.244549015502064, "statuses": {"resolved": 16}, "individual_seconds": [1.198519978999684, 1.865004264000163, 2.1791449409997767, 2.2066251910000574, 3.2823787550000816, 3.2856738569998925, 2.006694099000015, 3.162988564999978, 0.8955249440000443, 2.7571164910000334, 1.3854442779997953, 1.786269796000397, 2.080970983000043, 2.0663014200004, 1.0872264140002699, 0.5214840280000317], "dependencies": {"catalog_sha256": "4ab230c35a933dd82331507ab4dc6c8c8c81fb4fedb3dc22d4ed38ed1f023649", "cpm_sha256": "4182d2ee3e7469712b01355f0ee413800df9f89809b6980fe9d4ee6a051d1ecb", "engine_sha256": "e9fbb4080557735aea0761a596e4971284d0b5df4994f23ce665c33db5ef6e7e"}, "own": [{"species_id": "mewtwo_mega_y", "fast_move": "PSYCHO_CUT", "charged_moves": ["PSYSTRIKE", "THUNDERBOLT"], "ivs": [15, 15, 15], "level": 50.0, "mega_level": 4}, {"species_id": "dialga_origin", "fast_move": "DRAGON_BREATH", "charged_moves": ["IRON_HEAD", "ROAR_OF_TIME"], "ivs": [15, 15, 15], "level": 51.0}, {"species_id": "zacian_crowned_sword", "fast_move": "METAL_CLAW", "charged_moves": ["BEHEMOTH_BLADE", "CLOSE_COMBAT"], "ivs": [15, 15, 15], "level": 50.0}], "tested_scenario_ids": ["ml-0475", "ml-0415", "ml-0236", "ml-0157", "ml-0279", "ml-0225", "ml-0437", "ml-0181"], "stage_A_pilot_based_hours": 141.59749099333885, "note": "Tiny hardware/runtime pilot, not a team comparison or reliable full-run ETA."}
```

The `--rankings` file is the exact Mega ML ranking JSON at the recorded PvPoke commit. Omit that flag to retrieve the same pinned public URL; its SHA-256 is checked. Use a new output directory on every invocation. PyPy was downloaded from its official release and checksum-verified; the full 16-cell result comparison reported:

```text
PILOT_PARITY {"cells": 16, "full_result_mismatches": 0, "outcome_mismatches": 0}
```

Re-read the committed aggregate inputs (no private record fields):

```bash
python3 - <<'PYMETA'
from pathlib import Path
import csv,json
r=Path('data/meta')
p=json.loads((r/'2026-11-19-ml-provenance.json').read_text())
for s in p['sources']:
 print(s['id'],'complete_observations='+str(s['complete_observations']),'declared_mass='+str(s['mass']))
rows=list(csv.DictReader((r/'2026-11-19-ml-species.csv').open()))
for row in sorted((x for x in rows if x['source']=='gbl-current'),key=lambda x:-int(x['observations']))[:20]:
 print(row['species_id'],row['observations']+'/'+row['records'])
menu=json.loads((r/'2026-11-19-ml-core-menu.json').read_text())
print('CORE_GROUPS',len(menu))
for i,row in enumerate(menu,1):print(i,'+'.join(row['core']),'THIRDS',','.join(t['third'] for t in row['third_options']))
PYMETA
```

```text
gbl-current complete_observations=88 declared_mass=0.5
gbl-earlier complete_observations=294 declared_mass=0.25
shiori-season complete_observations=1390 declared_mass=0.25
zacian_crowned_sword 50/97
mewtwo_mega_y 28/97
kyogre_primal 27/97
dialga_origin 15/97
ho_oh 14/97
gyarados_mega 12/97
xerneas 12/97
palkia_origin 11/97
metagross_mega 9/97
reshiram 8/97
zekrom 8/97
garchomp_mega 7/97
kyurem_black 7/97
kyurem_white 7/97
yveltal 5/97
zygarde_complete 5/97
kyogre 4/97
lugia 4/97
lunala 4/97
mewtwo_mega_x 4/97
CORE_GROUPS 21
1 mewtwo_mega_y+zacian_crowned_sword THIRDS dialga_origin,kyurem_white,zekrom,yveltal
2 kyogre_primal+zacian_crowned_sword THIRDS dialga_origin,palkia_origin,zekrom,xerneas
3 dialga_origin+zacian_crowned_sword THIRDS kyogre_primal,mewtwo_mega_y,metagross_mega,mewtwo_mega_x
4 dialga_origin+kyogre_primal THIRDS zacian_crowned_sword,lunala,palkia_origin,zekrom
5 gyarados_mega+ho_oh THIRDS zacian_crowned_sword,reshiram,zekrom,lugia
6 palkia_origin+zacian_crowned_sword THIRDS mewtwo_mega_y,kyogre_primal,gyarados_mega,metagross_mega
7 gyarados_mega+zacian_crowned_sword THIRDS ho_oh,palkia_origin,zygarde_complete,xerneas
8 dialga_origin+mewtwo_mega_y THIRDS zacian_crowned_sword,xerneas,ho_oh,yveltal
9 zacian_crowned_sword+zekrom THIRDS mewtwo_mega_y,kyogre_primal,garchomp_mega,gyarados_mega
10 yveltal+zacian_crowned_sword THIRDS mewtwo_mega_y,mewtwo_mega_x,kyogre_primal,salamence_mega
11 mewtwo_mega_y+yveltal THIRDS zacian_crowned_sword,reshiram,dialga_origin,xerneas
12 mewtwo_mega_x+zacian_crowned_sword THIRDS yveltal,zamazenta_crowned_shield,dialga_origin,palkia_origin
13 kyurem_black+zacian_crowned_sword THIRDS mewtwo_mega_y,kyogre_primal,garchomp_mega,gyarados_mega
14 kyogre_primal+xerneas THIRDS zekrom,zacian_crowned_sword,zygarde_complete,reshiram
15 kyurem_white+mewtwo_mega_y THIRDS zacian_crowned_sword,reshiram,tyranitar,zamazenta_crowned_shield
16 garchomp_mega+zacian_crowned_sword THIRDS zekrom,kyurem_black,kyogre,lunala
17 ho_oh+rayquaza_mega THIRDS zekrom,yveltal
18 dragonite_mega+zacian_crowned_sword THIRDS chandelure,rhyperior_shadow,palkia_origin,ho_oh
19 dialga_origin+groudon_primal THIRDS kyurem_white,reshiram,necrozma_dusk_mane,palkia_origin
20 tyranitar_mega+zacian_crowned_sword THIRDS kyogre,zekrom
21 metagross_mega+palkia_origin THIRDS zacian_crowned_sword,lugia,zygarde_complete,zekrom
```

## Continuation and unresolved outcome

Stopped **before Stage A** because preserving all requested kit/order/Best Buddy axes produces a multi-day computation on the available machine. Only the small runtime pilots were executed. There is no top-ten Stage B leaderboard, no selected non-default winning kit, no best-team loss profile and no projected set-win probability. No team has been asserted to reach 60%.

A result needed today requires an explicit bounded search scope, for example testing observed full lineups before targeted joint-kit/order refinement. That changes the original exhaustive requirement and must be disclosed. The source-controlled inputs, fixed sample hash, planner and regression evidence preserve the work for continuation. The planner is a preflight/runtime tool, not an implementation or completion claim for the full search.

When full scoring is completed, preserve unresolved outcomes and publish weighted win-rate bounds. A best-of-three projection `3p^2 - 2p^3` additionally assumes independent games and no draws; ordinary five-battle GBL sets require the separate at-least-three-of-five formula. Neither calculation calibrates simulated rates to the ladder.
