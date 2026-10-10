# Objective fact chain — focused follow-up audit (2026-10-10)

**Status: PARTIAL audit; not mechanical-parity certification.** This document
records verified corrections in the source-to-static-coverage and IV/level
calculation chain. It does **not** certify every deterministic subsystem or
every real 2026 battle state transition.

## Repository and evidence boundary

- Base: `main` at `623d4be16450f36e117549289a25b9af17058d95`.
- Audited the checked-in `research_engine/live_battle_data_adapter.py` alongside
  `research_engine/battle_state_core.py`, `countercurrent/catalog.py`,
  `countercurrent/iv_analysis.py`, `countercurrent/stat_precompute.py`,
  their tests, source validation, and documented downstream coverage features.
- The pinned third-party PvPoke Game Master has 1,751 species/forms and
  352 moves. This review **did not** promote newly fetched data to that pin.
- The `type_relation` fix follows Pokémon GO effectiveness factors:
  SE `1.6`, ordinary resistance `0.625`, and immunity-style resistance
  `0.390625 = 0.625²`. The exact-value counterpart in
  `battle_state_core.type_effectiveness` independently exposes the same
  relation. See:
  [PvPoke published multipliers](https://github.com/pvpoke/pvpoke/blob/master/src/moves.php),
  [GO type effectiveness description](https://bulbapedia.bulbagarden.net/wiki/Type_effectiveness).
- The expected legal levels are half-level increments and IVs are
  three integers in `0..15`, independently enforced already in
  `countercurrent.catalog.cpm_for` and `check_ivs`.

## Confirmed, corrected defects

### 1. False neutral source-only coverage against deep resistances

**Code:** `research_engine/live_battle_data_adapter.py::type_relation`.

Previously, immunity-style resistances decremented the symbolic exponent
by only one step. Example: Ground attacking Flying/Rock was marked
**neutral** (`-2 + 1` should be `-1`; old code computed `-1 + 1 = 0`).
The actual multiplier is `0.390625 × 1.6 = 0.625`, resisted, not neutral.
Electric against Ground/Water, Dragon against Fairy/Dragon and Poison
against Steel/Grass exhibit the same contradiction.

The source-only mechanical record consumes the wrong result when deriving
`wall_fraction`, `neutral_or_better_fraction`, and
`super_effective_fraction`. Those features then feed static feature
normalization, so the defect propagated beyond the classifier.

**Fix:** count immunity-style resistance as **two** exponent steps,
ordinary resistance as one. Preserve neutral cancellation for ordinary
weakness+resistance. A deterministic test covers explicit counterexamples
and a 3,078-case (18 attack types × 171 legal defensive profiles)
cross-check against the numeric battle damage type multiplier; float32
roundoff near 1× is correctly treated as neutral.

**Before-fix CI proof:** [red test run](https://github.com/Aeacb-1227/countercurrent/actions/runs/38082065575)
ran 335 core tests successfully and reported 23 failed subtest cases in
149 research tests (19 distinct exact-chart disagreements plus four
illustrative cases). [Isolated fix CI](https://github.com/Aeacb-1227/countercurrent/actions/runs/38082123426)
subsequently succeeded.

### 2. Invalid levels and IVs silently accepted by secondary CP calculator

**Code:** `LiveBattleDataAdapter.cpm`, `.cp` and the
`.reference_stats` forwarding path.

Before the change, `cpm(1.25)` rounded to a multiplier for level 1,
`cpm(1.75)` rounded to level 2, and a boolean or string such as
`True`/`"1.5"` was converted to a plausible level. Likewise
`cp(..., (16,0,0))` and `cp(..., (True,0,0))` generated numbers for
impossible IV triples rather than rejecting the input. This contradicted
the strict existing `catalog` implementation and allowed dependent CP
calculations to diverge.

**Fix:** require finite numeric exact half-levels and correctly bounded
integer IV triples. The reference spread now uses those validated paths
without early float/int coercion. Added positive boundary cases and
negative inputs (fractional, string, boolean, negative, beyond bounds,
nonfinite and malformed spread length).

**Before-fix CI proof:** [red test run](https://github.com/Aeacb-1227/countercurrent/actions/runs/38082161044)
ran 335 core tests successfully and reported nine failed cases and
two errors among 151 research tests; the new tests exposed the malformed
CP/CPM behavior.

### 3. Symbolic type coverage could silently invent neutral matchups

**Code:** `research_engine/live_battle_data_adapter.py::type_relation`.

Even after the deep-resistance arithmetic repair, the symbolic classifier
could return a neutral relation for an unrecognized attacking type, an
unrecognized defending type, an empty or `("none",)` defending profile,
a duplicated type such as `("fire","fire")`, a primary `"none"`, or
a string supplied instead of a type sequence. No such opponent can form
a valid Pokémon GO typed battle matchup. Numeric damage calculation and
the catalog reject unsupported identities, but the source-only feature
path previously turned these inputs into plausible coverage numbers.

The correction rejects impossible type identities/profiles with
`ValueError` before deriving the symbolic multiplier, while continuing
to accept pinned one-type source forms represented as e.g.
`("fire","none")`. The pinned source census found **zero** profiles
with duplicate types or `"none"` in the primary slot.

**Before-fix CI proof:** [red test run](https://github.com/Aeacb-1227/countercurrent/actions/runs/38082497357)
passed 335 core tests, then failed seven explicit malformed-type
cases in 152 research tests. The regression covers both invalid profiles
and the valid `"none"` secondary sentinel.

### Earlier audit branch reclassified (not a demonstrated bug)

The original `audit/objective-fact-chain-pass` commit
[`34c4744`](https://github.com/Aeacb-1227/countercurrent/commit/34c4744acba7b09b5e0dd1e9e464145a0e8fa66d)
called `Move.from_gm`'s final `bool(m.get("isMegaMove"))` coercion a
*confirmed medium-severity correctness risk*. That characterization was
too strong. `Move.from_gm` explicitly rejects any present nonboolean
`isMegaMove` before construction; the last coercion cannot change
accepted values (`True` and `False`), and an omitted field is
intentionally `False`. This is **redundancy**, not a demonstrated
behavioral defect. No speculative change to this parser was made; the
earlier document should not be used as a confirmed-bug register.

## Remaining review obligations (not established new defects)

- Independent real-game validation and complete 2026 3v3 phase parity are
  still blocked by [issue #29](https://github.com/Aeacb-1227/countercurrent/issues/29).
  Test success cannot establish that the experimental simulator exactly
  matches charged priority, switch timing, fainting or special forms.
- The pinned third-party snapshot and current actual release/move access
  differ in scope; [issue #41](https://github.com/Aeacb-1227/countercurrent/issues/41)
  tracks an **unreviewed** upstream Zoroark source change. No source
  promotion occurred.
- Follow-up inspection should reconcile special HP cases across
  `catalog.battle_stats` and `LiveBattleDataAdapter.reference_stats`.
  The former forces dex 292 (Shedinja) to 10 HP while the latter computes
  from raw stamina and a reference IV spread. External material presents
  inconsistent max-HP claims. This is a **detected divergence requiring
  mechanic-source adjudication**, not independently established here as
  a live-game bug or license to guess a correction.
- Other source-to-simulation and derived-feature paths have **not** been
  exhaustively independently verified in this focused pass. Issues
  #29 and #33 remain open; no 3v3 strategic ranking is certified.
- The execution container had Python and Git but no repository clone and
  no outbound GitHub DNS. The authenticated GitHub connector supplied
  original file contents and committed changes; real GitHub Actions
  ran complete checked-out source and research test suites. Independent
  local snippets were only targeted reproductions, never represented
  as a complete local repository reconstruction.

## Follow-up verification criterion

After applying these changes, run **both** `.github/workflows/ci.yml`
commands on the committed PR head, examine job output, and perform a
second comparison of source/adapter/catalog and downstream consumers.
Do not call the full objective-fact-chain milestone complete on the
basis of the present partial audit.
