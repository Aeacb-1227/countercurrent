# Season 29 Mega Master calibration

The comparison starts at PR #169 head `5e4d4cf`. The November 19 frozen
opponent panel is Season 28 and the November 20/22 owner stress rows are
from different owner lineups. These panels are comparison inputs. The
owner's reported Season 29 results are aggregate checks. No Season 29
battle-level trace for the target lineup is present in these files.

Use the Daydream Destinations rules data for the Season 29 comparison.
Keep the November inputs and original policy defaults reproducible.

## Comparison design

The candidate uses `public_threat_pressure` as the opposing policy. It can
switch after a Fast Attack reveal and shields when public energy and damage
bounds allow a lethal hit. That models observable decisions illustrated in the
November owner notes with one existing policy. There are no measured decision
frequencies. Keep `protect_cheap` as the control. The comparison retains all
three requested player policies, level-51 Mega Metagross, and first surviving
forced entry as used by the owner stress script. The assumed player kits are
Dragon Breath / Aqua Tail / Spacial Rend, Geomancy / Close Combat / Moonblast,
and Shadow Claw / Earthquake / Meteor Mash.

The 600 draws have 251 unique ordered scenarios and reflect the original
source and recency mix. Opponent builds use the historical reference kits,
15/15/15, and the historical level and Mega profiles. The separate stress
panel gives equal mass to each of 20 modelable November encounters and splits
each row across form and kit interpretations. It includes a paired Fire Blast
probe for two reported rows. The data do not establish current opponent
loadout rates, bracket frequencies, or which teams the reported Season 29
outcomes came from. [Frozen provenance](../data/meta/2026-11-19-ml-provenance.json)
· [November owner notes](OWNER_BATTLE_NOTES_2026-12-01.md)

Before inspecting the Season 29 comparison, the earlier Kyurem White /
Mega Metagross / Palkia Origin lineup provides a small cross-check. Across
the 15 modelable November 22 encounters, the owner reported 10 wins (66.67%).
At seed 0 with the historical data and the owner on `public_counterplay`,
the control scores 83.33%, revealed matchup plus unconditional protection
scores 78.33%, and the public-threat candidate scores 73.33%. Holding every
shield scores 93.33%. This is a separate earlier lineup and includes reported
execution problems. It provides a direction check with uncertain opponent
builds and decisions. [November battle rows](../data/battle_logs/2026-12-01-owner-mega-master.csv)

The clock test reuses the existing 45-second elapsed-time model with
8,000 hypothetical extra milliseconds per resolved Charged Attack. The
engine preserves banked energy across a switch and clears stages. The
available records do not timestamp Fast Attacks or charge animations, so
they cannot establish a bank-and-dip rate, validate energy at a particular
decision, or fit an animation duration. [Elapsed switch-clock model](ELAPSED_SWITCH_CLOCK_2026-11-06.md)

Run the paired study with seed 0 and the three most frequently drawn ordered
opponent trios as comparison teams.

```bash
python scripts/season29_mega_master_calibration.py \
  --season daydream-destinations --variant baseline --variant threat \
  --out /tmp/mega-master-paired.json
```

Use `--variant typed --variant switch --variant hold --variant clock --variant bank`
for the component checks. Use `--variant switch --threat-loadouts --comparison-teams 0`
for the three legal equipment probes. Omit `--season` for the historical rules
control. The JSON includes strict win mass, ties, unresolved mass, and
half-tie score bounds. Real records report wins and losses.
