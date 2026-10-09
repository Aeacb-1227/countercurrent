# Matchup-aware IV scouting and private roster workflow

## Why this exists

The highest stat-product spread can be beaten in relevant conditions by a
different IV spread: +1 Fast Move damage (attack breakpoint), -1 incoming Fast
Move damage (bulkpoint), one more survived hit due to HP, or favorable CMP
against an opponent with lower Attack. Stat-product rank alone cannot guarantee
all these properties, especially the mirror.

The scanner examines **all 4,096 IV spreads** by default, subject to the user's
explicit IV-floor, CP cap, level cap and source level floor. It compares multiple
distinct opponent IV scenarios for the mirror **and** named nearby/meta species.

- `best_stat_product` — best product under CP cap.
- `max_attack` — highest underlying Attack and usually favorable mirror CMP.
- `max_defense`, `max_hp`, `max_bulk` — different relevant survival objectives.
- `published_reference` — pinned PvPoke reference spread, only if inside level floor.
- `explicit_opponent_iv` — exact supplied opponent IV spread.

These are **sensitivity scenarios**, not claims about opponent IV prevalence.
In Pokémon GO a CMP event requires both participants actually activating
charged moves on the same turn; a higher Attack stat does not mean a guaranteed
earlier charged move on all turns. Stat stages and Shadow damage bonuses don't
affect underlying CMP attack.

The dynamic finder compares each eligible focal spread against each scenario,
calculates ordinary, unboosted, unshielded *fast hit* damage using the existing
mechanics core, and tracks discontinuities relative to max stat product:

- `attack_breakpoint`: additional outgoing damage per Fast Move.
- `defense_bulkpoint`: reduced incoming damage per Fast Move.
- `outgoing_fast_count`: reduction in Fast Moves needed to deal opponent's HP.
- `survival_fast_count`: extra incoming Fast Moves survived with HP alone.
- `cmp_result_improvement`: change in conditional CMP outcome, including
  losses becoming ties or wins.

Objective winners and user-selected spreads are returned with percent of
stat-product maximum, CP, level, full Attack/Defense/HP, all discrete improvements,
and opponent IV profiles. **No made-up win percentages or match weights.**

### Example commands

```bash
# Mirror and additional nearby opponents, all 4096 spreads scanned.
python -m countercurrent.cli compare-ivs cramorant \
  --focal-fast PECK --opponent melmetal --opponent altaria --top 20

# Specify your specimen and a concrete opposing specimen's IVs.
python -m countercurrent.cli compare-ivs cramorant \
  --ivs 6/14/13 --opponent altaria --opponent-ivs altaria:15/15/15

# Explore alternative IV floors/maximum levels explicitly.
python -m countercurrent.cli compare-ivs cramorant \
  --min-ivs 10/10/10 --max-level 50
```

**Limits:** These are static individual hit breakpoints, NOT complete 3v3
battle simulations. The checker rejects special or non-damaging fast moves
instead of inventing their mechanics. It doesn't yet evaluate shield
strategies, stages, charged-move effects, CMP false ties, turn alignment,
energy, baiting, behavioral adaptation, win rates, IV distribution in a
real Elo band or recent live rule legality. Multi-scenario threshold value
must eventually be integrated into verified 3v3 outcomes.

## Private positive-ownership roster

No user inventory is committed to GitHub. Put your imported local roster
under `.countercurrent-private/` or `private_roster/`, both excluded from
version control. The old `GBL_OWNED_ROSTER_FLAGS_V2.csv` is supported.
Import retains only confirmed, exact-form ownership; unresolved forms remain
visible in the report and are not silently assigned to an arbitrary form.

```bash
python -m countercurrent.cli roster-import \
  --input GBL_OWNED_ROSTER_FLAGS_V2.csv \
  --output .countercurrent-private/roster.json
```

Update a Pokémon you have positively confirmed, separately specifying moves
you actually have and the evidence level:

```bash
python -m countercurrent.cli roster-set \
  --roster .countercurrent-private/roster.json \
  --species melmetal --ownership owned_confirmed \
  --build-status built_confirmed \
  --fast-move THUNDER_SHOCK --charged DOUBLE_IRON_BASH \
  --verification user_confirmed
```

```bash
python -m countercurrent.cli roster-verify \
  --roster .countercurrent-private/roster.json --species melmetal
```

Verification has **two distinct meanings**: an entered move can be compatible
with the pinned source learnset and tagged as legacy/Elite, while its real
possession on the user's account remains only as verified as the user-supplied
or reviewed evidence. A source move being Elite does NOT imply an Elite TM is
available, or that the player owns it. Resource budgets and acquisition
legality still require independent verification.

### Separate objective strategy from account readiness

An independent optimization engine must produce a candidate list in descending
*strategic value*, **without seeing the owner's inventory**. Feed it to:

```bash
python -m countercurrent.cli build-priorities \
  --roster .countercurrent-private/roster.json \
  --candidates independent_strategy_candidates.json
```

The candidate file is an ordered JSON list, for example:

```json
[
  {"species_id":"cramorant", "reason":"hypothetical strategy result 1"},
  {"species_id":"melmetal", "reason":"hypothetical strategy result 2"}
]
```

This example is **illustrative, not a recommended team**. The output preserves
the order and labels candidates as `already_built`,
`confirmed_build_opportunity`, `verify_existing_build_and_moves`,
`check_account_ownership_and_build_status`, or `explicitly_confirmed_absent`.
Unlisted means UNKNOWN, not unowned.

**The actual objective team evaluator is still under construction.**
Therefore the queue is a practical account-readiness overlay, not yet a
trustworthy autonomous "build these next" ranking. It avoids introducing
roster bias into candidate discovery.

## High-skill public footage without large files

To respect disk space and quality:
1. Prefer clear, unedited publicly viewable battle recordings with visible
   match state, full shields/switches/moves, and documented format/date.
2. Use **verifiable skill evidence**: official GO Battle League leaderboard,
   dated Elo visible in footage, or established high-level tournament results;
   follower count is not a skill metric.
3. Select strong play and annotate mistakes explicitly rather than assuming
   experts make perfect decisions.
4. Keep only **small observation JSONL records** with video URL, timestamp,
   provenance and review status. Do NOT store large video binaries in GitHub.
5. When independent validation is practical, hold out *entire uploaders/series*
   to prevent accidentally testing on replayed footage.
6. Respect publisher rights/platform terms and avoid unauthorized scraping;
   no fully automatic video processing pipeline is claimed yet.

The official [Pokémon GO leaderboard](https://pokemongo.com/en/leaderboard)
provides a time-stamped high-rating reference, not automatic proof that any
particular creator's video shows leaderboard play. PvPoke's
[Attack CMP Chart](https://pvpoke.com/attack-cmp-chart/) explains the
full-precision underlying Attack comparison. Footage *selection and annotation*
remain future implementation stages.
