# Explicit league and source eligibility

Choose battle scope with `ruleset_id`; free-text labels cannot substitute for rules.

| Ruleset | CP limit | Eligibility and automatic reference |
| --- | --- | --- |
| `ordinary_little_500_v1` | 500 | Has a source evolution and no prior evolution; source `cp500` reference |
| `ordinary_great_1500_v1` | 1500 | Source `cp1500` reference |
| `ordinary_ultra_2500_v1` | 2500 | Source `cp2500` reference |
| `ordinary_master_uncapped_v1` | None (`null`) | 15/15/15 at level 50 and level 51 profiles; one boosted buddy per team |
| `mega_great_1500_v1` | 1500 | Ordinary Mega forms permitted; at most one Mega per team |
| `mega_ultra_2500_v1` | 2500 | Ordinary Mega forms permitted; at most one Mega per team |
| `mega_master_uncapped_v1` | None (`null`) | Ordinary Mega forms permitted; at most one Mega per team, one boosted buddy |
| `mega_halloween_1500_v1` | 1500 | Ordinary Mega forms permitted; at most one Mega per team; Bug, Poison, Ghost, Dark, Fairy types only |
| `mountain_great_1500_v1` | 1500 | At least one Ground, Ice, Rock, or Steel type; no Megas or additional species bans in the December 2026 edition |

Missing `cp_cap` uses the selected ruleset. A supplied contradictory cap or league label fails. Exact IV/level builds preserve their stats and may reach level 51; only one member may be above level 50. Automatic capped builds retain the pinned source reference, not an inferred owner specimen or exhaustive IV optimum. Little Cup source-family metadata is an eligibility filter, not independently verified specimen/evolution history.

Released-only is the default; explicit `source_all` retains unrestricted source research. The decision reads the pinned PvPoke `released` boolean and cites that snapshot on `ruleset.release_manifest`. See [source-declared release filter](RELEASE_LEGALITY.md). Mega labels are permitted only when they match an explicit Mega ruleset. Ordinary rulesets still reject Mega forms; Mega Halloween checks allowed types for both teams, not just the user's team. Source-declared Mega+ third Charged Attack slots use the Mega model in an explicit Mega ruleset. The native API rejects Premier, Classic, and LAIC labels with unsupported cup rules. The exhaustive cup CLI reads the bundled LAIC rules. See [Mega format support](MEGA_FORMAT_SUPPORT.md). Mimikyu, Cramorant, Morpeko, Aegislash and Minior have modeled state adapters. Search, review, guided opponents, saved runs, frozen evaluation, charge subsets and execution sensitivity preserve the selected ruleset. Cache keys include it.

Examples:

```bash
python -m countercurrent.run_search --anchor bronzor --ruleset-id ordinary_little_500_v1 --output-dir /tmp/little-core
python -m countercurrent.run_search --anchor giratina_altered --ruleset-id ordinary_ultra_2500_v1 --output-dir /tmp/ultra-core
python -m countercurrent.run_search --anchor garchomp --ruleset-id ordinary_master_uncapped_v1 --output-dir /tmp/master-core
python -m countercurrent.run_search --request examples/mega-halloween.json --output-dir /tmp/mega-halloween-research
```

These automatic opponents are synthetic. For preparation with explicitly declared Little Cup probes, use `examples/little-cup-preparation.json`. Live availability, special-move acquisition, independent mechanics parity and human population calibration remain separate evidence gates.


For the December 8–15 Mountain Cup rotation, use
`--season daydream-destinations --ruleset-id mountain_great_1500_v1` with
an anchored headless run. For saved requests, set `format_id` to
`mountain-cup` and `ruleset_id` to `mountain_great_1500_v1`. The dashboard
also offers Mountain Cup in its league selector. Start it with
`python -m countercurrent --season daydream-destinations` to load the same
seasonal moves and species data as the headless run.
[Official season and cup rules](https://pokemongo.com/news/go-battle-league-daydream-destinations)
