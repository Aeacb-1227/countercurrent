# Open Great League exhaustive search preflight

The 1,500 CP open Great League search has 85,775 retained candidate movesets
after removing 10,127 dominated movesets. The panel covers 2,037 forms with
4,062 opponent movesets. Of those forms, 2,025 contribute two movesets and 12
contribute one. Scoring each candidate against every panel moveset at 0–0,
1–1, and 2–2 shields requires **1,045,254,150 duels** before team scoring.
[Cup rules](../data/cups/open-great-league.json) · [Search model](EXHAUSTIVE_SEARCH.md)

The preflight uses the November 24 Game Master (`d8e690f82c24d4037…`) and the
two-moveset opponent panel in `841d774`. It enumerates the real moveset pool
and panel, using the 0/0/0 spread to establish whether any spread fits the
cap. IV optimization does not affect panel selection. The five entries
excluded for form changes are Aegislash (Shield), Cramorant, Mimikyu, Minior
(Core), and Morpeko (Full Belly). Six checked-in opponent teams match the cup's
format, and all their names resolved. [Pinned data review](SOURCE_REVIEW_2026-11-25.md)

## Runtime estimate

The same 24 candidate–opponent moveset pairs were used for each shield
setting. The candidate and panel movesets were drawn uniformly from their
respective lists with Python's `Random(20261201)`. Both sides used the full
search's best-stat-product IVs. The measurement used process CPU time on
Python 3.12.14. All 72 sampled duels completed.

| Shields | Mean CPU time | Median CPU time | Highest CPU time |
| --- | ---: | ---: | ---: |
| 0–0 | 1.073 ms | 0.756 ms | 3.525 ms |
| 1–1 | 5.943 ms | 3.190 ms | 23.652 ms |
| 2–2 | 18.643 ms | 5.322 ms | 99.780 ms |

Extrapolating the sample means gives about 103 CPU-days of duels, or about
52 days with two fully occupied cores. This is a small-sample estimate with
wide variation across matchups. It excludes IV preparation, SQLite overhead,
and team construction. The full ranking and top-team moves and IVs remain
pending. Completed scores combine shield duels with a modeled team score,
and do not give ladder win rates. [Team scoring assumptions](GROUNDED_AND_MODELED.md)

## Run and resume

The task workspace run stopped after committing ten complete loadouts.
SQLite's integrity check passed. A full run needs a dedicated machine. The
runtime estimate and saved scores were for the earlier expected-stage model.
The current model can run eight trajectories per matchup with a chance
effect. Use a fresh output directory with the current engine.
The per-loadout checkpoints and run log are in
`build/open-great-exhaustive` in the original workspace.

```bash
python -m countercurrent.exhaustive_search \
  --cup data/cups/open-great-league.json \
  --output-dir build/open-great-exhaustive \
  --workers 2
```

The search commits each complete moveset's shield scenarios to `scores.sqlite` in
the output directory. To resume, rerun against the same directory with the
same engine and inputs. Across environments, the Git commit restores the code
and inputs, and the local SQLite file is needed to restore scoring progress.
The search writes `report.json` and `summary.md` after scoring and team
construction complete.
