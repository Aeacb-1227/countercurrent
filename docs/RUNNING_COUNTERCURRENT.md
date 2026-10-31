# Running Countercurrent

## Build around a Pokémon without JSON

In **Team lab**, choose **Build around a Pokémon** (the default), enter
`talonflame` or select another exact form, choose its attacks, then tap
**Find teammates**. The first card is included in the core and its selected moves
are locked by default. Position remains free unless you lock it. Use **Add another
core Pokémon** when you want to retain two or three members.

**Discover teams** starts without an anchor. **Review my team** requires all
three members and retains the original in the comparison. Collection entry is
under **My roster**, applied after the independent search.

The default **Automatic hypothetical sample** supplies four complete opponent
teams with exact source moves; you do not need to enter JSON. These are
reproducible, species-balanced samples of modelable source builds, **not the
current GBL meta**. They can contain poor competitive choices or forms with
unverified release/cup eligibility. Their value is a transparent starting
sensitivity test, not evidence of likely opponents or proven team strength.

Open **Advanced** to change search size, seeds, policies or use your own explicit
opponent scenarios. The report exposes every generated team/move, seed and
coverage census. Changing an anchor, collection or candidate pool does not
change the generated opponent sample at the same opponent seed.

After discovery, **Evaluate frozen policies on new scenarios** automatically
uses the next opponent seed while automatic mode is selected. Exact repeated
discovery teams are rejected even if renamed. Repeated clicks reproduce the
same evaluation; they do not search for a favorable test. No policy is selected
again or reordered by test outcomes. This remains synthetic sensitivity testing,
not independent human calibration.

## Start

For Android phones, use the [step-by-step Termux guide](ANDROID.md) and Android
launcher. A server running in a development workspace is not running on your phone.

Requirements: Python 3.12+ and a local checkout of this repository. The app uses
the standard library and bundled data; it needs no network connection.

```bash
python -m countercurrent
```

Visit `http://127.0.0.1:8765` on the same computer. Choose another port or
private data directory if needed:

```bash
python -m countercurrent --port 8766 --data-dir /your/private/countercurrent
```

The default private directory is `~/.local/share/countercurrent`. Battle records
and experimental cache cells stay there, outside Git. The server accepts only
loopback Host values and same-origin requests; API calls require its random
session token. There are no remote scripts, analytics, cloud uploads or automatic
training. Close the terminal with Ctrl+C to stop it. This is a local responsive
dashboard, not a native Android/iOS application or hosted service.

## Team Lab

Enter three exact source species/forms and their Fast and Charged Attacks.
Expand **Optional IVs** on a member to enter Attack, Defense and HP (0–15).
Leave all three blank to use the pinned source reference. Explicit IVs use the
highest allowed level at <=1500 CP / <=level 50, not an entered specimen level.
For a core member with IVs, also select **Lock moves**.
Selected defaults are hypothetical source choices, never automatically verified
equipped moves, legal current builds, or owned Pokémon. `Load fictional example`
fills a labeled software demonstration; it is not a recommended team.

Modes:

- **Review a submitted team:** retain the original, test one-move/second-slot
  changes and position edits. An explicit replacement pool also supplies full
  movesets for single-species replacements. `Keep exact slot` excludes all
  changes to that slot.
- **Build around a core:** anchor up to three species. Optionally lock their
  exact movesets and positions. Partially specified JSON moves are minimum
  requirements unless `lock_moves: true` explicitly locks the equipped slots.
- **Open discovery:** search a declared pool or every pinned source form, using
  no usage ranks, favorites, costs or personal roster inputs.

Opponent scenarios require complete explicit teams and exact moves. Label them
`hypothesis`, `adversarial` or `observed_complete_team`; the last requires a source
reference. A personal journal that reveals only one or two opponents does not
qualify as a complete observed scenario. Caller-selected weights are sensitivity
weights, not GBL population frequencies. Unknown moves never get filled from
PvPoke recommendations.

Named policies test shield preservation/protection, cheap/expensive throwing,
energy banking, first pivots, post-charge pivots and sacrifices. They are fixed
experimental hypotheses, not measured human action probabilities. The incoming
charge identity and opponent's selected throw intent are not made available to
shield/catch oracles. No oracle policy is accepted by this workflow.

Every candidate uses the same scenarios, policy matrix, seeds and both CMP tie
branches. Seed matching provides reproducibility; differing action histories can
consume random draws differently. A policy applies to the whole trajectory.
The six original policies retain first-surviving-slot forced replacements.
Two optional **Visible typing** policies instead choose a surviving member by
Fast Attack typed power per turn and choose charged moves using public shield
count and visible typing. They are deterministic reactive hypotheses, not a
lookahead optimizer. Both choices at a double KO are made before either new
member is revealed. See [exact rules and omissions](OBSERVABLE_POLICIES.md).
The finite battery does not span all meaningful human counterplay.

