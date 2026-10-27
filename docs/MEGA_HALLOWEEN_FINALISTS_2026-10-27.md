# Mega Halloween Cup: dated Countercurrent research and finalists

**Date:** October 27, 2026 (initial cup rotation). **Official cup:** October 27–November 3, 2026, with Pokémon at or below 1,500 CP and at least one Bug, Poison, Ghost, Dark or Fairy type. Megas are allowed. The code intentionally permits one Mega per team.

## Executive finding

**Recommended modeled frontline:** **Forretress → Mega Greninja (Mega Level 4) → Tinkaton.** This exact lead / switch / closer order was first of 41 finalist teams on a separate adversarial battery, with **modeled utility 0.900**, worst tested opponent-policy mean 0.875 and all **320/320** battle cells resolved. This is **not** a 90% in-game win-rate prediction.

**Second choice:** **Forretress → Mega Sableye → Tinkaton**, utility 0.875 and worst tested opponent-policy mean 0.850. This is a meaningful alternative to high-investment Mega Greninja; however it had a simulated outright loss to Mega Houndoom/Forretress/Clodsire, so avoid treating it as universally safe.

**Order-sensitive variant:** **Tinkaton → Mega Greninja (Level 4) → Forretress**, utility 0.8375 on the same independent battery; its first-stage training robustness was strong but it lost outright to the held-out Forretress/Tinkaton/Mega Houndoom lineup.

### Exact modeled equipment

| Role | Species | Fast attack | Equipped charged attacks | Source extra move |
| --- | --- | --- | --- | --- |
| Lead | Forretress | Volt Switch | Rock Tomb + Sand Tomb | None |
| Safe switch / pressure | Mega Greninja | Water Shuriken | Brutal Swing + Hydro Cannon | Surf+ (additional source Mega move) |
| Closer | Tinkaton | Fairy Wind | Bulldoze + Gigaton Hammer | None |
| Alternate switch | Mega Sableye | Shadow Claw | Foul Play + Dazzling Gleam | None in pinned October 10 Game Master |
| No-Mega option, with different team composition | Houndoom | Incinerate | Foul Play + Flamethrower | None |
| No-Mega option, accompanying Houndoom | Mimikyu | Shadow Claw | Shadow Sneak + Play Rough | Disguise state handled by repo adapter |

Other competitive but less robust modeled choices on the adversarial battery:
- **Houndoom (non-Mega) → Mimikyu → Tinkaton**: utility 0.8125; worst opponent-policy average 0.775; 320/320 cells resolved.
- **Mimikyu → Tinkaton → Forretress**: utility 0.7875; worst-policy average 0.775.
- **Forretress → Mega Greninja (Level 4) → Clodsire**: utility 0.800; worst-policy 0.750.
- **Forretress → Toxapex → Mega Greninja**: utility 0.800; worst-policy 0.700.

## Evidence boundaries and interpretation

This is **synthetic full-3v3 combat decision modeling**, not sampled empirical live GBL battles. Opposing teams in both batteries are expressly declared thought experiments, not invented player frequency measurements. All candidate teams use source reference IVs/CP unless exact IVs/levels declared. Actual player's owned CP and Mega Level may differ. Shield use, shield timing, banking, switches, information availability, move timing and tie branches were exercised through the engine's limited tested policy families; they are not calibrated to real human decision probabilities.

### Initial discovery battery

- Reproducibility input: `examples/mega-halloween-20261027.json`.
- GitHub Actions: https://github.com/Aeacb-1227/countercurrent/actions/runs/40601321630
- Full saved report artifact: https://github.com/Aeacb-1227/countercurrent/actions/runs/40601321630/artifacts/12778667812
- 150 sampled candidate teams; 10 declared opposing compositions; two own and two opponent policies; one seed and two CMP-tie resolutions.
- Exactly **12,000** simulated battles, with 22/22 modelable source forms represented. All top candidate cells 80/80 resolved.
- Broad-stage #1: Tinkaton/Mega Greninja Level 4/Forretress, utility 0.825, worst opponent-policy mean 0.800.
- Broad-stage #2: Golurk/Umbreon/Mega Houndoom, utility 0.850, worst-policy mean 0.700.
- Broad-stage #3: Forretress/Mega Sableye/Carbink, utility 0.850, worst-policy mean 0.700.
- Discovery rankings sorted by *robust lower policy bound*, not merely average utility.

