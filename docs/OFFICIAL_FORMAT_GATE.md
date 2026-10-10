# Official-published GBL schedule gate (reviewed partial 2026)

This deliberately small utility answers: **"Which formats did Niantic's
published season schedule say would be open at this instant?"**

It does **not** establish that the app is currently showing those formats,
that a given form is released, that a move is currently obtainable, or that
Mega CP scaling and special mechanics are correctly simulated.

## Provenance

- Niantic: https://pokemongo.com/news/go-battle-league-twilight-trails
- Reviewed transcription date: **October 10, 2026**
- The season page says the September/October rotations begin and end at
  **1:00 p.m. PDT (UTC-7)**.
- The code includes only the seven unambiguous weekly windows from
  **September 8 at 20:00 UTC through October 27 at 20:00 UTC**.
- The later published November schedule spans the end of daylight-saving
  time and includes apparent date gaps/overlaps (Nov 17/18 and Nov 24/25).
  Rather than silently resolve those ambiguities using guesses, the
  utility **refuses dates on or after October 27**. A reviewed update with
  confirmed boundary instants is required.

## Run

~~~bash
python -m countercurrent.official_formats --at 2026-10-10T18:00:00-04:00
~~~

Produces the **official published** October 6–13 rotation:

- Great League: Mega Edition — 1500 CP, Mega eligible per announcement
- Ultra League: Mega Edition — 2500 CP, Mega eligible per announcement
- Master League: Mega Edition — no CP cap, Mega eligible per announcement

~~~bash
python -m countercurrent.official_formats --at 2026-10-13T16:00:00-04:00
~~~

Produces the October 13–20 published rotation:

- Great League — 1500 CP, **not** Mega Edition
- Ultra League: Mega Edition — 2500 CP, Mega eligible
- Little Cup — 500 CP; eligibility other than CP is **unimplemented**

The same instant in any timezone offset returns the same rotation.
The boundary is **inclusive** at start, **exclusive** at end. If input
has no timezone offset, or falls outside reviewed source coverage, it
**raises an error**, not an inferred format.

## Integration policy

A future team-optimizer orchestration must:

1. Resolve an exact aware timestamp and official published format;
   verify the format against current in-game or independently checked
   current evidence. Do not turn a published forecast into live certainty.
2. Independently check special-cup criteria, form release/obtainability,
   current move access, 2026 switching/charging mechanics, and Mega scaling.
3. Scope dated Elo opponent observations to the relevant format.
4. Only then evaluate actual source-loadout candidates, and only rank from
   a separately validated full 3v3 evaluator and human-policy evidence.

This standalone guard intentionally says
"ready_for_live_legal_team_recommendations": false on every response.

## Future improvement: live schedule reconciliation

A useful app feature is a **"format certainty"** indicator that shows
the official schedule and any independently checked current game evidence
side-by-side, flags disagreements, and disables misleading recommendations
instead of choosing the more convenient source.

No network polling, in-game account login, background monitoring, or
real-time cup guarantee is included in the current module.
