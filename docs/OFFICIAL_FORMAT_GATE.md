# Reviewed Twilight Trails GBL schedule gate

This deliberately small utility answers: **"Which formats did Niantic's
published season schedule say would be open at this instant?"**

It does **not** establish that the app is currently showing those formats,
that a given form is released, that a move is currently obtainable, or that
Mega CP scaling and special mechanics are correctly simulated.

## Provenance

- Reviewed November 25, 2026. The 12 windows cover **September 8 at 20:00 UTC**
  through **December 1 at 21:00 UTC**, exclusive. Rotations change at 1:00 p.m.
  Pacific time, which was 20:00 UTC before the daylight-saving change in
  November and 21:00 UTC afterward. [Season announcement](https://pokemongo.com/news/go-battle-league-twilight-trails) · [November 3 rotation](https://leekduck.com/events/gbl-twilight-trails_great-league-mega-edition_ultra-league-mega-edition_master-league-mega-edition-split-3/)
- Niantic lists November 10–17, November 18–25, and November 24–December 1
  in adjacent rows. The reviewed middle window is November 17–24 at 21:00 UTC.
  Serebii records November 17–24. PokéEvent's November 24 update lists that
  Ultra, Mega Master and LAIC rotation under November 17 and identifies the
  Catch Cup rotation as current. Digancy gives November 17 at 1:00 p.m. PST
  for the earlier change. Leek Duck gives
  November 24 at 1:00 p.m. PST for the later change, and players reported already
  entering Catch Cup that day. [Serebii](https://www.serebii.net/pokemongo/battleleague/season28.shtml) · [PokéEvent](https://pokemongoevents.com/events/go-battle-league) · [November 17 report](https://digancy.com/pokemon-go-weekly-update-nov-16-22/) · [November 24 calendar](https://leekduck.com/events/gbl-twilight-trails_master-league_mega-catch-cup-great-league-edition/) · [Player reports](https://www.reddit.com/r/PokemonGOBattleLeague/comments/1y4prnh/mega_great_league/)
- The published Mega Catch Cup is capped at 1,500 CP, allows Mega Evolution,
  excludes Mythicals, and requires a Twilight Trails catch. The schedule
  gate does not inspect specimen catch dates. [Cup rules](https://pokemongo.com/news/go-battle-league-twilight-trails)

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

The dashboard uses the same reviewed calendar for its published rotation.
A team-optimizer orchestration must:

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
