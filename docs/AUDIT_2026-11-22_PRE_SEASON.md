# Pre-season audit, 22 November 2026

Audit of `main` at `4812d74` before the season that starts 1 December 2026.
Season 29 move changes are not shipped yet and are not applied here (see PR
#147). Numbers below were run on 22 November with the pinned Game Master
(`2ab858404ba403a8…`, PvPoke snapshot of 29 October) unless a line says
otherwise. PvPoke source: commit `a8c817915e29` (20 November 2026).

## Checked and matching PvPoke

| What | How it was checked | Result |
| --- | --- | --- |
| Damage constants (PvP bonus, super effective, resisted, double resisted, STAB, Shadow Attack/Defense, Mega bonus, the 0.5 factor) | `research_engine/pinned_pvpoke_scalars.py` against PvPoke `DamageCalculator.js` | identical |
| Type chart | all 18 × 18 attack/defense pairs against PvPoke `getTypeTraits` | 0 differences |
| CP multiplier table | `data/reference/cpms_pvpoke.json` against the `cpms` array in PvPoke `Pokemon.js` | 109 of 109 identical |
| CP formula | every species × every IV × every half level (782,204,928 values), this repo's operation order against PvPoke's | 0 differences |
| Buff stages | `(4 + s) / 4` and `4 / (4 − s)`, clamp ±4, `buffDivisor` 4 | identical |
| CMP | higher raw Attack (not Shadow-boosted) throws first | same rule as PvPoke |

## Shield duel against PvPoke's battle code

`scripts/pvpoke_parity` loads PvPoke's own `Battle.js` in Node and runs the
same cases. Shield baiting and move-timing optimization are off on PvPoke's
side. 30 random released species at their best stat product under 1,500 CP,
every pair (435 pairs per shield setting).

| Cases | Shields | Same final HP | Same winner |
| --- | --- | --- | --- |
| one Charged Attack each (seed 7) | 0-0 | 349 / 435 | 432 / 435 |
| one Charged Attack each (seed 7) | 1-1 | 237 / 435 | 409 / 435 |
| one Charged Attack each (seed 7) | 2-2 | 131 / 435 | 413 / 435 |
| two Charged Attacks each (seed 11) | 0-0 | 232 / 435 | 372 / 435 |
| two Charged Attacks each (seed 11) | 1-1 | 197 / 435 | 398 / 435 |
| two Charged Attacks each (seed 11) | 2-2 | 128 / 435 | 402 / 435 |

The research engine's ordinary battle (`run_battle` with a stay policy, one
active member) gives the same 349 / 432 on the first row, so both engines
share the gaps below.

### Gap 1: the turn after a Charged Attack (mechanics)

PvPoke blocks every new action on the turn right after a Charged Attack
(`Battle.js`: `if(chargedMoveLastTurn && action.type != "switch") continue;`)
and lands any Fast Attack that was still in progress on that turn. The shield
duel lets the thrower start a Fast Attack on that turn and lets a long Fast
Attack keep counting down. Example, 0 shields: Shadow Ninetales (Ember / Solar
Beam) vs Whimsicott (Razor Leaf / Hurricane). PvPoke: Ninetales wins with
63 HP. Shield duel: 68 HP, because Ninetales' Embers after Solar Beam land one
turn earlier.

A test copy of the duel with PvPoke's rule matched 434 / 435 final HP and
435 / 435 winners on the first row (and 747 / 780 HP, 774 / 780 winners on a
second 40-species sample). The remaining differences were PvPoke's AI waiting
before a Charged Attack, not mechanics.

