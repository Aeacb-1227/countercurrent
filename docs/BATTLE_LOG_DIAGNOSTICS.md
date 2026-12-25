# Battle-log diagnostics and 1-slot flex swaps

Paste a real set, see whether the dip is lag or variance, and only then test a
lead reorder or one flex change. Modeled utilities are experimental panel
scores, not ladder win rates.

## Diagnose a pasted log

```bash
python -m countercurrent.cli diagnose-battle-log --input my-sets.txt \
  --team "Azumarill, Altaria, Skarmory" --lead Azumarill --format great --no-flex
```

Accepted pastes include:

- one battle per line with `W`/`L`/`T`, `win`/`loss`, optional `gl` / `lag`
- numbered 100-battle pages and compact `WWLWL` markers
- optional `Team:` and `Lead:` lines
- CSV with `result` and opponent columns
- JSON battle arrays

The report separates raw win rate from the clean rate that drops lag-affected
games. Every rate includes a Wilson 95% interval. Samples under 10 decided
clean games stay `too_small`. The default verdict is **hold** after a 0-5 or a
2-3 bounce.

Possible actions:

- `hold` — sample too small, lag-distorted, or still inside variance
- `reorder_lead` — another of the current three led clearly better
- `swap_flex` — keep the core and test one third-slot change

Add `--roster` to keep flex candidates inside a supplied collection. Unlisted
forms stay ownership-unknown.

## Score a core and rank flex swaps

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

Open **Set check**. Paste the log, enter the team, and diagnose. **Score flex
swaps** runs the bounded panel. The same operations are available at
`/api/diagnose-log`, `/api/flex-swap`, `/api/score-core` and `/api/find-cores`.

## Limits

- Self-reported logs are not verified video.
- Unseen backlines and moves stay unknown.
- Reference kits fill missing equipment.
- Perturbations are stress tests, not a forecast of next week.
- Nothing here is eligible for strategic ranking.
