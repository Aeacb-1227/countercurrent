# Find unusual typings and source loadouts

This cheap query compares every pinned catalog entry before any battles. It
answers how many distinct Pokédex species share a typing or can select an exact
Fast Attack and one/two Charged Attacks. It does not measure observed usage,
team performance, unfamiliarity to players or current eligibility.

```bash
python -m countercurrent.source_distinctiveness
python -m countercurrent.source_distinctiveness --species electrode_hisuian
python -m countercurrent.source_distinctiveness --species ledian --fast ROLLOUT --charged ACROBATICS --charged DYNAMIC_PUNCH --include-peer-ids
```

The first command returns the complete typing census, including source entries
flagged unreleased. A form query returns every declared single/two-charge
loadout, or the exact attacks selected explicitly. Counts always cover the
whole comparison scope; add `--include-peer-ids` to inspect every matching form.
Queries selecting more than 200 loadouts fail with guidance to specify attacks
rather than silently omit results. This matters for Smeargle's enormous pools.

Each row reports two comparison scopes: `all_source` and
`source_released_nonmega`. The latter follows third-party release/mega flags,
without certifying availability or format legality. Both show distinct
Pokédex counts and form counts: ordinary/Shadow/costume copies of one species
do not inflate the distinct-species count. Regional forms retain their actual
typing and attacks, so an exact form ID still matters. Evolutionary relatives
with different Pokédex numbers count separately. Counts describe overlap,
not a strategic ranking. The optimizer's eligibility is unchanged.

Form details include ordinary defensive multipliers, Elite/legacy access
flags per loadout, nonordinary moves and special/dynamic mechanics disclosures.
Extra state-dependent charged attacks are listed separately, rather than
inventing an ordinary selectable slot. Numeric defensive multipliers are
existing engine calculations; independent game parity remains unfinished.

## Assistant workflow

1. Query the typing census or an exact candidate's loadouts. Use
   [trait searches](TRAIT_TAXONOMY.md) for concrete cadence, coverage, resistances
   and stage effects. Inspect source/format/move-access assumptions.
2. Once the user selects a candidate or unusual loadout to investigate, run an
   anchored search with free partners and order. Preserve exact attacks only
   when requested. Keep global discovery roster-blind and source-wide.
3. Read the saved summary first. Report tested teams and weak scenarios, then
   test promising changes or a separately frozen holdout. A poor sampled team
   does not eliminate a species or any untested partner/loadout combination.

The ready-to-run Ledian example locks Rollout/Acrobatics/Dynamic Punch and
leaves partners and order free:

```bash
python -m countercurrent.run_search --request examples/agent-unusual-loadout.json --budget broad --output-dir /tmp/countercurrent-ledian-001 --top 5
```

It reuses the existing **six hypothetical/adversarial research teams**, not a
current observed meta. It demonstrates the workflow, not a recommendation to
build Ledian or proof of its ladder viability. The exact pinned catalog query
finds only Ledian's ordinary/Shadow forms sharing this three-attack combination;
that fact alone says nothing about whether another loadout or species performs
better. Keep every evaluated result saved and disclose remaining coverage.

Python callers use
`countercurrent.source_distinctiveness.source_distinctiveness(catalog, ...)`.
Returned hashes and source timestamps bind comparisons to the pinned catalog.
