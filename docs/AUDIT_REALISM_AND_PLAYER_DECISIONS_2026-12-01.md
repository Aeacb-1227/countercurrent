# Reality audit after adding the Mega Master stress panel

Reviewed December 1, 2026 on `3787a28`, starting this round from `e1fb78e`.
Scope includes the compact duel, native 3v3, explicit replay, exact-specimen
and assumed-IV paths, two-stage ranking, and observed-team reports. Keep
ordinary arithmetic parity, live scheduling parity and population behavior
as separate questions. The work below uses the November pin. The
Daydream Destinations move changes were announced for the December 1
rotation at 4 p.m. Eastern and were not folded into the historical panel.
[Pin review](SOURCE_REVIEW_2026-11-25.md) ·
[Season and announced moves](https://pokemongo.com/news/go-battle-league-daydream-destinations)

## Game checks

| Area | Finding |
| --- | --- |
| Damage, Shadow, typing and IVs | The ordinary routes use power, underlying Attack/Defense, stages, STAB, type, charge quality and applicable Shadow/Mega modifiers before flooring and adding 1. OHKO checks use integer HP. Shadow changes damage and received damage but leaves CP and CMP Attack unchanged. Purification acquires Return and removes Shadow damage behavior. The pin already reproduces the 18-type matrix and CPM table. Current coverage tests exercise the same inputs, while live edge rounding, exact form triggers and conditioned buff rates still lack independent traces. |
| Energy, charge timing and stages | Energy and Fast Attack damage land at completion, energy caps at 100, and a canceled charge spends no energy. The November source-model gate blocks new attacks just after a charge and releases queued Fast Attacks. Voluntary switches clear stages and preserve stored energy. Ordinary stages cap at ±4. The exact post-charge gate across all live animations and delays is an assumption. |
| Charged priority and shields | Higher underlying Attack resolves first. The live rule historically assigns equal Attack a random first mover. The pinned default runs a simultaneous control and explicit replay takes a reviewed first mover. A shield costs one charge and normally leaves 1 damage. Buffs can take effect through a shield. Found two paths that mishandle the exact priority boundary, described below. |
| Switches, undercharge and match clock | Switches resolve before damage, and a same-turn switch can catch a charge. The pinned cooldown is 45 seconds. Ninety action turns are a proxy, and extra elapsed time must be supplied for the separate elapsed-clock model. The engine cap supplies unresolved status, not the real battle timeout result. Real players can deliberately undercharge to prepare a farm-down. Explicit replay currently cannot use a supplied charge-strength multiplier even though the core can apply one. |
| Eligibility and availability | CP comes from base stats, IVs and CPM. Ordinary maximum training level and explicit Best Buddy rules remain distinct from the published CPM table's last entry. The pin excludes Ditto and Shedinja in released-format play. Standard Little Cup applies first-stage evolution rules, and permitted Mega formats enforce the one Mega/Primal limit. Official seasons can add separate caught-date, type and form bans. Found a redundant late eligibility check in one ranking entry point, described below. |
| Special states | Source-backed form handlers cover Cramorant, Minior, Aegislash, Mimikyu and Morpeko, alongside selected Mega extra attacks. Simulated form stats and animation timing remain source hypotheses where footage never independently resolved the state. Exact own gear can be checked in ready-collection mode. Source-released fields and CP can support a model without certifying ownership or acquisition. |

[Pinned damage calculator](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/battle/DamageCalculator.js) ·
[Pinned CPM and effective stats](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/pokemon/Pokemon.js) ·
[2026 turn-system update](https://pokemongo.com/news/pvp-updates2026) ·
[Official historically documented CMP behavior](https://pokemongo.com/news/combatrebalance-dec2019) ·
[Official switches and party state](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/1163-battling-other-trainers/) ·
[Community timing and charge quality](https://bulbapedia.bulbagarden.net/wiki/Trainer_Battle_(GO)) ·
[Official Little Cup](https://pokemongo.com/news/go-battle-league-twilight-trails) ·
[Official Mega/Primal limit](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/1208-primal-reversion/).

## Player choices and rating

| Question | Evidence and model boundary |
| --- | --- |
| Leads and different ratings | The repository's dated GO Battle Log Mega Great capture shows the same first five listed leads in its all-rating and 2000+ filters. Cramorant led both with 19 in the displayed 424-battle scope and 16 in the 311-battle 2000+ scope. These are overlapping provider samples, not independent low- and high-rating cohorts. The repository capture has no matching 2000+ Mega Master comparison, and David's Ace observations only describe one account. Keep format, date, and source separate from ratings. |
| Switching and farm-downs | The tournament commentary and David's cases show catches, double switches and accepting damage to bank energy. The 2026 rules support the underlying mechanics. Neither source gives counts of eligible opportunities, opponent move knowledge, or a timing distribution by rating. A reactive switching policy and fixed replacement order are alternative models. |
| Shields and baiting | Public commentary shows an early threat shield, deliberate shield conservation, and a caster-described bait. A cheap attack that draws a shield does not establish intent without the stronger alternative being affordable. The owner's sample changes from 67.50% to 95.00% under two combined opponent policies. Those cells show sensitivity to the hypotheses and cannot isolate a causal shield or switch effect. |
| Team selection, copied meta and unusual equipment | GO Battle Log publishes ranked core/team guidance, and champion P4T0M4N publicly credits Maxy1000000P for a Shadow Beedrill idea before adapting a tournament roster. This is direct evidence of one player borrowing a team idea and of tools offering that workflow. Repeated lineups can also reflect availability or independent choice. The owner's Fire Blast example and the 9/21 trio overlap show a genuine coverage gap, with neither a copy-rate estimate nor evidence that off-meta gear is concentrated at a particular rank. |
| Buildability and mistakes | Ownership, Best Buddy, resources, and current move access affect what a player can build. The pinned roster-independent research and verified ready collection answer separate questions. David reports distraction and an unregistered charge. Paired execution profiles can represent a missed input separately, keeping it out of the nominal ranking. There is no observed probability for mistaps, bad timing, or social/psychological causes. |
| Tilt | A 2024 esports study identifies perceived unlikely losses as one reported trigger. Its respondents and game contexts do not establish a GBL effect. Two observed losses in sequence do not measure the player's emotional state. No tilt weight or rating-specific execution profile is warranted. A future test needs consented repeated sessions, action-opportunity labels and separation from lag, opponent strength and team changes. |

[Rank filters and team guidance](https://gobattlelog.com/guide) ·
[November rating-filter capture](../data/meta/2026-11-06-public-usage-snapshot.csv) ·
[Champion interview](https://www.pokemon.com/uk/features/champions-spotlight-learn-more-about-pokemon-go-superstar-p4t0m4n) ·
[Public tactical examples](PUBLIC_PLAYER_EVIDENCE_2026-12-01.md) ·
[Owner notes](OWNER_BATTLE_NOTES_2026-12-01.md) ·
[Owner stress results](OWNER_MEGA_MASTER_STRESS_2026-12-01.md) ·
[Esports tilt study](https://doi.org/10.1016/j.chbr.2024.100425).

Observational validators gate prompts by declared scope and support. Lack of
input still requires abstention. `whole_battle` uses exact hidden simulated
teams and remains a research control. Public-policy alternatives still use
synthetic threat forecasts and incomplete counterplay. No new empirical
choice weights or default policy choice follow from this evidence.

## Reproduced findings, fixing order

1. **Replay invents a shield prompt for a canceled CMP charge.** In a
   one-turn probe, side A has 300 Attack, one shield and a ready charge.
   Side B has 100 Attack, 10 HP, zero shields and a queued charge. A KOs B.
   With no shield answer recorded for A, replay currently raises
   `Unknown shield response`. Validate the shield decision when the charge
   actually resolves and reject an annotation on a prompt that never occurs.
2. **The capped-IV search can drop the exact CMP tie.** It checks strictly
   higher and lower Attack samples, then damage and bulk. Against 100 Attack,
   a rank-ordered band with 101, 100 and 99 Attack and identical damage
   breakpoints currently selects indices 0 and 2. The equal build can have a
   different outcome under the simultaneous control. Include the best-ranked
   equal-Attack possibility independently.
3. **Two-stage format errors appear only as rejected battle cells.** A
   500 CP two-stage pool with Ivysaur produced three journal rows rejected for
   `Battle member contains forms outside Little Cup evolution rules`.
   The battle engine protected the results, but the search still scheduled
   each ineligible configuration. Apply the existing format preflight to
   both pool and opponent forms before opening the journal.
4. **Explicit replay cannot pass supplied charge quality.** A known or
   hypothesized numerical multiplier remains unexpressible because the only
   undercharge input is a rejected boolean. Accept a bounded fraction for an
   explicit charge and leave unknown swipe strength unresolved. Nominal
   scoring still uses its existing full-strength or fixed control.

Live equal-Attack order, measured switch-clock animation and timeout parity,
and enough rating-matched actions to calibrate behavior remain open.

## Fix checkpoints

| Commit | Change |
| --- | --- |
| `e977063` | Require a replay shield answer only if the incoming Charged Attack resolves. An answer for a canceled move is spurious. |
| `14a0b52` | Retain the highest-ranked reachable spread for each underlying Attack relation. The regression uses identical damage and bulk breakpoints so it exercises priority alone. |
| `c07a846` | Preflight both the candidate pool and opponent draws against the declared format before creating the journal. |
| `b2f3e87` | Replay caller-supplied charge strength from 0.25 through 1 with the normal energy cost and shield resolution. Unknown strength remains an input gap. |

The supplemental owner panel also ran a matched opponent pair where only
the shield field changes. With reactive switches and charge decisions kept
fixed, the protection policy scored 73.75% and the preserve policy scored
95.00%. The difference is a controlled simulation, with no action rate or
calibration inferred from it. [Detailed stress results](OWNER_MEGA_MASTER_STRESS_2026-12-01.md#results)
