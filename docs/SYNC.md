# Sync Game Master and PvP snapshots

Run from a Python 3.12 checkout. The command uses the standard library and
writes review candidates under the ignored directory `build/sync/`. No
dashboard, search, or simulation starts a download. Sync never promotes a
candidate into the reviewed catalog, changes cup eligibility, or weights a
team search.

```sh
# Put the checkout launcher on PATH for this shell, or use python -m countercurrent sync.
export PATH="$PWD/bin:$PATH"
countercurrent sync --league master-mega --season 28
countercurrent sync --league master-mega --season 28 --offline
```

Season 28 above is a historical example. Use a season the published table
actually covers. A bare `countercurrent sync` refreshes PokeMiners, Great
League GoBattleLog history and the PvPoke Championship Series group. Pass
`--season` to include PokéSHIORI. Use `--source` one or more times to request
only specific feeds. The league choices are `great`, `ultra`, `master` and
their `-mega` variants. League applies only to the two ladder sources.
**Season applies only to PokéSHIORI.** The GoBattleLog window can cross season
boundaries. Never combine these counts as an estimate for a common period.

## Inputs and retained fields

| Source | Public input | Snapshot data |
| --- | --- | --- |
| `pokeminers` | [Latest Game Master](https://github.com/PokeMiners/game_masters/blob/master/latest/latest.json) | `pokemon` and `combat_moves` keyed by template ID. Includes form, types, base stats, ordinary and elite move pools, PvP power, energy, duration and buffs where present. |
| `gobattlelog` | [League history](https://gobattlelog.com/league_history?league=great) and its temporary records link | Ordered opponent `teams` with `species_ids` and `count`. UTC `window_start` and `window_end` cover complete records. `incomplete` counts rows with unknown slots excluded from totals. |
| `pokeshiori` | [English public party table](https://www.poke-shiori.com/en/usage-ranking/party?season=28&league=master_mega&term=all), all terms | `teams` with published slot order and uses. Slot one is not a verified lead. |
| `tournament` | [PvPoke Championship Series](https://github.com/pvpoke/pvpoke/blob/master/src/data/groups/championshipseries.json) | Curated `movesets`, including optional IVs and level. Inclusion in this group establishes neither event usage nor legality. |
| `tournament` with `--event` | [Dracoviz](https://www.dracoviz.com/) Usage Stats Data export | Event `usage` rows with the provider's Pokémon name, roster `count` and fractional `usageRate`. Multiple species can occur on one roster. |

To import an event, supply a public HTTPS link to an authorized
`usage-stats.json` export using `--tournament-url`, or place the export in a
local directory as `tournament.json`. The export lacks an event identifier.
Supply a distinct lowercase slug for each event and check its provenance.
A tournament web page is not an export URL.

```sh
countercurrent sync --source tournament --event example-cup \
  --input-dir /path/to/exports --offline
```

Make occasional requests only where permitted by the provider. The updater
does not log in, call PokéSHIORI's private API, or retain raw responses,
temporary access links, trainer identifiers, player teams, results, ratings,
notes or individual battle timestamps. Keep raw exports outside Git.
Game Master records describe upstream parameters, not proof of release or
a complete historical learnset. Numeric move IDs and optional fields retain
their native representation. Use the repository's separate review and
revalidation process for any pin update.

## Offline checks

Exercise every adapter without network access using fictional inputs.
`--input-dir` replaces all downloads. The expected files are
`pokeminers.json`, `gobattlelog.json` (the records payload),
`pokeshiori.html` and `tournament.json`. Gzip is detected from the bytes.

```sh
python -m countercurrent sync --offline --season 28 \
  --input-dir tests/fixtures/sync --cache-dir build/sync-example
python -m unittest discover -s tests -p 'test_sync*.py'
```

The parser rejects duplicate JSON keys, nonfinite numbers, inconsistent
template IDs, unresolved learnsets, duplicate observations, malformed
tables and scope mismatches. The public Game Master must contain at least
1,000 Pokémon templates and 250 combat moves. Local imports allow small
test datasets with the same field checks. Downloads have a 30-second socket
timeout and reject redirects. Limits apply before and after decompression
(64 MiB for Game Master, 16 MiB for other feeds).

## Reading the result

The JSON report gives each source's path, scope and status. Successful
entries also include collection sizes and a SHA-256 digest.

- `updated` means a complete candidate validated and was atomically saved.
- `cached` means the command reused a validated snapshot. Check `reason`
  for offline mode, an unavailable feed, a validation failure or a write
  failure. Cached data may be stale.
- `missing` means neither the selected input nor its cache was usable.
  Other sources still run. The command prints `"ok": false` and exits 1.

Exit 0 means all requested snapshots are usable. Require `updated` on every
source if your workflow needs successful refreshes. For cache-only reuse,
pass `--offline` with the same scope and cache directory. For an HTTPS event
repeat the same URL. Explicit local imports always try their local files
first and can fall back only to a previous import from the same location.

Each file contains `schema_version` (1), `source`, `scope`, `data` and
`sha256`. Scope includes a hash of the stable source URL or absolute input
path. Hashing excludes the digest field itself and uses sorted compact
ASCII JSON plus one newline. Identical normalized data at the same origin
produces identical bytes. No local clock enters the file. A fallback must
match the exact version, source, scope, digest, canonical encoding and data
schema. The digest detects accidental changes and cannot authenticate a
publisher. Each source has one last good file per scope. Failed updates
leave that file untouched.
