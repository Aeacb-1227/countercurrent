# Daydream Destinations Mega Great League with Shadow Marowak

This study is based on PR #165 at `721c9d66c7593ba5954e90ae27d99812bfe5e51e` for its reviewed Daydream battle-data overlay and documented unknown-IV rule. Main was `f746d1d33afb381c2f5a6bc7313e6c92d0d6ed0e` at preflight. PR #166 studies ordinary Great League. PR #161 records an earlier repository audit.

The official cup allows Mega Evolution and caps battle CP at 1,500. One Mega may be active on a team. The engine identifies the specified Kanto Shadow Marowak as `marowak_shadow`, IVs 1/14/14, level 33, 1,498 CP. The audit will use the current BattleFlow Mega Edition usage snapshot, with synthetic opponent compositions, equipment, and weights labeled where inferred. It will score each legal pair in the declared partner panel with all three leads using public backline decisions, compare Marowak loadouts, and report even-shield 0–0, 1–1 and 2–2 results.

The opponent's battle specimen uses the existing rank-1 legal stat-product rule when IVs are unknown. The public forced replacement engine separately uses its locked 98% stat-product band and visible-matchup fallback. The experiment is opt-in and targets byte-identical protected default outputs.

[Official cup rules](https://pokemongo.com/news/go-battle-league-daydream-destinations) · [One active Mega](https://niantic.helpshift.com/hc/en/6-pokemon-go/faq/3335-my-mega-evolved-pokemon-returned-to-its-regular-form-before-the-timer-ran-out/) · [BattleFlow usage](https://battleflow.app/usage/great-league-mega-edition/) · [Daydream overlay](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md) · [Unknown-IV rule](TEAM_SEARCH.md)