The independent simulator this repo already cites (gopvpsim, "In-game ground
truth for the new turn system", 2026-09-03) says PvPoke's model, including
the post-charge cooldown, matched its own corrected model in 242 of 243 cells
and fits Caleb Peng's live footage. That footage settles action order within a
turn; it does not isolate the post-charge turn by itself. The repo's current
choice ("no invented mandatory post-charge idle turn",
`docs/2026_TURN_MECHANICS_PARITY.md`) is the opposite. **Not changed in this
audit**: it changes every duel and both engines, so it needs the owner's call.

### Gap 2: which Charged Attack to throw (policy)

With no shields, the shield duel throws the hardest-hitting ready attack at
once. PvPoke plans ahead and banks energy when a bigger attack wins sooner.
Example, 0 shields: Alolan Grimer (Bite / Gunk Shot + Sludge Bomb) vs Shadow
Groudon (Dragon Tail / Solar Beam + Fire Blast). The shield duel throws Sludge
Bomb at 50 energy and loses. PvPoke waits for Gunk Shot and wins with 107 HP
left. This is the main reason two-Charged-Attack winners differ in 63 of 435
pairs at 0 shields. Open issue #79 covers it. **Not changed.**

### Gap 3: shields (policy)

The shield duel spends shields on the earliest Charged Attacks
(`docs/TODO_FOR_AGENTS.md`, "Replace the crude shield and bait model").
PvPoke decides per hit. That accounts for most 1-1 and 2-2 differences.
**Not changed.**

### Probability buffs

The shield duel never applies a buff below 100%. PvPoke applies them
deterministically with a running meter (`buffApplyMeter` in `Battle.js` and
`Pokemon.js`): each throw adds the chance, and the buff lands each time the
running total passes a whole number. That is a ready-made, labeled model for
the to-do item "Apply sub-100% move effects as a labeled model".

## Game Master currency

The pin is the 29 October snapshot. PvPoke's 20 November Game Master differs:

- Kingambit gains Kowtow Cleave (elite).
- Magnezone and Shadow Magnezone gain Magnet Bomb (elite).
- PvPoke marks Hisuian Sliggoo and Hisuian Goodra `released: true`. The
  owner reports they are not released in the game yet, so this is PvPoke's
  flag, not a game fact.
- Mega Clefable is added. Mega Chandelure is released with Defense 227
  (was 182). Mega Sableye gains the `supermega` tag.
- New move entries: `MOONBLAST_PLUS`, `NIGHT_SHADE_PLUS`, `SOAK`.

No existing move's power, energy, turns or buffs changed. The pin was not
updated here; the owner accepts a new pin (see PR #147 for the season data).

## Team-builder notes

- Every legal species is one equally weighted opponent (1,395 for the LAIC
  run). Unevolved and unplayed species count as much as the meta. Format
  rows in `data/meta` add a 35% observed component only when rows exist.
  Scores therefore reward broad coverage of the whole dex, not the meta.
- The opponent panel is one moveset per species, picked by a static score.
  Already a to-do item.
- Teams are built from the top 36 species by mean duel rating, all trios,
  all orders, plus near-best alternate movesets. That part is exhaustive
  within the pool.

## Owner decisions (22 November 2026)

1. Adopt PvPoke's rule for the turn after a Charged Attack, in both engines.
2. One Game Master update, when the Season 29 data ships. No interim update
   to the 20 November file.
3. Weight team scores by real usage, using `meta_distribution.py`. Usage
   may only change ranking: every species and every legal moveset stays in
   the search, and the equal-weight ranking stays available next to it.
4. Charged Attack choice must beat PvPoke's, not copy it: never throw a
   bigger attack when a smaller one KOs, prefer two cheaper attacks that KO
   over one big attack that leaves the target alive, and bank energy when
   that wins sooner. A switch-timing model is optional, labeled and off by
   default.

These are follow-up changes, not part of this pull request.

## Fixed in this audit

- **Stale duel cache after a Game Master change.** The exhaustive-search
  cache fingerprint used only loadout ids. A new Game Master that changes a
  move's power (the Season 29 update does) kept every id, so old duel scores
  would have been reused silently. The fingerprint now includes each fighter's
  exact stats and move numbers. Test:
  `tests/test_exhaustive_search.py::test_changed_move_numbers_do_not_reuse_old_duel_scores`
  (fails on the old code).
- The cache connection is closed before the mismatch error is raised.
- Added `scripts/pvpoke_parity` and a 435-case PvPoke fixture with a test
  that stops parity from getting worse (`tests/test_pvpoke_parity.py`).
- **Stale duel cache after a duel-code change.** The same cache also ignored
  the code that scores duels. Its identity now includes
  `experiment_cache.engine_fingerprint()`, which other caches already use.
  Test: `test_changed_duel_engine_does_not_reuse_old_duel_scores` (fails on
  the old code).
- **Misspelled cup rules banned nothing.** `cup_config.eligible_species`
  accepted an unknown type in `ban_types`, a tag no species has in
  `ban_tags`, or an unknown id in `allow_species_ids`, so a typo silently
  widened the cup. It now raises. Both committed cups still load (Little
  Ancient Ice Cup 1,397 species, open Great League 2,042). Test:
  `tests/test_cup_config.py::test_misspelled_rule_values_fail_instead_of_banning_nothing`
  (3 failures on the old code).
- **Example movesets checked against the Game Master.** New
  `tests/test_example_movesets.py` checks every species, Fast Attack and
  Charged Attack in `examples/*.json` (1,944 members, 0 problems today).
- Dead code removed: 38 unused imports in non-test code and 30 in test
  files (`ruff` F401), and 10 unused local variables. `MEGA_BONUS` stays exported from
  `research_engine/battle_state_core.py` because tests import it from there.
- Standing data-update checklist written into `AGENTS.md` and
  `docs/TODO_FOR_AGENTS.md`.

## Whole-repository checks

Coverage list for every tracked file: `docs/AUDIT_2026-11-22_COVERAGE.md`.

- 468 tracked files. Every `.py` compiles, every `.json` parses, no CSV has
  ragged rows, `node --check` passes on all JavaScript, `bash -n` passes on
  `start-android.sh`.
- `ruff` (F, E9, B, PLE) on all Python: 180 findings before the fixes, almost
  all unused imports and `zip()` without `strict=`. Every B023 (loop variable
  in a closure) was read: all are called inside the loop, so none is a bug.
- Markdown relative links: 0 broken.
- Tests with no assertion: 3, all "does not raise" checks.
- Line coverage with both suites: 90% overall. Never run by any test:
  `countercurrent/__main__.py`, `countercurrent/meta_distribution.py`,
  `scripts/high_end_discovery_20261010.py`, `scripts/offline_smoke.py` (run
  by hand in this audit: passes).
- `countercurrent/meta_distribution.py` is not imported anywhere yet (29
  lines, added in `656a3a2`). The owner decided to keep it and use it for
  usage-weighted team scores.

## Smaller notes

- `_score_loadout` counts ties and turn-cap draws as losses in `wins`/
  `mean_loss_turns`.
- CMP ties are broken by species-id spelling (already a to-do item). PvPoke
  gives an exact tie to the first Pokémon slot, which is also not the game.
- Several tests open SQLite with `with sqlite3.connect(...)`, which commits
  but does not close; that is where the suite's `ResourceWarning` lines come
  from.
- Two backtick paths in docs do not exist on `main`, both on purpose:
  `data/classification/` (described as absent in `docs/EXHAUSTIVE_SEARCH.md`)
  and `docs/FORMULAS.md` (a to-do item that asks for that file).
- The full test suite needs a `python` command for one launcher test. On a
  machine with only `python3`, add a shim or that test fails.
