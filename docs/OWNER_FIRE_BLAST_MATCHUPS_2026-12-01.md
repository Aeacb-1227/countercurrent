# The two Fire Blast Palkia matchups

On November 20, David used **Palkia Origin / Dusk Mane / Mega Metagross**.
The simulations here replay the observed opposing trios against his later
**Kyurem White / Mega Metagross / Palkia Origin** team. Exact opposing IVs,
the Palkia form, the other equipped attacks, and player inputs were unobserved.
The results explain the counterfactual losses in this model. Reconstructing the
actual November 20 losses would require the battle footage or turn records.
[Owner notes](OWNER_BATTLE_NOTES_2026-12-01.md) ·
[Panel settings and exclusions](OWNER_MEGA_MASTER_STRESS_2026-12-01.md)

## What decides the simulated battles

Under `protect_cheap`, both opponent leads beat Kyurem White. Mega Mewtwo Y's
first Psystrike lands for 152–153 damage and the next three land for 39 each
on Mega Metagross. Against Mega Gyarados, Kyurem White trades two Fusion
Flares for shields and still falls. Gyarados lands three 44-damage Aqua Tails
on Mega Metagross. In both lines Metagross clears the lead but falls while
Ho-Oh still has energy, forcing Palkia Origin in.

Palkia Origin shields Brave Bird and throws Aqua Tail to finish the
debuffed Ho-Oh. The opponent sends in a healthy Palkia with enough HP to win the
closing Dragon Breath/Aqua Tail race. The Mega Mewtwo Y line ends with 2 HP
on regular Palkia or 8 on Origin. The Mega Gyarados line ends with 17 or 23,
respectively. **Fire Blast is never thrown.** Replacing it with Draco Meteor
or Spacial Rend on the opposing kit leaves the outcomes and HP unchanged.
This checks the matchups that David highlighted while leaving his account of
Fire Blast's role in his actual games intact.

## Changes that improve both panels

These are matched simulations at combat seeds 0, 1 and 2 with
`public_counterplay`, fixed own replacement order and `protect_cheap`.
The owner panel is weighted equally by its 20 encounters, with the declared
variants sharing each encounter's weight. The frozen score covers all 600
ordered draws at each seed with original draw multiplicities. The four target
Fire Blast cases are the two trios crossed with regular and Origin Palkia.

| Exact change from David's November 22 team | Owner panel | Frozen panel | Target Fire Blast wins (three seeds) | Target wins across six opponent policies (seed 0) |
| --- | ---: | ---: | ---: | ---: |
| David's original team | 67.50% | 65.19% | 0/12 | 14/24 |
| Lead Palkia Origin, keep Mega Metagross second, replace Kyurem White with Dialga Origin third | **85.00%** | **74.39%** | 12/12 | 20/24 |
| Keep all three and replace Palkia Origin's Aqua Tail with **Draco Meteor** | **78.75%** | **67.67%** | 12/12 | **24/24** |
| Keep all three and replace Palkia Origin's Aqua Tail with **Fire Blast** | **73.75%** | **65.92%** | 12/12 | **24/24** |

Dialga Origin uses Dragon Breath / Iron Head / Roar of Time at level 50,
15/15/15. It keeps the original Palkia Origin and level-51 Mega Metagross
builds. It had the strongest pair of full-panel point scores in this shortlist.
The target wins drop to two of four against each of `public_threat_pressure`
and `bank_then_throw`. Draco Meteor with Spacial Rend is the more robust
one-move change for the specific matchups and requires no different Pokémon.
It won those four cases under all six policies. A separate Hydro Pump swap
also won all 24 seed-0 policy checks, with lower full-panel scores of 73.75%
owner and 65.75% frozen.

The expensive backup charge changes the simulated planner's ability to
choose Aqua Tail. Against the target trios, the Draco Meteor build uses
Spacial Rend to close both fights, with 69–70 HP left. It does not cast Draco
Meteor in those seed-0 replays. The improvement points to the tradeoff
between throwing Aqua Tail and banking for Spacial Rend. It supports testing
that timing on the existing build. The equipment change alone does not
ensure the same human decisions. Roar of Time and Spacial Rend have
legacy access flags on the pin, and the collection was not checked.

The shortlist came from testing reordered originals, single attack swaps
from the pinned source, and single-member Master League replacements with
the frozen PvPoke kits in different orders. Target battles were screened first,
followed by the owner panel and a 100-draw frozen prefix. The table shows
matched final scores on the full panels. Both panels participated in the
comparison and offer no independent holdout for these choices.
[Opponent behavior policies](OPPONENT_BEHAVIOR_RANGE.md)

## Reproduce the full-panel comparisons

Create an exact ordered team array from the December study inputs.

```bash
python - /tmp <<'PY'
import json
import sys
from pathlib import Path
from scripts.team_order_eval_20261119 import WK, MM, PO

path = Path(sys.argv[1])
for suffix, move in (("draco", "DRACO_METEOR"), ("fire", "FIRE_BLAST")):
    team = [WK, MM, {**PO, "charged_moves": [move, "SPACIAL_REND"]}]
    (path / f"cc-{suffix}-team.json").write_text(json.dumps(team))
dialga = {**PO, "species_id": "dialga_origin", "charged_moves": ["IRON_HEAD", "ROAR_OF_TIME"]}
(path / "cc-dialga-team.json").write_text(json.dumps([PO, MM, dialga]))
PY
for cc_build in draco fire dialga; do
  python scripts/owner_mega_master_stress.py --team "/tmp/cc-${cc_build}-team.json" \
    --with-frozen-baseline --seed 0 --seed 1 --seed 2 --workers 2 \
    --out "/tmp/cc-${cc_build}-result.json"
done
```
