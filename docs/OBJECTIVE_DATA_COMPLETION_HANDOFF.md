# Objective data completion: work packet for the data agent

Reviewed November 5, 2026. Read [docs/TODO_FOR_AGENTS.md](TODO_FOR_AGENTS.md)
first, then `AGENTS.md` and [CURRENT_PLAN.md](CURRENT_PLAN.md). Refresh live main, open PRs, source revisions and CI before changing files.
This is an execution assignment, not a request for another proposed roadmap.

## Owner requirement and scope

No battle-relevant player-PvP option may disappear because it is obscure, weak,
old, no longer catchable, absent from a ranking list, outside an arbitrary top N,
or not in the owner's collection. Include currently obtainable options and
historically obtainable options that existing specimens can still use. Exclude
never-obtainable combinations from certified legal pools. Keep uncertainty
explicit when the public evidence cannot establish either status.

This assignment owns objective collection, reconciliation, machine-readable
access rules, mechanics evidence and regression checks. The strategy track owns
team search, move-use plans, beliefs, bait/nuke decisions and opponent modeling.
Do not replace the strategy planner, invent strategic scores, recommend default
moves, import a private roster, or mark competitive validation complete.

The target is player Trainer Battles/GBL across supported rulesets. Keep Gym,
Raid, Rocket, Max Battle and official tournament rules in separate scopes.
Obtained, currently obtainable, PvP-usable and legal in a particular format are
different facts. Ditto being obtainable does not make Transform legal in GBL.

## Start from actual repository state

The raw pin at this review is PvPoke's October 29 snapshot: 1,752 records and
354 moves at this work packet's November 5 checkpoint. See
[data provenance](DATA_PROVENANCE.md) for the active pin. Source counts alone
cannot establish a complete live-game database.

Merged work to preserve: exact IV/CP calculations and stat partitions; source
monitor/audit; release filtering; supported eight-ruleset preflight; complete
3v3 scoring; source-wide move enumeration; persistent loadout atlas; one-Mega
and one boosted-buddy limits; Mega Levels 1–4; Cramorant/Mimikyu/Morpeko/
Aegislash/Minior adapters; public observation history and survival bounds;
source/input/cache integrity; frozen holdout/execution; durable jobs/workspaces.