### Independent adverse battery

- Reproducibility input: `examples/mega-halloween-holdout-20261027.json`.
- GitHub Actions: https://github.com/Aeacb-1227/countercurrent/actions/runs/40601871913
- Full saved report artifact: https://github.com/Aeacb-1227/countercurrent/actions/runs/40601871913/artifacts/12777884485
- 41 explicit finalist teams (including tested order variants and popular public triples); 20 **different** adversarial opponent teams (including Shadow Araquanid, Mega Houndoom, Runerigus, Morpeko and Mimikyu corebreakers); two own and two opponent policies; two seeds; two CMP tie outcomes.
- **13,120** fully resolved simulated battles. Each contender was evaluated in exactly 320 cells.
- The best exact team *order* was Forretress / Mega Greninja LV4 / Tinkaton (0.900 modeled utility, 0.875 worst opponent-policy mean). Weakest opposing probes individually: Dusclops (Shadow)/Tinkaton/Mega Greninja, Forretress/Tinkaton/Mega Houndoom, and Morpeko/Azumarill/Forretress, each utility 0.500.
- #2 Forretress / Mega Sableye / Tinkaton (0.875, 0.850 worst policy), but **0.000** versus Mega Houndoom/Forretress/Clodsire in tested setup.
- #3 Tinkaton / Mega Greninja LV4 / Forretress (0.8375, 0.800 worst policy), but **0.000** versus Forretress/Tinkaton/Mega Houndoom in tested setup.
- #4 non-Mega Houndoom/Mimikyu/Tinkaton (0.8125, 0.775 worst policy), but **0.000** versus Toxapex/Golurk/Mimikyu in tested setup.
- Models reported complete, zero-width utility bounds for the specified simulated cases. A zero-width bound is **not** a statistical confidence interval for actual player-population outcomes.

## Human behavior expectations (qualitative, not calibrated)

The individual ranking lists Mimikyu, Tinkaton, Clodsire, Carbink, Klefki, Forretress and Mega Sableye as prominent forms, so meta-chasing may increase Ghost/Fairy cores. Other players may respond with Dark/Steel/Fire anti-cores and repeat recommended three-Pokémon templates. Mega availability is gated by low CP/legal battle entry and invested Mega Level, which may reduce Mega usage even when rankings rate the Mega well. Shielding and saving Mimikyu's Disguise protection may create non-independent turn-by-turn outcomes; game parity requires separate validation.

Because the future CP downscaling implementation remains unconfirmed for *this cup*, **do not infer a Level 50 Mega suddenly fights at 1,500 CP**. The engine uses Mega-form source reference effective CP and rejects incompatible exact specimen levels. If the live game permits temporarily downscaled high-CP Megas, this research does not cover that alternative, and the top teams must be retested using Niantic-confirmed downscale formulas and eligible Mega distributions.

On November 1, a new Mega Sableye extra Charged Attack (Night Shade+) may change the individual and team ranking. It is **not** in the pinned 2026-10-10 source and is intentionally not fabricated here.

## Practical use

Try the highest-ranked team in the given order **only if its actual three members and Mega form are eligible in your app**. Confirm Mega Greninja's listed additional Surf+ attack, Mega Level 4, and your exact CP/IV configuration. A utility number from these battery probes does not establish matchup safety against an actual human opponent who shields, baits or swaps differently.

Official format source: https://pokemongo.com/news/go-battle-league-twilight-trails
Official Mega update: https://pokemongo.com/news/more-mega-updates-2026
Current PvPoke cup: https://pvpoke.com/rankings/halloweenmega/1500/overall/
