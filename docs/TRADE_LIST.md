# What should I hunt, request or power up?

Start with the [example priorities](../examples/trade-list/trade-list.md) or
[full JSON](../examples/trade-list/trade-list.json). Both use **fictional scans**.
In this example, Melmetal fills the last open slot in three saved teams.
Zekrom fills two, including the highest-scoring saved team in each Master format.
One shiny Kyogre can cover ordinary and Primal roles. Check that copy once
before spending XL.

## Run on your own export

From the repository root with Python 3.12, pass the original Poké Genie CSV
and a private destination outside the checkout.

```sh
python -m countercurrent.trade_list \
  --input ../private/pokegenie.csv \
  --output-dir ../private/priorities-01
```

Open `trade-list.md` for the shopping list and `trade-list.json` for every
matching scan and the teams behind each rank. Both files include private
specimen details. An existing report or symlink stops the write. Use a new
directory for the next export. The command runs offline and reads no saved
accounts, caches or other rosters.

The default evidence comes from the four [saved meta screens](BOX.md).
The command reads the reports as saved, without running new battles.

| Format | Default report | Single-file override |
| --- | --- | --- |
| GL | [great.json](../examples/box/meta/great.json) | `--great` |
| GL Mega | [great-mega.json](../examples/box/meta/great-mega.json) | `--great-mega` |
| ML | [master.json](../examples/box/meta/master.json) | `--master` |
| ML Mega | [master-mega.json](../examples/box/meta/master-mega.json) | `--master-mega` |

Use `--reports-dir ../screens` for a different set with those four filenames.
A single-file override takes precedence. For example, to examine the smaller
modeled box pools instead, pass `--reports-dir examples/box/baselines`.
Each file must be a standard Daydream `countercurrent.box` meta or box report
for its format, with a nonempty `box` and ranked `baseline`. Custom cups and
addition probes have different scopes and are rejected. A box pool describes
tested builds. Only the CSV provides collection evidence.

## Read the ranks

1. **One form short** lists teams where two different scans can supply the
   other slots. It allows a projected evolution or Mega, and expects at most
   one missing component. It checks that a fusion donor is free to use.
   Check resources, moves, special forms and availability in game.
2. **Remote trade requests** groups eligible targets by priority and points
   back to their ranks. **Hunt or check special access** collects targets
   without a remote request. A trade rerolls IVs. Recheck the received
   copy's CP, IVs and eligibility.
3. **Ranked upgrades** covers every tested form, even a pool entry with
   no saved top finish. Great and Master have separate investment decisions.
   Within a league the same exact form can earn evidence from both formats.
4. **Master League investment checks** groups first choices by scan index.
   Shared first choices can represent competing evolutions or a Great copy
   that would go over the cap. Resolve those conflicts before investing.
   Replaceable means a better spread is worth seeking for that role.
   Nothing here recommends a transfer.

The sort puts covered GL and already-maxed candidates last. For the remaining
targets it favors more one-form gaps, more formats with a ranked finish,
more distinct ranked teams, better first rank, then broader pool coverage.
Remaining ties use the action order in `ACTIONS`, exact ID and league. A trio
counts once per format, retaining its highest-ranked order even if several
leads or kits appear. Team scores describe the historical opponent panel.
They cannot establish current usage, ladder win rates or the individual
gain from a trade. For a measured change on one panel, use
[`countercurrent.box --trade`](BOX.md).

## Match scans and protect good copies

The [Poké Genie reader](POKEGENIE_STORAGE.md) needs `Index`, `Name`, `Pokemon`
(dex number), `CP`, `HP`, `Atk IV`, `Def IV`, `Sta IV`, `Level Min` and
`Level Max`. Index must be unique. A UTF-8 BOM is fine. Optional `Form`,
`Gender`, `Shadow/Purified` and the status suffix in `Name` help resolve
identity. `Shiny` accepts yes, true, 1, y, shiny or ✨, case-insensitively.
An absent or unfamiliar shiny flag stays unknown. Favorite status has no
effect.

- Missing means absent from usable scans in this export. Check review rows
  for ambiguous forms, contradictory status, or CP/HP that do not reconcile
  with the IVs and level range. Missing gender withholds dependent evolutions.
  Normal, Shadow, Purified and regional forms remain distinct.
- GL uses the target's best attainable level through 50 under the 1,500 CP
  cap. An over-cap specimen cannot be powered down. Mega and Primal targets
  use Countercurrent's experimental capped scaling. The keep threshold is
  99.5% of that form's best modeled stat product. This bulk heuristic can
  miss useful attack breakpoints.
- ML flags 15/15/15, shiny or Shadow copies with **each IV at least 14**,
  and 15/15/x copies with identical battle HP to the hundo at level 50.
  It checks HP again at 51, separately for each form. Equivalence only
  at 51 requires Buddy review. Check levels at or above 50 for an active
  boost. These are spending preferences. A shiny has no battle bonus.
- Max candidates still need a useful role. Special scans outside the
  Master pools are listed separately for review. No recommendations assume
  a particular moveset, Elite TM, fusion energy or Mega level is available.

## Remote eligibility

Meltan and Melmetal are the [tradeable Mythical exceptions](https://bulbapedia.bulbagarden.net/wiki/Trade_(GO)#Restrictions).
Meltan can evolve into Melmetal. Other Mythicals, Shadow forms and forms
marked untradeable by the catalog stay off the request list. Ask for the
base of a Mega or Primal, the Hero form for a crown, or the missing fusion
components. The program cannot verify copy-specific restrictions such as
catch date, previous trades, active transformations or buddy status. Check
the [official remote trading rules](https://scopelyexplore.helpshift.com/hc/en/5-pokemon-go/faq/861-trading-remotely/)
and the in-game eligibility tag.

## Reproduce the saved example

The test fixture combines synthetic box examples with the ordinary and
Shadow Machamp CSV pair from the storage tests. No personal export is bundled.
The `--sample` flag labels the output and applies the same privacy checks.

```sh
demo=$(mktemp -d)
PYTHONPATH=tests python -c 'from test_trade_list import SAMPLE_CSV; print(SAMPLE_CSV, end="")' > "$demo/scans.csv"
python -m countercurrent.trade_list --sample --input "$demo/scans.csv" --output-dir "$demo/out"
cmp "$demo/out/trade-list.md" examples/trade-list/trade-list.md
cmp "$demo/out/trade-list.json" examples/trade-list/trade-list.json
python -m unittest discover -s tests -p test_trade_list.py -v
```

JSON schema version 1 stores the canonical SHA-256 and sample counts per
report in `reports`. Each `priorities` row carries its action, league,
formats, team evidence, ordered copies, over-cap indices, form components
and trade options. The first copy is the preferred one. `trade_requests`
maps requested species to ranks, while `shared_choices` maps repeated first
choices to ranks. `review_scans` and `outside_master` keep uncertainty visible.
The reports contain no timestamps or local paths. Unchanged inputs reproduce
the same bytes even if the CSV rows are reordered.
