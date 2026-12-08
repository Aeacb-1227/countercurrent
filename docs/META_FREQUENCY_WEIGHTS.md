# Opponent frequency weights

The saved search can give common opponents more influence inside an explicit
opponent battery. The example uses the November 6 Mega Great snapshot and
complete owner opponent teams reported during the November rotation.

```bash
python -m countercurrent.run_search \
  --request examples/mega-great-meta-weighted-review.json \
  --meta-weights examples/mega-great-meta-weights.json \
  --output-dir /tmp/countercurrent-weighted-review
```

The same flag works with explicit search and multi-round optimizer requests.
With `--opponent-evidence` it applies after discovery scenarios are prepared.
Holdout scenarios keep their declared weights. Use the saved effective
`request.json` without the weighting flag to repeat the exact weighted run.
Use `input-request.json` and the flag to regenerate weights from the data.

## How the blend works

- The example gives 60% of total scenario weight to public appearances, 25%
  to the owner's logs and 15% to the existing scenario prior. Edit the source
  slices and shares to test sensitivity. The prior keeps unreported threats
  in the battery.
- For each public source, add the appearance values of the three exact
  species/forms in each distinct lead and unordered backline. Normalize
  across those lineups before averaging the sources. The GO Battle Log counts
  and BattleFlow percentages therefore have equal source weight. Their
  samples may overlap. Appearance marginals provide no joint team or move
  frequency. Repeated hypotheses for the same lineup split its evidence
  weight in proportion to their original weights.
- The owner component counts complete teams after matching league, format and
  date and deduplicating the same source and battle ID. An observed lineup in
  the battery gets its exact share. Observed lineups outside the battery
  contribute that remaining share via individual species appearances.
  Battle results, ratings and the player's team are absent from this input.
- Scope matching uses exact public source, window and rating floor. Each
  source contributes at most one slice. Set `captured_on` to the date the
  snapshot was collected, including when the advertised window is still in
  progress. It defaults to the window end and must fall on or after the window
  start and on or before `as_of`. The audit records the capture date and whether
  the window was still in progress. Receipt dates are allowed only by
  explicit opt-in and the audit records how many rows used them. Exact source
  IDs, unique catalog names and explicit aliases resolve forms. The audit
  lists ambiguous or unresolved labels, such as an unidentified Gourgeist size
  or the second Quagsire row in the example snapshot.

The engine saves effective weights in `request.json` and the source windows,
input hashes, exclusions and weight shares in `meta-weights.json`. The feature
currently accepts the bundled public CSV schema for Mega Great, Mega Ultra and
Mega Master. The available scenarios still determine which matchups can be
scored. Source overlap, unobserved moves, partial reveals, sparse owner data,
and incomplete human decision calibration limit interpretation.