Results show per-policy and per-scenario utility bounds. A terminal experimental
win has utility 1, loss 0 and tie 0.5. Unsupported mechanics, event caps and turn
caps retain utility in [0,1]. They are never silently discarded, counted as ties,
or normalized out. These logical bounds are not statistical confidence intervals.

The display orders teams by the best tested own policy's worst tested opposing
policy lower bound, then its aggregate lower bound. This selects a policy on the
discovery battery; it is an optimistic selection step, not validated strength.
Paired edit deltas compare the original and modified team using **the same own
policy**, opponent, seed and CMP branch, averaging across the entire battery.
They are distinct from differences between separately selected best policies.

All results keep `eligible_for_strategic_ranking: false` until independent
mechanics, legality and human-calibration gates pass.

## Search coverage

For feedback-driven search, select **Optimize across multiple rounds** under
**Search process**. It works with review, open discovery and locked cores.
The candidate budget covers all rounds together; previous cells are cached.
The report includes search history and remains eligible for frozen-policy
evaluation on new scenarios. See [algorithm, budgets and limits](ADAPTIVE_SEARCH.md).

The October 4 source census includes 1,751 forms and 1,012,531 unique ordinary
one/two-charge loadouts. The new ordinary adapter can construct 54,404 reference
loadouts across 1,015 Pokedex species. It records 81 forms with no modelable
reference loadout, with reasons; some other forms have partial loadout exclusions.
Scored search now defaults to the pinned source `released` flag. That exclusion is the snapshot's boolean, cited on the ruleset manifest, and is not an independently verified live-game ban. See [source-declared release filter](RELEASE_LEGALITY.md).

Special state routes, Mega routes, extra charge slots, native stat-stage source
routes, invalid reference levels, and move-specific unsupported mechanics remain
explicit exceptions. Search does not pretend these are all weak or unobtainable.
The ordinary adapter uses published reference IVs at <=1500 CP and <=level 50;
exact IV anchors may be supplied. It does not search all IV spreads or substitute
the owner's specimens. Alternate forms of the same Pokedex species cannot occupy
multiple team slots.

If the full declared modeled team space fits the candidate budget, every moveset
and allowed order is enumerated. Larger spaces use a deterministic seeded sample:
uniform distinct Pokedex species draws, followed by uniform modelable source
loadouts inside each selected species group. This preserves eligibility for
unpopular species and does not call a bounded sample exhaustive or optimal.
The complete declared source/form/loadout census accompanies each search.

Review budgets use a seeded round-robin across edit kinds so positions alone do
not consume the budget. Explicit alternative teams can also be supplied. No
proposed edit modifies the submitted team or the private journal automatically.

## Reproducible CLI

Bundled examples are fictional; none contains owner data or empirical frequencies.

```bash
python -m countercurrent.experiments --request examples/review.json \
  --output /your/private/discovery.json
python -m countercurrent.experiments --request examples/core-search.json \
  --output /your/private/core-search.json
```

The default CLI cache is `~/.cache/countercurrent/experiments.sqlite3`.
Use `--db` to choose another cache. Completed cells commit independently, so an
interrupted run can reuse them. Each cache key includes source data, CPM data,
engine dependencies, exact builds/IVs, both policies, seed, CMP branch and turn
cap. Payload checksums reject accidental cache corruption. Checksums are integrity
checks, not signatures authenticating the source or an independent reviewer.

## Frozen-policy holdout

Export a discovery report, change the opponent scenarios to genuinely new cases
with distinct scenario IDs and distinct exact ordered opponent builds, then select **Evaluate frozen policies on new
scenarios**. Each team retains its discovery-selected policy. Test results remain
in discovery order; the holdout does not choose a new policy or reorder teams.

```bash
python -m countercurrent.validation --discovery /your/private/discovery.json \
  --request examples/holdout.json > /your/private/holdout.json
```

For actual evidence, attach this declaration to each scenario:

```json
{"evidence":{"date":"2026-10-10","battle_id":"unique-battle",
             "recording_id":"unique-recording","creator_id":"creator-id",
             "duplicate_group_ids":["known-reupload-family"]}}
```

The checker refuses renamed copies of exact discovery opponents and declared battle/recording/creator/duplicate-family overlaps
and requires test dates strictly later than all declared discovery dates. Missing
declarations remain reported missing, not authenticated by inference. New
hypothetical scenarios are sensitivity benchmarks only. Actual media hashes,
rights, independent reviews and transitive derivative audits remain the existing
private evidence/parity workflow's responsibility. Real-game calibration remains
unverified even if two simulators agree.

