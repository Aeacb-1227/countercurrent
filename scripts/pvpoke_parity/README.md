# PvPoke parity check

Runs the same 1v1 cases through Countercurrent's shield duel and through
PvPoke's own battle code (`Battle.simulate()` loaded in Node), then counts how
often the final HP and the winner agree. PvPoke is a simulator, not the live
game, so agreement is a cross-check, not proof.

Needs Node and a PvPoke checkout. Only `src/js` is read; the Game Master comes
from this repo, so both sides use the same data.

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

`data/reference/pvpoke_parity_2026-11-22.json` is the seed-7, one-Charged-
Attack, 0-shield run. `tests/test_pvpoke_parity.py` replays it without Node.
