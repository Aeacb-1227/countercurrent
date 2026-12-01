# What the public samples show about player choices

## Observed leads and team reuse in Mega Master

The November 19 GO Battle Log intake contains 294 complete Mega Master
observations in the earlier window and 88 in the following window.
Both windows came from the same provider. The comparison below uses
the source's ordered rows and excludes the separate PokéSHIORI feed,
whose published slot order has not been established as lead order.
The later window was already visible when this check was written.
[Aggregate](../data/meta/2026-11-19-ml-teams.csv) · [Windows and provenance](../data/meta/2026-11-19-ml-provenance.json)

- The earlier top five leads were Crowned Zacian, Mega Mewtwo Y,
  Origin Dialga, Mega Gyarados and Primal Kyogre. They cover **51 of 88**
  leads in the later sample. Four stayed in its top five. Mega Metagross
  replaced Origin Dialga.
- **24 of 88** later observations repeat a full ordered row seen earlier.
  Ignoring order, **39 of 88** repeat an earlier trio. The higher unordered
  overlap shows why a composition prior cannot also serve as a lead or
  reveal-order prior. The last two positions use the provider's order.

These counts make lead persistence and repeated team picks observable
for those windows. They do not identify why a person chose a team or show
that a lineup with a familiar lead wins more. The samples may share
contributors. No rating cohort, owned roster, or move inventory was
inferred. Comparing a candidate on these exact observed lineups still
requires explicit assumptions for unrecorded equipment and IVs.

One player's motivation is directly documented. In the official P4T0M4N
interview, he describes preferring the pressure of Shadow Beedrill and Shadow
Drapion to a bulkier option at 2026 EUIC. This is a reported preference
in a roster-preview tournament. It supports using style as a hypothesis
when exploring team choice. It gives no ladder-wide preference weight.
[Official interview](https://www.pokemon.com/uk/features/champions-spotlight-learn-more-about-pokemon-go-superstar-p4t0m4n)

Reproduce the counts from the repository root:

```bash
python - <<'PY'
import csv
from collections import Counter
from pathlib import Path

sources = ("gbl-earlier", "gbl-current")
teams = {source: Counter() for source in sources}
with Path("data/meta/2026-11-19-ml-teams.csv").open(newline="") as handle:
    for row in csv.DictReader(handle):
        if row["source"] in teams:
            teams[row["source"]][tuple(row["species_ids"].split("/"))] += int(row["count"])

leads = {source: Counter() for source in sources}
for source, rows in teams.items():
    for trio, count in rows.items():
        leads[source][trio[0]] += count
    print(source, sum(rows.values()), leads[source].most_common(5))

early, later = (teams[source] for source in sources)
early_top, later_top = ({species for species, _ in leads[source].most_common(5)}
                        for source in sources)
early_unordered = {frozenset(trio) for trio in early}
print("Recurring top leads", len(early_top & later_top))
print("Later leads covered", sum(leads["gbl-current"][species] for species in early_top))
print("Repeated ordered rows", sum(n for trio, n in later.items() if trio in early))
print("Repeated trios", sum(n for trio, n in later.items() if frozenset(trio) in early_unordered))
PY
```
