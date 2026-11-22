# PvPoke parity check

Counts final HP and winner matches for the shield duel and ordinary research
battle against PvPoke's `Battle.simulate()`. The research battle uses the stay
policy with one living member per side. Compare against the committed seed-7,
one-Charged-Attack, 0-shield fixture with Python alone.

```
python3 scripts/pvpoke_parity/parity.py compare data/reference/pvpoke_parity_2026-11-22.json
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
