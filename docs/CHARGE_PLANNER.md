# Whole-battle Charged Attack planning

Countercurrent uses one bounded planner in the exhaustive shield duel and the
ordinary team simulator. It chooses a legal Fast Attack or one affordable,
equipped Charged Attack. Choosing a Fast Attack can bank energy through a
charge turn, farm down the current opponent, or set up a teammate. On each
turn the opponent can throw a Charged Attack at a side with shields left, it
also chooses whether to shield that hit. See [SHIELD_PLANNER.md](SHIELD_PLANNER.md).
Replacement and voluntary switch decisions still follow the selected policies.

The default shield duel plans for side A against the original damage/energy
chooser. The default ordinary team battle plans for the candidate team
against the existing `cheap` charge policy. Experiments can select a named
opponent policy explicitly.
Team rollouts know the two supplied simulated builds and the declared opponent
policy. They measure outcomes for those inputs.

## Objective

The planner compares tuples directly in the following order. There is no
weighted sum.

1. A win outranks a double faint, which outranks a loss. A capped trajectory
   ranks below resolved trajectories.
2. Maximize own surviving HP, then surviving energy, shields remaining,
   opposing shields spent, and switch-clock advantage. Within this level
   each quantity is compared in the stated order. The clock advantage is
   the opposing remaining cooldown minus the own remaining cooldown, in
   milliseconds. The ordinary proxy uses 500 ms per turn. The elapsed-clock
   sensitivity model uses its own remaining milliseconds.
3. Minimize the opponent's surviving HP, then surviving energy and shields.
4. Minimize turns through the last knockout. The two simulators use their
   existing turn caps.

The shield duel measures the final duel state. The team adapter simulates
through the end of the full 3v3 using the ordinary engine. Levels 2 and 3 read
the end state, summing HP and energy over each side's surviving slots and
reading each team's shield count and cooldown directly. The engine preserves
energy when a healthy Pokémon switches out. Energy earned in the lead
matchup, damage a teammate can finish, and shields spent on the lead can
therefore change subsequent actions and the eventual winner.

## Search boundary

The shield duel searches every legal charge and shield choice to the end of
the duel. In the team simulator, search branches until either side has resolved
four Charged Attacks since the start of the window, or the active pair changes,
whichever comes first.
Reusing the selected suffix preserves the same horizon for decisions within
a window. A later decision can start a new window after either boundary.
The engine advances forced turns between
legal decisions. Conditional opponent replies use the chosen charge, shield,
replacement and switch policies. In the team continuation, a planner slot
uses fixed visible-type pressure for later charge choices. The duel
continuation uses the player's damage/energy chooser and the selected
opponent policy.
Continuation calls use the same mechanics, team state and policy memory
without nested planning. The planner memoizes identical decision states and
remaining horizons for the battle, including elapsed time, move queues, shield
counts and any relevant policy or RNG state. Time-independent resolved fixed
continuations can be reused when they fit within the remaining caps. Exact
objective ties use stable candidate order.

When a fixed scenario can advance through consecutive forced Fast Attacks,
the simulator stops that span at the next affordable charge, faint, or turn
cap. Stochastic planning branches share a reproducible forecast sample at
independent positions. The executed battle uses its own separately seeded draw
sequence to resolve effects. Changing only an unseen live draw can change a
resolved outcome while the opening choice still uses the same forecast.

## Optional PvPoke-style reply

Select `pvpoke_style_reply` explicitly for a state-based reply. Use
`duel(..., opponent_policy="pvpoke_style_reply")`, pass
`PVPOKE_STYLE_OPPONENT` as `run_battle`'s `policy_b`, or include
`pvpoke_style_reply` in an experiment's `opponent_policies`.
The reply weighs a pending Fast Attack, the energy it earns, accessible Charged
Attacks and attack priority over the next Fast Attack's duration. It can
farm down, bank for a stronger move, hold a self-debuffing move, or spend
energy before being knocked out. It uses the two simulated builds and the
current state, with no access to the candidate's chosen input or action tapes.
The forecast makes a decision and the existing engine resolves the action.
The 3v3 objective reads the resulting HP and energy across all surviving
slots at battle end.

