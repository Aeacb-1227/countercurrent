# PvPoke parity check

Counts final HP and winner matches for the shield duel and ordinary research
battle against PvPoke's `Battle.simulate()`. The research battle uses the stay
policy with one living member per side. Compare against the committed seed-7,
one-Charged-Attack, 0-shield fixture with Python alone.

```
python3 scripts/pvpoke_parity/parity.py compare data/reference/pvpoke_parity_2026-11-25.json
```

Generating fresh reference results needs Node and a PvPoke checkout. The Node
harness reads PvPoke's `src/js` and this repo's pinned Game Master.

```
git clone --depth 1 --filter=blob:none --sparse https://github.com/pvpoke/pvpoke.git /tmp/pvpoke
git -C /tmp/pvpoke sparse-checkout set --no-cone '/src/js/'
python3 scripts/pvpoke_parity/parity.py make-cases --out /tmp/cases.json --seed 7 --charged 1 --shields 0-0
node scripts/pvpoke_parity/run_pvpoke.js /tmp/pvpoke data/pvpoke/gamemaster.json /tmp/cases.json /tmp/pvpoke_out.json
python3 scripts/pvpoke_parity/parity.py compare /tmp/cases.json /tmp/pvpoke_out.json
```

`compare` stops with an error if PvPoke built a different Pokémon (Attack, HP
or moves) than the case asked for. PvPoke's shield baiting and move-timing
optimization are turned off. With `--charged 1` each side has one Charged
Attack, so differences come from timing, damage and energy, not from which
attack the AI picks. With `--charged 2` and with shields, PvPoke's AI choices
also differ from the shield duel's simple rules.

`tests/test_pvpoke_parity.py` enforces the measured agreement on the committed
fixture. See [turn mechanics parity](../../docs/2026_TURN_MECHANICS_PARITY.md)
for the owner decision and the scope of this simulator comparison.

## Objective comparison for the charge planner

The original seed-7 fixture remains the mechanical control. The planner
compares final resources, winner and duration against the source action log.
For each 3v3 case it replays the lead pair with the fixed reserves in
`data/reference/pvpoke_charge_team_context.json`.

```bash
python scripts/pvpoke_parity/compare_objective.py compare --seed 7 --mode matched --out /tmp/seed7-matched.json
python scripts/pvpoke_parity/compare_objective.py compare --seed 11 --mode default --out /tmp/seed11-default.json
python scripts/pvpoke_parity/compare_objective.py compare --seed 11 --mode default --opponent-policy pvpoke_style_reply --out /tmp/seed11-pvpoke-style.json
```

Repeat each mode for both seeds. Matched is the primary planner gate. Default
compares the planner's actual lead trace with the recorded PvPoke trace. The
first difference qualifies as an opponent divergence if the player actions
match through that turn. The comparison includes Charged Attacks and timed
shield uses when both lines record them. Each `opponent_divergences` entry
includes the turn, actions and final HP. The `divergent_would_grade` totals
show how the objective would score those entries. Ordinary grades cover only
comparable cases.
Default mode also grades every case against `same_opponent`: PvPoke's
recorded player charges replayed against our own opponent, with the planner's
continuation. This is the default-mode exit gate, and no case is excluded.

The packed fixtures use PvPoke revision
`797820327642f49deb8e9706492090ccac680bc7`. The November 25 refresh replayed
the existing specimens, moves and shield combinations under the new pin.
Keeping the cases fixed makes changes in the reference outcomes measurable.
The commands below build a fresh seed-11 sample.

```bash
python scripts/pvpoke_parity/parity.py make-cases --seed 11 --charged 2 --species 30 --shields 0-0 --out /tmp/seed11-cases.json
node scripts/pvpoke_parity/run_pvpoke.js /tmp/pvpoke data/pvpoke/gamemaster.json /tmp/seed11-cases.json /tmp/seed11-reference.json
python scripts/pvpoke_parity/compare_objective.py pack --seed 11 /tmp/seed11-cases.json /tmp/seed11-reference.json data/reference/pvpoke_charge_parity_seed11.json
```

The [planner documentation](../../docs/CHARGE_PLANNER.md) defines the objective,
modes and comparison limits.
