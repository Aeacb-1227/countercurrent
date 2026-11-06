# Public same-turn CMP and earned-energy continuation — November 6, 2026

**Status: opt-in two-window public-only counterplay research, tested against Countercurrent's ordinary native resolver; not independently certified live 2026 timing parity.**

## Why this correction is material

The first two-window `public_counterplay` planner considered an opponent shielding or calling our Charged Attack, but not an **opponent throwing a Charged Attack on the same turn**. That could falsely award our first charged damage/KO and charge energy consumption without considering **Charged Move Priority (CMP)**. It also froze enemy possible charged moves to those affordable in the *first* decision window, omitting newly affordable nukes after a future Fast Attack. Both mistakes directly affect overfarming, baiting, shield/call and stored energy.

2026 mechanics references:
- Niantic's [Strengthening the Foundations of Pokémon GO Trainer Battles](https://pokemongo.com/en/news/pvp-updates2026) says Charged Attacks start on the following turn, charged effects resolve before Fast Attacks that finish during the sequence, and Fast Attack damage and energy register together.
- [PvPoke's CMP explanation](https://pvpoke.com/attack-cmp-chart/) states **higher underlying Attack acts first** when both players throw together; actual Attack comes from level and IVs, with identical Attack ties broken randomly. Shadow and attack-stage buffs do **not** change CMP priority.

## Implemented and audited

The **same opt-in policy name `public_counterplay`** now, for each currently affordable own Charged Attack:

1. Enumerates an opponent *not charging*, with every possible opponent shield/call choice. Because the opponent may have an in-flight Fast Attack, branches both **no Fast completion** and source-compatible Fast completion **after** our charged effects. No Fast energy or damage is awarded to an opponent that fainted from our Charged Attack.
2. Enumerates all currently affordable **source-possible** opposing Charged Attacks on the same turn. No hidden equipped move, hidden queued action, exact opponent Attack or IVs enters the decision.
3. Determines possible CMP orders from our actual **unmodified Attack** and the source-bounded opposing `attack_range`: only our first throw if strictly above the opponent's maximum, only opponent first if strictly below the minimum, **both** otherwise (including the exact-stat-tie boundary). Shadow and stage attack multipliers are excluded from this comparison.
4. Branches each opponent shield/call, any possible stage effects (including shielded hits), and **one own shield/call commitment across all unobserved opposing moves and orders**. It does not see the hidden move before selecting a shield.
5. Applies damage, stage changes and energy in first-to-second resolution order. If the first charge KOs the other actor, the second queued charge **is canceled without spending that actor's energy**. A one-HP shield can still faint.
6. Keeps all source-possible Charged Attack definitions in the public context, then **rechecks energy affordability in every hypothetical state**. Thus a nuke newly affordable after one Fast Attack is not lost from the next window.

These are **hypothetical branches**, not a claim that a hidden move is equipped or an exact underlying event-loop reimplementation. The actual 3v3 result remains in `research_engine/ordinary_team_battle.py`.

## Proof and repeatability

`research_engine/test_public_counterplay.py` covers:
- public source CMP attack below, above, overlapping and precisely equal to our underlying Attack;
- first attack KO canceling second with the **unspent energy** intact, including a comparison with the native three-member ordinary battle resolver;
- probabilistic/guaranteed stage effects applied before the second charge and shields that never depend on a hidden throw;
- a source-possible nuke becoming legal after *future* earned Fast energy but not before;
- post-charge possible Fast completion and suppression after the Fast user faints, compared against native charge-then-fast turn behavior;
- original public-threat/team-reserve shield regressions, frozen experiment policies and cache integrity through the focused workflow.

The fixture is `examples/public-counterplay-adversarial.json` and has **128 full 3v3 hypothetical battle cells**. Its win/tie/loss battery utility is *not* the planner's synthetic resource utility, and neither metric is a verified ladder win rate. Always retain counterexample losses and unresolved cases.

## Still unresolved

- The two-window planner does not retain all active Fast Attack initiation phases, authoritative real charged trigger timestamps, CMP queue latency, or incoming move timing. It represents no-Fast vs possible Fast completion rather than asserting exactly which turn the Fast Attack would land.
- The unknown enemy roster remains unknown. Its possible new counter-switches are declared and excluded from favorable proactive switch selection rather than filled with imagined species.
- Public maximum-energy possibilities and attack/defense source upper bounds produce deliberately pessimistic estimates. The policy has **not** learned actual human bait rates, swap reactions, catches or live IV distributions.
- Next priorities: **independent dated 2026 video/turn-log parity**, recognized/public **ongoing Fast Attack phase**, opponent *known revealed* backline counter-switch responses, and complete multi-turn contingent play with calibrated endgame/regret. These are necessary before treating the planner as verified expert 3v3 play.

The original [two-window checkpoint](PUBLIC_COUNTERPLAY_2026-11-06.md), [team reserve checkpoint](TEAMWIDE_SHIELD_RESERVE_2026-11-06.md) and [current plan](CURRENT_PLAN.md) remain canonical references.
