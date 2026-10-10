# Source-only team pressure audit (experimental, executable)

This is a **usable mechanical inspection tool**, not the full Countercurrent
3v3 optimizer. It exposes structural hypotheses for later 2026 replay tests.

The audit is **roster-blind**: give it three hypothetical Pokémon with their
exact source fast/charged moves, optional IV spreads, and an unweighted list
of opponent source IDs. Nothing is imported from old chats or user roster
data. Nothing is uploaded or persisted by the tool.

## Run

Put this illustrative request in a local JSON file *outside Git*.
This example is not a statement about account ownership.

~~~json
{
  "format_id": "great-league-review",
  "cp_cap": 1500,
  "team": [
    {"species_id": "quagsire", "fast_move": "MUD_SHOT",
     "charged_moves": ["AQUA_TAIL", "STONE_EDGE"]},
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK",
     "charged_moves": ["DOUBLE_IRON_BASH", "DYNAMIC_PUNCH"]},
    {"species_id": "whimsicott", "fast_move": "FAIRY_WIND",
     "charged_moves": ["SEED_BOMB", "MOONBLAST"]}
  ],
  "threats": ["ninetales_shadow", "charjabug", "clodsire", "mimikyu"]
}
~~~

~~~bash
python -m countercurrent.team_pressure_audit --request /private/team-review.json
~~~

The JSON report describes:

- The first charged-attack energy milestone, Fast Attack count, turn count,
  and energy-only timing to two consecutive copies of the same Charged Attack.
- Source Elite/legacy move flags and buff/debuff probability and target.
  Buff/debuff effect application is **not simulated**.
- Explicit IV stats, or transparently tagged PvPoke reference IVs; source
  reference CMP against each opponent.
- Single-hit ordinary-move damage at neutral stages with no shields only
  where dynamic/special-mechanics fidelity is not required.
- Fast/Charged Attack type effectiveness, plus **potential** incoming
  coverage from *all* source-declared opposing moves. The opponent's actual
  equipped moves are always unknown.
- A narrowly defined single-point coverage flag: if only one member has
  a super-effective Charged Attack option, that option disappears if
  that member faints. This does NOT prove a battle is unwinnable.

For the illustrative Fire matchup, Quagsire is the only super-effective
charged response among these three. That is a structural coverage warning,
not a prediction that the other two lose.

## Strict evidence boundaries

1. The pinned Game Master is **not** independently certified against Niantic
   live data, release legality, cup rotations or current TM acquisition.
2. Threat IDs are explicitly chosen; no online logs, player battle history,
   sample weighting, Elo inference or unseen Pokémon are invented.
3. The published reference IV is not an opponent population average or
   known actual IV. Supplying IVs does not confirm ownership.
4. Energy milestones are NOT a full charge/switch/fast-turn scheduler.
   CMP, baiting, shields, queued attacks, catching and buffs need replay.
5. Dynamic forms, extra Mega moves and special damage methods do not get
   invented single-hit damage values.
6. The tool never computes 3v3 win rates, strategic rankings, or the best
   available team. Do not make Stardust/Elite TM decisions from it alone.

The next dependencies are complete independently verified 2026 full-battle
state parity and a calibrated human-opponent scenario distribution.
See [mechanics blocker](https://github.com/Aeacb-1227/countercurrent/issues/29)
and [optimizer milestone](https://github.com/Aeacb-1227/countercurrent/issues/33).
