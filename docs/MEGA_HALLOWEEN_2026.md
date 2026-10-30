# Experimental Mega Halloween Cup (October 27–November 3, 2026)

This repository branch adds the **explicit** `mega_halloween_1500_v1` research ruleset. It is a scoped, source-based battle experiment, not independent confirmation of Niantic's runtime.

Official announcement: https://pokemongo.com/news/go-battle-league-twilight-trails

## Supported input

- `format_id: "Mega Halloween Cup"` and `ruleset_id: "mega_halloween_1500_v1"` are **both** required. The format label never selects a hidden new ruleset.
- CP ceiling: 1500. Eligible members must have at least one of Bug, Poison, Ghost, Dark or Fairy typing. There may be **at most one Mega form per team**, never two in own, opponent or proposed teams.
- Ordinary Pokémon retain ordinary one/two Charged Attack slots. Source-declared Mega forms use their actual Mega typing, base stats and regular move pools.
- Mega `mega_level` is an optional declared integer 1–4. Absent levels use the source's standard Mega-form reference battle profile. This is not an ownership or Mega unlock assertion.
- For source-flagged `supermega` entries with **exactly one** source `extraChargedMoves`, the additional attack is available at **any Mega Level**. Its damage multiplier is **1.0x, 1.1x, 1.2x, 1.3x** for Mega Levels 1–4 respectively (pinned-source reference assumes Level 3 when no level is supplied). Mega Level 4 adds **2 effective battle levels** for exact specimen IVs and levels. The extra move cannot be manually equipped in ordinary attack slots.
- Strategy commitments use all attacks resolved by the battle adapter. A two-charge Mega with one automatic extra has seven nonempty move-use subsets; with two ordinary two-charge partners the joint space is 63, rather than 27. An explicit ordinary-only mask excludes the extra attack. Full-equipment and restricted commitments keep identical meanings through search, standalone comparison, frozen replay, cache reuse and execution sensitivity. Reports retain the ordinary equipment separately from `battle_charged_moves`. These finite commitments do not implement adaptive endgame planning.
- Example exact member: `{"species_id":"greninja_mega","fast_move":"WATER_SHURIKEN","charged_moves":["BRUTAL_SWING","HYDRO_CANNON"],"ivs":[4,11,15],"level":12.5,"mega_level":4}`. Its modeled battle level is 14.5, *subject to 1500 CP*.

## Important remaining evidence gates

- **Temporary Mega CP scaling is a disclosed hypothesis, not independently verified game parity.** The integrated adapter preserves main's highest-legal-half-level model for capped Mega formats. Explicit specimen levels and IVs stay recorded unchanged; a declared Super Max bonus is applied before any effective-level cap. Ordinary non-Mega specimens are not downscaled. Multiple Mega league routes and the one-active-buddy constraint are preserved.
- PvPoke Game Master snapshot is pinned to October 10, 2026; later Mega level unlocks, added Mega+ attacks, move changes or temporary events need reviewed updates. In particular, the announced November 1 Mega Sableye third attack must not be fabricated by this snapshot.
- Source `released` is not verified today; obtaining a low-level Mega specimen, normal move access, any temporary in-app bans and full 2026 game-state mechanics are independent questions.
- `mega_level=4` may be selected from the source-level input where declared, but other Mega level thresholds are not simulated as strategic traits. Automatic capped battle reference stats do not describe a specific owned specimen's real level.
- Battle results remain bounded policy/seed experiments. Observed PvP opponents and human strategy probabilities are **not** automatically available, and no expected ladder win rate, strong confidence interval or globally optimal team can be claimed.

## Suggested research workflow

1. Confirm the active cup and in-app Mega CP behavior. Run `python -m countercurrent.official_formats --at 2026-10-27T16:00:00-04:00` to confirm the *published* schedule only.
2. Run `python -m unittest discover -s tests -p test_mega_halloween.py -v`.
3. Build a dated, explicit `mode: search` request with `format_id`, `ruleset_id`, candidate species/equipment, full opponent scenario batteries, declared policies and seeds. Then use `python -m countercurrent.run_search --request ... --budget broad --output-dir ...` and read `summary.md`.
4. Keep opponent hypotheses separate from real observations, and retest finalists against independent withheld matches; test additional Mega CP-model interpretations separately when verified.
