# Daydream Destinations Mega Great League with Shadow Marowak

This study is based on PR #165 at `721c9d66c7593ba5954e90ae27d99812bfe5e51e` for its reviewed Daydream battle-data overlay and documented unknown-IV rule. Main was `f746d1d33afb381c2f5a6bc7313e6c92d0d6ed0e` at preflight. PR #166 studies ordinary Great League. PR #161 records an earlier repository audit.

The official cup allows Mega Evolution and caps battle CP at 1,500. One Mega may be active on a team. The engine identifies the specified Kanto Shadow Marowak as `marowak_shadow`, IVs 1/14/14, level 33, 1,498 CP. The study used the current BattleFlow Mega Edition usage snapshot, with synthetic opponent compositions, equipment, and weights labeled where inferred. It scored each legal pair in the declared partner panel with all three leads and public backline decisions.

The opponent's battle specimen uses the existing rank-1 legal stat-product rule when IVs are unknown. The public forced replacement engine separately uses its locked 98% stat-product band and visible-matchup fallback. The experiment is opt-in and targets byte-identical protected default outputs.

[Official cup rules](https://pokemongo.com/news/go-battle-league-daydream-destinations) · [One active Mega](https://niantic.helpshift.com/hc/en/6-pokemon-go/faq/3335-my-mega-evolved-pokemon-returned-to-its-regular-form-before-the-timer-ran-out/) · [BattleFlow usage](https://battleflow.app/usage/great-league-mega-edition/) · [Daydream overlay](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md) · [Unknown-IV rule](TEAM_SEARCH.md)

**Cramorant lead with Shadow Kanto Marowak and Azumarill in back ranked first at 88.6% weighted wins in each shield start.** Marowak used Mud-Slap / Bone Club / Rock Slide. The engine logged Marowak as the first voluntary switch in 77.2% of the weighted trials on this lineup. Both Melmetal-led lines beat it at every shield start. The next-best lineup led Marowak with Galarian Corsola and Jellicent and scored 85.1% with both shields at the start.

## Measured results

The screen scored **944 legal trios** from **45 eligible partners** for this anchor. The engine resolved **292,032** full 3v3 simulations across 2,832 initial and 912 additional configurations. The two backline names have no prescribed entry order.

| Rank | Lead | Backline | Overall W | 0–0 | 1–1 | 2–2 |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1 | Cramorant | Shadow Kanto Marowak + Azumarill | 88.6% | 88.6% | 88.6% | 88.6% |
| 2 | Shadow Kanto Marowak | Galarian Corsola + Jellicent | 88.1% | 89.2% | 89.9% | 85.1% |
| 3 | Shadow Kanto Marowak | Cramorant + Jellicent | 86.3% | 84.7% | 91.3% | 83.0% |
| 4 | Cramorant | Shadow Kanto Marowak + Umbreon | 86.5% | 89.2% | 91.5% | 78.9% |
| 5 | Shadow Kanto Marowak | Jellicent + Melmetal | 83.1% | 73.7% | 89.9% | 85.7% |
| 6 | Cramorant | Shadow Kanto Marowak + Galarian Corsola | 81.9% | 79.5% | 79.5% | 86.6% |
| 7 | Cramorant | Shadow Kanto Marowak + Greninja | 82.7% | 73.0% | 90.1% | 85.1% |
| 8 | Shadow Kanto Marowak | Galarian Corsola + Tinkaton | 81.7% | 73.6% | 81.7% | 89.9% |
| 9 | Shadow Kanto Marowak | Galarian Corsola + Mega Sableye | 81.8% | 81.0% | 78.9% | 85.7% |
| 10 | Shadow Kanto Marowak | Melmetal + Tinkaton | 80.3% | 79.9% | 75.4% | 85.7% |

The highest-scoring team with a Mega used Shadow Kanto Marowak lead with Galarian Corsola + Mega Sableye in back at 81.8% overall.

## All three openings with the listed equipment

| Rank | Lead options and overall win rates | Shadow Kanto Marowak moveset |
| ---: | --- | --- |
| 1 | Cramorant 88.6% · Shadow Kanto Marowak 78.7% · Azumarill 60.9% | Mud Slap / Bone Club / Rock Slide |
| 2 | Shadow Kanto Marowak 88.1% · Galarian Corsola 60.7% · Jellicent 56.2% | Mud Slap / Bone Club / Rock Slide |
| 3 | Shadow Kanto Marowak 86.3% · Cramorant 76.8% · Jellicent 63.2% | Mud Slap / Bone Club / Rock Slide |
| 4 | Cramorant 86.5% · Shadow Kanto Marowak 69.2% · Umbreon 59.3% | Mud Slap / Dig / Rock Slide |
| 5 | Shadow Kanto Marowak 83.1% · Melmetal 69.8% · Jellicent 67.8% | Mud Slap / Bone Club / Rock Slide |
| 6 | Cramorant 81.9% · Shadow Kanto Marowak 70.6% · Galarian Corsola 64.3% | Mud Slap / Bone Club / Rock Slide |
| 7 | Cramorant 82.7% · Shadow Kanto Marowak 78.9% · Greninja 75.3% | Mud Slap / Dig / Rock Slide |
| 8 | Shadow Kanto Marowak 81.7% · Galarian Corsola 68.0% · Tinkaton 67.9% | Mud Slap / Bone Club / Rock Slide |
| 9 | Shadow Kanto Marowak 81.8% · Mega Sableye 55.7% · Galarian Corsola 51.1% | Mud Slap / Bone Club / Rock Slide |
| 10 | Shadow Kanto Marowak 80.3% · Melmetal 74.6% · Tinkaton 62.3% | Mud Slap / Bone Club / Rock Slide |

Shadow Marowak led 6 of the ten highest-ranked trios. The best lead on the winning trio was Cramorant, using Mud Slap / Bone Club / Rock Slide on Marowak.

## Moveset comparison over the same finalist trios and leads

| Moveset | Weighted W | Win + half-tie score |
| --- | ---: | ---: |
| Mud Slap / Bone Club / Rock Slide | 69.7% | 70.3% |
| Mud Slap / Dig / Rock Slide | 66.2% | 66.7% |
| Mud Slap / Earthquake / Rock Slide | 66.2% | 66.7% |
| Mud Slap / Frustration / Rock Slide | 66.2% | 66.7% |
| Mud Slap / Bone Club / Dig | 64.1% | 64.7% |
| Mud Slap / Bone Club / Earthquake | 64.1% | 64.7% |
| Mud Slap / Bone Club / Frustration | 64.1% | 64.7% |
| Mud Slap / Dig / Earthquake | 60.4% | 60.9% |
| Mud Slap / Dig / Frustration | 60.4% | 60.9% |
| Mud Slap / Earthquake / Frustration | 56.6% | 57.2% |
| Rock Smash / Bone Club / Dig | 42.7% | 43.4% |
| Rock Smash / Bone Club / Earthquake | 42.7% | 43.4% |
| Rock Smash / Bone Club / Frustration | 42.7% | 43.4% |
| Rock Smash / Bone Club / Rock Slide | 42.7% | 43.4% |
| Rock Smash / Dig / Earthquake | 39.7% | 40.4% |
| Rock Smash / Dig / Frustration | 39.7% | 40.4% |
| Rock Smash / Dig / Rock Slide | 36.2% | 37.1% |
| Rock Smash / Earthquake / Rock Slide | 35.8% | 36.6% |
| Rock Smash / Frustration / Rock Slide | 35.8% | 36.6% |
| Rock Smash / Earthquake / Frustration | 31.6% | 32.4% |

## Opponent lines that still beat the leading teams

Loss weight counts how often the modeled team lost after applying the opponent-line weight at each even shield start. A losing line can reflect coverage, alignment, or the selected policies.

| Rank | Highest-weight loss lines | Loss weight |
| ---: | --- | ---: |
| 1 | Melmetal / Altaria / Mimikyu | 165 / 165 |
| 1 | Melmetal / Mega Sableye / Azumarill | 165 / 165 |
| 2 | Shadow Kanto Marowak / Altaria / Azumarill | 84 / 126 |
| 2 | Greninja / Clefable / Corviknight | 60 / 60 |
| 2 | Clefable / Corviknight / Shadow Hydreigon | 58 / 174 |
| 3 | Cramorant / Mimikyu / Melmetal | 104 / 156 |
| 3 | Clefable / Corviknight / Shadow Hydreigon | 58 / 174 |
| 3 | Cramorant / Clodsire / Tinkaton | 52 / 156 |
| 4 | Shadow Kanto Marowak / Altaria / Azumarill | 126 / 126 |
| 4 | Dunsparce / Clefable / Jellicent | 120 / 120 |
| 4 | Clefable / Corviknight / Shadow Hydreigon | 58 / 174 |
| 5 | Corviknight / Shadow Hydreigon / Quagsire | 72 / 72 |
| 5 | Altaria / Melmetal / Marowak | 68 / 204 |
| 5 | Shadow Machamp / Altaria / Jellicent | 66 / 66 |
| 6 | Melmetal / Altaria / Mimikyu | 165 / 165 |
| 6 | Shadow Hydreigon / Corviknight / Clodsire | 124 / 186 |
| 6 | Melmetal / Mega Sableye / Azumarill | 110 / 165 |
| 7 | Clefable / Corviknight / Shadow Hydreigon | 116 / 174 |
| 7 | Dunsparce / Clefable / Jellicent | 80 / 120 |
| 7 | Shadow Machamp / Altaria / Jellicent | 66 / 66 |
| 8 | Melmetal / Mega Sableye / Azumarill | 110 / 165 |
| 8 | Shadow Kanto Marowak / Altaria / Azumarill | 84 / 126 |
| 8 | Cramorant / Mimikyu / Melmetal | 52 / 156 |
| 9 | Shadow Kanto Marowak / Altaria / Azumarill | 84 / 126 |
| 9 | Marowak / Cramorant / Tinkaton | 72 / 108 |
| 9 | Altaria / Melmetal / Marowak | 68 / 204 |
| 10 | Tinkaton / Jellicent / Ninetales | 186 / 186 |
| 10 | Mimikyu / Cramorant / Morpeko (Full Belly) | 80 / 120 |
| 10 | Azumarill / Melmetal / Ninetales | 56 / 84 |

## Partner equipment

| Partner | Fast Attack / Charged Attacks | Modeled IVs | Level | CP |
| --- | --- | ---: | ---: | ---: |
| Azumarill | Bubble / Ice Beam / Play Rough | 4/15/13 | 43 | 1499 |
| Galarian Corsola | Astonish / Night Shade / Power Gem | 4/15/14 | 47.5 | 1500 |
| Cramorant | Peck / Dive / Fly | 5/15/13 | 26 | 1498 |
| Greninja | Water Shuriken / Hydro Cannon / Night Slash | 5/12/12 | 21 | 1500 |
| Jellicent | Hex / Surf / Shadow Ball | 4/15/14 | 24 | 1499 |
| Mega Sableye | Shadow Claw / Dazzling Gleam / Foul Play | 4/13/15 | 29 | 1496 |
| Melmetal | Thunder Shock / Double Iron Bash / Dynamic Punch | 4/10/14 | 15.5 | 1500 |
| Tinkaton | Fairy Wind / Bulldoze / Gigaton Hammer | 4/15/14 | 25 | 1500 |
| Umbreon | Snarl / Foul Play / Last Resort | 4/15/9 | 27 | 1500 |

## Reproducibility hashes

| Input or output | SHA-256 |
| --- | --- |
| battery.json | `61ff32d00ad6babdb20bb2ab0bbe100bf93beffa769372049fa62ef0b060e738` |
| screen.jsonl | `36afcbc2cbf14705aae113f53cb269fbf30e84fbb74fec1c2285315d8a3ffa39` |
| alternatives.jsonl | `76f11977c48a783d6d4296080f02e6c2223e46999762335ee33074d48d71ed94` |
| report.json | `9c3401ca0382c4a40328ccb484a87a7d519a3dddc6048cb5eb1c2aa3c05bea9d` |
| Engine fingerprint | `e2beecb47b1f596d746061eba202d4f26b6b3ad1ae897e8e31adf9bea11de6aa` |

## Search and verification

The [frozen battery](../examples/daydream-mega-marowak/battery.json) combines the December BattleFlow usage view showing 997 battles, forms in the top 30 of the December 4 Mega Great League ranking, four additional forms seen in a second BattleFlow view, and legal Mega coverage picks. Every pair in that declared pool was considered. Duplicate Pokédex species and multiple Megas were excluded. The [runner](../scripts/daydream_mega_marowak.py) uses the Daydream overlay plus two source-confirmed local corrections. Mega Clefable is eligible after its November 28 debut. Mega Slowbro gets Chilling Water+ from the December 1 event, at 45 power and 40 energy with a one-stage opposing Attack drop. All forms with source-supported bonus attacks use the engine's usual Mega Level 3 reference. Capped Mega CP conversion and live acquisition remain engine assumptions. [BattleFlow usage](https://battleflow.app/usage/great-league-mega-edition/) · [December ranking](https://pogomate.com/en/battles/mega-great-league) · [Mega Clefable release](https://pokemongo.com/en/news/clefable-super-mega-raid-day-2026) · [Mega Slowbro update](https://pokemongo.com/en/news/tropical-paradise-2026) · [Chilling Water+ energy](https://pokemon.gameinfo.io/en/moves/509-chilling-water-plus)

The 26 modeled opponent lines cover the 20 most-used forms and include three extra Mega probes. Ten reported lead rates set relative weights. For unlisted leads, the weight uses 30% of reported overall usage, rounded in tenths of a percentage point. The three extra Mega lines use the same formula with an assumed 2% usage. Multiple lines with the same lead split its weight. Where available, reported two-form cores informed lineup construction. The leads, partner pairings, moves, and scores in the generated panel are model choices on top of these published marginals. The normalized weight sum is 966 units per shield start.

The initial screen uses Mud-Slap / Bone Club / Rock Slide against the entire panel, with all three leads and even shield starts of 0–0, 1–1 and 2–2. The 16 highest-ranking distinct trios advance to a comparison of all 20 source-declared two-charge Shadow Marowak loadouts on all three leads. Each partner has one frozen modeled moveset and a reference IV spread. The two backliners start in a stable slot order for tie breaking. The engine picks replacements based on public field history, with a visible-matchup fallback. The player uses `team_reserve_pressure` and the opponent uses `revealed_matchup_protect`. The simulation uses the default switch-clock model, simultaneous exact CMP ties, and fixed proc seed 29. The three shield starts have equal weight. Ties count half for ranking and zero in reported win rates.

The two protected Great League fixtures reproduced byte-identical raw reports, summaries and ordered cell journals on repeated local runs, 218 resolved cells each. The scored reports reproduced the published SHA-256 values after removing only the engine fingerprint metadata. The three Daydream overlay tests, 19 two-stage search tests, and 15 research public-rollout tests passed.

| Policy | Scored report SHA-256 |
| --- | --- |
| `public_counterplay` | `b38cf8ca304043442094f08d93dff37d7e4c02702c87f0e0581f80ad8d551d1f` |
| `public_rollout_switch` | `9a92c2fb30b5aeb1c75552437afda1778c942e8aed1392d66e9c185c0e79cdca` |

Reproduce from the checkout root.

```bash
PYTHONHASHSEED=0 python -m scripts.daydream_mega_marowak --out /tmp/daydream-mega-marowak --workers 8 --finalists 16
```

## Initial screen checkpoint

All 944 legal trios and all three lead positions resolved, for 2,832 configurations and 220,896 full battles. Among the fixed Mud-Slap / Bone Club / Rock Slide configurations, Cramorant lead with Shadow Marowak and Azumarill in back ranked first at 88.6% weighted wins. Shadow Marowak received the highest-ranked lead position in 639 of the 944 trios, with exact score ties broken by the runner's deterministic rule. The subsequent pass compares all declared two-charge Marowak sets across 16 trios and all their leads.

The completed screen journal SHA-256 is `36afcbc2cbf14705aae113f53cb269fbf30e84fbb74fec1c2285315d8a3ffa39`.

## Winning-team opponent IV sensitivity

The rank-1 check reproduced all 78 original winning-lineup cells. The sensitivity run then replayed the ruleset's existing matchup-relevant alternatives in the 98% stat-product band, changing one opponent slot at a time and using the worst resolved result per cell. Its weighted wins were 73.7% at 0–0, 64.6% at 1–1, and 68.3% at 2–2 across 2002 simulations including the rank-1 replays. The table ranks the original common rank-1 panel.