[PR #122](https://github.com/Aeacb-1227/countercurrent/pull/122) contains a separate
reviewed battle-catalog supplement. Check its live merge/check status; do not
describe an open draft as shipped. Extend/reconcile it rather than duplicating
or overwriting its work. It adds:

- Shadow Frustration and separate purified Return identities, including Megas;
- retained Incarnate Tornadus/Thundurus/Landorus signature attacks;
- release overrides for Spewpa/Cosmog/Cosmoem;
- a single-charge Smeargle battle route and removal of impossible two-charge kits;
- reviewed Mega Sableye/Chandelure fields, while preserving the raw source pin;
- an adapter census and short entry trajectories across all eight rulesets.

Those are source/software improvements, not a universal acquisition certificate.
In particular, `acquisitionConstraintsVerified`, Smeargle joint acquisition and
the independent historical-completeness gate remain false. A generated purified
form count is not evidence every form/specimen was obtainable.

Key implementation files: `catalog.py`, `battle_catalog.py`, `battle_coverage.py`,
`legality.py`, `rulesets.py`, `source_audit.py`, `source_monitor.py`,
`team_coaching_contracts.py`, `experiments.py`, `special_adapters.py`,
`loadout_atlas.py`, `stat_precompute.py`, `public_knowledge.py` under
`countercurrent/`; `battle_state_core.py`, `special_mechanics_state.py`,
`ordinary_team_battle.py`, `observational_parity.py`, `phase_trace_parity.py`
under `research_engine/`. Read their existing contracts before adding a second
implementation. Reference data belong under `data/`, with cited review records.

## Required evidence and data model

Build or extend versioned tables with stable identifiers and independently
auditable relationships. Exact serialization can follow repository conventions.
Do not collapse these relations into one `released` boolean.

| Record | Required facts |
| --- | --- |
| Entity/form | Pokédex species, exact form/variant, aliases, normal/Shadow/purified state, typing, base stats, parent/battle transitions, battle-equivalence group and its justification |
| Acquisition route | Entity, route type, event/window/region, whether announced or actually released, minimum/effective level and IV constraints, trade/evolution/form-change rules, historical/current availability |
| Move access | Entity, exact move ID and slot, normal/Elite/event/retained/error/copy access, relevant dates, present usability, forced removal/replacement, compatible acquisition routes |
| Equipment constraints | One/two ordinary slots, mandatory or locked attacks, mutually exclusive options, evolution/purification retention, valid joint combinations and the evidence/derivation establishing them |
| Stat/build access | Final IVs/level/CP, attainable bounds, acquisition floors, trading/rerolls, purification, buddy/effective boosts, form-specific constraints, with unknowns retained |
| Mechanics | PvP-specific power, energy, duration, typing, effects/chance/targets, damage method, rounding, conditional attacks/transitions and patch/version scope |
| Format | Effective interval/timezone, CP/evolution/type/species restrictions, Mega/buddy constraints, per-format bans; tournament rules separate from GBL |
| Evidence | Publisher/source kind, canonical URL, exact source revision/hash, source event date, publication date, retrieval time, claim supported, confidence/review state, contradictions and supersession |

Preserve raw snapshots where licensing permits, plus normalized facts and hashes.
A new crawl date does not establish a new source-data date. A second site that
copies the first is not independent corroboration. Official announcements can
prove a release or attack power while leaving energy, IV floors or exact timing
unproven. Never expand a citation's claim beyond what it supports.

## Work in this order

1. **Reconcile the universe independently.** Compare the pinned/effective
   catalog with the current raw Game Master, a maintained form-aware released
   roster, official release announcements and historical releases. Join by
   explicit identifiers and reviewed aliases; never by a fuzzy name alone.
   Produce a symmetric-difference ledger, not just matching total counts.
   Investigate every unmatched/mismatched row, including source entries marked
   unreleased that players actually obtained. New unreleased data-file entries
   must not be promoted merely because they exist.
2. **Reconcile historical move access and joint equipment.** Inspect normal,
   Elite, removed, event and error grants. Existing specimens retaining a move
   remain eligible even after it leaves all current TM pools. Distinguish removal
   from a learnset from server replacement on already-owned specimens. Do not
   infer that two individually obtainable attacks could coexist on one specimen.
   A supported acquisition-rule derivation can establish a family of combinations;
   a separate screenshot for every combination is not required when that
   derivation is complete and its premises are verified.
3. **Reconcile specimen/stat access.** Audit encounter floors and historical
   exceptions, trade rerolls/downscaling, egg/research/raid/Shadow routes,
   purification, buddy boosts, form changes and applicable Hyper Training.
   The ability to calculate 0/0/0 at level 1 is not proof it was obtainable.
   Conversely, a missing published reference spread is not a reason to exclude
   every otherwise valid build. Keep source-reference builds, modelable bounds
   and legally attainable specimens distinct.
4. **Close mechanics facts needed by strategy.** Prioritize the data requested
   by [#119](https://github.com/Aeacb-1227/countercurrent/issues/119): real elapsed
   time through charged sequences, switch-clock progression, actionable windows,
   and special-state effects. Record PvP turns and wall time separately. Do not
   assume a universal charged-animation duration. Collect permitted action-linked
   traces/ranges; implementation-source agreement alone is insufficient.
5. **Connect reviewed rules to every simulator entry point.** Exact teams,
   anchors, source pools, ready specimens, opponent ensembles, trait queries,
   atlas restoration, CLI/API, frozen evaluation and caches must use consistent
   identities and equipment constraints. Make illegal and unresolved cases
   visible before a long practical run; preserve separately labeled research
   exploration rather than silently deleting candidates.
6. **Automate maintenance and prove coverage.** Extend existing monitors,
   dependency invalidation, source reviews and coverage workflows. New species,
   moves, Shadow releases, costume exceptions or rule changes must appear in a
   review queue and coverage ledger automatically. Reviewed promotions must be
   resumable/reproducible and have a rollback path. Scheduled checks are best
   effort; do not claim instant or comprehensive live monitoring without evidence.

## Mandatory omission/false-inclusion checklist

- Regional, sex-dependent, size-dependent, origin/altered, fusion/crowned,
  battle-changing and other alternate forms. Preserve source aliases without
  merging forms that have different stats, typing, moves or transitions.
- Normal, Shadow, purified, Apex and Mega/Primal combinations. Shadow legacy
  access does not automatically equal normal legacy access. Purification must
  not apply its IV bonus twice to already-final specimen stats. Review actual
  low-trainer/trade history before imposing an absolute purified level floor.
- Costume-exclusive attacks and evolution restrictions: existing Pikachu
  Shaymin, Flying, Libre, Pop/Rock Star and Horizons entries are useful controls.
  Shiny/lucky/background/pattern/Max designations can share a PvP battle state
  only after equivalence is established; retain an explicit mapping and record
  collection/acquisition restrictions separately. Gourgeist/Pumpkaboo sizes and
  different battle stats must never be dismissed as cosmetic.
- Hidden Power types, typed Weather Ball/Techno Blast/Aura Wheel and attacks
  whose similar names represent different mechanics. Plus attacks are distinct
  IDs; do not merge a Mega automatic attack with its ordinary namesake.
- Return, Frustration, event/Community Day/raid grants, non-Elite legacy moves,
  retained accidental grants, and server-corrected errors. Do not restore a
  removed move to current specimens without evidence it still exists.
- Smeargle: verified copy/random-replacement allowlists, relevant effective dates,
  donor first charged slot, one ordinary charged slot, no invented TM access,
  and jointly attainable pairs. Its existing 12,464 source one-slot combinations
  are a model pool, not proof all are currently/historically obtainable.
- Dynamic entry versus internal battle states: Aegislash Shield/Blade, Minior
  entry/Meteor/Core, Mimikyu intact/busted, Morpeko and Cramorant states. An
  internal transition being supported does not make that state a legal starter.
- Mega Levels 1–4, automatic extra attack slots, ordinary/purified Mega equipment,
  one Mega per side, level-51 buddy allocations and any separate effective-level
  bonuses. Verify capped scaling instead of inventing a universal formula.
- PvP versus PvE damage/energy/effects, stages and reset timing, simultaneous
  effects, chance, CMP, fast completion, shields, swaps, forced replacement,
  post-charge action windows, KO cancellation and timer behavior.
- Historical/active special-cup rules. The eight implemented rulesets are not a
  claim that every live cup has been implemented or independently certified.

## Sources, disagreements and privacy

Use official game/Help Center announcements for rules/releases; versioned raw
Game Master data for mechanical declarations; original observed reports and
permitted recordings for implementation gaps and historical exceptions. PvPoke
is useful for source mechanics and aliases, never a complete legal universe or
recommendation oracle. PokeMiners/current raw data do not alone establish release.
Check maintenance timestamps before relying on PoGoAPI or another aggregated
roster. Community collector ledgers can be valuable while still containing
stale errors; preserve and resolve contradictions rather than taking a majority
vote between sites that may share the same source.

Track [#81](https://github.com/Aeacb-1227/countercurrent/issues/81),
[#67](https://github.com/Aeacb-1227/countercurrent/issues/67),
[#29](https://github.com/Aeacb-1227/countercurrent/issues/29),
[#111](https://github.com/Aeacb-1227/countercurrent/issues/111) and #119.
Older source-review issues may describe fields already incorporated by a later
pin; compare exact hashes/diffs before doing the work again or closing an issue.

Do not collect account credentials, silently import old personal rosters/logs,
invent reviewers, declare recording rights without evidence, or put private
videos/specimens/reports in Git. Public observed facts and permitted source
snapshots need attribution/licensing. Keep private evidence and runtime caches
outside Git. Follow existing cache-integrity rules: preserve rejected data and
use a new cache instead of deleting contradictory rows to make a check pass.

## Deliverables and acceptance

Save coherent increments to GitHub frequently. Each checkpoint must name the
exact commit, changes, evidence, validation and remaining gaps. The final packet
must contain reproducible import/reconciliation commands, versioned manifests,
reviewed access rules, complete coverage and conflict ledgers, changed-source
invalidation tests, and the exact unresolved cases with the evidence needed to
settle them. Supply a compact summary the strategy track can consume directly.

Run appropriate targeted regressions, then all current core/research/frontend
checks and offline workflows; validate the combined current-main tree. Run the
eight-format battle coverage workflow and full atlas coverage when those exist
on the selected merged revision. Add negative controls for newly discovered
impossible combinations as well as positive examples of previously omitted
legal options. Do not weaken fixtures to hide a real failure.

The gate for **complete objective coverage in a declared scope** requires:

1. No unexplained difference against the independently reconciled obtainable
   form/variant universe; every equivalence and exclusion has cited reasoning.
2. Every retained move and jointly attainable equipment route is represented;
   no never-obtainable combination is admitted as certified legal.
3. Applicable specimen IV/level/form/CP constraints are machine-enforced or
   explicitly unresolved; unknown does not silently become legal or forbidden.
4. Every required modeled form/equipment route passes the adapter and appropriate
   mechanical/complete-team regressions; unmodeled routes remain named blockers.
5. Date/format/version provenance, conflict handling, refresh and rollback work.
6. Source inventory, computed facts, model support, actual evaluated search
   coverage, live legality and independent game parity remain separate metrics.

If public evidence cannot establish a case, mark the case and universal gate
unresolved and explain exactly why. Do not declare the assignment finished from
an inventory count, a green unit suite, absence of an issue, or agreement among
derivative databases. Continue all other independent work that is still possible.
