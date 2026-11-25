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
reduced-cost workflows on November 22. The existing November exhaustion
still fits the observed failures. Both November 25 validation jobs and the
latest main monitor had no runner assignment and recorded zero steps. The
exact later job annotation was unavailable to the audit.
[Tests](https://github.com/Aeacb-1227/countercurrent/actions/runs/45561464874) · [Coverage](https://github.com/Aeacb-1227/countercurrent/actions/runs/45561464879) · [Monitor](https://github.com/Aeacb-1227/countercurrent/actions/runs/45488167628)

The November allowance resets at December 1 00:00 UTC, which is November 30
at 7:00 p.m. Eastern. Check a post-reset Tests and Battle form coverage run
for runner assignment and completion, and a main-branch monitor run for its
source review artifact. If any still fail before assigning a runner, inspect
the job annotation and account Actions usage before editing the workflow.
[GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)

During an outage, the local unit and coverage commands in
[TODO_FOR_AGENTS.md](TODO_FOR_AGENTS.md) verify the checkout. For the upstream
monitor use `python -m countercurrent.source_monitor --output build/source-monitor`
and `python -m countercurrent.alert_report`. They produce the same diff and
review status used by the workflow.

## Per-workflow cost

| Workflow | Before | After |
| --- | --- | --- |
| Tests (`ci.yml`) | every push to every branch, plus pull requests (a PR push ran it twice); `ubuntu-latest`; about 5.5 billed min → 5.5 std-min | main pushes and pull requests, skipped when only `docs/` or top-level Markdown changes; superseded PR runs cancelled (main runs never are); `ubuntu-slim`, 14-minute timeout; 5–10 min → **1.7–3.3 std-min** |
| Battle form coverage | 8-job matrix on main and every PR push; each job under 30 s but billed 1 min → 8 std-min | one job runs all 8 rulesets in sequence and still reports each failure; same docs-only skip; `ubuntu-slim`; 2–3 min → **0.7–1 std-min** |
| Exact moveset atlas | main and every PR push touching code; 2 × 2.3 min on `ubuntu-latest` → 4.7 std-min | every main push (except docs-only) and manual runs; `ubuntu-slim`, 12-minute timeout; 2 × 3–5 min → **2–3.3 std-min** |
| Upstream data check (`monitor.yml`) | every 3 hours, 248 runs/month × 1.05 → **260 std-min/month** | 11:17 and 23:17 UTC daily, plus every 3 hours on December 1–3; `ubuntu-slim`; at most 80 runs × 1 min → **≤27 std-min/month** |
| Branch-specific regression workflows | pushes to named old branches only | unchanged; those branches are inactive |

The `ubuntu-slim` durations are estimates. On one box core the full Tests job
took 4.5 minutes (unit tests 242 s, offline smoke 25 s). Each atlas ruleset
took 75 s, and the coverage loop took 41 s. Worst-case figures assume the
runner is twice as slow.

## Monthly totals (worst case)

Before, November's events at real per-run costs:
2,710 (Tests 491 × 5.52) + 1,120 (coverage 140 × 8) + 669 (atlas 143 × 4.68)
+ 260 (monitor) + about 70 (others) ≈ **4,830 std-min**, which is 2.4 times
the allowance.

After, the same November activity:
- 152 PR pushes × (3.3 Tests + 1 coverage) = 654
- 27 main pushes × (3.3 + 1 + 3.3) = 205
- monitor 27
- **total ≈ 886 std-min ($5.32)**

Pushes to non-main branches without a pull request no longer run CI. An idle
month costs about 21–27 std-min. A month with 300 PR pushes and 40 main pushes
costs 1,290 + 304 + 27 ≈ 1,621 std-min, which is over target but still inside
the 2,000-minute allowance. Above about 250 PR pushes a month, batch pushes or
run the suites on the box.

## Rules for new workflows

- Use `ubuntu-slim` for jobs under 15 minutes, and `ubuntu-latest` only when
  a job needs more than 1 vCPU or 5 GB RAM, or more than 14 minutes.
- Never macOS or Windows.
- Always set `timeout-minutes` and `concurrency`.
- Prefer one job with a loop over a matrix of sub-minute jobs.
- Skip only `docs/**` and top-level `*.md`. Tests read `data/battle_logs`,
  `data/meta` and `research_engine/README.md`, so those must still trigger them.
- Group concurrency by PR number for pull requests and by commit SHA otherwise,
  so a newer main push never cancels an older main run.
- Schedules only run from `main`. Recompute the monitor line above before
  changing its cron.
