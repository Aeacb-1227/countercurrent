# Dashboard, CLI and report audit

Reviewed December 1, 2026 on the PR #165 branch. The review followed the
dashboard and saved CLI requests into their experiment, holdout and evidence
evaluators, and followed default and resumed two-stage cells into the report.
It built on the [battle and decision audit](END_TO_END_REALITY_AUDIT_2026-12-01.md).

| Priority | Reproduced finding | Correction |
| --- | --- | --- |
| 1 | The two-stage resume reader accepts a JSON cell whose utility and winner disagree. The scorer counts its winner and can produce a different ranking from a cold run. A repeated key can also silently overwrite the earlier cell. | Validate the compact outcome protocol at read and append time, and reject conflicting records before ranking. |
| 2 | The dashboard only offers ordinary rulesets, renders uncapped Master League as `null CP`, and cannot carry an explicit Pokémon level or Mega Level through team editing. A real Best Buddy build can be replaced by a level-50 assumption. | Expose the supported Mega rulesets and exact specimen fields, carry them through review and locked core requests, and label applied rules and levels accurately. |
| 3 | The dashboard behavior endpoint routes `switch` to an evaluator that accepts `switch_timing`. Even an empty valid request fails the scope check. | Normalize the dashboard alias and accept the CLI's canonical spelling. |
| 4 | The charged-cast forecast assigns probability to a third ordinary charge when two different attacks are already publicly revealed. Its comparator can give that impossible move mass too. | Condition both distributions on the legal remaining attack labels. This is a supervised cast mix on reviewed observations. |
| 5 | The exact IV CLI silently ignores a Fast Attack override for an opponent absent from the requested comparison. An empty attack after the colon silently falls back to a default. | Fail explicitly for unselected opponents and invalid or repeated overrides. |
| 6 | The two-stage summary labels the back line “chosen in battle” when the analyst explicitly requested fixed faint replacement. | Identify the tested pool slot order in the fixed-order summary. |

The saved-run manifest still separates discovery from holdout, verifies exact
training/test opponent separation, and retains existing discovery order. The
public survival and rollout checks use visible information and preserve
unknown results when source options or limits prevent a forecast. The held-out
shield, action and cast evaluators keep whole battles on one side of a
calendar-date split and report abstention for sparse cohorts. Sample metrics
remain scoped to the caller's observation stream. They do not estimate Ace,
Veteran or population decision rates without representative input.

## Evidence still needed

- **Exact Attack ties.** The live PvPoke chart reports random priority, and
  the reviewed mirror protocol still has no verified paired live recording.
  The current default matches the pinned simulator. The opposed ordered
  endpoints remain available for sensitivity testing.
  [PvPoke CMP chart](https://pvpoke.com/attack-cmp-chart/) ·
  [Evidence and mirror protocol](LIVE_CMP_AND_SHIELD_EVIDENCE_2026-12-01.md)
- **Shield, bait and switch calibration.** Complete opponent lineups and
  aggregate usage have no legal decision opportunities or timing. The new
  matched policy ranges measure how much that uncertainty can matter.
  [Evidence review](LIVE_CMP_AND_SHIELD_EVIDENCE_2026-12-01.md) ·
  [Behavior range](OPPONENT_BEHAVIOR_RANGE.md)
- **LAIC team-level forecast.** BattleFlow offers early and later
  role/species aggregates and a separate example-teams page. The latter
  lists complete lineups and movesets without per-battle dates, counts or
  provenance tying those lineups to the later sample. It can inform
  hypothetical panels. The existing retrospective top-ten result remains
  the verified descriptive check. A forward/team-level holdout is open.
  [BattleFlow usage](https://battleflow.app/usage/laic-cup/) ·
  [BattleFlow teams](https://battleflow.app/teams/laic-cup/) ·
  [LAIC backtest](LAIC_2026_META_BACKTEST.md)
- **Open Great League.** The exhaustive run has a resumable checkpoint.
  Its full modeled matrix still requires a dedicated machine.
  [Checkpoint](OPEN_GREAT_LEAGUE_EXHAUSTIVE_STATUS.md)
- **Season boundary.** Niantic schedules Daydream Destinations GBL for
  4 p.m. Eastern on December 1. The November analysis uses the November pin
  and declared historical panels. A future move-data promotion requires the
  live-upstream reconciliation in the standing checklist.
  [Niantic season announcement](https://pokemongo.com/news/go-battle-league-daydream-destinations)

## Switch cooldown verification

The historical standard cooldown was 60 seconds before September 3, 2024.
The Max Out adjustment used 50 seconds, which Niantic retained for Dual
Destiny. Niantic cut it to 45 seconds on September 2, 2025, and reaffirmed
45 seconds in Precious Paths. The December 2026 Daydream Destinations
announcement has no newer cooldown change. The engine already uses 45,000
milliseconds on its elapsed clock and 90 half-second action turns as its
default proxy. No timer constant or scored report changes in this check.
The action-turn proxy still omits elapsed time during charge animations.
[Max Out](https://pokemongo.com/news/go-battle-league-max-out) ·
[Dual Destiny](https://pokemongo.com/news/go-battle-league-dual-destiny) ·
[Tales of Transformation](https://pokemongo.com/news/go-battle-league-tales-of-transformation) ·
[Precious Paths](https://pokemongo.com/news/go-battle-league-precious-paths) ·
[Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Trainer_Battle_(GO)) ·
[PokeDaily changes](https://pokedaily.net/go/changes/)

## Charged Attack priority

The native simulator and shield duel already give the first charge to the
Pokémon with strictly higher unmodified Attack. Shadow damage bonuses and
combat stage changes leave this order unchanged. The public planner now
shares its Attack-range test with the pressure audit. An exact usable Attack
above every possible opposing Attack acts first. An Attack below every
possible opposing Attack acts second. An overlapping range keeps both orders
open, including exact ties. The audit keeps the published reference relation
for inspection and separately reports what the source envelope establishes.
Without opposing specimen evidence the range can include underpowered
Pokémon. The exact-tie simulation fixture retains its declared convention.
[PvPoke CMP chart](https://pvpoke.com/attack-cmp-chart/) ·
[Exact-tie evidence](LIVE_CMP_AND_SHIELD_EVIDENCE_2026-12-01.md)
