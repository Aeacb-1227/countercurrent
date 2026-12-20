# GBL battle log and observed meta

Run the analyzer from the repository root. It reads only the file you give it.

```sh
python -m countercurrent.battle_log /tmp/my-battles.txt
```

Write one battle per line, with opponents in lead-first order and a result of
`W`, `L`, or `T` from your perspective. Use a comma or slash between opponents
and `?` for any slot you did not see. A rating closes a set and is recorded as
the rating **after** the set. An optional `Set 2` header can start a new set
without a rating. A blank line is spacing. You can use `Team:` and `Lead:` to
set your own lineup and known lead for subsequent battles. Either can be
cleared with `?`. Changing teams clears the prior lead. You can also supply
initial values with `--team` and `--lead`. Teammate order never implies your
lead.

```text
Set 1
Team: Forretress, Nidoqueen, Tinkaton
Lead: Nidoqueen
Jellicent, Drapion, Azumarill L
Altaria, Skarmory, Azumarill W (caught the charged move)
Lead: Forretress
W: Shadow Dragonair / Charjabug / ? # opponent resigned
-2183
```

Inline notes after the result can go in parentheses or after `#`. For
result-first lines, use `#` to separate the note. Standalone notes are saved
with the set. Form labels like `Castform (Normal)` belong before the result.
Exact species IDs such as `gourgeist_small` work when a common name could refer
to multiple forms. Historical narrative with several battles on one line
should be transcribed into the one-battle-per-line format.

The JSON report includes overall and per-set records, win rates for your
teams and leads, and your win rates against each opponent lead, ordered
lineup and species. Rates divide wins by all battles in the group, including
ties. A species' observed frequency is the fraction of all logged battles in
which you saw it, counted once per battle. Partial teams can contribute known
species and leads. Frequencies need not sum to 100%. Opponent roles come from
the written slot order. Only enter slot one as known if you saw the lead.

## Use observed opponents in Box

Keep a separate input log per format. Choose one of Box's supported formats
(`great`, `great-mega`, `master`, `master-mega`) for export.

```sh
python -m countercurrent.battle_log /tmp/my-battles.txt \
  --format great --meta-out /tmp/observed-great.json > /tmp/battle-summary.json

python -m countercurrent.box great --mode box \
  --box /tmp/my-box.json --meta /tmp/observed-great.json
```

Each complete, recognized and Box-eligible opponent lineup adds one to
its weight regardless of the outcome. The export keeps all three slots in
logged order. It contains no results, ratings, notes or owner teams. No
opponents are generated to fill gaps. The summary reports excluded battles
and their reasons, including unresolved forms, incomplete trios and illegal
teams. Export requires at least one eligible trio and a fresh output path.

The log records species. Box needs explicit builds to simulate them, so the
export uses the repository's reference kits where available and otherwise
uses the first legal catalog moveset, with fallback species listed in the
summary. Moves and specimen stats used by Box are modeling defaults. Usage
weights describe this log and can reflect a particular rating range and time
window. A custom cup passed later to Box may further restrict eligibility.
