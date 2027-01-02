# Storage review

Upload a Poké Genie CSV on the WinCon **Storage review** tab, or run:

```bash
python -m countercurrent.storage_review \
  --input /your/private/pokegenie.csv \
  --output-dir /your/private/storage-review-01
```

WinCon ignores Poké Genie's rank and evolution columns and recomputes every
reachable form. Non-Mega paths treat the copy's current level as a floor.
Mega paths in Mega Edition leagues use the scaled-down battle level, so an
over-cap Mega is ranked rather than marked impossible.

The page is built around copyable search strings. Transfer strings and tag
strings each show the expected in-game match count. Check that count before
transferring: Poké Genie history can include Pokémon already transferred.

Keep, Transfer and Edge results stay on the page for phone review. There is
no CSV download. Tag names follow David's current folders: Leagues, Keep,
Status, Form, Action, Drop, Trade and Transfer. The repository did not
already define those tag meanings, so the mapping in
`data/reference/storage_tags.json` is a conservative assumption.

Keep and transfer decisions use practical battle results: matchups at 0, 1
and 2 shields, breakpoints, bulkpoints and charge-move ties against the
current meta. Stat product is only a tiebreaker. Meta size, shield scenarios
and the meaningfully-better margin live in
`data/reference/storage_review_rules.json`. Commonness tiers live in
`data/reference/storage_rarity.json`. Refresh PvPoke rankings
with `python -m countercurrent.storage_review --refresh-rankings`.
