# Live Attack ties and shield and bait evidence

Review on December 1, 2026, starting from Countercurrent `f746d1d`. The
saved battle notes supply zero qualifying exact Attack ties, shield choices,
or bait opportunities. Both live-play checks remain open.

## Exact Attack ties

Niantic's December 2019 combat update says that an exact Attack tie selects
the first attacker randomly. Niantic's 2026 turn-system announcement and
deployment notice cover turn ordering and one-turn Fast Attack ties and leave
exact Charged Attack priority unspecified. The live-facing PvPoke CMP chart
still describes random priority. The September 2026 footage review covers
swaps and Charged Attack versus Fast Attack ordering. It supplies no reviewed
same-turn Charged Attack pair with both Pokémon's underlying Attack verified.
[2019 combat update](https://pokemongo.com/news/combatrebalance-dec2019) ·
[2026 turn-system announcement](https://pokemongo.com/en/news/pvp-updates2026) ·
[June deployment](https://pokemongo.com/en/news/pvp-updates-competitors-cup-2026) ·
[PvPoke CMP chart](https://pvpoke.com/attack-cmp-chart/) ·
[September footage review](https://github.com/mglerner/gopvpsim/blob/main/docs/validations/2026-09-03_new_turn_system_ground_truth.md)

Both Countercurrent engines default to simultaneous resolution at equal
underlying Attack, including mutual lethal charges. The mirror regressions
check that model. Recorded-action replay requires a reviewed `cmp_tie_winner`
when both sides queue a charge with equal Attack and supports sequential
resolution using the observed priority.
[Duel mirror regression](../tests/test_charge_planner.py) ·
[Native mirror regression](../research_engine/test_whole_battle_charge_planner.py) ·
[Recorded-action replay](RECORDED_ACTION_REPLAY.md)

The Python full-team `battle_cell` entry point also accepts an explicit
`tie="a"` or `tie="b"` for sensitivity checks. Run both with the same
builds and chance seed. These runs hold the selected side fixed on every
exact tie in the cell. They are ordered endpoints for comparison, with
no claim about the frequency or independence of live tie orders.

### Priority audit at `4a18f43`

The earlier bug was an ignored priority request. It was already fixed on
main. The simultaneous default remains a deliberate compatibility choice
that can produce a different winner from the published game rule.

- `e013b41` implemented simultaneous resolution. `c8ab6f2` forced it in
  `battle_cell` even for cells labelled A-first and B-first.
- `ec83697` counted that outcome once per experiment configuration.
  It still overrode a caller's explicit choice.
- `a005a5b` removed the override and added the lethal mirror regression.
  Standard experiment batteries still request one simultaneous outcome.

The [native resolver](../research_engine/ordinary_team_battle.py) and
[shield duel](../countercurrent/shield_duel.py) compare underlying Attack
directly. Higher Attack wins even when the explicit tie choice favors the
other side. Only exact equality activates the tie rule. In simultaneous
mode, A appears first in the trace, but both attacks use pre-charge state.
In ordered mode a lethal first hit cancels the reply before energy spend.

Reproduce from the repository root with
`python -m unittest discover -s tests -p test_elapsed_clock_integration.py -k ExperimentCmpTests`.
The level-18 Gengar mirror below produced these turn-13 Shadow Ball casts
with the same seed and policies in all three runs.

| Requested tie rule | Casts in event order |
| --- | --- |
| `simultaneous` | A, B |
| `a` | A only |
| `b` | B only |

A random choice between the two ordered outcomes cannot produce the
two-cast result in this fixture. Keep the live verification task open
until controlled observations establish current behavior.

### Discriminating trial

Use a consenting pair in a Great League Trainer Battle on the current system.
Both leads can be ordinary Gengar at level 18 with 15/15/15 IVs, Hex and Shadow
Ball. Confirm both specimens' levels, IVs, forms, equipped moves, starting
state and battle format on both recordings. The November 24 pin models both
at 1,480 CP and 96 HP with identical underlying Attack. Four Hex completions
leave each at 36 HP and 52 energy in that model. Shadow Ball costs 50 energy
and does 190 unshielded damage at full charge.
[November 25 source review](SOURCE_REVIEW_2026-11-25.md)

Have both players queue Shadow Ball on the first actionable turn after the
fourth Hex. Both call any shield prompt. Align both screens and record build
and battle date, charge input and readiness, resolution order and faint(s).
Exclude ambiguous input windows or extra Fast Attacks. Require independent
annotation of which inputs were queued before the first charge resolved.
The pinned shield duel on the same pair resolves both charges on turn 13 by
default. Running with `cmp_tie="a"` or `cmp_tie="b"` instead yields one cast
and one faint, with the first attacker retaining 36 HP. Repeat across fresh
battles while alternating player and device sides, and include an unequal
Attack control with both charges verified ready. Both first-attacker orders
in valid equal-Attack trials would rule out fixed priority in that setup.
Record the sample size and excluded trials before estimating any split.

## Shield and bait calibration

The eight individual battle CSVs contain 142 rows, 62 with a recorded battle
day and none with a video reference. The other 80 rows retain report dates or
rotation windows where available. The three aggregate sets add no individual
events. The battle rows hold opposing species and results. The October 29
Halloween note remembers a simultaneous Nidoqueen faint with an opponent shield
remaining. It leaves the preceding prompt, both chosen actions, HP, energy and
the exact battle date unrecorded. That case supplies zero admissible shield
decisions, bait opportunities or exact Charged Attack ties.
[Historical import register](../data/battle_logs/HISTORICAL_IMPORT_2026-11-06.md) ·
[October 29 source note](../data/battle_logs/2026-10-29-reported-halloween.txt)

`evaluate-shields`, `evaluate-actions --kind charge_timing` and `evaluate-casts`
all returned `insufficient_evidence` with zero selected events on the empty
eligible input. This checks the evidence gate. No agreement metrics or
behavioral parameters can be derived from the current notes.
[Prediction validation](PREDICTION_VALIDATION.md) ·
[Action and cast evidence](ACTION_AND_BACKLINE_EVIDENCE.md)

For a future comparison, replay the same pre-decision states for the
`whole_battle` planner and `protect_cheap` control. `protect_cheap` spends the
first available shields and throws its cheapest ready attack. The planner can
save a shield, wait, or throw either affordable move. Freeze the two policies
and track their agreement with independently reviewed decisions on later,
source-family-separated battles. Keep the observed choice and the modeled
outcome of an alternative in their respective records.
[Per-hit shield planning](SHIELD_PLANNER.md) ·
[Whole-battle charge planning](CHARGE_PLANNER.md) ·
[Holdout integrity](ADJUDICATION_AND_HOLDOUT_GATES.md)

Each shield row needs a real prompt with a shield available, the decision,
defender HP or a visible interval, both remaining shield counts, and the
threats the defender could infer from the matchup, previously seen moves and
opponent energy bounds. Record the actual incoming move only after reveal.
Each bait comparison needs the thrown move, a source-legal stronger alternative
whose cost the attacker could already pay, the defender's shields and HP, and
separate shield/call continuations. If the opponent's energy or equipment
remains uncertain, record the range and leave ambiguous cases ungraded.
A cheap cast and a shield use alone do not establish bait intent.
