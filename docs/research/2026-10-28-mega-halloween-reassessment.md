# Mega Halloween Cup: October 28 reassessment (hypothetical opponent models)

Date researched: October 28, 2026, approximately one day after the Mega Halloween Cup began.

## Research question

Can another team improve on **Thievul / Nidoqueen / Forretress** without increasing dependence on the very popularized top-three core **Mimikyu / Tinkaton / Clodsire**? This study intentionally excludes Galarian Moltres, which the player does not own. Discovery remains otherwise roster-agnostic.

## External evidence and observation boundary

- Official format and schedule: https://pokemongo.com/news/go-battle-league-twilight-trails — Bug, Poison, Ghost, Dark, Fairy; ≤1,500 CP, up to one Mega Evolution.
- PvPoke current Halloween Mega rankings (accessed October 28): https://pvpoke.com/rankings/halloweenmega/1500/overall — Mimikyu #1, Tinkaton #2, Clodsire #3, Forretress #6, Mega Sableye #7, Nidoqueen #10, Mega Greninja #12, Thievul #59. Rankings predict performance, *not player usage*.
- Published pre-Cup team proposals: https://www.dexerto.com/pokemon/pokemon-go-battle-league-best-mega-halloween-cup-great-league-edition-team-3422295/ and https://www.theclick.gg/pokemon-go-mega-halloween-cup-best-teams/.
- First-day gameplay showcases are now documented by HomeSliceHenry (Mega Greninja), ItsAXN (Halloween Cup), DanOttawa (anti-meta), and ZyoniK (updated Mega scaling) at https://www.gopvphub.com/videos. Their searchable index **does not expose a sufficiently complete, independently verifiable set of opponent triples**; the titles cannot be converted to usage counts or exact teams.
- GO Battle Log https://www.gobattlelog.com/ hosts crowdsourced battle data, but an accessible, date- and league-scoped complete-opponent sample was not retrieved. No actual contemporaneous opponent triples were used here.
- PvPoke https://pvpoke.com/ documents third Mega Charged Attacks and Mega Level damage scaling; Countercurrent's current experimental Mega adapter **does not yet model the third Mega+ attack**, so Mega-bearing comparisons have a material mechanics uncertainty.

**No real-world frequency percentages or claims that human forecasts were disproven are justified by these sources.** The opponent scenario weights below were authored as sensitivities rather than measured population frequencies. Creator showcases can create awareness and encourage imitation, but do not independently establish frequency.

## Reproducible Countercurrent tests

### Broad model

Input: `examples/mega-halloween-oct28-reassessment.json`.

GitHub Actions run: https://github.com/Aeacb-1227/countercurrent/actions/runs/40752857906

- **150 complete, source-legal candidate teams**, including the prior Thievul recommendation, prominent predicted teams, non-Mega substitutes, Shadow and lesser-known Pokémon and Megas.
- **28 complete hypothetical/adversarial opponent scenarios**, six derived from publication suggestions plus counter-meta reactions; *zero* labelled observed complete teams.
- One per-team Mega cap, Halloween typing and 1,500 CP rules applied.
- Own battle policies: `revealed_matchup_protect`, `bank_for_coverage_protect`; opposing policies: `protect_cheap`, `revealed_matchup_preserve`; one seed, two CMP tie sides.
- **33,600 resolved battle cells; no reported unresolved**.
- Lead order and exact source-declared move pairs matter. Source representative IVs are not the player's exact specimens, and all move pairs were selected before evaluation rather than globally optimized.

### Subset crosscheck

Input: `examples/mega-halloween-oct28-quick.json`.

Run: https://github.com/Aeacb-1227/countercurrent/actions/runs/40753180255

27 shortlisted teams, same 28 opponents and battery conditions; **6,048 resolved cells**. Where the same team appeared in both batteries, the resulting modeled utilities match, supporting deterministic reproduction. This is *not* independent battle data or an out-of-sample holdout; it is a quick comparison against the same constructed field.

### Symmetry control

Input: `examples/mega-halloween-oct28-mirror-calibration.json`.

Run: https://github.com/Aeacb-1227/countercurrent/actions/runs/40754326334

