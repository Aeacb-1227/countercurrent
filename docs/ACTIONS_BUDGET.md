# GitHub Actions budget (GitHub Free, private repository)

The owner does not pay for GitHub. Every workflow must fit inside the free
allowance. Read this before adding a trigger, job, matrix entry or schedule.

## The allowance

GitHub Free includes **$12 of Actions compute a month** for private
repositories. It resets at **00:00 UTC on the 1st** of each month. With no
payment method on file, jobs stop when it runs out. The error says "recent
account payments have failed or your spending limit needs to be increased";
on this account that means the allowance is used up. Nothing is ever billed.

| Runner | Rate | Minutes for $12 |
| --- | --- | --- |
| `ubuntu-slim` (1 vCPU, 15-minute job limit) | $0.002/min | 6,000 |
| `ubuntu-latest` (2 vCPU) | $0.006/min | 2,000 |

Each job is billed in whole minutes, rounded up. Below, "std-min" means
`ubuntu-latest`-equivalent minutes (cost ÷ $0.006). The target is at most
**1,500 std-min ($9)** in a worst-case month.

Sources: [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions),
[billing cycles](https://docs.github.com/en/billing/concepts/billing-cycles),
[runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

## What happened in November 2026

Job timings from the Actions API show about 2,000 std-min of real runs between
November 1 and 6. From November 6 on, almost every job failed within
seconds without starting. Real use was Tests 1,444, Battle form coverage 274,
Exact moveset atlas 192, and other workflows about 90.

The November events were: Tests 312 pushes to non-main branches, 152
pull-request runs and 27 main pushes; coverage 140 runs (each an 8-job
matrix); atlas 143 runs (2 jobs); the monitor 8 times a day.

## November 25 audit follow-up

[PR #148](https://github.com/Aeacb-1227/countercurrent/pull/148) merged the
reduced-cost workflows on November 22. On November 25, validation jobs had no
runner assignment and recorded zero steps. Their check-run annotations cite a
payment or spending-limit gate, consistent with the documented exhaustion of
the November allowance. The latest main monitor at the time also had no runner
and zero steps.
[Tests job](https://github.com/Aeacb-1227/countercurrent/actions/runs/45557951558/job/139014477764) · [Coverage job](https://github.com/Aeacb-1227/countercurrent/actions/runs/45557951519/job/139014477184) · [Monitor](https://github.com/Aeacb-1227/countercurrent/actions/runs/45488167628)

The allowance reset at December 1 00:00 UTC (November 30 at 7:00 p.m.
Eastern). The next scheduled main run uploaded the `source-monitor` artifact.
The push of `f746d1d` then ran Battle form coverage and Exact moveset atlas to
completion. Its Tests job received a runner, passed setup, and hit the
14-minute timeout during core unittest discovery and execution. The workflow
now distributes core unittest modules across four slim jobs, with a fifth
slim job for the research suite, dashboard checks, and offline smoke.
The CLI evidence-inheritance test uses three small moveset pools and an
explicitly different format ID to exercise the conversion in real battles.
[Monitor](https://github.com/Aeacb-1227/countercurrent/actions/runs/46541879007) · [Coverage](https://github.com/Aeacb-1227/countercurrent/actions/runs/46577578155) · [Atlas](https://github.com/Aeacb-1227/countercurrent/actions/runs/46577578152) · [Tests job](https://github.com/Aeacb-1227/countercurrent/actions/runs/46577578117/job/142403816211)

During an outage, the local unit and coverage commands in
[TODO_FOR_AGENTS.md](TODO_FOR_AGENTS.md) verify the checkout. For the upstream
monitor use `python -m countercurrent.source_monitor --output build/source-monitor`
and `python -m countercurrent.alert_report`. They produce the same diff and
review status used by the workflow.

## Per-workflow cost

| Workflow | Before | After |
| --- | --- | --- |
| Tests (`ci.yml`) | every push to every branch, plus pull requests (a PR push ran it twice); `ubuntu-latest`; about 5.5 billed min → 5.5 std-min | main pushes and pull requests, skipped when only `docs/` or top-level Markdown changes; superseded PR runs cancelled (main runs never are); five parallel `ubuntu-slim` jobs, 14-minute timeout each; 18 total billed job minutes would cost **6 std-min** |
| Battle form coverage | 8-job matrix on main and every PR push; each job under 30 s but billed 1 min → 8 std-min | one job runs all 8 rulesets in sequence and still reports each failure; same docs-only skip; `ubuntu-slim`; 2–3 min → **0.7–1 std-min** |
| Exact moveset atlas | main and every PR push touching code; 2 × 2.3 min on `ubuntu-latest` → 4.7 std-min | every main push (except docs-only) and manual runs; `ubuntu-slim`, 12-minute timeout; 2 × 3–5 min → **2–3.3 std-min** |
| Upstream data check (`monitor.yml`) | every 3 hours, 248 runs/month × 1.05 → **260 std-min/month** | 11:17 and 23:17 UTC daily, plus every 3 hours on December 1–3; `ubuntu-slim`; at most 80 runs × 1 min → **≤27 std-min/month** |
| Branch-specific regression workflows | pushes to named old branches only | unchanged; those branches are inactive |

The Tests budget below projects 18 total billed job minutes, including the
per-job setup and rounding. Compare this planning figure with the sum of the
five job durations after a completed run. On one box core, each atlas ruleset
took 75 s and the coverage loop took 41 s. The atlas and coverage projections
allow for slower runners.

## Monthly totals (worst case)

Before, November's events at real per-run costs:
2,710 (Tests 491 × 5.52) + 1,120 (coverage 140 × 8) + 669 (atlas 143 × 4.68)
+ 260 (monitor) + about 70 (others) ≈ **4,830 std-min**, which is 2.4 times
the allowance.

After, projected at the same November activity:
- 152 PR pushes × (6 Tests + 1 coverage) = 1,064
- 27 main pushes × (6 Tests + 1 coverage + 3.3 atlas) ≈ 278
- monitor 27
- **total ≈ 1,369 std-min ($8.21)**

Pushes to non-main branches without a pull request no longer run CI. An idle
month costs about 21–27 std-min. At the projected job durations, 220 PR pushes
and 40 main pushes would cost about 1,979 std-min. Use actual billed minutes
when planning how much headroom remains.

## Rules for new workflows

- Use `ubuntu-slim` for jobs under 15 minutes, and `ubuntu-latest` only when
  a job needs more than 1 vCPU or 5 GB RAM, or more than 14 minutes.
- Never macOS or Windows.
- Always set `timeout-minutes` and `concurrency`.
- Prefer one job with a loop over a matrix of sub-minute jobs. Split suites
  when an individual job approaches the runner limit.
- Skip only `docs/**` and top-level `*.md`. Tests read `data/battle_logs`,
  `data/meta` and `research_engine/README.md`, so those must still trigger them.
- Group concurrency by PR number for pull requests and by commit SHA otherwise,
  so a newer main push never cancels an older main run.
- Schedules only run from `main`. Recompute the monitor line above before
  changing its cron.
