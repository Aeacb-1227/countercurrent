# Public survival-aware throw, bank and farm choices

The software path for survival-aware decisions against the **currently visible
opponent** is implemented through the shared scorer. `survival_protect` and
`survival_preserve` compare ready throws, the whole wait for a preferred charged
attack, a fast-only finish and one bounded catch delay. Earlier charge/banking/
catch/affordability-only policies remain comparison baselines. This completes
this bounded capability; adaptive countersearch, optimal play and independent
game/human validation remain separate work under M4/M5.

```bash
python -m countercurrent.run_search --request examples/survival-review.json --output-dir /tmp/countercurrent-survival-001 --db /tmp/countercurrent-survival.sqlite3
```

This fictional mirrored team is a workflow example, not a current meta sample.
Python `run_request`, saved CLI and authenticated `POST /api/team-builder` use
the identical scorer. Capabilities/dashboard expose both policies.
`examples/agent-survival-open.json` adds both alongside every earlier policy and
keeps the original six-opponent battery. Its single pass fits quick/standard/broad
budgets at 3,456/18,432/57,600 cell visits. Existing three-round examples retain
their original batteries. Changed batteries require a new search history.

## Information and source envelopes

The view contains exact **own** stats/HP/energy/equipment/shields/Disguise and
the intended full/undercharged multiplier, and public opponent typing,
rounded HP, shields, first-sighting moves, energy and
stage intervals. Only the visible species' source options enter it. No opposing
build, exact HP/IVs/stats/energy, hidden bench, pending phase or chosen input is
available to the chooser.

Stat envelopes enclose every IV 0–15 and every legal half-level from the source
floor through level 51, including underpowered specimens. CP is monotone in
each IV: optimize one stat with the other two IVs zero, checking all sixteen
values at every level. An independent full Cartesian-space test verifies the
extrema. Correlation between separate extrema is relaxed, so bounds can be
conservative. No reference/rank-one opponent is substituted for unknown stats.

Super Mega envelopes include the engine's +2 effective-level hypothesis and all
source Mega multipliers. Capped Mega downscaling remains the existing modeled
rule. Damage uses the pinned core's Shadow/STAB/type/stage/Mega/rounding rules.
This is not new independent Niantic validation.

Fresh battles know zero energy and neutral stages. Arbitrary starts remain
uncertain. Stage observations use publicly announced source deltas and special
effects in their actual clamp order, never hidden initial counters. Exits reset
Attack knowledge; native Defense uncertainty remains. Morpeko history now records
actual Dark Aura Wheel when it resolves, fixing the earlier observation mismatch.

## Decisions and limits

- A ready KO requires the outgoing damage lower bound to exceed the HP upper
  bound, with no opposing shields/Disguise blocking it. It is a KO **if the move
  resolves unshielded**, not proof of winning CMP, avoiding a catch/reflection or
  winning the team battle.
- Banking checks every fast needed to reach its target. A wait that cannot be
  proved survivable prefers an available throw. No-ready-move limitations remain
  explicit. The desired move still uses a declared coverage-efficiency proxy.
- Farming requires lower-bound fast damage to finish the HP upper bound and a
  survivable whole wait. It considers a one-fast finish or a finish no later
  than its prospective coverage bank.
- A known catch opportunity may delay once per active entry only when the
  one-fast bound survives; cooldown and energy-cap controls remain.

The incoming evaluator enumerates fast/charge sequences with actual energy costs
and durations, all consistent fast identities and initial phases, shields,
possible source stage effects and own Disguise/Defense transitions. Seeing one
charge never removes unseen source alternatives. A charge at the return boundary
is included when the opponent could win/tie raw-Attack CMP. Affordable nonlethal
charges need not force throws; lethal fast pressure can stop a charge-free bank.

Bounds assume the **visible opponent stays in**. They ignore our fast damage to
the opponent and overinclude equipment/stat combinations, so they can overstate
danger. They do not bound an unrevealed pivot or predict human shield/catch rates.
The event records that condition. More than 128 turns or 20,000 explored states,
missing facts and unsupported effects return `unknown`, never partial safety.

## Acceptance and reproducibility

Every `survival` event saves the action/reason/target, all allowed attack damage
and HP intervals, every evaluated wait/finish bound, CMP assumption, state count
and unknown status. Dependency hashes bind source, CPM and engine; source caches
key actual numerical inputs. Teams, policies, order and move-use commitments stay
frozen through holdout/execution. All cells and traces remain saved.

Acceptance covers a repaired lethal bank and a separate conservative wrong read
that loses while banking wins, both with three living members initially; short
full-scheduler trajectories across durations 1–5/energy/phases/shields/chance
effects; all eight rulesets; level 51/Mega/Shadow/Disguise; exact toy stat extrema;
stage clamp order; actual Aura Wheel identity; hidden-input invariance; exhausted
forecasts; Python/CLI/cache/API agreement; both commitment modes; frozen holdout
and zero-error replay. These are controlled fixtures, not ladder observations.

Development base: main `0c375883a7661532c3f70e6b48dc5e4a2c570370`, reconciled
with existing PR #101. The final commit/tree and suite results are recorded on
that PR. No private logs, rosters or personal reports are committed. Next separate
capability: adaptive opponent countersearch and full-team contingent branches.
