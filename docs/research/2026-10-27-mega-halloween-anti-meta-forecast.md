# Mega Halloween Cup: opening-day forecast, anti-meta screening and counter-adaptation checks

Date: 2026-10-27 (results from the evening of October 27 in North America, displayed October 28 UTC in GitHub Actions).

## Objective and epistemic status

Find competitive, less-telegraphed **three-Pokémon lead / switch / closer teams** for the **Mega Halloween Cup (1,500 CP)**. The preference is *not* to use unfamiliar Pokémon arbitrarily: prefer fewer commonly recommended / heavily prepared-for picks at comparable predicted success. Do not constrain discovery to the player's collection.

**No representative October 27–28 opponent battle-log population has been verified.** Sources below are dated public rankings and **published team recommendations, not recorded usage counts**. For that reason:

- All opponent scenario rows are marked `hypothesis` or `adversarial`, not `observed_complete_team`.
- Weights reflect an explicitly **authored forecast**, *not inferred real usage*. There are no empirical prediction-vs-actual error rates yet.
- Early popular predictions cannot be labeled definitively wrong. They can be shown to fare worse against a specific model battery.
- The simulations expose a stylized, finite policy subset, not validated GBL human execution; utility values **are not win-rate predictions**.
- A modeled mega CP level-equivalence scaling rule has not been independently verified against game behavior; Mega+ third charged attack is not modeled. Mega results warrant extra caution.
- Move choices are source-valid, not jointly optimized; IV selection uses published source representative profiles. Real moves, access, specimens, CP and entry eligibility require validation.

## Public inputs (accessed October 27, 2026)

1. Niantic cup format: https://pokemongo.com/news/go-battle-league-twilight-trails (one of Bug/Poison/Ghost/Dark/Fairy; ≤1,500 CP; eligible Mega).
2. PvPoke overview: https://pvpoke.com/ ; top meta center Mimikyu, with Dark / Steel checks and Mega Sableye, Mega Greninja, Houndoom.
3. Published team suggestions:
   - https://www.dexerto.com/pokemon/pokemon-go-battle-league-best-mega-halloween-cup-great-league-edition-team-3422295/ : Forretress / Mega Greninja / Nidoqueen; Mimikyu / Tinkaton / Clodsire.
   - https://www.theclick.gg/pokemon-go-mega-halloween-cup-best-teams/ : Tinkaton / Mimikyu / Clodsire; Umbreon / Nidoqueen / Azumarill; Carbink / Forretress / Morpeko; Mega Sableye / Clodsire / Tinkaton.
   - https://www.reddit.com/r/TheSilphArena/comments/1xgeiww/halloween_cup_oakedex_and_university/ : personal predictions Tinkaton / Mimikyu / Clodsire; Umbreon / Nidoqueen / Azumarill; Lokix / Haunter / Golbat.
4. https://pogomate.com/en/battles/mega-halloween-cup : PvPoke-derived individual ranking; **not** a separate independent usage survey.
5. https://www.gobattlelog.com/guide : describes logging and querying battle usage; no verified matching contemporaneous complete-team export supplied for this study.

Published rankings & recommendations could induce imitation, but that is a hypothesis, not a measured behavioral effect. Predictions derived from those sources are not independent of them.

## Reproducible research

### Weighted opening-day forecast battery

- Input: `examples/mega-halloween-anti-meta-forecast-20261027.json`.
- Run: https://github.com/Aeacb-1227/countercurrent/actions/runs/40615342086
- 154 complete legal candidate lineups from 57 source-validated species/form/moves profiles; **16,016 resolved simulation cells**.
- 26 full hypothetical opponent scenarios, with explicit forecast weights: published teams 49, predicted adaptations 28, alternatives 17, adversarial counters 30 total raw weight units.
- Two non-oracle own policies, one opponent policy, two CMP tie sides, one seed. No observed opponent teams.
- Screened examples intentionally included prominent cores and many unusual species (Thievul, Galarian Moltres, Alolan Marowak, Froslass, Golbat, Grafaiai, etc.).
- Spotlight exposure proxy: one point for each member in {Mimikyu, Tinkaton, Clodsire, Mega Greninja, Mega Sableye, Forretress, Nidoqueen}. This is **editorial prominence**, not quantitative GBL usage. Count members, do not impose a hard ban.

### Different-team counter-adaptation holdout

- Input: `examples/mega-halloween-anti-meta-holdout-20261027.json`.
- Run: https://github.com/Aeacb-1227/countercurrent/actions/runs/40615801862
- 18 frozen finalists; 27 new, explicitly **adversarial**, complete opponent lineups; **5,832 resolved cells**.
- Three own policies, two opponent policies, two CMP tie sides, one seed.
- The holdout scenarios were authored **after screening initial candidate scores**; this is not a blinded real-world holdout or a calibrated population forecast.

