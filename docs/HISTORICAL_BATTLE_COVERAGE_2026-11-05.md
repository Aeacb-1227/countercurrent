# Historically retained battle options

> The counts below describe the November 5 checkpoint. See
> [the current source review](SOURCE_REVIEW_2026-11-25.md) for the refreshed
> coverage record.

The owner requires every battle-relevant option that can be obtained now or
still exists on a previously obtained Pokémon. A feed inventory is insufficient.
This checkpoint fixes concrete omissions and adds executable form checks. It does
**not** certify an independently complete history of every obtainable specimen.

## Implemented changes

- The default `Catalog.pinned()` is now a battle catalog: the exact upstream
  snapshot plus a separately versioned, cited supplement. The original
  `data/pvpoke/gamemaster.json` stays byte-for-byte intact. Use
  `Catalog.pinned(source_only=True)` to reproduce that upstream reference.
- Every source Shadow form retains the possibility of Frustration. A separate
  `_purified` identity gets Return without the Shadow damage modifier. Purified
  Mega/Primal identities also retain Return, extra attacks and Mega Level choices.
  The current feed generates **535** purified identities, for **2,287** total
  battle-catalog records. These include source-unreleased entries, which remain
  excluded from default battles. An inventory count is not a playable count.
- Purified pools come from the corresponding Shadow pools, preserving the source
  exclusion of old non-Elite legacy attacks that predate the Shadow release.
  Acid Grimer and purified Return Grimer cannot become a fabricated combined kit.
  Supplied purified IVs/levels are final specimen values: no extra +2 is applied.
- Incarnate Tornadus, Thundurus and Landorus retain their GO Tour: Unova signature
  moves. They are tagged as historical encounter access, not current Elite-TM
  access. [Direct trainer report](https://www.reddit.com/r/TheSilphRoad/comments/1vg8z18/incarnate_genies_still_unable_to_learm_signature/)
  and [historical collector ledger](https://p337.info/pokemongo/pages/legacy-moves/).
- Spewpa, Cosmog and Cosmoem receive cited release overrides. Their source
  `released:false` flags must not silently remove their usable ordinary routes.
  The original flags and separate evidence are retained.
- Smeargle can enter ordinary complete-team battles with exactly **one** Charged
  Attack. The pinned copy allowlists yield **12,464** one-slot combinations;
  941,032 fictional two-slot combinations are removed from the battle catalog.
  Its learned attacks use normal damage/energy mechanics. Copy acquisition is
  a separate uncertainty: a move allowlist is not proof every pair was jointly
  observed or that TMs can freely change Smeargle's equipment.
- The reviewed November 3 source fields add Mega Sableye's Night Shade+ and
  mark Mega Chandelure released with the corrected source stats/reference IVs.
  The [official Sableye announcement](https://pokemongo.com/news/halloween-part-2-2026)
  and [Chandelure announcement](https://pokemongo.com/news/chandelure-super-mega-raid-day-2026)
  establish the releases and additional attack powers. Their energy/stat values
  remain explicitly source-model values. Unrelated source cup changes were not
  silently promoted.
- An invalid published reference no longer excludes a tradeable form when a
  feasible 1/1/1 traded stat profile exists under its source level floor/cap.
  This restores Sinistcha's modeled Great League route. Untradeable research
  forms do not receive invented zero-IV fallback specimens.

The supplement is `data/reference/historical_access.json`. The effective catalog,
review file, engine, CPM and ruleset fingerprints invalidate caches appropriately.
Every reviewed move remains available to complete-team equipment search; these
changes do not attach a recommended kit after choosing a species.

## Reproducible coverage checks

```
python -m countercurrent.battle_coverage --ruleset-id mega_great_1500_v1 \
  --exercise-entries --require-no-model-gaps > /tmp/coverage.json
python -m countercurrent.loadout_atlas --db /tmp/current-atlas.sqlite3 build
```

The coverage command enumerates the actual adapter's entire equipment pool,
classifies every exclusion and optionally runs a short complete-team trajectory
for every modelable starting form. Starting energy is explicitly 100 to exercise
a charged action; these are software fixtures, not fresh-game performance tests.
The GitHub `Battle form coverage` workflow applies this to all eight supported
rulesets. Future unexpected released-form exclusions fail CI. The separate atlas
workflow refreshes ordinary/Mega Great facts after reviewed supplement changes.

Software checks do not establish current cup eligibility, full battle replay
parity, exhaustive IV/partner/strategy search or historical obtainability.
`no_unexpected_model_exclusions` is deliberately separate from
`complete_independent_historical_obtainability_verified` (still false).

## Historical access boundaries

The [official Shadow/purification documentation](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/1193-shadow-pokemon-purified-pokemon/)
establishes Frustration and Return. The source's actual Shadow lists establish
which pools this implementation expands; those lists are not an independent
release audit. Per-specimen encounter levels, trades, IV floors, event overlap,
purification history and simultaneous move attainability remain unverified.
Do not claim every modeled stat combination is obtainable. Do not impose a
blanket level-25 floor without reviewing low-level trainer/trade history either.

Shininess, luck, backgrounds and other attributes with identical player-PvP
mechanics can share a battle state. Distinct typing, stats, moves or transitions
must retain separate identities (including sizes and costume-exclusive moves).
For example, the upstream `pikachu_shaymin` already includes Grass Knot; granting
it to ordinary Pikachu is not necessary or justified by that event.

Historically granted moves that were subsequently removed from existing
specimens are different from retained legacy moves. Pawmi's Brick Break has
replacement reports and is not silently granted by this supplement. Ditto and
Shedinja are listed separately from unreleased species because player Trainer
Battles exclude them; their Gym/Raid/Rocket behavior is outside this PvP engine.

Still required for a universal completion claim: an independently reconciled,
form-aware historical release/access manifest with dated acquisition routes,
joint equipment/IV/level constraints and current usable/banned status, including
unresolved copy/costume/rare-event cases. That evidence cannot be manufactured
by increasing a source count or passing synthetic trajectories.
