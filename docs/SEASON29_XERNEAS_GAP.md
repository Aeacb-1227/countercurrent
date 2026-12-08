# Season 29 Xerneas matchup investigation

Base revision: `d93622165fad9bcbfe96d9d0ef1ea6e5c1b67571` (PR #171).

The published simulated 56.08% is strict win mass across three player
policies and 63 Xerneas-containing draws of the frozen November panel, with
`public_threat_pressure` on the opponent side. The reported live comparison
is approximately one win and five losses. The calibration record has no
battle-level Season 29 rows for the target lineup, so the opponent lineups,
moves and decisions in those six battles cannot be paired directly.

The simulation probes will keep scenario, draw weights, builds, policy and
seed paired except for the named intervention. The comparison will report
strict wins and ties separately, along with the revision and result hashes.
[Original calibration](SEASON29_MEGA_MASTER_CALIBRATION.md)

## Shield chip correction

The native resolver deals one HP through Protect Shields. The public
lethal-threat rule previously spent a shield on a one-HP active, which
still fainted. The public counterplay and reserve variants already
recognized this condition for a known lethal hit. Moving the guard into
the shared public-threat assessment covers unknown source and preserves
the earlier checks for zero shields and intact Disguise. Fixed protect
and preserve policies retain their existing rules.

The isolated change moves strict simulated wins from 106/189 to 102/189
(56.08% to 53.97%), with two ties each. The matched cohort
`protect_cheap` control retains its full result hash
`c288e97fb69c8f748297fb9f48823daf89271946cdcb48357a7264e6bd814449`.
This shows a simulation policy defect accounts for part of the gap.

## Fully revealed Charged Attack slots

The public-threat assessment kept considering unrevealed regular Charged
Attacks after all regular slots had been revealed. It now constrains static
source pools once the public reveal fills those slots. A separate Mega
attack can still be credible. Dynamic forms retain the source-wide rule,
and contradictory reveals take the conservative fallback. The public
reserve policy uses the same candidate pool for its follow-up check.

The matched Xerneas cohort produces the same full result hash as the
one-HP correction alone
(`eaf8f4567e94a9d75847810e2a7d546d60b491509efd4a773f3f3a4423a0b258`).
The regression fixture verifies the incorrect shield directly.

## Super Max public stat bounds

The public combat envelope always added two effective levels for Super Mega
forms. The Mega Master ruleset grants zero extra battle levels at Super Max.
The forecast now uses the ruleset bonus for its stat envelope and separately
retains the extra attack's Mega multiplier. This affects source-based public
forecasts involving eligible Super Mega forms, including Mega Mewtwo Y in
the Xerneas cohort.

The matched cohort result hash changes to
`1d2b992ab5454acf3f2478c60448ea3763fd06168be24e1ac61b5afec5528326`.
Win, loss and tie counts remain 102, 85 and 2.

## Matched findings

The seed-0 rows below use 23 unique scenarios, 63 weighted draws, and the
same three player policies. Each row has 189 draw-policy outcomes. Unless
labeled corrected, rows use the engine at
`abc0369ee5744dcd53b98eb2d922f9a3eef3e8bd` and change just the described
input. The simulations retain the opponent's other members, levels and
moves when changing Xerneas's kit or order.

| Intervention | Wins | Ties | Strict win rate |
| --- | ---: | ---: | ---: |
| Published public-threat reference | 106 | 2 | 56.08% |
| Always shield, same charge and switch policy | 112 | 2 | 59.26% |
| Never shield, same charge and switch policy | 168 | 0 | 88.89% |
| Throw cheapest when ready | 114 | 2 | 60.32% |
| Bank for coverage | 83 | 0 | 43.92% |
| Survival-aware farming/charge selection | 67 | 0 | 35.45% |
| Add 4 / 8 / 12 seconds per charge to the switch clock | 64 / 100 / 72 | 0 / 2 / 6 | 33.86% / 52.91% / 38.10% |
| Move the same opposing Xerneas to the lead / middle / last slot | 75 / 114 / 114 | 0 / 2 / 2 | 39.68% / 60.32% / 60.32% |
| Replace the opposing Xerneas's Close Combat with Thunder | 118 | 0 | 62.43% |
| Replace the owner's Shadow Claw with Bullet Punch | 120 | 0 | 63.49% |
| Replace the owner's Dragon Breath with Dragon Tail | 131 | 0 | 69.31% |
| Corrected public-threat reference | 102 | 2 | 53.97% |
| Corrected engine, historical catalog | 80 | 0 | 42.33% |
| Corrected engine, historical Psystrike only | 80 | 0 | 42.33% |

- **Equipment and lineups.** All ten Geomancy/two-charge pairs for the
  opposing Xerneas scored 56.08–62.96% at seed 0. Xerneas started in the
  lead on only seven of the 63 original draws. Forcing it to lead while
  preserving both partners and their relative order drops the rate to
  39.68%. Giving each ordered trio equal weight moves the uncorrected
  reference to 37/69 (53.62%) and the corrected reference to 35/69 (50.72%).
- **Shield and charge choice.** The one-HP fix flips two unique cells
  representing four weighted wins. Both use Chandelure, Xerneas and
  Crowned Zacian against `typed_pressure_protect`. In `ml-0002`,
  Xerneas formerly shielded Aqua Tail on turn 34 and fainted anyway.
  After the fix the saved shield blocks the owner's Close Combat on
  turn 75, and Chandelure wins with 25 HP. Banking and survival-aware
  charging are larger policy sensitivities. They change multiple charge
  decisions, including waiting and move choice. The differences do not
  supply a separate live bait frequency.
- **Timing.** With a fresh start, the trace audit compared inferred
  energy to native energy for living, revealed members, including
  benched members. All 84,724 observations matched across 69 unique
  reference cells. This checks bookkeeping and banked energy inside the
  engine. The non-monotonic clock probes measure what happens when swap
  opportunities move and leave animation and input timing unmeasured.
  At seed 1 on the original engine, the reference, survival and forced-lead
  counts repeat, while the 4-second clock drops to 58/189 (30.69%).
- **Data.** Psystrike's move cost rises from 45 to 50 in the reviewed
  Daydream overlay. It is the only changed equipped attack in this
  cohort, on 24 draws. Reverting that one record reproduces each
  historical-catalog cell's outcome on the corrected engine, including
  24 win-to-loss changes, two loss-to-win changes and two tie-to-loss
  changes. Some traces still differ because the full overlay can affect
  source-possible moves. The seasonal change increases the modeled gap,
  and both reviewed sources agree on the seasonal cost.
  [Season data review](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md)

## What the live aggregate can establish

The corrected result remains about 37.3 percentage points above the
reported one win in roughly six battles. The matched probes show that
opponent charging, clock and alignment can move the estimate substantially,
and the Psystrike change explains the matched seasonal-data shift. The
frozen Season 28 panel does not reveal which Xerneas partners, lead order,
loadouts, shield choices or timings the owner actually faced in Season 29.
Those are hypotheses about the live gap. The simulation defects above were
identified by mechanics or public-information constraints independent of
the owner's outcome and leave the largest part of the gap unresolved.

## Reproduction

```bash
python scripts/season29_xerneas_probes.py --out /tmp/xerneas.json
python scripts/season29_xerneas_probes.py --audit-energy --probe reference \
  --out /tmp/xerneas-energy.json
python scripts/season29_xerneas_probes.py --full-panel --probe protect_cheap \
  --probe typed_pressure_protect --probe revealed_matchup_protect \
  --out /tmp/xerneas-fixed-controls.json
```

The JSON includes weighted counts, paired transitions, ordered builds and
a hash over the full native result of each cell, including events and final
HP. The full-panel comparison has 1,506 fixed-policy versus fixed-policy
unique cells, with identical results between the probe commit and the
Super Max fix. Hash the object keyed by the three fixed opponent policy
IDs, with each value containing the ordered cell rows for the typed and
revealed fixed player policies. Both revisions give
`67bc2f6af772afb653f1691fb3d7a2d8111f403747d60faac18beca6d61446ea`.
Cells using the opt-in public counterplay player can change their trace
when a corrected Super Mega stat envelope enters the forecast. No wins,
losses or ties change across those three fixed-opponent control rows.

## Main integration and live evidence check, December 8

After merging main `51ec1d4080fe3ea86cb893eefb444d489bf3b592`
into the original draft, the seed-0 reference replayed as 106 wins, 81
losses and two ties on main and 102 wins, 85 losses and two ties on the
integrated branch (`5364906925d2a2cb7fc85fee8b94e70edce6e7e2`).
The integrated historical-catalog and historical-Psystrike-only variants
each had 80 wins, 109 losses and zero ties, with identical per-cell
outcomes. The energy audit checked 84,724 observations. The fixed-policy
control hash still matched across 1,506 cells.

| Seed-0 probe | Main wins / ties | Integrated wins / ties |
| --- | ---: | ---: |
| Survival-aware charging | 67 / 0 | 63 / 0 |
| Opposing Xerneas in the middle | 114 / 2 | 110 / 2 |
| Opposing Xerneas last | 114 / 2 | 110 / 2 |
| Owner Bullet Punch | 120 / 0 | 116 / 0 |

The repository's two individual opposing-Xerneas records are dated
November 20 and 22. They describe different owner teams and contain no
action timelines. The calibration record still gives the target Season 29
comparison as approximately one win and five losses, with no individual
rows. [Owner battle rows](../data/battle_logs/2026-12-01-owner-mega-master.csv)
· [Calibration](SEASON29_MEGA_MASTER_CALIBRATION.md)

The December 8 GoBattleLog `master-mega` export had 1,037 records. Filtering
at the season start, December 1 at 4 p.m. Eastern, left 46 records with
complete opponent trios, logged December 2–6 Eastern. Zero had opposing
Xerneas, and zero matched the three target player forms even ignoring
order. The downloaded gzip SHA-256 was
`b9ce915451e9e792e2c543c9e699ba0e0e5042c7083995cf04d7bda1f8f5ab43`.
The public record timestamps were used as supplied. PokeSHIORI's Season 29
page and GBL Note's 30-day page were checked for context. Their team and
usage summaries do not identify an owner's battle or provide a complete
action timeline.
[GoBattleLog](https://gobattlelog.com/league_history?league=master-mega)
· [PokeSHIORI](https://www.poke-shiori.com/usage-ranking/party?season=29&league=master_mega&term=all)
· [GBL Note](https://gblnote.com/en/gbl/meta/master_mega)

The 46 public records describe only the export sample. The live comparison
still requires dated, format-matched owner rows with outcome, lineup and
order, observed moves, and enough of the action sequence to locate shield,
charge and switch decisions. The sensitivity runs cannot establish which
of those decisions or conditions occurred in the reported losses.

### Integration verification

The tested engine and fixtures are from
`5364906925d2a2cb7fc85fee8b94e70edce6e7e2`. The follow-up commits update this
report. Both protected fixtures used the documented one-worker, cold-journal
procedure with `PYTHONHASHSEED=0`. Each resolved 218 cells. The scored
report normalization removed only `dependencies.engine_sha256`.

| Policy | Scored report SHA-256 |
| --- | --- |
| `public_counterplay` | `b38cf8ca304043442094f08d93dff37d7e4c02702c87f0e0581f80ad8d551d1f` |
| `public_rollout_switch` | `9a92c2fb30b5aeb1c75552437afda1778c942e8aed1392d66e9c185c0e79cdca` |

1,001 core tests, 380 research tests, JavaScript syntax, 22 dashboard
tests, 15 offline
smoke workflows, the owner top-30 screen and its six regression tests
passed locally. The eight ruleset coverage ledgers classified every
catalog form and exercised every modelable entry.

The older branch-specific public-policy demonstration assertions expect
128, 24 and 144 cells. The checked-in single-seed requests resolved 64,
12 and 72 cells on both main and the integrated branch. All three counts
matched their corresponding assertions when rerun with temporary
two-seed requests. The checked-in requests and assertions were kept as-is.

GitHub's Tests and Battle form coverage runs on the integration commit
were cancelled before all jobs finished. The local results above
provide the full suite and coverage counts.

### Reverification after the Daydream Mega overlay update

Main advanced to `34b4276180857aac4305e964c20720c6fed23a63` (PR #180).
The second integration commit,
`dba2f4321572f59fc172d4a19be5e11ec7e0e212`, again matched both protected
scored reports and reproduced the reference trace hash, historical
Psystrike per-cell outcome agreement, 84,724 energy checks, and the
1,506-cell fixed-policy control hash.

All four core shards passed locally, with 237, 251, 226 and 289 tests
(1,003 total). The research, dashboard, offline smoke, owner screen,
and eight ruleset coverage results also passed locally with the same
counts. The legacy single-seed demo counts repeated. GitHub's
[Tests](https://github.com/Aeacb-1227/countercurrent/actions/runs/48051612643)
and [Battle form coverage](https://github.com/Aeacb-1227/countercurrent/actions/runs/48051612770)
both passed at the second integration commit.
