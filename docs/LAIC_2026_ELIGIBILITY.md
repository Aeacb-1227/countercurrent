# 2026 GO LAIC Cup eligibility and scoring coverage

Checked December 1, 2026 against the November 24 PvPoke Game Master pin
(`d8e690f82c24d4037e3bb15ff664b63ff7a11005e8255e40c903e1b01712009b`)
and the reviewed historical supplement. The bundled GBL cup applies the
published 1,500 CP cap, type and category bans, 14 distinct named bans and
Mega exclusion. Shadows are admitted where their species and typing pass.
The in-person championship uses a separate format with Mega eligibility.
[Cup config](../data/cups/2026-go-laic.json) ·
[Niantic rules](https://pokemongo.com/news/go-battle-league-twilight-trails) ·
[Source review](SOURCE_REVIEW_2026-11-25.md)

The augmented catalog has **2,288 forms**. **1,397** pass the cup filter
and have listed moves. The filter assigns each excluded form to the first
applicable reason in the order below. The tag count includes Mega and Super
Mega forms as well as the listed Legendary, Mythical and Ultra Beast bans.

| Cup filter outcome | Forms |
| --- | ---: |
| Unreleased in the battle catalog | 129 |
| Named ban, including applicable related forms | 31 |
| Banned tag | 280 |
| Banned type | 451 |
| Outside explicit allow-list | 0 |
| Outside linked PvPoke cup | 0 |
| Missing Fast or Charged Attacks | 0 |
| Pass the cup filter | 1,397 |

The duel pool contains **1,395 forms** with **55,807 movesets**. Of these
forms, 341 are Shadow, 341 are Purified and 713 have neither tag. The pool
contains 23,223 one-charge and 32,584 two-charge movesets. No form failed
CP fit. Dominance pruning removed 8,359 movesets. Cramorant and Core Minior
pass cup eligibility and are marked unscored by the ordinary duel. No other
special entries were excluded. [Form-change details](LAIC_FORM_CHANGE.md) ·
[Search model](EXHAUSTIVE_SEARCH.md)

The counts classify source-backed pool coverage. Live specimen acquisition,
usage and team performance require their own evidence. The November 10 team
ranking remains a historical result on the October pin.
[Historical LAIC report](LAIC_2026_EXHAUSTIVE_TOP.md)

## Reproduce without running battles

From the repository root:

```bash
python - <<'PY'
from collections import Counter

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.cup_config import eligible_species, load_cup
from countercurrent.exhaustive_search import build_pool

catalog = Catalog.pinned()
cup = load_cup("data/cups/2026-go-laic.json")
eligible, _ = eligible_species(catalog, cup)
loadouts, special, exclusions = build_pool(catalog, cup, load_reference_cpm())
forms = {row.species_id: row for row in loadouts}
print("Catalog forms", len(catalog.species))
print("Cup-eligible forms before CP fit", len(eligible))
print("Forms in the ordinary duel pool", len(forms))
print("Form counts by (shadow, purified)", Counter(
    (row.shadow, row.purified) for row in forms.values()))
print("Scorable movesets", len(loadouts))
print("Moveset counts by charged slots", Counter(len(row.charged) for row in loadouts))
print("Exclusions", exclusions)
print("Special cases", special)
PY
```
