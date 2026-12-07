# Countercurrent end-to-end reality audit

Baseline `0fdd631`, December 1, 2026. This audit follows the two executable
paths from source data and team inputs through battle state, policy,
ranking, and build feasibility. Source parity means the local calculation
agrees with the cited implementation. Live parity requires game evidence
at the relevant decision boundary. Neither establishes a human choice rate.

The reviewed November 24 PvPoke pin contains 1,753 forms and 357 moves,
with SHA-256 `d8e690f82c24d4037e3bb15ff664b63ff7a11005e8255e40c903e1b01712009b`.
All 357 cooldowns equal 500 ms per listed turn. No pinned Fast Attack has
a fractional stage effect, a guaranteed stage effect, or zero energy gain.
The Daydream Destinations announcement describes a December 1, 4 p.m.
Eastern rollover and later events. This audit uses the November pin and
makes no post-rollover live availability claim. The published-format gate
currently stops at rollover. [Pin review](SOURCE_REVIEW_2026-11-25.md) ·
[Published new season](https://pokemongo.com/news/go-battle-league-daydream-destinations)

## Battle mechanics

| Check | What the evidence supports | Audit result at the baseline |
| --- | --- | --- |
| Damage, rounding and STAB | The audited PvPoke blob uses floor after multiplying power, effective Attack/Defense, typing, charge quality, the 0.5 coefficient and the PvP scalar, then adds 1. STAB is approximately 1.2. Player Trainer Battles have no weather bonus, and taking a hit does not generate energy. | Both routes use this operation. They matched the pinned JavaScript in 10,080 full-strength ordinary damage cases (30 each for 336 moves with sampled pinned stats, IVs, types, stages and Shadow status). The constants retain PvPoke precision. A server trace would still be needed to certify exact live rounding and breakpoint behavior. Most high-level policies use full-strength charges. |
| Type chart | GO uses approximately 1.6 for a weakness, 0.625 for a resistance and 0.390625 for immunity-style resistance. Dual type factors multiply. | Compared all 3,078 attack versus single/dual type combinations directly to the November pin's JavaScript. Zero mismatches. The damage calculator's Git blob was `00364332642420607f9809efd4e3562cfb27f411`, as recorded in the review. |
| Shadow and Purified | Shadow damage uses approximately 1.2 Attack and 5/6 Defense. Purification ends these modifiers, changes IVs at purification, and can add Return. Trading can reroll stats. | Neither multiplier enters CP or the underlying Attack used for priority. Final input IVs are applied once. Source-generated Purified builds have unverified acquisition histories. Player level and trading can permit below-level-25 purified specimens, so a universal floor of 25 would also be wrong. Equivalence folding applies to matching numbers, moves and form behavior. |
| Energy and Fast Attacks | The 2026 deployment specifies end-of-turn damage and energy together. Attacks finishing on the same turn can both land. Energy banks to 100. | Native and compact engines credit completions, not starts, and cap gains. Both apply the owner-approved November PvPoke post-charge action gate and queued-Fast rule. The official 2026 account and independent footage support action order. The exact reset and next-turn gate across every duration and alignment remain a source-model assumption. |
| Charged Attack Priority | Niantic's 2019 rule gives higher underlying Attack priority and random first attacker on exact ties. The current PvPoke game-facing guide agrees on randomness. The June 2026 announcement does not restate exact Charged Attack ties, and the reviewed footage does not establish them. | Higher underlying Attack acts first and a lethal first charge cancels the other. Both defaults use simultaneous resolution as a November PvPoke parity assumption. Confirmed defect: `battle_cell` silently replaces its explicit tie argument with the default, so a caller cannot test either ordered branch through that entry point. Preserve the historical control and make the ordered alternatives observable. |
| Shields and charge strength | Trainer Battles have two Protect Shields per side. A shield normally leaves 1 HP damage, and a successful move effect can still apply. Players can deliberately undercharge and farm. | Native simulation starts with two and both ordinary solvers resolve shield chip and effects. The simulator has a fixed half-power undercharge hypothesis and replay refuses unknown strength. Neither establishes real swipe damage or how to choose the strength. Special-form shield effects use separate state handlers. |
| Switch order and timer | The 2026 update says switches target the incoming Pokémon before damage. Ordinary voluntary switches take one turn, faint replacements and end-of-charge swaps take zero. The published cooldown is 45 seconds. Community documentation reports a 4:30 battle timer, with surviving count then remaining health breaking timeouts. | Native models the action costs and clears stages on switching. Its default 90 action turns omits animation time. The optional elapsed-clock model requires declared milliseconds, with no reviewed universal value. The exhaustive team score has no switch action. The duel and native turn caps are computational limits. Implementing the game tiebreak needs elapsed inputs and a reviewed HP comparison, especially in Little Cup matches that can time out. |
| Stages and move effects | The pin supplies a divisor and cap of four. Niantic says stages last until faint or switch. Reported effect chances are per listed source move. | Both clamp at ±4 and use `(4+s)/4` for nonnegative stages and `4/(4-s)` for negative stages. Ordinary exhaustive forecasts fractional expected stages, but each executed trajectory rolls and applies an integer stage change. The native form forecast uses an independent stream. A finite mean and a forecast at expected stages carry different uncertainty. |
| Dynamic forms and special equipment | Cramorant, Minior, Aegislash, Mimikyu and Morpeko have separate effects in the pin. Mega Extra and Super Max rules are format-specific. | Exhaustive cells with a reviewed dynamic kit enter the native form handlers. Alternate battle-only phases cannot be starting entries. Unreviewed contracts and special equipment can be omitted or classified unsupported. Independent form-trigger, animation, Mega CP-downscaling and special attack parity remain open. |

References for this table: [pinned damage calculator](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/battle/DamageCalculator.js) ·
[GO damage summary](https://bulbapedia.bulbagarden.net/wiki/Damage_(GO)) ·
[Shadow and Purified support](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/1193-shadow-pokemon-purified-pokemon/) ·
[Purification and trading levels](https://bulbapedia.bulbagarden.net/wiki/Power_up) ·
[Niantic 2026 turn system](https://pokemongo.com/news/pvp-updates2026) ·
[Independent 2026 timing review](https://github.com/mglerner/gopvpsim/blob/main/docs/validations/2026-09-03_new_turn_system_ground_truth.md) ·
[2019 CMP rule](https://pokemongo.com/news/combatrebalance-dec2019) ·
[Current PvPoke CMP explanation](https://pvpoke.com/attack-cmp-chart/) ·
[Official stage reset rule](https://pokemongo.com/news/statbooststrainerbattles2019) ·
[45-second switch timer](https://pokemongo.com/news/go-battle-league-precious-paths) ·
[Trainer Battle shields, undercharge and timeout](https://bulbapedia.bulbagarden.net/wiki/Trainer_Battle_(GO)) ·
[Official Trainer Battle input guide](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/1163-battling-other-trainers/) ·
[Undercharge demonstration](https://www.youtube.com/watch?v=FHckdthCAa4) ·
[Form route](LAIC_FORM_CHANGE.md).

## CP, availability and formats

| Check | Audit result at the baseline |
| --- | --- |
| CP, IVs, HP and stat product | CP floors `(baseAtk+IV) × sqrt(baseDef+IV) × sqrt(baseStam+IV) × CPM² / 10` at a minimum of 10. HP floors scaled Stamina with the same minimum, while effective Attack and Defense retain fractions. All 109 CPM values agree exactly with the pin's `Pokemon.js` array. All IV axes span 0–15. The per-form optimizer scans the permitted IV grid and searches the last half-level under the cap. Stat product multiplies unrounded Attack and Defense by integer HP. It does not imply better breakpoints, priority, matchup performance, or ownership. |
| Half-level indexing | Confirmed defect: `cpm_for(24.5 - 1e-10)` accepts the number as close enough to a half-level and then looks up level 24.0, because it truncates the unrounded index. That can give different CP and HP for two equivalent level inputs. Use the index already accepted by half-level validation. |
| A verified acquisition counterexample | Both automatic capped opponent IVs and exhaustive rank-1 Mew use an unobtainable 0/10/13, level 17.5 build at 1,500 CP. The documented Mew and Shiny Mew research starts at level 15 with at least 10 on each IV, and Mew cannot be traded. The best stat product with this floor is 10/15/13 at level 16.5 and 1,499 CP. Enforce the reviewed Mew rule for released-format modeled builds. Keep raw CP math available for explicit hypothetical stats. |
| Level and party caps | Typical powered levels top out at 50 and Best Buddy can add one effective level. Native rulesets admit an explicit level-51 profile and at most one such profile per team. They cannot infer buddy status for lower effective levels. The supplied exhaustive cups currently cap their rank-1 profiles at level 50. Both routes enforce one Pokédex species per trio, including regional, Shadow and other alternate forms, and the one-Mega constraint where modeled. Trainer level, XL, TMs, trade access and joint historical equipment are distinct feasibility checks. |
| Cups and versioning | Ordinary caps are 500, 1,500, 2,500, and uncapped Master. The two bundled exhaustive JSON cups are 1,500 CP. LAIC bans Fire/Dark/Steel/Fairy Pokémon, the stated categories and named forms, and excludes Mega Evolution in GBL. It must stay distinct from the in-person event and its PvPoke list. Regular Great excludes Mega forms. Pinned release flags and source slots do not certify current game eligibility. |
| Little Cup rule drift | Confirmed defect: the native standard Little Cup requires first-stage Pokémon that can evolve. The exhaustive cup parser accepts `league: little`, but `eligible_species` applies no default evolution rule. With a 500 CP cap and no source list, the two routes can disagree about an evolved or non-evolving entry. Use the shared standard restriction while allowing explicitly different Little-format rules. |

[CP and levels](https://bulbapedia.bulbagarden.net/wiki/Power_up) ·
[Pinned CP implementation](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/pokemon/Pokemon.js) ·
[Official Best Buddy CP boost](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/1131-buddy-adventure/) ·
[Official party rules](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/1156-go-battle-league/) ·
[Official trade exclusions](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/1143-trading-pokemon/) ·
[Mew acquisition history](https://bulbapedia.bulbagarden.net/wiki/Mew_(GO)) ·
[Research encounter IVs and level](https://bulbapedia.bulbagarden.net/wiki/Special_Research) ·
[Twilight Trails cup rules](https://pokemongo.com/news/go-battle-league-twilight-trails) ·
[Reviewed LAIC eligibility](LAIC_2026_ELIGIBILITY.md).

## Player decisions and recommendation scope

| Decision | Observable evidence | Assumption in current recommendations |
| --- | --- | --- |
| Leads and team picks | In the ordered Mega Master sample's later 88 rows, 24 repeated an earlier ordered lineup and 39 repeated a trio. In separate LAIC opt-out aggregate logs six of ten lead forms recur between windows. Dunsparce led the Switches table both times. | The exhaustive panel weights forms evenly and splits up to two source-selected kits equally. Its lead, switch and closer coefficients are fixed synthetic weights. Aggregate roles do not reveal exact equipment, sequencing, motivation or rating-level behavior. A complete-team battery with dated, ordered observations tests only its declared sample. |
| Shields and bait | 2026 Worlds commentators report strong charges shielded, shields preserved through a faint, and a caster-described bait that drew a shield. | Scripted protect-all can exaggerate cheap baits. The lethal-threat and reserve policies use public move and energy bounds. The finite planner has synthetic utilities and a bounded horizon. There is no representative frequency for shielding early, respecting an unseen nuke, or calling a bait. The tournament uses roster preview. |
| Fast vs. charged attacks, switching and farming | The same public footage documents taking a direct hit, farming down to bank energy, and switching to catch a charge. Published instruction demonstrates undercharge and counting. | Throw-ready, an extra Fast Attack, a proactive or conservative pivot, and alternate opponent policies test different responses. They are neither optimal-human policies nor calibrated probabilities. Unknown counter-switches, timing and missed inputs limit planning. Compact duel combinations cannot reproduce carrying energy/shields through a team or sacrificing to align a later matchup. |
| Favorites and buildability | An official competitor interview gives a concrete example of choosing pressure over a bulkier option. Ready-collection mode uses supplied equipment, CP, level and IVs. | No population estimate ties choices to favorites, collection constraints or a rating band. Global discovery stays roster-blind. There is no implication that a rank-1 build is obtainable today, can be afforded by a given person, or would be the same person's preferred team. |

[Public usage and tournament evidence](PUBLIC_PLAYER_EVIDENCE_2026-12-01.md) ·
[LAIC backtest and coverage boundaries](LAIC_2026_META_BACKTEST.md) ·
[Official competitor interview](https://www.pokemon.com/uk/features/champions-spotlight-learn-more-about-pokemon-go-superstar-p4t0m4n) ·
[Decision evidence gate](PREDICTION_VALIDATION.md) · [Ready collection](READY_COLLECTION.md).

The default `whole_battle` policy plans with both exact simulated teams,
including unrevealed benches, equipment and stats. A real player starts with
less information. `public_counterplay` and `public_rollout_switch` offer
concealed-information comparison policies with bounded forecasts. In
particular, a small difference under the known-state policy is insufficient
evidence for a practical recommendation. Run the same teams against the
alternative assumptions or use a frozen holdout when decision data exists.
[Planner information and horizon](CHARGE_PLANNER.md) ·
[Public counterplay](PUBLIC_COUNTERPLAY_2026-11-06.md)

### Open Great League cross-check

BattleFlow's public November 10–17 Great League window lists 871 logged
battles. Mimikyu was first in the provider's overall and closing tables
(15.1% and 7.4%), Altaria led its lead table (4.8%), and Cramorant led its
switch table (4.8%). Altaria plus Melmetal was the top listed core (6.0%).
These are percentages as published, with potentially different role
denominators. They show why both dynamic-form coverage and role-specific
observations matter even within a single rotation. These aggregate tables
supplied no full ordered teams, rating-specific counts, exact moves,
choice opportunity or win rates. They were not used to set rank weights
or to select the study's narrow set of opponents.
[BattleFlow Great League usage](https://battleflow.app/usage/great-league/) ·
[Collection scope](https://battleflow.app/privacy/)

## Priority and sensitivity work

1. Expose and honor exact ordered CMP alternatives. Keep the simultaneous
   source-parity control explicit until a current live fixture distinguishes
   the outcomes. Preserve the default protected two-stage run.
2. Reconcile standard Little Cup eligibility across both paths.
3. Correct the CPM index. Check cached and direct stat calculations.
4. Enforce reviewed acquisition bounds for Mew, a verified counterexample
   found during the cross-check. Do not infer acquisition floors for the
   rest of the catalog from a tag.
5. Rerun the smallest baseline score gaps on a frozen Great League subpanel
   at higher trajectory counts and multiple seeds, using the real matrix
   aggregation and fixed candidate builds. This is a sensitivity result for
   those builds. The current full Great League matrix remains a dedicated
   machine task, and the older LAIC top list used another pin.

The exhaustive report must keep panel scores and independent duel assumptions
visible. Its static move pruning tests a comparison of damage, durations,
energy and guaranteed effects on paper. Deliberately weak hits, partner
alignment and how a player responds to threats are outside that comparison.
Symmetric shield starts also omit asymmetric states. No fresh sample justifies
assigning population weights or changing default shield or team-pick behavior.

## Near-tie reruns

Two of the three closest team comparisons reversed in **eight of nine**
higher-count runs. Both reversed at every 128- and 256-trajectory seed.
The third team comparison and the three closest single-kit comparisons
kept their order. The two leaders of this small panel were also unchanged.

The baseline used 32 trajectories with panel seed 0. The reruns used
64, 128 and 256 trajectories with seeds 0, 41 and 271 at each count.
Deterministic cells ran once. Candidate and opponent builds stayed fixed,
with one Charged Attack per side, pinned rank-1 stat product, level 50
maximum, and starting energy at zero. The four opponents had equal weight
and each matchup contributed the average of 0–0, 1–1 and 2–2 shields.
This exercised 96 candidate-by-opponent-by-shield cells and the existing
exhaustive aggregation over 50 distinct-species three-member compositions.
This was a frozen subpanel chosen to exercise several proc moves and a
variety of opponent types. Its scores do not represent full Great League
rankings or frequencies in the public usage table.

Signed differences are the first team's score minus the second team's score.
Teams are named in their baseline lead, switch and closer order. Each triple
of values follows seed order 0, 41 and 271. The signs were identical with
the baseline lead and order frozen, and with the best order recomputed.

| First team | Second team | 32 | 64 | 128 | 256 |
| --- | --- | ---: | --- | --- | --- |
| Jumpluff / Pangoro / Primeape | Jumpluff / Obstagoon / Drapion | +0.409 | +0.487 / −2.119 / −1.724 | −0.412 / −1.178 / −1.061 | −0.568 / −0.830 / −0.913 |
| Drapion / Shadow Ninetales / Quagsire | Pangoro / Primeape / Shadow Ninetales | +0.437 | +1.110 / +4.766 / +4.898 | +2.500 / +3.633 / +3.969 | +2.800 / +3.493 / +3.358 |
| Obstagoon / Primeape / Shadow Ninetales | Drapion / Primeape / Ninetales | +0.506 | +0.423 / −3.353 / −2.685 | −0.850 / −1.832 / −1.485 | −0.984 / −1.236 / −1.260 |

The three closest kits, across the baseline and all nine reruns, were
regular Ninetales over Shadow Ninetales (+3.934), Quagsire over Primeape
(+16.663 to +18.684) and Drapion over Quagsire (+17.772 to +24.458). The
two leading trios were Jumpluff / Pangoro / Drapion and Jumpluff /
Obstagoon / Pangoro, respectively, with a gap between 4.048 and 6.680
points in these runs. The reversals demonstrate that sub-point differences
can be smaller than trajectory variation. Higher-count agreement is
conditional on this panel, shield mix, model and equipment.

### Exact inputs

| Side | Form | Fast Attack | Charged Attack |
| --- | --- | --- | --- |
| Candidate | Pangoro | Karate Chop | Night Slash |
| Candidate | Primeape | Karate Chop | Night Slash |
| Candidate | Obstagoon | Counter | Night Slash |
| Candidate | Drapion | Poison Sting | Crunch |
| Candidate | Shadow Ninetales | Fire Spin | Weather Ball (Fire) |
| Candidate | Jumpluff | Fairy Wind | Acrobatics |
| Candidate | Ninetales | Fire Spin | Weather Ball (Fire) |
| Candidate | Quagsire | Mud Shot | Aqua Tail |
| Opponent | Gastrodon | Mud Slap | Body Slam |
| Opponent | Dunsparce | Rollout | Drill Run |
| Opponent | Mandibuzz | Snarl | Foul Play |
| Opponent | Azumarill | Bubble | Ice Beam |

To reproduce the aggregation, construct the listed fighters with
`iv_options(..., cp_cap=1500, max_level=50)` and `make_fighter`. Compute
`_duel_matchup` for every cell with each `_chance_panel(count, seed)`.
Use `_lookup_tables`, `_panel_weights` and `_team_score` with the bundled
Great League team model. Rank each distinct-species trio by its best order
and choose the smallest adjacent score gaps at 32 trajectories. Use the
same two trios in each rerun. The scratch replay reused planner states
within a matchup because their expected-stage forecasts never see the
live randomness. Both unmodified control cells matched, and the
unmodified baseline reproduced the same reported adjacent ranks and scores.
No planner optimization or sample-count change was applied to the tool.

## Changes from the baseline

- `a005a5b` honors the explicit tie order in the full-team cell API.
- `0aa7d3a` applies the standard Little Cup evolution restriction in the
  exhaustive path. Other stages require explicit variant rules.
- `1900d2f` uses the validated half-level index for CPM and normalizes the
  resulting stat profile's level.
- `cec1de1` applies the verified Mew acquisition floors to released-format
  builds and forecasts. Great League exhaustive cells involving Mew and any
  ranks they affect can intentionally change. Other acquisition histories
  still require review.
