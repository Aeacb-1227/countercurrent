# What is grounded, and what is still a model

This note is for the battle math and the exhaustive cup search. A number is
grounded when it is read from the pinned PvPoke Game Master or from the
checked-in PvPoke files that the Game Master does not contain. A model is a
choice about how a player behaves. Models are not ladder facts.

The pinned Game Master is the November 24, 2026 PvPoke snapshot in
`data/pvpoke/gamemaster.json`. [Source review](SOURCE_REVIEW_2026-11-25.md)

## Read from the Game Master

- Species base stats, types, dex number, tags (including shadow, mega,
  legendary, mythical, ultrabeast), and the `released` flag.
- Fast and charged move lists, plus elite and legacy flags on those moves.
- Move type, power, energy, energy gain, turns, buff chance, and buff targets.
- `settings.partySize`, `settings.maxBuffStages`, and `settings.buffDivisor`.
  The stage formula uses that divisor. It is not a separate hardcoded 4.
- Move `cooldown` is `turns * 500` for every move in this pin. Fast Attack
  length follows `turns`. Charged Attacks do not: since 22 November 2026 both
  engines use PvPoke's timing, where every Charged Attack resolves in one turn
  and the next turn blocks new attacks, whatever its `turns`. Muddy Water's
  `turns: 2` (1000 ms) is kept in the data but no longer lengthens it. See
  [2026_TURN_MECHANICS_PARITY.md](2026_TURN_MECHANICS_PARITY.md).
- Cup include/exclude lists, when a cup file sets `pvpoke_cup` to one of
  those names.

Tests in `tests/test_gamemaster_grounding.py` and
`research_engine/test_source_fact_chain.py` check these against the file.

## Pinned next to the Game Master, because the JSON does not store them

| Value | Where it lives | Why it is not inside gamemaster.json |
| --- | --- | --- |
| CP multipliers for levels 1 through 55 | `data/reference/cpms_pvpoke.json` | PvPoke keeps them in Pokemon.js |
| STAB, type multipliers, shadow multipliers, PvP bonus, Mega bonuses, the 0.5 damage window | `research_engine/pinned_pvpoke_scalars.py` | PvPoke DamageCalculator.js |
| Which types hit which | `research_engine/type_chart.py` | The Game Master only stores each move's type and each species' types |

The type chart used to be copied in two modules. Both now use the one table.
Every species type and move type in the Game Master is on that table, or is
the empty second type `none`.

CP, HP, and the best stat product under a cap use the CP formula and that
multiplier table. Rank-1 IVs are the best product the formula allows. They are
not a guess about which IVs people own.

The energy cap of 100 is not a Game Master settings field. Every move in this
pin has energy and energy gain inside 0..100, and the battle core still caps
energy at 100.

## Still a model

These are labeled in the search report. Do not quote them as measured player
behavior.

| Choice | What it is | Source |
| --- | --- | --- |
| Shield use in the 1v1 | The candidate plans shielding per hit. The fixed opponent uses its earliest shields | Modeled policy. [Per-hit planner](SHIELD_PLANNER.md) |
| Charged Attack choices | The candidate plans bank, bait and throw decisions. The fixed opponent uses cheapest ready with shields or highest damage ready without them | [Charge planner and fixed replies](CHARGE_PLANNER.md) |
| Chance-based Charged Attack stat changes | Exhaustive ranks average 32 seeded trajectories when a matchup has a stochastic stage effect. An executed charge applies a whole stage change on a successful roll | Ordinary planning forecasts expected stages. Native form planning uses a separate forecast stream. The finite sample describes modeled outcomes |
| CMP ties | Both Charges resolve on exact underlying Attack ties | PvPoke parity model. Live tie behavior remains unverified |
| Opponent panel | Up to two sets per species chosen by damage, energy and kit diversity, sharing equal species weight | [Exhaustive search](EXHAUSTIVE_SEARCH.md) |
| Team weights | Lead, switch, closer, coverage, shared-weakness penalty, timing weight | Defaults in `countercurrent/cup_config.py`, overridable in the cup file |
| First-charge proxy | Compares the reserve's zero-energy time to first charge with the losing lead's duel length. The default ranking weight is zero | The exhaustive team proxy has no switches or switch clock. A cup may explicitly weight the diagnostic |
| 360-turn duel cap | Stops a duel that never faints | Search limit, not the match clock |
| Format-matched opponent rows | Names from `data/meta` whose format id is listed on the cup | Counts of those files only. Missing moves use the selected panel movesets |

The ordinary three-Pokémon battle still uses its existing policies (protect,
preserve, and the public-counterplay family). Those policies are documented
in their own checkpoints. The exhaustive search does not replace them and
does not claim they are human frequencies.

## What this pin does not prove

- Live 2026 damage, CMP, or catch timing.
- That `released` means the Pokémon is in the current cup rotation. Cup files
  add the extra bans.
- Real charged-move animation length beyond the Game Master's own `turns` and
  `cooldown` fields. The public write-up of the 2026 timer does not give one
  duration for every move.
- A win rate on the ladder.
