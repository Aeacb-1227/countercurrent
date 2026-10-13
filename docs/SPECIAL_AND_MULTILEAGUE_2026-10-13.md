# Special-state integration and league support — October 13, 2026

The previous team-builder gate rejected Mimikyu, Cramorant and Morpeko despite existing research handlers. Observable policies and charge masks also rejected all special states. The revised adapter connects reviewed battle-entry forms to full 3v3 search/review and evidence ensembles while keeping unsupported states and Mega third-slot mechanics unresolved.

## Mechanics and tactical hypotheses

Mimikyu starts disguised. A real shield preserves Disguise. The first unshielded non-instant charged attack deals 1 HP, busts it and adds a persistent native −1 Defense stage; normal move buffs/debuffs still apply. Switching clears ordinary stages but retains that native stage and the busted state. Fast attacks and instant Cramorant retaliation do not bust Disguise. The trace records the transition.

Observable policies receive the publicly visible intact/busted flag, never hidden opponent energy, IVs, equipment or bench. They pop intact Disguise with the cheaper reachable charge even at zero real opponent shields. `disguise_first_protect` uses Disguise before real shields; existing protect policies preserve it by spending real shields first. `disguise_fast_pressure` tests a declared strong-fast-pressure heuristic (typed power/turn ≥4, ending before energy overflow). These are competing reproducible hypotheses, not measured human frequencies or optimal play.

Morpeko toggles after every charged attack and resets on switching. Policies see the current Aura Wheel type; equipment masks retain the same slot through the type change. Cramorant arms after Dive/Surf according to its HP, preserves prey when shielding, retaliates after an unshielded charge even if fainted, applies the appropriate debuff and returns to base. Switching discards prey. Retaliation is instant and cannot recursively activate another reaction.

The source contracts fail closed if the reviewed form-transition or special-move metadata changes. Battle-only forms cannot be chosen as starting builds. Capabilities distinguish supported source-conformant adapters from independently verified game parity.

## Reviewed sources

- [Official Mimikyu debut](https://www.pokemon.com/uk/pokemon-news/mimikyu-debuts-in-pokemon-gos-a-shockingly-good-time-event), April 1, 2026: one charged-attack protection and persistent lowered Defense.
- [Official GBL rollout](https://pokemongo.com/en/news/pvp-updates-competitors-cup-2026), June 23, 2026: Mimikyu eligibility outside Competitors Cup.
- [PvPoke Battle.js](https://github.com/pvpoke/pvpoke/blob/master/src/js/battle/Battle.js), reviewed blob `eb0b855324b0b0738b493a04d63440677301bb62`: shield-like 1 damage, instant exclusions, form changes and Gulp Missile. The pinned Game Master supplies stage values, reset rules and percent-max-HP move parameters. This is source-code conformance, not independent live-game evidence.
- [Official Morpeko release](https://pokemongo.com/news/halloween-part-1-2024): charged-triggered form changes, Electric/Dark Aura Wheel and Attack increase.
- [Official Cramorant release](https://pokemongo.com/news/water-festival-2026): battle-only transformations; detailed rules are reviewed against source.
- [Public Mimikyu player discussion](https://www.reddit.com/r/TheSilphArena/comments/1v4pk6n/mimikyu_is_extremely_annoying/), July 2026: firsthand reports of cheap disguise-breaking moves and strong fast pressure motivate competing hypotheses. These are qualitative self-reports, not authenticated trajectories, current usage rates or calibrated skill models.

## Public evidence intake

`python -m countercurrent.public_meta_intake` decodes complete public training teams using source abbreviations, retaining ambiguity, unsupported-row and budget ledgers. It uses the dataset's own update date, not retrieval/crawl time. Stale samples are excluded unless explicitly permitted as historical hypotheses. Player/bot training counts are never relabeled as ladder observations or assigned an unsupported rating band.

The retrieved Mega-1500 training file (blob `b598f971d661c5a46d2305c1c48f899833112f35`) was last updated September 18, 2026. All 36 rows decoded; the current-meta intake excluded the stale sample, while explicit historical intake retained 30 probes with six disclosed budget omissions. Nine selected special-containing historical probes produced 576/576 resolved cells under four own/opponent policies and two chance seeds. This checks integration and reproducibility, not current ladder performance.

## League support

See [ruleset preflight](RULESET_PREFLIGHT.md). The same runner now executes Little Cup, Great, Ultra and uncapped Master statistics. Source-only discovery stays independent of roster, rankings and popularity. Master discovery includes level-50 and level-51 profiles and the legal one-buddy constraint in both team-space counts and candidate generation. Exact effective levels are preserved.

The owner priority is Little Cup first, then broader cross-league optimization. Ace is a local evidence slice, not the project's target ceiling. Ownership and resource convenience must not constrain the ultimate-team search unless separately requested. Current/meta source and player-behavior calibration, empirical 2026 timing parity, other special forms and Mega/Super Max mechanics remain unfinished.
