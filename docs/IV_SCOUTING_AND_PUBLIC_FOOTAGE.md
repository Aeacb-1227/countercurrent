# Matchup-aware IV scouting and high-skill video research

Shadow status now defaults to each exact source form's `shadow` tag in static
and all-IV comparisons. CLI `--shadow` / `--no-shadow` and `--opponent-shadow` /
`--no-opponent-shadow` are explicit hypothetical overrides; omitted flags infer
each opponent form independently. Outputs disclose the effective flags and
whether each came from source metadata or an override. This fixes issue #80's
missing default multipliers; CP/Attack/Defense/HP statistics and CMP are not
artificially multiplied, and independent game parity remains unverified.

## IV tradeoffs

In Pokémon GO PvP, highest stat product is not always the right IV spread.
A higher Attack spread can reach a Fast Move damage breakpoint or win a CMP
tie; higher Defense can avoid one point of incoming Fast Move damage; and an
extra integer HP point can survive another hit. The right decision depends
on named opponents, their unknown IV distributions and actual turn/energy
state.

The `compare-ivs` command enumerates all feasible focal spreads, rather
than restricting to the top stat-product rankings. It calculates ordinary
static damage against the mirror and selected rival species over several
source-derived IV *scenarios*:

- highest stat product;
- highest actual Attack (a useful CMP stress case);
- highest Defense;
- highest HP;
- best Defense*HP;
- a source-provided reference spread if inside the source level floor;
- a custom exact opponent IV spread when supplied.

Each selected focal IV profile includes:
- CP, level, true floating-point Attack and Defense, integer HP;
- stat-product rank and percentage of rank-1 product;
- +1 or more ordinary Fast Move damage breakpoints;
- 1 or more avoided damage bulkpoints;
- pure-Fast-Move hit-count and HP survival thresholds;
- CMP changes (higher **underlying Attack** in a *true* simultaneous charged-attack tie);
- individual matchup metrics for every specified opponent IV scenario,
  compared to the rank-1 stat-product baseline.

Primary max-stat-product, max-Attack, max-Defense, max-HP and max-bulk
candidates **always appear** even with a small display limit, as do
explicitly requested owned IVs.

```bash
python -m countercurrent.cli compare-ivs cramorant \
  --focal-fast PECK --opponent melmetal --opponent altaria --top 20

python -m countercurrent.cli compare-ivs cramorant \
  --ivs 6/14/13 --opponent altaria --opponent-ivs altaria:15/15/15
```

All 4,096 ordinary IV combinations are enumerated by default, subject to
chosen IV floor, level range and CP cap. Source-specific forms and Shadow
attack/defense effects can be explicitly flagged; this is not a released or
legality certification.

**Boundaries:** These are static, zero-stage, unshielded, no-energy,
ordinary-fast-hit comparisons. Full battles require charged moves, turn
resolution, shields, dynamic forms, species-specific abilities, opponent
decisions and multiple moves. The current engine does **not** claim that
any stat or CMP point automatically wins a fight, nor that a reference IV
profile is the modal opponent distribution.

PvPoke has independent descriptions of [CMP using full Attack
precision](https://pvpoke.com/attack-cmp-chart/) and
[breakpoints/bulkpoints](https://pvpoke.com/).

## Separate unranked candidate inspection from personal roster

The currently deployed private roster workflow already lives in:
- `countercurrent/roster.py`
- `countercurrent/private_cli.py`
- `countercurrent/build_priorities.py`
- `docs/ROSTER_AND_BUILD_PRIORITIES.md`

Import your prior ownership CSV without claiming all builds are completed:

```bash
python -m countercurrent.private_cli roster-import \
  --input GBL_OWNED_ROSTER_FLAGS_V2.csv \
  --output ~/countercurrent-private/roster.private.json
```

Add the moves and IVs of any particular specimen **only when verified**:

```bash
python -m countercurrent.private_cli roster-add-specimen \
  --roster ~/countercurrent-private/roster.private.json \
  --species melmetal --id my-melmetal-1 --fast THUNDER_SHOCK \
  --charged DOUBLE_IRON_BASH --evidence user_confirmed \
  --built yes --output ~/countercurrent-private/roster-v2.private.json
```

Then audit source Elite/legacy flags with:

```bash
python -m countercurrent.private_cli roster-audit \
  --roster ~/countercurrent-private/roster-v2.private.json
```

Roster information is downstream of roster-blind research, never the
initial candidate search filter. **There is currently no strategic ranking
system.** An unlisted species means ownership unknown, not absent; a source
Elite move flag does not mean the owner already has it or an Elite TM.

The `build-gaps` command now processes **unranked** inspection candidates
in alphabetical order. It labels move and ownership readiness only,
**rejects any supplied strategic rank or score**, and does not recommend
what to build or spend resources on. Actual priorities must wait for
independently validated whole-team strategy evaluation.

## High-skill public videos without storing giant files

The main branch already provides URL-only evidence records, avoiding video
downloads or large GitHub assets:

```bash
python -m countercurrent.private_cli vault-add-reference \
  --vault ~/countercurrent-private/evidence \
  --url https://example.org/authorized-video \
  --provenance human_gbl
```

The evidence-selection standard:
1. Prefer recordings with demonstrably high-skill play: dated official
   leaderboard/rating evidence or verified high-level tournament performance,
   *not* subscriber count or entertainment popularity.
2. Require sufficient visible turns, charged attacks, switch and shield
   actions to reconstruct a legal state. Avoid compilations that hide the
   setup to a bait or the consequence of a switch.
3. Annotate mistakes **even in exceptional players**; never label all
   expert decisions automatically optimal.
4. Preserve source URL, recording time offset, game date, exact format,
   known rating/provenance, uncertainties and review status in tiny local
   event JSONL; don't retain full videos by default.
5. Respect platform rights and creator permissions; public viewability
   does not grant unrestricted download, scraping, redistribution or training.
6. Split evaluation across distinct creators/events where possible to
   avoid one uploader's repeated pattern masquerading as universal behavior.
7. Reconcile the high-Elo/tournament sample against real blind GBL
   meta sources before assuming it represents all ranks.

The [official GO Battle League leaderboard](https://pokemongo.com/en/leaderboard)
can corroborate a player's high rating for a specific date; it is not by
itself evidence about which recorded game the player performed or its
opponent's decisions.

**No automatic video annotation, external footage scraper, or accurate
behavioral prediction has been claimed as completed.** Current automated
analysis works on verified input events, not on arbitrary livestream video.
