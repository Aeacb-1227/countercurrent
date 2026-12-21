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


## Review logged losses

```sh
python -m countercurrent review-log ../my-season-log.txt
python -m countercurrent review-log ../my-season-log.txt --json
```

Use a season header, then league sections. Add a team or a team change when
needed. A new league section clears the previous team and lead. Team names
can be supplied as exact catalog forms or unambiguous display names.

```text
Season 29 — Daydream Destinations
=== Great League (Dec 1–8) ===
Team: Altaria, Azumarill, Skarmory
Lead: Altaria
Rank 19 · Set 1
L: Melmetal, Talonflame, Clodsire # lost alignment after the switch
W: Jellicent, Drapion, Azumarill
T: Umbreon, ?, Wigglytuff
Ace 2010 · Set 2
Team change: Skarmory -> Mandibuzz
L: Talonflame, Dunsparce, Clodsire
```

List opposing Pokémon in lead-first order. A result may also come at the
end, as in `Melmetal, Talonflame, Clodsire L`. You can use `Team (lead
first):` when you know the first named teammate led. Ordinary `Team:`
entries and team changes leave the lead unknown until you record one.
Use `--league great` for a file without section headings. Supported sections
include the open league formats and the bundled Box cup presets. An
unknown cup or incomplete lineup stays in the report as a skipped loss.

The reviewer starts each modeled battle at full health and energy zero
with two shields per side. It uses reference builds or clearly identified
catalog fallback kits. Supply `--builds ../equipped.json` with a JSON array
of your exact [Box build objects](BOX.md) to replace your modeled builds.
Opponent kits and stats remain assumptions. Season 29 uses the Daydream
Destinations overlay. Other logs use the base pin.

- **Hidden winnable** means the logged starting lead and the same own
  policy win against both tested opponent policies at both fixed seeds.
  The report gives a lead and an example switch when available.
- **Lead to test** means a repeatable result with a possible lead when the
  actual lead was unknown. **Conditional win** means some tested branches
  won. **No win found** means the tested lines produced no wins.
- **Weak opponent patterns** group observed results by format and own trio.
  They flag opponent leads and types shared by both opposing backline
  members with at least two losses and a loss share of at least 60%.

These simulations are practice hypotheses. They do not replay any actual
shield, energy, switch, timing, or move choices hidden by a shorthand log.
JSON includes assumptions, each modeled build, and each simulated result.
