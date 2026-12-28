# Recommend teams from a Poké Genie export

Run the offline recommender from the repository root. Keep the collection CSV
and any battle log outside the checked-out repository.

```sh
python -m countercurrent.recommend --input /path/to/pokegenie.csv --league great
python -m countercurrent.recommend --input /path/to/pokegenie.csv --cup holiday \
  --battle-log /path/to/holiday-battles.txt
python -m countercurrent.recommend --interactive
```

The league flags are `little`, `great`, `ultra`, and `master`, with `-mega` variants for Great, Ultra, and Master. The Little League flag uses the bundled Little Cup preset.
`--cup` accepts a bundled cup ID or a Countercurrent CupSpec JSON file whose
league, CP cap and Mega rules match a supported Box format. The bundled
historical panel is selected by league or cup. Supply `--panel` with an
ordered-team JSON or count CSV for custom cups without a bundled panel.

## Collection and saved evidence

The CSV uses the same headers and form rules as the Poké Genie importer.
The recommender requires a unique half-level consistent with each specimen's
exported CP, HP and IVs. It evaluates the scanned form at that level. It uses
no proposed evolutions, trades, or power-ups. Unsupported or unresolved rows
are counted in `excluded`. Explicit Mega scans use the engine's default Mega
level assumption.

Optional `Fast Move`, `Charge Move`, and `Charge Move 2` columns accept
catalog move IDs or unambiguous English names. If all three are blank, a
moveset comes from the saved Box report or the format's reference kits.
These entries carry `move_basis: "saved kit"` so you can check the equipped
moves and access requirements before using the team. A partial or
unrecognized supplied kit is held out.

The first appearance of a form in the saved rankings sets its shortlist
priority. Use `--baseline` to select another saved Box report for that format.
The tool keeps one specimen per exact form, preferring supplied moves and
then higher modeled stat product. Forms past the shortlist stay eligible:
if the top pair loses to the same panel Pokémon, up to two lower-ranked
owned forms that win those matchups are added, including a non-default fast
move when the CSV did not lock the moves. It screens all legal orders of the
shortlist, which defaults to five forms. Increase `--pool-size` to include
more forms. Battle count grows with team orders times distinct opponents.

## Local meta and recovery

Supply a [Battle Log](BATTLE_LOG.md) shorthand file from the same league or
cup. Each complete, resolvable opposing trio contributes one occurrence,
regardless of the battle result. Partial, unresolved and out-of-cup entries
are counted separately. When usable local teams are present, they contribute
half the total panel weight. Relative counts within each panel are
preserved. The JSON result records the sample size and exclusions. Screen
small or mixed-format samples with care.

The result contains up to three distinct trios, each in lead-first order with
the selected CSV row indices. The score is the harmonic mean of overall
weighted score and win rate from a modeled losing lead. A losing lead is
either a unilateral opening knockout before a voluntary switch or a
one-shield lead duel lost under both CMP tie orders. At least one modeled
recovery win is required. With fewer qualifying trios, the output contains
fewer than three teams.

This is a bounded, fixed-policy screen on a selected panel. Scores are
simulation evidence for that panel. The command prints JSON to stdout and
uses a temporary local cache that is removed at exit.
