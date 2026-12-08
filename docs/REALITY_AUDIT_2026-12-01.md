# Countercurrent reality audit, December 1, 2026

Reviewed `b7a1ece` against the November 24 PvPoke Game Master
(`d8e690f82c24d4037e3bb15ff664b63ff7a11005e8255e40c903e1b01712009b`),
published rules, community footage analysis, and available player evidence.
The three scored paths have different scopes. Full-team experiments can
compare complete 3v3 batteries. Two-stage search ranks a supplied pool and
draws under one named policy pair. Exhaustive cup search scores 1v1 duels
and combines them with a team heuristic. The last path has no actual
switching or shared team shields. [Source review](SOURCE_REVIEW_2026-11-25.md)
· [Prior audit](AUDIT_2026-11-22_PRE_SEASON.md)

## Findings in repair order

### 1. High — two-stage rankings are sensitive to opponent decisions

The default opponent shields the earliest charges, throws the lowest-cost
charge when ready and stays until faint. It is a reproducible control. A
counting opponent may call an early, affordable bait, shield a credible
lethal move, bank energy, counter-switch, or farm to carry energy into the
next matchup. A single fixed policy and seed cannot show robustness.

Use the exact builds in [PERF_BASELINE.md](PERF_BASELINE.md), the first
`water-steel` draw, seed 0, `public_counterplay` with `public_rollout`
replacement, and the first kit of Talonflame, Toxapex and Clodsire. Talonflame
lead, then Toxapex and Clodsire, wins against `protect_cheap` (125 turns)
and loses against `public_threat_pressure` (129). Clodsire lead, then
Talonflame and Toxapex, wins against `public_threat_pressure` (112) and
loses against `public_rollout_switch` (123). Comparing the first four draw
entries, Talonflame lead wins 4/4 against `protect_cheap` and 1/4 against
`public_threat_pressure`. These are synthetic counterexamples, with fixed
kits, rules and seed. A loss is evidence of sensitivity to the modeled
response, with no inferred prevalence. Expose a paired policy stress test for
frozen finalist kits and leads. Include each policy's unresolved bounds and
retain the original ranking. [Policy definitions](../countercurrent/experiments.py)
· [Two-stage runner](../countercurrent/two_stage_team_search.py)

**Implemented.** Add repeatable `--stress-opponent-policy` arguments to the
same two-stage search command, for example `public_threat_pressure`,
`bank_then_throw`, and `public_rollout_switch`. The original ranking is
retained. Each selected finalist keeps its exact loadouts and lead while
facing each hypothesis on the same draws and fixed seed. Unresolved draws
enter score bounds. This comparison uses the supplied teams and policies.
The whole-battle planner has both simulated builds and the opponent script.
Its shield decision can anticipate the exact move. A human sees the prompt
and must infer the move. Public-information policy tests retain a different
knowledge boundary. [Per-hit planning](SHIELD_PLANNER.md)

### 2. High — expected-stage outcomes can be physically impossible

At a +3 stage, a +2 effect with 12.5% chance produces +3.125 as the mean
of the clamped legal stages. The shortcut produces +3.25. Floor, KO,
energy, and shield decisions add further nonlinearities. For a real-kit
reproduction, use ordinary Obstagoon (Counter and Night Slash) and
Corviknight (Sand Attack and Sky Attack), best stat product at 1,500 CP
through level 50, both with two shields and `duel(..., plan_for=None)`.
The pinned Night Slash chance is 0.125. Setting it to 0 produces a
Corviknight win with 2 HP (493.42). The fractional stage produces an
Obstagoon win with 2 HP (507.14). Setting chance to 1 produces an Obstagoon
win with 68 HP (742.86). The forced endpoint runs are examples of legal
roll sequences. Multiple casts mean the endpoint scores alone are
insufficient to compute the mean or the chance of winning.

