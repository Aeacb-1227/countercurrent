# What is grounded, and what is still a model

This note is for the battle math and the exhaustive cup search. A number is
grounded when it is read from the pinned PvPoke Game Master or from the
checked-in PvPoke files that the Game Master does not contain. A model is a
choice about how a player behaves. Models are not ladder facts.

The pinned Game Master is `data/pvpoke/gamemaster.json` (timestamp 2026-11-12).
Existing move power, energy, and turns match the 2026-10-29 pin. The
November differences are Mega-only and are listed in
[SOURCE_REVIEW_2026-11-13.md](SOURCE_REVIEW_2026-11-13.md).
It is a PvPoke snapshot, not a Niantic server capture.

## Read from the Game Master

- Species base stats, types, dex number, tags (including shadow, mega,
  legendary, mythical, ultrabeast), and the `released` flag.
- Fast and charged move lists, plus elite and legacy flags on those moves.
- Move type, power, energy, energy gain, turns, buff chance, and buff targets.
- `settings.partySize`, `settings.maxBuffStages`, and `settings.buffDivisor`.
  The stage formula uses that divisor. It is not a separate hardcoded 4.
- Move `cooldown` is `turns * 500` for every move in this pin. Those fields
  supply action-turn counts, not measured Charged Attack animation lengths.
  Muddy Water's source fields are 2 turns / 1000 ms; other charges are usually
  1 turn / 500 ms. Live sequence durations come from the separate measured
  evidence below, not these source fields.
- Cup include/exclude lists, when a cup file sets `pvpoke_cup` to one of
  those names.

Tests in `tests/test_gamemaster_grounding.py` and
`research_engine/test_source_fact_chain.py` check these against the file.

## Owner-provided animation measurements

The shared charge duration is 10.0 seconds and each actual form change adds
3.5 seconds: **MEASURED, not official**. The owner supplied six clean charge
sequences (9.60–10.60 seconds, mean 10.17, ±0.2 second error) and two Morpeko
form increments (+3.1–3.9 seconds) from
[HwKoCakHPrk](https://youtube.com/watch?v=HwKoCakHPrk) and
[IN9bGLpgph4](https://youtube.com/watch?v=IN9bGLpgph4).
This implementation did not independently remeasure the footage. Both switch
clocks advance during those sequences; a surviving opposing in-progress Fast
Attack resolves afterward, and a fainted user's Fast Attack has no effect.
The measured ranges are configurable; timing-dependent reports disclose their
selected values, ranges and provenance. See
[R5_MEASURED_ANIMATION_TIMING.md](R5_MEASURED_ANIMATION_TIMING.md).
Independent full-trajectory replay parity remains unverified (issue #119).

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
| Shield use in the 1v1 | Uses the scenario's known energy and all source-possible charged moves. Shields an affordable possible KO and otherwise calls, without reading the queued move. Unknown move options are labeled and conservatively shielded | Model. Known energy is a scenario input, not footage-derived knowledge. `data/meta` and `data/battle_logs` do not record shield presses |
| Charged-move choice, `greedy` | Throws as soon as any charged move is ready. With shields, a cheaper nonlethal move can bait only when a higher-energy lethal move is ready. Does not read the classification or wait for a second move | Model. This is the older search policy |
| Charged-move choice, `bank` | Reads bait, nuke, coverage, and debuff from `charged_move_roles` (the same formulas as the classification). Baits while shields remain, banks to the named bigger move when it can be reached, throws it when shields are down or the hit would be called, skips an overkill, farms a fast-move knockout, and does not farm into a CMP knockout | Model. Not a recording of human presses |
| Stat changes under 100% | The stage moves by the printed chance times the printed stages | Expected-value model. Chance 1 is exact |
| CMP | Higher Attack throws first; Niantic specifies a random exact tie | The duel evaluates both orders at each tie with equal probability and reports expected values, both conditional outcomes, and weighted physical terminal states. `fight_three` continues physical states separately and discloses tied pairings. Explicit `cmp_seed` selects and records a reproducible single branch |
| Opponent panel | Up to three non-dominated movesets per species, by damage/energy and charged-move pair | Not usage |
| Team weights | Lead, switch, closer, coverage, shared-weakness penalty, timing weight | Defaults in `countercurrent/cup_config.py`, overridable in the cup file |
| Switch timing | Compares turns to the first charge with how long a losing lead lasted, on the engine turn clock | Legacy scoring diagnostic, separate from the measured animation switch clock. Its scoring bonus is still open R12; issue #119 stays open |
| 360-turn duel cap | Stops a duel that never faints | Search limit, not the match clock |
| Format-matched opponent rows | Names from `data/meta` whose format id is listed on the cup | Counts of those files only. Missing moves are filled with the panel moveset and the report says so |

The ordinary three-Pokémon battle still uses its existing policies (protect,
preserve, and the public-counterplay family). Those policies are documented
in their own checkpoints. The exhaustive search does not replace them and
does not claim they are human frequencies.

## What this pin does not prove

- Live 2026 damage, CMP, or catch timing.
- That `released` means the Pokémon is in the current cup rotation. Cup files
  add the extra bans.
- Official animation totals or independently replay-validated timing. The
  owner-provided measured durations are separate evidence with observed ranges;
  they are not supplied by Game Master `turns`/`cooldown`.
- A win rate on the ladder.
