# Seasonal opponent intake

[Season 29](SEASON29_MOVE_UPDATE.md) started 2026-12-01 at 21:00 UTC.
Use observation times or fully contained sample windows. Receipt, publication
and crawl times cannot establish when someone played. Keep date-only samples
that straddle the boundary out unless the provider explicitly limits them to
the season. Never split a published total across seasons by extrapolation.

Import only authorized local extracts. Check the publisher's terms and robots
rules before collection. Skip automation when permission is unclear, and never
scrape authenticated pages. Keep private inputs and outputs outside Git.
No trainer identifiers, credentials, player teams or outcomes are needed.

Separate individual sightings, published party counts and marginal usage.
Repeated opponents in different battles are legitimate. A mirrored observation
should contribute once. Unknown slots stay unknown. Confidence is an explicit
sensitivity assumption and does not estimate ladder probabilities.

## Reproduce offline

From the checkout root run the fictional example with Python 3.12.

```bash
python -m scripts.season_opponents tests/fixtures/season/manifest.json
python -m unittest discover -s tests -p test_season_opponents.py
```

Copy the [manifest](../tests/fixtures/season/manifest.json) to a private
directory and replace the fictional entries with your authorized CSVs.
Only use trusted manifests. Paths are relative to the manifest. Each source
needs a unique id, stable original dataset or recording family (`origin`),
public reference or anonymous local label, retrieval timestamp, season number,
format, league, kind and confidence in (0, 1]. Set `authorized` to true only
after review. This is your attestation. The program never contacts a provider.
Keep logins, tokens, personal URLs and trainer names out of identifiers.

Use one league and format per run. Supply exact row filters for `source`,
`cup`, `rating_floor` and, for local logs such as “Master League”,
`league_label` when those columns carry values. Columns absent from a file
inherit manifest scope. Check the source's format before declaring it.
Use ISO timestamps with offsets for `as_of` and `retrieved_at`. A date-only
observation covers the whole UTC day. Convert local dates to verified instants
or omit them if the day cannot be placed safely. Only use this version for
Season 29 while in progress. It caps evidence at retrieval, as-of and now.
It has no automatic rollover or official end-date lookup.

| Kind | Authorized input | Interpretation |
| --- | --- | --- |
| battle | Owner log or opponent-only CSV with battle_id, observed_date or date_time_local, opp_lead, opp_second, opp_third | Only opponent slots are read into the team. Empty or unknown slots get zero complete-team weight. |
| community | Same columns for a dated observed team, with a stable opaque event ID | Exclude suggested teams, simulations and undated posts. Use party for a published count. |
| party | PokéSHIORI or GO Battle Log style source,species_ids,count with slash-separated IDs and window_start/window_end in CSV or manifest | Positive counts of published triples. Preserve provider order. |
| usage | GBL pick rates, GO Battle Log, BattleFlow or GBL Note normalized to pokemon,value,value_kind with observation window | pct uses 0–100. count requires positive battles. Supported sections are meta, most_used and pick_rate. |

Use the repository's [public snapshot format](../data/meta/README.md) or
the [minimal percent example](../tests/fixtures/season/percent.csv).
Supply exact form IDs or use a reviewed top-level `form_aliases` mapping
from labels to Daydream catalog IDs. Ambiguous forms stay excluded.
A catalog match alone cannot establish cup legality. Raw website HTML, free
text and session-level lead notes are unsupported. Never infer a lead from
a sorted party table. Only project party rows with verified slot semantics.

## Audit and weighting

The JSON records input SHA-256, source labels, retrieval time, confidence,
counts and exclusion reasons. Each accepted record links to every contributing
CSV row (header counts as row 1). The first occurrence counts as accepted.
The highest-confidence copy supplies weight. Mirrors must share origin and
battle ID. Separate battles can repeat a lineup. For aggregates the key uses
origin, metric, window, rating slice and ordered IDs. Conflicting duplicates,
overlapping aggregate windows and mixing party totals with their origin's
battle rows stop the import. Unknown overlap across independent publishers
cannot be detected. Select one if the same underlying sample is suspected.

Each origin receives mass proportional to its highest contributing confidence.
Within it, weight rows by count times confidence. For usage, apply this per
species using sample size (one when omitted), then average reported fractions.
An absent species supplies no rate. Team weights sum to one when complete
teams exist. Rates are separate and need not sum to one. Record confidence
choices with the analysis and rerun with alternate assumptions.

For optional search integration pass `--request private/request.json
--team-share 0.4 --usage-share 0.2` with a matching explicit scenario
battery. Save the resulting `projection.request` as JSON for
`python -m countercurrent.run_search --request`. Keep the full audit separately.
The example allocates up to 40% to exact ordered matches and 20% to summed
species appearances across distinct supplied lines. Variants split their
line's mass according to prior weights. Unmatched team mass returns to the
prior. A positive share with zero matches fails. Use a new search history.
No default engine battery, selection policy, game data or holdout changes.

## Source availability on December 15, 2026

The repository's November public tables and November battles reported on
December 1 predate the boundary. The Daydream search examples reuse earlier
observations or hypotheses. None establishes a current-season sample.
PokéSHIORI's robots file disallows API and account paths. GO Battle Log's
robots request redirected to the home page. BattleFlow and GBL Note allowed
general crawling in robots. These checks alone grant no terms or reuse
permission. No external battle pages were harvested. All new sample rows
are fictional. Source-specific export layouts may require manual conversion.
