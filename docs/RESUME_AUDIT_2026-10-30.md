# October 30 audit and next implementation sequence

**Archived checkpoint.** Its merge/next-step sequence is superseded by
[CURRENT_PLAN](CURRENT_PLAN.md). #96 and later survival/history work have shipped;
retain this document as evidence of the October 30 review, not an instruction
to redo those changes or use its dated meta observations as current ladder data.

This checkpoint resumes existing implementation before adding a new opponent
policy. The forecast date is October 31, 2026. It is not a claim that mechanics,
human prediction or competitive ranking acceptance gates have passed.

## Reviewed implementation

- Main snapshot: `8ee10f3c62eace176be1f239b5cb9efb355999f1`; all 303
  tracked files were checked against the remote Git blob identities. The fresh
  local baseline passed 691 core, 196 research and 19 frontend tests, JavaScript
  syntax, and the bundled offline workflows.
- Existing open PR [#96](https://github.com/Aeacb-1227/countercurrent/pull/96),
  reviewed at `f02e1bd1c99b283e34576c84978adad29b59dfa4`, already implements
  source-declared Mega extra attacks and Mega Levels. Its eight dedicated
  Mega tests passed before this repair. It is an unfinished integration path;
  rebuilding that capability separately would duplicate work.
- Main has capped-Mega reference scaling hypotheses and multiple Mega formats.
  PR #96 retains an older, stricter over-cap refusal and narrower ruleset
  interface. Reconcile both deliberately before merging; do not replace main's
  supported routes with older files wholesale.
- [#99](https://github.com/Aeacb-1227/countercurrent/issues/99) tracks a source
  update including `chandelure_mega` and `OMINOUS_WIND_PLUS`. The pinned source
  and source-review acceptance must be handled separately from mechanics code.

Existing completed pieces include shared search/review execution, static charged
move commitments, frozen checks, execution sensitivity, dated opponent-ensemble
preparation, ready-specimen search and durable jobs/workspace state. The review
does not reclassify those as missing features.

## Reproduced Mega strategy defect and repair

PR #96's battle adapter provides Mega Greninja with Aerial Ace, Hydro Cannon
and automatic Surf+. Strategy enumeration still used only the two manually
equipped ordinary attacks. This caused three connected defects:

1. A two-charge Mega plus two two-charge ordinary partners produced 27
   commitments instead of the actual 63; Surf+-only and other mixed subsets
   were missing. Optimizer and benchmark workload estimates inherited the error.
2. An explicit ordinary-only mask equal to the equipment tuple was treated as
   unrestricted, silently allowing Surf+ despite the requested restriction.
3. Discovery and execution replay disagreed about the same saved full mask.
   Their cache key could omit a restriction that execution nevertheless applied.
   A mirror fixture changed from a simultaneous faint to a loss when Surf+
   disappeared from one side; warm caches could conceal the discrepancy.

The repair resolves available attacks through the existing battle adapter, then
uses that same complete move set in joint search, standalone comparison,
allowlist validation, frozen replay and execution cache keys. Ordinary equipment
remains distinct from the derived `battle_charged_moves` report field. Mega
formats budget up to 63 masks per team; ordinary two-charge teams retain 27.

Six regressions failed on the previous PR head and pass with the repair. They
cover complete subset enumeration, explicit exclusion, third-attack commitments,
fresh/cached zero-error replay, pre-battle workload refusal, standalone/joint
agreement and an exhaustive six-order optimizer fixture. The final code passed
696 core, 196 research and 19 frontend tests (911 total), JavaScript syntax and
the bundled offline workflows on Python 3.12/Linux. An existing unsupported-move
fixture still returns unscored [0, 1] bounds; resolving strategy inventory must
not turn that unknown into a fabricated battle result. Independent real-game
parity and physical Android acceptance remain open.

## New public meta evidence and October 31 forecast

The [Pokemapi opponent-party feed](https://pokemongo-get.com/taimanparty/) was
retrieved with season parameter 29, Mega Halloween league parameter 63 and the
real-time report view. It yielded 50 complete reported opposing triples.
The site's specification says these are opponents, not submitters' own teams.

| Form group | Appearances in 50 reports | Leads |
| --- | ---: | ---: |
| Forretress, regular and Shadow | 21 | 10 |
| Nidoqueen, regular and Shadow | 15 | 4 |
| Mimikyu | 11 | 1 |
| Clodsire | 10 | 0 |
| Greninja, regular and Shadow | 10 | 5 |
| Araquanid | 6 | 1 |
| Crobat, regular and Shadow | 6 | 4 |

Actual battle timestamps, stable battle identities, exact opponent ratings and
attacks are unavailable. Reporter rank is not opponent Elo. Two line structures
overlap the prior 50-report snapshot; that does not prove that the other 48
are distinct new battles. Voluntary submissions and complete-reveal selection
prevent treating these counts as population probabilities or a dated holdout.
Retain them as a separate uncertainty/stress battery, not authenticated training
for human decisions. Logs of Pokémon triples contain no catch/throw labels.

The [creator index](https://www.gopvphub.com/videos) currently highlights
Gust Crobat, Shadow Houndoom and Mega Greninja. These are potential exposure
signals; titles do not establish opposing teams or usage frequencies. Editorial
team lists and simulator rankings are likewise separate from battle samples.

[Mega Chandelure debuts October 31, 2–5 p.m. local time](https://pokemongo.com/news/chandelure-super-mega-raid-day-2026),
with the additional Ominous Wind+ attack and Mega-Level-dependent power.
The debut justifies a forecast scenario, not an assumption of competitive
strength or common usage. An exploratory PvPoke comparison enumerated 350
loadout/level profiles across Mega/regular/Shadow Chandelure and Houndoom,
against 20 declared relevant opponents, 0/1/2 equal shields and both bait
settings: 42,000 isolated cells. Mega extra attacks were explicitly equipped
on both sides. Random buffs were disabled; source reference IVs and capped
reference levels are assumptions, not independently verified live scaling.

The best average Mega Chandelure kit in this finite check used Incinerate,
Energy Ball, Shadow Ball and automatic Ominous Wind+. At Mega Level 3 its
one-shield starts beat both Forretress forms and Tinkaton, but lost to Mimikyu,
both Nidoqueen forms, ordinary/Shadow/Mega Greninja, Morpeko, Azumarill and
Mega Sableye under both tested bait settings. Several other matchups were
bait-sensitive. Astonish variants narrowly flipped Mimikyu; none of the 40
Mega Level 3 kits beat regular Nidoqueen, Greninja, Morpeko, Azumarill or Mega
Sableye in these one-shield checks. This supports a niche test candidate, not a confirmed meta
staple or a reason to overhaul a team. No full-team or human win-rate inference
is made. The new source remains unpromoted in this patch.

## Resume the existing decision layer next

The requested catch anticipation belongs to the original core scope of
[#33](https://github.com/Aeacb-1227/countercurrent/issues/33),
[#79](https://github.com/Aeacb-1227/countercurrent/issues/79) and
[#83](https://github.com/Aeacb-1227/countercurrent/issues/83).

`decision_timeline.py` already preserves what was revealed before a decision.
`action_model.py` already has supported, scoped throw/hold and switch/stay
baselines, and separate shield/cast/backline evidence exists. These components
are not wired into the 3v3 decision loop. `PolicyView` currently lacks opponent
HP history, remaining/fainted members and switch-cooldown beliefs. Its coverage
banker explicitly does not predict catches. The research `switch="catch"`
policy reads the selected opposing throw and is correctly gated as an oracle;
it must not be reused as a human predictor.

Recommended sequence:

1. Complete PR #96's software integration and the reviewed source delta. Start
   independent timing/stat checks required for the advertised Mega routes.
   Preserve main's existing supported formats and disclose scaling assumptions;
   continue the public-information work while independent evidence is gathered.
2. Extend the existing versioned observation/history boundary with positively
   revealed member identities, HP observations/ranges, faint/re-entry events,
   switch availability and estimated energy ranges. Keep original hidden team
   array slots, exact opponent energy, unseen moves, queued choices and future
   outcomes out of policy inputs. A historical observation is not automatically
   the current state.
3. Add a bounded endgame decision evaluator on that view. For two remaining
   opponents, one healthy and one low-HP, represent healthy entry followed by
   a sacrifice/catch as one possible legal response. Compare throwing now,
   waiting a fast move, farming, cheap clearing and retaining a stronger move.
   Account for dying, energy capping and letting the opponent reach an attack.
   A locked switch timer or fainted catcher removes that branch. Do not hardcode
   "low-HP bench means always wait" or invent a catch probability.
4. Connect the evaluator to the existing full-team scorer, then compare teams,
   moves, lead order and policy parameters jointly against frozen complete
   batteries. Keep one selected policy across each battery while allowing it to
   react to its current public history. Add opponent counterplay hypotheses and
   report performance lost when timing/beliefs are wrong.
5. Calibrate "most likely" only with reviewed decision windows and independent
   chronological/source-separated evidence. Before that, expose conditional
   tactical risks and declared opponent hypotheses. A fresh crawl or synthetic
   suite does not supply behavioral calibration.

Acceptance fixtures must include the low-HP catch example, no-legal-switch and
already-fainted negative controls, an immediate lethal race where waiting is
wrong, energy-cap pressure, simultaneous forced replacements, and post-charge
swap windows. Identical observable histories must produce identical predictions
when hidden energy/equipment/input intentions change. Later reveals must never
alter earlier decisions. Then verify full-team paired outcomes and frozen
replay before using the policy to claim a strategic improvement.

This patch repairs an existing integration defect and records the next work;
it does not claim that catch anticipation or a calibrated human model has been
implemented.
