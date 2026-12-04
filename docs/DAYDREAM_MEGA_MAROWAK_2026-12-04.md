# Daydream Destinations Mega Great League with Shadow Marowak

This study is based on PR #165 at `721c9d66c7593ba5954e90ae27d99812bfe5e51e` for its reviewed Daydream battle-data overlay and documented unknown-IV rule. Main was `f746d1d33afb381c2f5a6bc7313e6c92d0d6ed0e` at preflight. PR #166 studies ordinary Great League. PR #161 records an earlier repository audit.

The official cup allows Mega Evolution and caps battle CP at 1,500. One Mega may be active on a team. The engine identifies the specified Kanto Shadow Marowak as `marowak_shadow`, IVs 1/14/14, level 33, 1,498 CP. The audit will use the current BattleFlow Mega Edition usage snapshot, with synthetic opponent compositions, equipment, and weights labeled where inferred. It will score each legal pair in the declared partner panel with all three leads using public backline decisions, compare Marowak loadouts, and report even-shield 0–0, 1–1 and 2–2 results.

The opponent's battle specimen uses the existing rank-1 legal stat-product rule when IVs are unknown. The public forced replacement engine separately uses its locked 98% stat-product band and visible-matchup fallback. The experiment is opt-in and targets byte-identical protected default outputs.

[Official cup rules](https://pokemongo.com/news/go-battle-league-daydream-destinations) · [One active Mega](https://niantic.helpshift.com/hc/en/6-pokemon-go/faq/3335-my-mega-evolved-pokemon-returned-to-its-regular-form-before-the-timer-ran-out/) · [BattleFlow usage](https://battleflow.app/usage/great-league-mega-edition/) · [Daydream overlay](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md) · [Unknown-IV rule](TEAM_SEARCH.md)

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