The reply is a deterministic policy derived from the ordinary no-bait race
heuristics in [PvPoke `ActionLogic.js` at `a8c8179`](https://github.com/pvpoke/pvpoke/blob/a8c817915e2978b433a38317b93dce267b64bde7/src/js/battle/actions/ActionLogic.js#L20-L243)
and its [outgoing race estimates](https://github.com/pvpoke/pvpoke/blob/a8c817915e2978b433a38317b93dce267b64bde7/src/js/battle/actions/ActionLogic.js#L398-L810).
It is an ordinary matchup model. Explicit fixed policies and specialized
form routes keep their own decision rules.

## Switch timing and CMP

The optional timing model is **off** by default. It is separate from the
ordinary switch clock and available in the 3v3 engine, where the opponent can
switch to a reserve. Results report the mode and the seed where applicable.

| Mode | Opponent timing |
| --- | --- |
| `off` | The selected existing switch policy runs as usual. |
| `skilled` | With a living reserve and a ready switch clock, the opponent tries to switch on the first legal turn on which the player has enough energy for the planned move. A chosen bank can carry a planned move across fast turns. |
| `unskilled` | A stable seeded draw per turn selects one of four equally likely outcomes. One outcome attempts a switch when the opponent can act and has a living reserve and a ready clock. |

The modeled destination is the first living reserve. Both models respect an
in-progress opposing Fast Attack. When the player can act before a longer
opposing Fast Attack finishes, an early throw can land on the original target.
The timing modes are scenario assumptions about switch behavior.

Higher underlying Attack wins CMP. For the default exact tie, both announced
charges resolve from the pre-charge state, even if each is lethal. Apply HP,
energy and shield changes to both sides and merge stage deltas. For simultaneous
form reactions that both change the same form, the defensive reaction takes
precedence. Explicit priority branches remain available for scenario batteries.

## Runtime and cancellation

The native planner checks for cancellation during the live battle and each
simulated continuation. A cancelled cell is left incomplete so completed
cells can be reused. The public counterplay resolver reuses identical damage
calculations within a decision and skips duplicate observations at the same
turn. It keeps the full decision window and the same action order.

On the November 24 audit pin, the first frozen November 19 Master League
opponent against `1_WK_MM_PO` took 72.0 seconds before these changes and 37.0
seconds afterward. The complete result, including all 77 events, was
byte-identical when serialized with sorted JSON keys. Individual cells can
still vary in runtime with the number of legal choices.

## PvPoke comparison

The independent reference is PvPoke revision
[`a8c8179`](https://github.com/pvpoke/pvpoke/commit/a8c817915e2978b433a38317b93dce267b64bde7).
The seed-7 fixture and its 434 HP / 435 winner mechanical control floors are
preserved. A companion stores the observed charge turns and terminal energy
and shields. The seed-11 fixture uses `parity.py make-cases --seed 11 --charged 2
--species 30 --shields 0-0` on the same Game Master. Each fixture has 435
ordered lead pairs at 0–0 shields. Both reference runs disable PvPoke shield
baiting and move timing optimization, as in the mechanical fixture.

For the research comparison, each recorded pair leads a 3v3 with the committed
ordered reserves in `data/reference/pvpoke_charge_team_context.json`. Both
lines use the same fixed policies once the lead matchup ends. The comparison
verifies the recorded lead state before grading the whole battle. The report
counts identical traces, strictly better traces by their deciding objective
level, objective ties, and worse traces. All differences list HP, actions,
the objective, and the deciding level. The parity command exits nonzero on
a worse case, an unproven winner change or a failed reference replay.

- **Matched replies** are the primary planner gate. They hold the PvPoke
  opponent's lead charge tape fixed through
  its recorded final turn. The planner can change the player's legal actions.
  The player's fixed continuation in that window is the reference tape. After
  any lead change, both sides use the declared continuation policies.
  Precommitted charges that become illegal stay unexecuted.
- **Default replies** test the original engine opponent or the optional
  `pvpoke_style_reply`. Compare the planner's actual lead actions with
  the PvPoke trace. With the stay policy and the same equipped Fast Attack,
  the charge tape and turn rules determine the implicit fast actions until
  the first difference. Compare shield uses when both traces record them.
  A player difference on or before the first different opponent action
  keeps the case in the ordinary objective grades. An opponent difference
  while the player actions still match goes in `opponent_divergences`.
  The `divergent_would_grade` totals show those cases' objective grades
  separately. Both 3v3 lines use the original fixed continuation after any
  lead change.
- **Same-opponent baseline** is the default-mode gate. In default mode the
  PvPoke trace faces a different opponent, so it can score better for reasons
  the planner does not control. Every case, divergent or not, is also graded
  against PvPoke's recorded player charges replayed against our own opponent.
  The 3v3 baseline uses the planner's shield, switch and fixed continuation
  policies with the same lead-only flag. `same_opponent` reports better,
  equal and worse totals, and lists each worse case. Default mode exits
  nonzero on a same-opponent worse case. The worse count against the PvPoke
  trace is still reported there, but it does not gate.

In seed-11 case 120, Shadow Vigoroth has 36 energy on turn 13 and its
cheapest charge costs 45. The default Shadow Gengar throws Shadow Punch
and the reference opponent continues farming. The default row reports the
opponent divergence on turn 13. With the recorded opponent reply, Vigoroth
wins with 115 HP in both engines.

Reproduce the comparisons, one seed and opponent at a time.

```bash
python scripts/pvpoke_parity/compare_objective.py compare --seed 7 --mode matched
python scripts/pvpoke_parity/compare_objective.py compare --seed 11 --mode matched
python scripts/pvpoke_parity/compare_objective.py compare --seed 7 --mode default
python scripts/pvpoke_parity/compare_objective.py compare --seed 11 --mode default
python scripts/pvpoke_parity/compare_objective.py compare --seed 7 --mode default --opponent-policy pvpoke_style_reply
python scripts/pvpoke_parity/compare_objective.py compare --seed 11 --mode default --opponent-policy pvpoke_style_reply
```

See the [reference harness](../scripts/pvpoke_parity/README.md) to rebuild the
fixtures. The exhaustive-search cache includes the engine fingerprint. Both
adapters and the shared planner contribute to that fingerprint, so scores from
the old engine are invalidated.
