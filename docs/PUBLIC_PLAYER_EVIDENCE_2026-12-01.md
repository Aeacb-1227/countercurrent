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

## Observed shield, bait, switch and farm decisions

These are examples picked from commentary on the August 28–30, 2026 World
Championships after the new battle system went live. The timestamps below
refer to the linked Twitch transcripts. The transcripts are automated.
Move names are included only where unambiguous, and commentary labels
about intent are kept as such. This is tournament play with roster preview.
[Official Day 1 broadcast](https://www.youtube.com/watch?v=EE56y2TsUVI)
· [Day 1 transcript](https://www.twitchtranscripts.com/channel/pokemongo/2858803970)
· [Championship Sunday rebroadcast transcript](https://www.twitchtranscripts.com/channel/pokemon/2861340878)

| Transcript offset | Observed or reported choice | What it supports testing |
| --- | --- | --- |
| Day 1, 02:30:05–02:30:18 | The casters describe letting Guzzlord faint with two shields available and later allowing a weaker hit to land. | Saving shields for an endgame can beat the assumption that everyone spends the first available shield. |
| Day 1, 03:13:58–03:14:19 | The casters describe using Acrobatics without baiting, a shield on Acrobatics, and a subsequent catch onto Lickilicky. | Threats can draw shields directly. A real target swap can redirect a committed charge. |
| Day 1, 07:28:48–07:29:11 | The casters describe Galarian Corsola taking Aqua Tail, farming down and carrying energy forward. The next Night Shade is allowed to land while the defender saves shields. | A player may take damage to bank energy and leave shields for a different matchup. |
| Championship Sunday, 03:08:13–03:08:23 | The casters call a charge a bait and describe a second Protect Shield being used on it. | Stress both shield and no-shield responses to a lower-cost threat. The item's bait label is the casters' interpretation. |

These cases confirm that players sometimes preserve shields, commit to an
expensive move, shield a commentator-described bait, catch a charge, or
farm down. They give no denominator for how often players do so. Exact
pre-decision HP, energy, equipment knowledge and rejected alternatives were
not independently annotated. The cases therefore stay out of the shield
predictor and out of population weights. Independent, format-matched
decision data with negative cases and rating information are still needed
for calibration. [Evidence gates](PREDICTION_VALIDATION.md)