Three identical team-vs-team mirrored scenarios, two own/opponent policies, and both CMP tie sides; **72 resolved cells**. For each self-match where both sides use the same strategy, one side won one CMP tie ordering and lost the other: **mean utility 0.500** for all six same-team/same-policy pairings. This rules out a simple fixed-side advantage *under the mirror setup*, but not policy-model realism, distorted scenario weighting or other engine inaccuracies.

## Results and exposure tradeoff

These numbers are weighted **simulator utilities under invented opponent distributions**. They are not empirical or forecast real-world win rates; artificially high figures are entirely possible when the tested policy and opponent sets are limited.

| Team (lead / second / third) | Modeled utility | Worst-opponent-policy lower bound | Contains Mimikyu/Tinkaton/Clodsire? |
|---|---:|---:|---|
| Thievul / Nidoqueen / Tinkaton | 97.8% | 95.7% | Tinkaton |
| **Thievul / Nidoqueen / Forretress** | **97.4%** | **94.8%** | **None** |
| Froslass / Nidoqueen / Tinkaton | 94.4% | 94.0% | Tinkaton |
| Alolan Muk / Nidoqueen / Forretress | 94.2% | 94.0% | None |
| Thievul / Nidoqueen / Azumarill | 92.9% | 91.8% | None |
| Thievul / Nidoqueen / Mandibuzz | 93.1% | 90.5% | None |
| Shadow Murkrow / Nidoqueen / Forretress | 92.7% | 88.8% | None |
| Nidoqueen / Tinkaton / Mimikyu | 88.8% | 87.1% | Tinkaton, Mimikyu |
| Tinkaton / Mimikyu / Clodsire | 68.5% | 54.3% | All three |

Caveat: The less popularized teams gained an advantage against the **author-defined field**, but cannot be declared superior in actual GBL without contemporary observations. The 0.4 percentage-point difference between the top two teams is much smaller than model uncertainty.

For a broader editorial exposure proxy, the spotlight set was {Mimikyu, Tinkaton, Clodsire, Forretress, Mega Sableye, Mega Greninja, Nidoqueen}. Lowest-exposure strong candidates were Thievul/Nidoqueen/Azumarill and Thievul/Nidoqueen/Mandibuzz, at only one spotlight member. Eliminating *all* popularized names severely reduced modeled utility in the tested pool. **Treat this as a tradeoff, not an arbitrary prohibition.**

## Movesets for useful playable finalists

- **Thievul**: Sucker Punch / Night Slash / Icy Wind (legacy/event move access must be checked).
- **Nidoqueen**: Mud-Slap / Earth Power / Poison Fang.
- **Forretress**: Volt Switch / Sand Tomb / Rock Tomb.
- **Tinkaton**: Fairy Wind / Gigaton Hammer / Bulldoze.
- **Alolan Muk**: Poison Jab / Brutal Swing / Ice Punch.
- **Azumarill**: Bubble / Ice Beam / Play Rough.
- **Mandibuzz**: Air Slash / Dark Pulse / Aerial Ace. This is the exact source-valid set in the experiment, not a guarantee that it is the globally best move pairing.
- **Froslass**: Powder Snow / Avalanche / Shadow Ball.
- **Shadow Murkrow**: Peck / Drill Peck / Foul Play.

## Decision

**Retain Thievul / Nidoqueen / Forretress as the current working recommendation.** Compared with the modeled top team, it surrenders just 0.4 points of weighted utility, avoids the top-three publicly targeted core, and retains Electric pressure on Water-type opponents and Fairy resistance.

**Consider Thievul / Nidoqueen / Mandibuzz** if avoiding additional commonly anticipated Pokémon is worth a modeled ~4.3 point drop from the current team. It offers a distinctive fast-pressure Dark/Flying backline but forfeits Forretress's Electric coverage and Steel resistances.

**Consider Alolan Muk / Nidoqueen / Forretress** as a less predictable alternative to the Thievul lead. It performed comparatively well but does not share Thievul's Icy Wind speed-control utility.

Do not recommend investing in a Mega based on this result until its actual third move, scaling, IVs, and legal configuration are confirmed.

## Next real-data study

Collect at least 20–50 **dated, complete opposing teams** from the actual Mega Halloween Cup, ideally from multiple non-selected sources and within comparable Elo brackets. Distinguish full teams from revealed-only logs; count lead and backline separately. Split earlier logs from later to test how players adjust. Only then calibrate scenario weights and distinguish false usage predictions from true shifts.