Use discrete seeded rolls for scored exhaustive trajectories, preserve the
expected-stage planner as an explicitly separate approximation, and label
sampled win/loss/tie and rating bounds as model outputs. Guaranteed effects
should preserve their exact arithmetic. The two-stage native engine
already rolls integer effects on execution, with seed 0 in this runner.
[Shield duel](../countercurrent/shield_duel.py)
· [Stage update and effect validation](../research_engine/battle_state_core.py)
· [Community damage mechanics](https://bulbapedia.bulbagarden.net/wiki/Damage_(GO))

**Implemented.** The exhaustive matrix uses eight seeded integer-stage
trajectories for matchups with chance effects and one for deterministic
matchups. The first rolls span eight probability ranges, and the remaining
rolls follow each seed's stream. Matchups retain their original relative
weight. The planner still uses expected stages as a forecast before rolls,
and the native two-stage defaults are unchanged.

### 3. High — an unearned switch bonus can reorder exhaustive teams

`_team_score` adds up to 25 points when the reserve's first-charge turn
count is less than the losing lead's total duel length. The reserve begins
with zero energy in these duels. The comparison does not show that it can
enter, stay, survive, gain that energy, or avoid a counter-switch. The report
also describes a 90-turn switch clock while it scores no switch actions.
Default the unsupported bonus to zero, retain the comparison as a labeled
diagnostic, and accurately disclose the 1v1 proxy. Preserve explicitly
configured historical settings with a clear label.
[Team scoring](../countercurrent/exhaustive_search.py)
· [Default weights](../countercurrent/cup_config.py)

**Implemented.** The default timing weight is zero. The report discloses
that the proxy has no switch actions, switch clock or shared team shields.
A cup with an explicit weight still uses the labeled first-charge proxy.

### 4. Medium — duplicate purified kits can still get opponent weight

The existing folding is appropriate for battle-equivalent normal and
purified candidate kits with the same final stats, moves and level.
Shadow damage, Return, IV differences, and access costs are distinct.
The same filter is missing before `choose_panel`. Both equivalent
specimens can enter the equal-per-form matrix, so one battle behavior
gets two votes. Form visibility or collection constraints can make normal
and purified relevant at selection time without changing the identical
duel. Apply equivalent-kit folding before selecting panel kits. Check
exact battle inputs and preserve distinct Return and IV builds.
[Catalog supplement](../countercurrent/battle_catalog.py)
· [Shadow and purification](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/1193-shadow-pokemon-purified-pokemon/)

**Implemented.** Both team selection and the opponent panel now fold
equivalent normal and purified kits by matching the actual battle inputs.
Return, different IVs and distinct combat profiles retain their own entries.

### 5. Medium — balanced panel scoring hides the vulnerable kit and overstates sparse usage

Two kits broaden coverage relative to one. The diversity rule is a static
heuristic that may choose an unusual or single-slot loadout. Equal weights
are a deliberate stress specification, with no observation of adoption.
A mean of 650 from opponent-kit scores 950 and 350 can conceal a loss
against the second kit. Add a paired worst-kit coverage diagnostic for
ranked trios. A second issue is the default 35% rank blend from any matched
log. Exhaustive search reduces log rows to membership in a set of form
IDs. It discards lead, frequency, team cores, date, and rating. Six open
Great League rows are insufficient for a population weight. Default this
blend to excluded and retain the matched subset as a diagnostic. An
explicit cup override remains a scenario choice. [Panel and observed-log scoring](../countercurrent/exhaustive_search.py)
· [Observation provenance](../data/meta/README.md)

**Implemented.** Matched forms get a separate score at zero default rank
weight. For each displayed team the report identifies the opponent kit and
shield scenario where even the best member's sampled floor is lowest.
It gives that answer's rating range and outcome counts independently of the
balanced mean ranking.

### 6. High evidence gap — a leading LAIC form is outside exhaustive scoring

The native path has five special entry adapters. The exhaustive path
intentionally leaves them unscored. BattleFlow's November 18–24 LAIC
sample (860 battles, self-selected app users) puts Cramorant third at 11.9%.
Treating selected exhaustive teams as field-tested would hide a materially
common matchup in this sample. Publish complete exclusions and make the
scope and recommendation status explicit. This does not substitute for
validated form-aware exhaustive scoring. [LAIC form audit](LAIC_FORM_CHANGE.md)
· [BattleFlow LAIC sample](https://battleflow.app/usage/laic-cup/)

**Implemented in reporting.** Exhaustive reports list all special exclusions
and flag observed forms outside the opponent panel. They mark the result
exploratory and ineligible for strategic ranking. Scoring dynamic forms in
this exhaustive path still requires a form-aware matrix and verified mechanics.

## Game reality and verification boundaries

| Area | Evidence and current behavior |
| --- | --- |
| Damage and energy | The two paths use pinned CP multipliers, Attack/Defense, STAB, typing, Shadow factors and floor-plus-one damage. Move data supply PvP power, cost, gain and turns. Ordinary energy is credited when Fast Attacks resolve and capped at 100. A Protect Shield reduces ordinary charged damage to 1. Undercharge and latency can alter a live line. [Formula and named tests](FORMULAS.md) · [Community damage reference](https://bulbapedia.bulbagarden.net/wiki/Damage_(GO)) |
| Turns and fast/charge priority | Niantic describes end-of-turn fast damage/energy, charged actions beating same-turn lethal fast damage, simultaneous one-turn fast ties and swaps preceding incoming damage. The footage-linked community check supports swap, charge, then fast resolution. Both engines' blocked post-charge action turn and completion of queued long fast moves follow the pinned PvPoke implementation and fixture. Independent coverage of every long-attack edge case remains open. [Niantic 2026](https://pokemongo.com/news/pvp-updates2026) · [Footage analysis](https://github.com/mglerner/gopvpsim/blob/main/docs/validations/2026-09-03_new_turn_system_ground_truth.md) · [PvPoke parity](2026_TURN_MECHANICS_PARITY.md) |
| CMP and ties | Higher underlying Attack wins CMP in the model. Both scoring paths resolve exact ties simultaneously by default. Niantic's 2019 rule said an exact tie randomly chooses who goes first. The 2026 announcement describes fast ties and leaves exact charged ties unstated. The Gengar mirror can double-faint in the default while either sequential order leaves a survivor. Keep the compatibility default and its live evidence gate. [2019 announcement](https://pokemongo.com/news/combatrebalance-dec2019) · [Discriminating trial](LIVE_CMP_AND_SHIELD_EVIDENCE_2026-12-01.md#exact-attack-ties) |
| Shielding and effects | Pinned stage vectors and chance identify discrete effects. Damage is calculated before a resolved attack's stage change, effects can apply through a shield, and ordinary switching clears stat stages. Shield choices depend on what information is available and the simulator controls are policy assumptions. [Niantic buffs](https://pokemongo.com/news/combatrebalance-dec2019) · [Shield planner](SHIELD_PLANNER.md) |
| Switch timer | Niantic documents a 45-second GBL timer, one-turn ordinary swaps, zero-turn forced and end-of-charge swaps. The 90-turn default advances by model turns, missing real animation time. The native elapsed-clock option requires declared extra milliseconds and evidence provenance. No measured timing distribution was available to select a real default. [Niantic 2026](https://pokemongo.com/news/pvp-updates2026) · [45-second rule](https://pokemongo.com/news/go-battle-league-tales-of-transformation) · [Elapsed clock](ELAPSED_SWITCH_CLOCK_2026-11-06.md) |
| Forms and cup legality | Verified pinned triggers for Aegislash, Mimikyu, Morpeko, Cramorant and Core Minior against the adapter contracts. Public Cramorant tests confirm Surf/Dive and shield-preserved arming. Minior's official ban is for the championship, a different ruleset from GBL LAIC. The checked-in cup is the 1,500 CP GBL cup with the published exclusions, while Great League's max level is an explicit model bound. Source release and move lists cannot attest actual acquisition, Catch Cup catch date, or every Mega scaling case. [Cup census](LAIC_2026_ELIGIBILITY.md) · [Adapter tests](../tests/test_special_adapters.py) · [Cramorant battle checks](https://pokemongohub.net/post/meta/cramorant-form-change-mechanic-in-pokemon-go-explained/) · [Official Minior announcement](https://pokemongo.com/en/news/minior-meteor-showers-2026) · [Season rules](https://pokemongo.com/news/go-battle-league-twilight-trails) |

## Human reality and what the available data can support

- **Leading and team choice.** Players can lead a strong generalist or
  counter a popular lead, protect alignment, or lead to draw a particular
  counter out for a planned closer. The provider guide offers rank-specific
  reports. Its sample and the BattleFlow usage snapshot support testing
  popular leads and team cores where recorded. They cannot estimate the
  full field, the chance of owning a build, or how much favorites matter.
  The complete-team runner can vary leads; slot order, replacements, IV
  assumptions and the supplied opponent draw set remain part of the result.
  The checked-in November 6 Mega Great League snapshot makes the distinction
  concrete. BattleFlow's 316 logged battles show Mimikyu at 17.5% overall and
  10.8% in its closer list, with Melmetal leading its lead list at 6.1%. GO
  Battle Log lists 19 Cramorant leads among 424 reports and 16 among the 311
  reports at a 2,000 rating floor. These are overlapping cuts. The November
  19 Mega Master sample lists 13 Crowned Zacian and 12 Mega Mewtwo Y first
  slots among 88 complete current observations. The separate published
  PokéSHIORI group lacks confirmed lead order in this repository's provenance.
  [GO Battle Log guide](https://gobattlelog.com/guide)
  · [Official team construction](https://www.pokemon.com/us/features/team-construction-tips-for-pokemon-go-competitive-play)
  · [November 6 usage](../data/meta/2026-11-06-public-usage-snapshot.csv)
  · [November 19 provenance](../data/meta/2026-11-19-ml-provenance.json)
- **Shielding and bait.** An early protect-all rule can spend a shield on a
  cheap charge before a strong move is affordable. At plausible lethal
  energy, fear of the nuke can make that same cheap move credible. A
  last-shield call depends on backline HP, stored energy and alignment.
  Coaching examples describe tactics, with no observed action counts
  from which to fit such probabilities by rating. The repository review
  found zero qualifying shield or throw events in 142 saved battles.
  The official strategy guide encourages learning a second Charged Attack
  as players move up the ranks. This supports testing equipped coverage,
  with no estimate of how often players field a second move at each rating.
  [Official attacks guide](https://www.pokemon.com/us/strategy/master-charged-attacks-and-fast-attacks-in-the-go-battle-league)
  [Strategy evidence and controls](STRATEGY_INTELLIGENCE_2026-11-05.md)
  · [Dated log review](LIVE_CMP_AND_SHIELD_EVIDENCE_2026-12-01.md)
- **Fast versus charged, switching and farming.** Elite examples explain
  holding energy, farming down for the next matchup, timing a charge, and
  catching or counter-switching. The decision depends on visible HP,
  energy bounds, the switch clock, and which reserves have already been
  revealed. `bank_then_throw`, `public_threat_pressure` and
  `public_rollout_switch` exercise different tactics. Each remains a
  rule-based hypothesis. Real input errors, undercharge, preferences,
  skill and fatigue need independent observed opportunities. [Niantic
  competitive tactics](https://pokemongo.com/news/pokemon-go-world-championship-2023-pvp-advanced)
  · [Tournament overfarming examples](https://pokemongohub.net/post/article/pokemon-world-championships-2025-go-day-2-highlights/)
- **Popularity, favorites, ownership and rating.** The November LAIC
  persistence check recovered 7 of 10 later top forms in one provider.
  The public aggregates omit player-matched teams, ownership, precise
  equipment, and rating cohorts. Those preferences may matter but cannot
  be inferred from the species margins. Ready-collection search is a
  separate personal-feasibility input, and a held-out dataset must retain
  format, date, rating, source family and censored evidence.
  [LAIC backtest](LAIC_2026_META_BACKTEST.md)
  · [Observed decision validation](PREDICTION_VALIDATION.md)

The executable fixes below this audit can improve scenario realism and
disclosure. Live CMP, measured switch timing, population calibration and
representative held-out team performance need independent observations.