## Meta opponent log: complete opposing triples only

**Meta evidence is only the three observed opponent Pokémon** (lead, second
reported/revealed, third reported/revealed), plus source/battle identifier,
format, league, and provenance/reporting dates. There is no W/L, your lineup,
rating, shields, or personal performance in this dataset. If any opponent is
unseen, the battle is **excluded entirely** from the meta log; its known lead
must not contribute to meta frequencies. Do not guess unseen backlines or
moves. The second/third slots are the reporter's observation order, not
necessarily the opponent's intended safe swap/closer.

The separate **private personal journal** may still store your own played
team, result, rating and incomplete sightings for personal review. Those
details do not enter meta. When viewing `GET /api/meta-log?format_id=great-mega`,
Countercurrent projects only *complete* opponents from existing private
journal records, together with separately imported meta-only records.
Returns team/lead/species counts and sanitized opponent-only records, with
no outcomes. Private `GET /api/log` remains a personal-performance API only.

Optional explicit local import for other contributors:
`POST /api/meta-log-import` with `{"records":[...]}`, where each record
contains exactly:

```json
{"source":"volunteer-records","battle_id":"sample-0001",
 "reported_date":"2026-10-11","observed_date":"",
 "format_id":"great-mega","league":"great","source_kind":"crowdsourced",
 "opp_lead":"Quagsire","opp_second":"Magnezone","opp_third":"Altaria"}
```

Unknown actual battle date is blank (not falsely treated as observation date).
All three opponents are required, and unexpected fields such as `result`,
`our_team`, `elo_before` and `win_rate` cause a hard rejection. Imports
are locally deduplicated using `(source,battle_id)`, and stored under the
private data directory `opponents.meta.private.jsonl`. No external sharing,
network aggregation, third-party imports or automatic crowdsourced ingestion
is implemented yet. Counts describe volunteer samples, not a population
prior or reliable ladder frequency. Cross-uploader matching/duplicates
and source permission must be verified before claims of independent volume.

## Other workspaces

- **Trait Explorer:** source-only mechanical facets, near misses and
  fingerprint-bound paging. Moveset comparison preserves shared species traits.
- **Decision replay:** import the existing timeline JSON. Each decision shows
  only preceding reveals and timestamped state/energy estimates. It does not
  grade a decision using the final hidden team.
- **Human evidence:** import an evaluation request containing reviewed records,
  explicit permission, format/league/date/rating/source/role scope and `kind`.
  Existing shield, action and cast models evaluate strictly later complete-battle
  holdouts against baselines. Small samples abstain. Inputs are not persisted or
  used to silently train the experiment policies. The empty evidence example is
  an abstention demonstration, not fake human calibration.
- **Personal battle journal:** locally retain your lineup, W/L/T, rating and partial
  sightings only for your own review. The separate meta log projects only complete
  opposing three-Pokémon teams, never win/loss, your team or rating. Exports and
  backups require separate deletion. No roster is inferred from a played team.
- **Sources:** inspect pinned counts, hashes, published schedule boundaries and
  outstanding acceptance gates. The published rotation is not a live game query.

## Checks

```bash
python -m unittest discover -s tests -v
(cd research_engine && python -m unittest discover -p 'test_*.py' -v)
node --check countercurrent/web/app.js
node --test tests/dashboard.test.cjs
```

Core tests exercise the actual loopback HTTP API, async jobs, private journal,
CSRF/Host gates, facts/tradeoffs/replay routes, cache invalidation, bounded search,
exhaustive small pools and frozen-policy leakage controls. Browser UI access remained
blocked by a saved permission setting during development; visual rendering and click-through behavior remain
unchecked. JavaScript has passed syntax, static structure and automated job-state
checks. Physical Pixel/LineageOS testing has not been performed.


## Check your collection after discovery

In the phone browser, open **My roster**. Pick an exact form from the Pokémon
field and tap **Add owned form** for each Pokémon you own. If you already have
an exported Countercurrent roster, tap **Import saved roster** instead. Existing
files with exact specimen moves and IVs are supported; form-only entries do not
claim those details are known.

Complete a Team Lab comparison, then return to **My roster** and tap **Check
latest team results against my roster**. Teams stay in discovery order. Each
shows ownership and move gaps; exact requested IVs are matched only when your
specimen record supplies them. Matching moves/IVs does not certify level, CP,
cup legality, investment value, or the simulated reference build.

Tap **Export roster** before closing or refreshing the page, then import that
private file next time. The roster is currently session-only, not automatically
saved. **Remove** deletes a form and its specimen records from this session;
**Clear roster** clears the session. Previously exported files remain yours to
keep or delete. No roster information affects independent candidate generation.
