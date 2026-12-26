# Battle-log pattern learning and optional flex swaps

Paste a real set to learn how you win and lose. The old team from that paste
is not treated as the recommendation. Modeled utilities, when requested, are
experimental panel scores, not ladder win rates.

## Learn from a pasted log

```bash
python -m countercurrent.cli diagnose-battle-log --input my-sets.txt \
  --team "Azumarill, Altaria, Skarmory" --lead Azumarill --format great
```

Accepted pastes include:

- one battle per line with `W`/`L`/`T`, `win`/`loss`, and natural notes
  such as `lag`, `lagged`, `misclick`, `missed catch`, `missed swap`,
  `bad lead` or `baited`. `gl` is treated as a Great League label, not as lag
- numbered 100-battle pages and compact `WWLWL` markers
- optional `Team:` and `Lead:` lines
- CSV with `result` and opponent columns
- JSON battle arrays

The report separates raw win rate from the clean rate that drops lag-affected
games. Every rate includes a Wilson 95% interval. Samples under 10 decided
clean games stay too small for a personal-tendency claim.

Losses are attributed only from explicit notes. A loss with no note stays
**unattributed**. That usually means either a small execution miss or an
ordinary lost-lead or neutral loss. The engine does not invent which one
happened.

Every seen opposing Pokémon is tagged from source stats and a disclosed
reference or first source moveset: bulky, glass cannon, fast-move pressure,
charged-move pressure, spammy, and nuke. Opponent moves are usually unknown.

The personal pattern profile can be saved locally and optionally applied later
as a disclosed overlay on newly tested teams. It does not change original
battle scores.

Add `--flex` to also score the optional 1-slot flex panel. Add `--roster` to
keep flex candidates inside a supplied collection. Unlisted forms stay
ownership-unknown.

## Optional core and flex tools

```bash
python -m countercurrent.cli score-core --core azumarill,altaria --format great \
  --candidates skarmory,lanturn,registeel

python -m countercurrent.cli flex-swap --core azumarill,altaria --flex skarmory \
  --format great --log my-sets.txt --candidates skarmory,lanturn,registeel

python -m countercurrent.cli find-cores --pool azumarill,altaria,skarmory,lanturn \
  --format great
```

Each completed team is scored with the existing native 3v3 `battle_cell` path.
The opponent panel is the league example, the pasted log, or a blend. Top meta
species and the top lead are spiked by 5–10% and the **worst-case** utility is
kept beside the baseline. Shared core-breakers are opposing species that win
both lead-duel CMP branches against both core members.

Without a roster or candidate list, flex options come from the declared panel
species. That pool is disclosed and is not a global ranking.

## Local dashboard

Open **Battle patterns**. Paste the log and learn from it. **Optional: score a
one-slot flex** runs the bounded panel. Team lab result cards show each
member's full moveset, mark Elite or legacy moves with `*`, and list modeled
switch exceptions. The same operations are available at `/api/diagnose-log`,
`/api/pattern-profile`, `/api/pattern-overlay`, `/api/switch-exceptions`,
`/api/flex-swap`, `/api/score-core` and `/api/find-cores`.

## Limits

- Self-reported logs are not verified video.
- Unseen backlines and moves stay unknown.
- Reference kits fill missing equipment for archetype tags.
- Switch exceptions are 1-shield lead-duel screens, not full 3v3 results.
- Perturbations are stress tests, not a forecast of next week.
- Nothing here is eligible for strategic ranking.
