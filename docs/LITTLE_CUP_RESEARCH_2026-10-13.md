# Little Cup preparation — October 13, 2026

Priority: broad roster-independent Little Cup discovery, then robust move/order/IV and execution checks. Ace is one useful slice of future evidence, not a scope ceiling. No convenience or ownership cutoff is applied to global discovery.

## Verified format and time boundary

[Niantic's Twilight Trails schedule](https://pokemongo.com/news/go-battle-league-twilight-trails) starts Little Cup on October 13 at 13:00 PDT (16:00 Eastern, 20:00 UTC) and ends it October 20. The rules are ≤500 CP, able to evolve, and never evolved. Do not mix Little Catch, Little Remix, Element, Holiday or other 500-CP formats with this cup. In particular, evolved Marill and non-evolving Shuckle/Smeargle cannot enter this ruleset. Current field usage for the new rotation is not observable before its start.

## Retrieved public material

| Source | Actual date/type | What it establishes | What it does not |
| --- | --- | --- | --- |
| Official rotation/rules | Published 2026 season | Date window, CP and evolution rules | In-app verification or current usage |
| PvPoke Little rankings, 528 forms | October 3, 2026; simulator output | Exact recommended moves and matchup hypotheses | Ladder usage, human win rate or optimal teams |
| Public preparation discussion | October 4–5, 2026; qualitative self-reports | Player expectations and debated moves/strategies | Authenticated battle logs or representative frequencies |
| Official Little Cup Remix announcement | 2022; historical usage statement | Vulpix/Bronzor/Cottonee/Deino were historically most used | Their 2026 frequency or unchanged mechanics |

The ranking file is [src/data/rankings/little/overall/rankings-500.json](https://github.com/pvpoke/pvpoke/blob/master/src/data/rankings/little/overall/rankings-500.json), blob `cf1cdae1d2aa1f0b6ea1d0b9652aebc00f252cb7`. Its last path commit is [6bfa75a](https://github.com/pvpoke/pvpoke/commit/6bfa75a925c01e5fea05b7ca28fa4a522c9df60b), October 3, 2026, titled Little Cup rankings and interface fixes. The pinned mechanical source remains Countercurrent's reviewed October 10 snapshot. Ranking recommendations are independent hypotheses and do not restrict candidate eligibility.

[Public preparation discussion](https://www.reddit.com/r/TheSilphArena/comments/1wxrsev/little_cup_rankings_are_now_available_on_pvpoke/) debates Bronzor's Tackle/Confusion and Psyshock/Gyro Ball choices, the effect of small HP pools on one-turn fast damage, stronger Peck users (Hoothoot/Togepi), Infestation users (Dewpider/Skorupi/Shelmet), and possible responses such as Ledyba/Impidimp/Nickit. These claims should be tested, not adopted as ground truth. It also reports concerns about bulk, alignment and timeouts.

The previous dominant-core assumptions therefore need re-testing under current move parameters. Deino and Cottonee remain probes based on historical usage, not filters or assertions they dominate now. Hoothoot, Togepi, Binacle, Galarian Meowth and bugs broaden the opponent battery. Old footage/teams with outdated moves can supply structural ideas but cannot become current exact battle evidence.

No public Little training-analysis JSON was available at the inspected PvPoke repository path. GoBattleLog's public landing page did not expose a dated Little Cup ladder export. This records a retrieval limitation, not proof that no data exists. No authenticated current multi-contributor/rating-specific usage sample was obtained in this preparation.

## Reproducible search

`examples/little-cup-preparation.json` declares twelve complete hypothetical/adversarial teams, two chance seeds, three own policies and two opponent policies. All weights are explicit equal scenario assumptions. Recommended source moves are hypotheses, not seen moves. The current eligible source pool contains **528 modelable forms and 8,671 equipped loadouts**. These inventory counts are not battle coverage.

```bash
python -m countercurrent.run_search --request examples/little-cup-preparation.json --budget broad --output-dir /tmp/little-global-001
```

Run broad coverage continuation and retain previous finalists before refining partners/moves/order. Inspect Bronzor's alternative fast/charged choices, fast-pressure rounding, bait-resistant policies, wrong alignment, separate later opponent probes and declared execution perturbations. Source-reference IVs are explicit starting assumptions; representation of a form does not exhaust its moves/partners/IVs or show that it is good/bad.

The actual game timer and timeout winner rule are not independently implemented/validated by this research scheduler. A turn cap remains unresolved, never an invented win. This matters particularly for bulky Little Cup mirrors.

Future observations must preserve actual dates, exact cup, complete teams, uncertainty in forms/moves, and source/creator/recording identities. Do not assign uploader rank or an upload date as the actual opponent rating/battle date. After the rotation begins, compare real dated team structures against the preparation hypotheses and keep sources/ratings separated.

## First preparation batch

The first actual broad run evaluated 200 complete teams and **418/528** modelable forms, leaving **110** unrepresented. Its final 57,600 cells resolved under the declared preparation battery. This is source-wide discovery with no roster or rank cutoff. Results and exact source/engine hashes are saved privately outside Git. The model produced uncommon candidates; they are hypotheses requiring move/order and separate counter-battery checks, not endorsed ladder teams. Subsequent continuation must use matching dependency hashes and retain earlier finalists.

## Completed source survey and exact-IV anchor

Two matched discovery batches represented all 528 source-eligible modelable forms cumulatively. The 200 retained finalists were reevaluated on eight separate hypothetical counterprobes with fixed policies (12,800 cells). This is preparation research, not authenticated ladder evidence or exhaustive partner/move/IV search. The archived source/loadout inventory has 8,671 entries. Stat-product tables compare all 4,096 IV spreads per form at level ceilings 50 and 51; they are arithmetic comparisons, not battle testing of every IV spread.

The next focused search uses [a 15/15/15 Shadow Torchic anchor](../examples/little-cup-shadow-torchic-hundo.json). Its exact spread reaches 500 CP at level 16 in the pinned source. IV-only anchors now preserve the specimen while allowing all source moves and all team positions; providing exact moves plus IVs retains the previous equipment lock. Partners remain sourced globally without ownership filtering. Do not infer that a private specimen is currently level 16, has its Frustration removed, or is ready to enter.
