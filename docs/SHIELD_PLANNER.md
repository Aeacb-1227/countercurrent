# Per-hit shield planning

The whole-battle planner chooses shields as well as Charged Attacks. It uses
the same objective as [CHARGE_PLANNER.md](CHARGE_PLANNER.md): a win first,
then own value carried forward (HP, energy, shields left, opposing shields
spent, switch clock), then opposing value, then fewer turns.

## Decisions

- A shield choice exists on every turn the opponent can throw a Charged Attack
  while the planning side has a shield left. The planner branches on shield
  and no shield. It can predict the exact move of its scripted opponent. In
  live play the defender gets a shield prompt and has to infer the move from
  what they have seen and the opponent's possible energy and equipment.
- The shield duel searches every legal charge, timing and shield choice to
  the end of the duel. A test compares it with an independent exhaustive
  search on sampled 1-1 and 2-2 fixture cases.
- The 3v3 engine keeps the bounded window: four resolved Charged Attacks per
  side, or the end of the active matchup. A window ends with the planner's
  fixed policies, so a 3v3 line is planned, not proven optimal.
- The opponent never sees hidden information. The default opponent shields
  every Charged Attack while it has shields (`protect`). The optional
  `pvpoke_style_reply` opponent keeps that shield rule.

## PvPoke fixtures

`data/reference/pvpoke_shield_lines_seed7.json` and
`pvpoke_shield_lines_seed11.json` hold 870 cases each: the same 435 species
pairs at 1-1 and 2-2 shields, two Charged Attacks per side, from PvPoke
`a8c817915e2978b433a38317b93dce267b64bde7` with PvPoke's default shield
baiting on (`baitShields = 1`) and move-timing optimization off. Each line
records Charged Attacks and the turn of each shield use.

```bash
python scripts/pvpoke_parity/parity.py make-cases --seed 11 --charged 2 --species 30 --shields 1-1,2-2 --out /tmp/s11.json
node scripts/pvpoke_parity/run_pvpoke.js /tmp/pvpoke data/pvpoke/gamemaster.json /tmp/s11.json /tmp/s11-ref.json --bait
python scripts/pvpoke_parity/compare_objective.py pack --shielded --seed 11 /tmp/s11.json /tmp/s11-ref.json data/reference/pvpoke_shield_lines_seed11.json
```

## Mechanical control

Replaying PvPoke's recorded charges and shield uses (`_shield_replay` in the
duel, `_lead_shield_replay` in the 3v3 lead) reproduces PvPoke's final HP in
all 1,740 duel cases and PvPoke's lead state in all 1,740 3v3 cases. The 3v3
shield rows use PvPoke's Attack-tie rule (both Charged Attacks resolve), which
is also the production default. The unshielded rows keep their side-a tie rule.

## Gates

```bash
python scripts/pvpoke_parity/compare_objective.py compare --shielded --only-shields 1-1 --seed 7 --mode matched --out /tmp/sm7-11.json
python scripts/pvpoke_parity/compare_objective.py compare --shielded --only-shields 2-2 --seed 7 --out /tmp/sd7-22.json
```

Run seeds 7 and 11, matched, default and `--opponent-policy pvpoke_style_reply`,
for both `--only-shields` halves (each command stays under ten minutes).

- **Matched** holds PvPoke's opponent charges and shields fixed. Worse must
  be 0, with no winner-floor violation and no failed reference replay.
- **Default** grades every case against `same_opponent`: PvPoke's player
  charges and shields replayed against our own opponent, with the planner's
  continuation. Worse must be 0; the first objective level is the winner, so
  this includes a winner floor. The comparison with PvPoke's own trace,
  including `opponent_divergence` and its winner-floor list, is reported but
  does not gate the shield rows, because that trace faces a different
  opponent. The unshielded default rows keep their existing winner floor.
