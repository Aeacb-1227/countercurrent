# Multi-round full-team optimization

The runnable optimizer now uses earlier discovery results to generate later team
candidates. It connects directly to the existing full 3v3 trajectory engine,
paired comparisons, private cell cache and frozen-policy evaluator. The separate
generic optimizer interfaces are retained, but this route needs no injected
score function or pretend evaluation.

## Use on the phone

In Team Lab, choose your existing mode: review a submitted team, build around a
core, or open discovery. Set exact moves, optional IVs and locks as usual. Under
the policy choices, select **Optimize across multiple rounds** in **Search
process**. Start with **3 rounds** and a **candidate budget of 12**. Tap **Run
full-team comparison**. The budget covers retained distinct candidates across
all rounds, not 12 new teams every round.

Results include the original submitted team, per-candidate comparisons, selected
policy, utility bounds and an expandable history showing which round and parent
produced each candidate. Export includes the original optimizer request. The
existing cancellation, polling recovery and private cache remain available.
No roster, previous journal or meta log is automatically imported.

After discovery, replace the opponent scenarios with genuinely new cases and
use **Evaluate frozen policies on new scenarios**. Holdout data are never input
to this optimizer. If you use holdout results to choose another search, that
holdout has become development data and cannot be claimed as independent again.

## Search and scoring contract

- Check the entire open/core candidate allowance against the declared source
  space. If the whole modelable ordered-loadout space fits, evaluate it once
  with its exact cell cost. Otherwise begin a sampled first generation. Review
  generates the existing submitted-team edit batch.
- Retain all evaluated candidates. Take the leading beam (default three) as
  parents, using the same experimental maximin lower bound and aggregate lower
  bound used by the existing evaluator. No new score or population frequency is
  invented. Named own policies are selected on discovery data.
- Propose order, Fast Attack, one/two Charged Attack and species/form changes.
  Exact IVs stay attached to same-species move edits; replacements use source
  reference IVs. Source-valid unsupported routes remain unresolved in evaluation.
- Optional `proposal_strategy: mixed` adds explicit constrained local neighbors,
  joint fast/charge changes, a beam retaining leading and composition-distinct
  parents, and recombination of evaluated members. Proposal generation is
  bounded and cancellation-aware. `random` remains the established default:
  initial matched tests found both improvements and regressions for unseeded
  mixed search. Use saved-finalist refinement to retain the best tested parent.
- Open/core search interleaves mutations with fresh constrained source samples.
  Species draws do not use usage, ownership, favorites, rank or investment cost.
  Review without an explicit replacement pool explores moves and order only,
  as in the existing one-pass review; use open discovery for all-source search.
- Validate every later candidate against original exact-slot locks or anchored
  species, required moves, exact IVs and position constraints. Deduplicate full
  ordered builds. Keep candidates with unknown simulation results; uncertainty
  does not become an invented loss or a reason to remove an entire species.
- Reevaluate the cumulative set under exactly the same full battery. Completed
  cells are reused, so normally only new candidates require new trajectories.
  Every retained original comparison uses matched policies/scenarios/seeds.
- Stop at the total candidate budget, exhaustion of an initially complete small
  modeled space, or failure to find a new candidate within a declared proposal
  attempt cap. The last condition is **not** proof of search-space exhaustion.

This is bounded stochastic beam search, not global exhaustive optimization,
all-IV search or a learned human-policy model. Mutations can miss strong teams,
and limited beam width can trap search in a local region. The
[exhaustive small-pool benchmark](SEARCH_QUALITY.md) measures objective recovery,
recall and regret under matched assumptions; larger-pool superiority does not
follow from better discovery scores or a successful small-pool case. Ranking eligibility,
live legality and real-game parity remain false/unverified.

## Reproducibility and workload

The request is `{ "experiment": <existing search/review request>, "rounds": 3,
"beam_width": 3 }`. Optional outer controls are `proposal_strategy` and
`initial_teams`; see [ENGINE_API](ENGINE_API.md). `rounds` accepts 1–10, `beam_width` 1–20 and the original
candidate limit remains at most 200. Explicit `alternatives` belongs to the
one-pass comparator, not this generative route.

`max_battles` limits total cell visits across cumulative rounds, including cache
hits. The worst-case visit count is checked before any battles; the optimizer
refuses excessive work instead of dropping opponents or policies. The report
distinguishes cell visits from unique declared cells. A deterministic private
cache allows a cancelled run to reuse completed work when the same request is
submitted again. In-memory caching serves direct API calls without a cache.

`optimization.request` reproduces the search; `request` reproduces evaluation of
the final generated pool through the ordinary experiment engine. Every result
retains dependencies and the final experiment fingerprint. Round history is an
audit of hypothetical selection, not authenticated human evidence.

Programmatic entry points: `optimize_request`, `POST /api/optimize`, and
`python -m countercurrent.adaptive_search --request /private/optimizer.json`.
The dashboard is the phone-facing entry point; the CLI is optional.
