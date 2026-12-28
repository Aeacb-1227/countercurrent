# PokéStop Showcase scorer

WinCon can estimate a **The Biggest** Showcase score for any bundled species or
form. Open the **Showcase** tab, pick the exact form, then enter the height and
weight shown on the Pokémon. IVs are optional.

The score is:

```
(height / form mean height / max height class) × 800
+ (weight / form mean weight / max weight class) × 150
+ (IV sum / 45) × 50
+ 7300/41 if the Pokémon is XXL
```

CP is not an input. Since June 2026, regional and alternate forms use that
form's own Pokédex height and weight. The in-game storage preview can still
show the older inflated score for some forms; this calculator uses the
corrected per-form baseline.

Height and weight on the Pokémon screen are rounded to two decimals, so WinCon
reports a range using ±0.005 m and ±0.005 kg. Blank IVs widen that range by
0–50 points. Add two or more copies to compare them; overlapping ranges are
called out because rounding or unknown IVs can flip a close matchup.

Form baselines are extracted from the PokeMiners Game Master with
`python scripts/extract_showcase_forms.py --game-master <latest.json>` and
stored in `data/reference/showcase_forms.json`. A form is omitted when that
dump has no Pokédex height and weight. Pumpkaboo and Gourgeist keep their
custom size-class bounds from `sizeSettings`.
