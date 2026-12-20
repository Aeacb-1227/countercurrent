# Pokémon GO search strings

Run from the repository root. Copy one complete output line into the Pokémon
storage search bar. Each line is an independent search. If the tool splits a
long list, paste each line separately to cover the whole list.

## Copy a query

```sh
# Use the top three ranked teams in a saved league report.
python -m countercurrent.search_strings --report examples/box/meta/great.json --top 3

# Use the bundled Great League report with an optional appraisal screen.
python -m countercurrent.search_strings --league great --top 3 --iv-screen

# Search for every stage in two evolution families.
python -m countercurrent.search_strings --mode hunt --species kingambit "Mr. Rime"

# Find recent catches in the families of a saved Holiday Cup shortlist.
python -m countercurrent.search_strings --mode catches --cup holiday \
  --report examples/box/meta/holiday.json --top 3 --days 2

# Use a standalone cup selection and split it into shorter queries.
python -m countercurrent.search_strings --mode catches --cup 2026-go-laic \
  --days 0 --max-length 250
```

`--report` reads ranked team entries from Box (`baseline`), experiment
(`results`), exhaustive cup (`best_teams`), and two-stage team search
(`final_ranking`) JSON. `--top N` takes the first N ranked rows before
deduplication. The full ranked section is used by default. Opponent panels,
unranked candidates, acquisition comparisons, and report diagnostics do not
supply targets.

`--league` accepts `little`, `great`, `ultra`, `master`,
`great-mega`, `ultra-mega`, or `master-mega`. A league flag by itself
uses the bundled Box meta report where available. Supply a report or explicit
species for other leagues. The tool reads recognized league and cup metadata
from the report and rejects conflicting format flags.

`--cup` accepts a bundled cup ID or the path to a Countercurrent CupSpec JSON
file. By itself it selects the modeled forms allowed by the CupSpec's source
rules. With a report or custom list, it filters their target forms before
expanding families. Without a cup flag, a saved cup shortlist supplies its own
targets.

`--species` accepts catalog IDs, exact English catalog names, or Pokédex
numbers. Separate entries with spaces or commas, and quote names with spaces.
Repeat the flag or combine it with a report to add targets.

| Mode | Search behavior |
| --- | --- |
| `keepers` | Searches the target families. Ordinary capped leagues and cups add a current-CP ceiling. Mega formats omit the ceiling because downscaling may apply. |
| `hunt` | Searches the target families at any CP and appraisal. |
| `catches` | Searches the target families at any CP. Add `--days 0` for the game's `age0` filter or `--days N` for age zero through N. |

The optional `--iv-screen` in keeper mode uses `0-1attack&3-4defense&3-4hp`
for capped league searches and `4*` for Master. These appraisal buckets can
exclude good builds, including CP-limited species that prefer high Attack.
Run the broader keeper query when reviewing possible investments or transfers.

## How family coverage works

The generator combines the catalog's family IDs, parent and evolution links,
and shared Pokédex numbers. For Kingambit, it prints `624,625,983` for
Pawniard, Bisharp, and Kingambit. It includes babies, intermediate stages,
regional evolution lines, and sibling branches in the selected families.
Pre-evolutions can appear even when their own typing would exclude them
from the cup.

The app's numeric terms match Pokédex entries across forms, so a search can
include a regional or alternate form that cannot become the exact ranked
build. Check forms, evolution conditions, projected CP, and in-game cup
eligibility individually. These queries filter Pokémon already in storage.
They do not predict wild spawns, guarantee availability, or verify exact
PvP IV ranks. Search terms follow the game's
[Pokémon storage search syntax](https://niantic.helpshift.com/hc/en/6-pokemon-go/faq/1486-searching-filtering-your-pokemon-inventory/).

`--max-length` sets the line length budget, defaulting to 1,000 characters.
All filters repeat on each line. Lower the budget if your client requires a
shorter query.
