# Explicit league and source eligibility

Choose battle scope with `ruleset_id`; free-text labels cannot substitute for rules.

| Ruleset | CP limit | Eligibility and automatic reference |
| --- | --- | --- |
| `ordinary_little_500_v1` | 500 | Has a source evolution and no prior evolution; source `cp500` reference |
| `ordinary_great_1500_v1` | 1500 | Source `cp1500` reference |
| `ordinary_ultra_2500_v1` | 2500 | Source `cp2500` reference |
| `ordinary_master_uncapped_v1` | None (`null`) | 15/15/15 at level 50 and level 51 profiles; one boosted buddy per team |

Missing `cp_cap` uses the selected ruleset. A supplied contradictory cap or league label fails. Exact IV/level builds preserve their stats and may reach level 51; only one member may be above level 50. Automatic capped builds retain the pinned source reference, not an inferred owner specimen or exhaustive IV optimum. Little Cup source-family metadata is an eligibility filter, not independently verified specimen/evolution history.

Released-only is the default; explicit `source_all` retains unrestricted source research. Mega labels, third charged slots, Premier/Classic rules and unimplemented special cups remain rejected. Mimikyu, Cramorant and Morpeko have reviewed state adapters; other special forms remain unresolved. Search, review, guided opponents, saved runs, frozen evaluation, charge subsets and execution sensitivity preserve the selected ruleset. Cache keys include it.

Examples:

```bash
python -m countercurrent.run_search --anchor bronzor --ruleset-id ordinary_little_500_v1 --output-dir /tmp/little-core
python -m countercurrent.run_search --anchor giratina_altered --ruleset-id ordinary_ultra_2500_v1 --output-dir /tmp/ultra-core
python -m countercurrent.run_search --anchor garchomp --ruleset-id ordinary_master_uncapped_v1 --output-dir /tmp/master-core
```

These automatic opponents are synthetic. For preparation with explicitly declared Little Cup probes, use `examples/little-cup-preparation.json`. Live availability, special-move acquisition, independent mechanics parity and human population calibration remain separate evidence gates.
