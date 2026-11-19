# Great League wave1 attempt — failed before search

The exact requested command exited with code 1 before any simulated battles. No top-team scores, off-meta findings, or winning moveset comparisons were produced. No results have been inferred.

Source: `cursor/laic-meta-prediction-e0b0` at `7308a06408b5f72b46b6d41786aabe7ef9580dfa`.
Output branch: `codex/gl-search-wave1-20261119`.
The preflight was saved remotely in commit `8ab162835b556dbcf0a2d90a6335170fc026488e` before execution.

## Exact command and output

```text
$ python3 -m countercurrent.run_search --request examples/agent-open.json --budget broad --top 10 --output-dir out/wave1 --db out/cells.sqlite3
Search failed: Private battle records must stay outside the Git repository. Any completed discovery files remain in the output directory.
Exit code: 1
Standard output bytes: 0
```

The runner calls `_private_path(Path(args.output_dir) / "request.json")` before creating the output directory, opening `ExperimentCache`, or running the engine. `_private_path` rejects paths underneath the source root, including the requested `out/wave1` path. The requested `out/cells.sqlite3` cache path uses the same guard. This is a runtime validation error in the requested revision, not a permission prompt or an interruption.

Progress: **0 / 47,629,200,384 planned cells (0%)**. No throughput or ETA is available because execution stopped during path validation. `out/wave1`, `out/cells.sqlite3`, and a search result report do not exist.

## Native workload, calculated before execution

These are planning outputs, not completed evaluation counts. See `preflight.stdout.txt`, `preflight.json`, and the reproducible read-only `preflight.py`.

| Quantity | Native planned value |
| --- | ---: |
| Available modelable form/stat trios | 1,398,777,211 |
| Sampled trios in this command | 5 |
| Modelable forms in the source pool | 2,035 |
| Forms represented by the sample | 15 |
| Moveset tuples before order | 80,048 |
| Moveset and order configurations | 480,288 |
| Base opponent scenarios | 2,137 |
| Opponents after niche-moveset expansion | 8,264 |
| Own policies | 1 |
| Opponent policies | 3 |
| Chance seeds | 2 |
| CMP branches | 2 |
| Cells per ordered configuration | 99,168 |
| Planned cell-visit upper bound | 47,629,200,384 |

Formula: 480,288 × 8,264 × 1 × 3 × 2 × 2 = 47,629,200,384.

This command does **not** search every released Great League team. `budget_request` selects at most five distinct trios for the weighted example. The sampler uses the full source pool without a popularity exclusion, but does not exhaust that pool. Ranked exact forms keep the pinned recommendation plus movesets passing the native 10% simulation-use cutoff. Unranked forms retain all modelable kits. `best_combo` also enables conservative pruning, so the exact executed cell count would only be known after completion. `--top 10` changes report display; it does not increase the candidate-trio count or make this a global top-ten search.

| Sampled trio (unscored; not a recommendation) | Moveset tuples | Ordered configurations |
| --- | ---: | ---: |
| aurorus / shelmet_shadow / swinub | 15,120 | 90,720 |
| frogadier_purified / grubbin / mareep | 4,800 | 28,800 |
| giratina_altered_shadow / scizor_purified / tyrantrum_purified | 50,400 | 302,400 |
| infernape / wooper_shadow / xurkitree | 8,000 | 48,000 |
| pidgeotto / shieldon / vanillish | 1,728 | 10,368 |

## Saved state and restart requirements

Committed files preserve the original request, effective broad-budget request, native workload plan, dependency hashes, capability output, read-only audit script, checkout provenance, and exact failed-command stdout/stderr/status. No database was created, so there is no cache to compress, split, or restore. This is a reproducible failed attempt, not a resumable partially completed battle run.

A future attempt must use output and database paths outside the repository, or a separately authorized code change to the path guard. An example with only the output/cache locations changed is below. It has **not** been executed and would still sample the same five trios, rather than enumerate every Great League team:

```bash
python3 -m countercurrent.run_search --request examples/agent-open.json --budget broad --top 10 --output-dir ../countercurrent-wave1-output --db ../countercurrent-wave1-cells.sqlite3
```

The search logic, settings, pruning, weighted opponent battery, and source data were not edited. Achieving exhaustive team coverage would require a separate change to search settings/logic and cannot be claimed for this invocation.

## Access and interpretation caveats

Terminal HTTPS cloning failed because Git had no private-repository credentials. The authenticated GitHub connection supplied the exact Git commit/tree objects and a shallow sparse checkout. Every materialized source blob was hash-verified against the requested tree; details are in `checkout-provenance.json`. Two large classification tables (`data/classification/great/moveset_roles.csv` and `data/classification/laic/moveset_roles.csv`) could not be downloaded through the connector and were excluded from the sparse working tree. The runner/planner does not read those tables, and they are absent from its dependency fingerprint. They remain present in the GitHub source tree and output branch. All runner code and requested input data were materialized unchanged.

Source-release flags do not prove current in-game legality or historical obtainability, and simulation scores would be experimental battery utilities rather than validated ladder win rates. Since this attempt produced no scores, an off-meta list or a claim that any optimized moveset beats a PvPoke recommendation is unavailable.