## Key comparative results

The numbers are **scenario-weighted modeled utilities**, not empirical win rates. Top examples:

| Lead / switch / closer | Forecast utility | Holdout utility | Spotlight proxy |
|---|---:|---:|---:|
| Galarian Moltres / Nidoqueen / Tinkaton | 97.6% | 97.2% | 2 |
| Thievul / Nidoqueen / Forretress | 91.9% | 96.3% | 2 |
| Froslass / Nidoqueen / Tinkaton | 94.3% | 87.0% | 2 |
| Nidoqueen / Tinkaton / Mimikyu | 90.7% | 88.9% | 3 |
| Forretress / Mega Greninja / Nidoqueen | 94.8% | 88.0% | 3 |
| Alolan Marowak / Tinkaton / Mandibuzz | 86.3% | 77.8% | 1 |
| Mega Houndoom / Nidoqueen / Azumarill | 81.5% | 84.3% | 1 |
| Golbat / Nidoqueen / Azumarill | 69.0% | 87.0% | 1 |

The zero-spotlight experiment winner was Mega Houndoom / Mawile / Mandibuzz at **60.5%** on the forecast battery. Therefore excluding all anticipated picks was costly in the *tested candidate pool*; this is not a general proof for all potential teams.

### Recommendations and tactical hypotheses

**Overall preliminary strongest:** `moltres_galarian / nidoqueen / tinkaton`. Galarian Moltres (Sucker Punch, Fly, Ancient Power) is much less conspicuous than the common Ghost/Fairy/Steel core; Nidoqueen (Mud-Slap, Earth Power, Poison Fang) supplies fast-move pressure; Tinkaton (Fairy Wind, Gigaton Hammer, Bulldoze) adds defensive coverage. Two members are still high-profile; this is an intentional performance vs concealment tradeoff. Validate that a ≤1,500 CP Galarian Moltres and relevant moves are available.

**Best tested way to avoid all three most prominent picks (Mimikyu, Tinkaton, Clodsire):** `thievul / nidoqueen / forretress`. Thievul (Sucker Punch, Night Slash, Icy Wind) supplies surprise Dark pressure; Nidoqueen protects against Fairy and Steel; Forretress (Volt Switch, Sand Tomb, Rock Tomb) has strong resistances and debuffs. It still includes two other commonly discussed Pokémon. Its coverage profile rather than novelty alone is why it was selected.

**Most concealed contender with only one spotlight member:** `marowak_alolan / tinkaton / mandibuzz`. Alolan Marowak (Fire Spin, Bone Club, Shadow Bone), Tinkaton, and Mandibuzz (Snarl, Foul Play, Aerial Ace) have complementary Fire/Ghost, Steel/Fairy, and Dark/Flying roles. **Holdout weakened from 86.3% to 77.8%**, indicating greater dependence on the opponent distribution and policy.

**Mega alternative with one spotlight member:** `houndoom_mega / nidoqueen / azumarill`: Mega Houndoom (Incinerate, Foul Play, Flamethrower) with Nidoqueen and Azumarill (Bubble, Ice Beam, Play Rough). 81.5% in the forecast and 84.3% in holdout, but CP scaling mechanics remain model-dependent.

### What early forecasts got wrong—and what has *not* been disproven

- The mechanical premise *that top-ranked individuals automatically form the strongest complete team* does not follow; the two candidate searches consistently favored novel team combinations against the declared field.
- The claim that a predictable, fully common meta core is necessarily safest is unsupported within these modeled batteries; `Nidoqueen / Tinkaton / Mimikyu` was passed by the two strongest novel-core options in the **authored** field.
- There is no evidence that forecasters were factually wrong about **real-world usage**; contemporaneous complete-team observed logs were not established. Avoid making this leap.

### Next validation priorities

1. Obtain *dated complete opponent triples only*, ideally separating lead order and rating bracket; avoid counting incomplete teams, user wins/losses as opponent facts, or mixing prior rotations.
2. Compare empirical frequencies against forecast categories and report sample size, source selection bias and shifts over days.
3. Reweight scenarios using the observed data with future dates held out; confirm the recommended teams under rank-specific and anti-meta exposure uncertainty.
4. Verify live Mega CP downscaling, special mechanics, true move access, and IV breakpoints before making irreversible Mega investment claims.
5. Widen candidate search beyond this curated sample and independently validate policy execution. Do not claim optimality from 154 candidates.
