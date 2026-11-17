# Countercurrent shield-decision spec (owner-approved 2026-11-16)

Source tags used below:
- **(Owner)** = David's stated rule, in his words or a close paraphrase.
- **(Inference)** = my interpretation or extension; confirm before coding.
- **(Fact)** = verified game mechanics.
- **(Expert)** = cited public guidance, not David's rule.

## 1. PvPoke today (src/js/battle/Battle.js ~L1083–1190, actions/ActionLogic.js `wouldShield` L1164)
- **Default sims shield every Charged Move while shields remain** (`useShield = true`). It uses `wouldShield` only for 4 exceptions: self-buffing moves and opponent debuffs like Power-Up Punch or Acid Spray; a defender whose best move lowers its own Defense; Aegislash Shield form; and Cramorant.
- `wouldShield` returns true when one of these holds. (a) HP after the hit ≤ (fast hits needed to recharge this move + 1) × fast damage + 1, × shields left. (b) Any charged move ≥ HP/1.4 and fast DPT > 1.5. (c) Any charged move ≥ HP − that cycle damage. (d) A self-Attack-debuffing nuke (e.g. Superpower) that does more than 55% of HP. It also always returns true when the attacker's `baitShields == 2`. Form exceptions save shields when damage × 2 < HP.
- **Bait setting** (`Pokemon.baitShields`): 0 = never bait, 1 = selective (default since 1.27: bait only if the other move plus the following fast moves would KO), 2 = always bait. Selective means the defender is assumed to **always bite** when the nuke is a credible threat.
- Random mode draws YES/NO from weights. It forces a shield when the cheapest move does at least 95% of HP.
- Training AI `decideShield` (training/TrainingAI.js L1181) guesses the move from estimated energy ± a range. It weighs damage share, the current matchup rating, the switch timer and last-Pokémon status ("protect at all costs"), and it halves the shield weight to keep shield parity. It has no lookahead.

## 2. Countercurrent today
- `countercurrent/shield_duel.py` `should_shield`: shield iff the largest **publicly possible affordable** charged move ≥ HP. Unknown kit → shield. There is no team or future term. A lethal throw is always shielded, even when letting it through would be better.
- `research_engine/ordinary_team_battle._shield` policies: `protect` (always), `preserve` (never), `public_threat` (same as above), `team_reserve` (`public_team_shield.py`: call a possible KO only if a strictly healthier bench member with no worse typing and enough HP to survive any affordable charge plus a fast hit exists; refuses when HP==1 because 1 chip would faint it), `counterplay` (`public_counterplay.py`: 2-step **maximin**, shield vs call over every affordable source move, scored by a utility of HP 0.65, survivor 0.35, shield 0.21 and energy 0.03; the unseen enemy backline is excluded).
- The engine already models the Fast-move cancel (`cancelled_by_charge_ko`).
- Gap: nothing plays the **whole remaining 3v3** both ways. The horizon is 2 actions, and the utility weights are hand-set, not outcome-based.

## 3. Verified mechanics (facts)
- A shielded charged move still does 1 damage. At 1 HP, shielding faints you. ([Reddit](https://www.reddit.com/r/TheSilphArena/comments/17xu6mi/bug_or_intended_behavior/))
- Charged moves resolve before Fast moves. If the Fast-move user survives, its damage applies right after the charged move. If it is KO'd, the Fast move is cancelled. ([Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Move_(GO)), [GO Hub rework](https://pokemongohub.net/post/pvp/pokemon-go-gbl-trainer-battle-update/))
- Swapping on the turn a charged move starts sends the hit to the incoming Pokémon (sacrificial or absorb swap). (same GO Hub source; [pokemon.com Worlds lessons](https://www.pokemon.com/us/features/eight-go-battle-league-lessons-from-the-2022-pokemon-go-world-championships))

## 4. Expert guidance (opinion, cited)
- There is no universal rule. Shield based on win condition, energy and what the Pokémon must still do. ([PVPium myths](https://www.pvpium.com/guides/pokemon-go-pvp-myths-debunked), [win conditions](https://www.pvpium.com/guides/win-conditions-explained))
- Let a losing Pokémon faint to keep the shield your closer needs. ([PVPium win conditions](https://www.pvpium.com/guides/win-conditions-explained), [r/TheSilphArena](https://www.reddit.com/r/TheSilphArena/comments/vvyr1u/to_shield_or_not_to_shield/))
- Don't shield moves that aren't affordable yet; count energy. ([PVPium energy reading](https://www.pvpium.com/guides/reading-opponent-energy))
- Players down on shields tend to get nuked, and players up on shields tend to get baited. ([r/TheSilphArena](https://www.reddit.com/r/TheSilphArena/comments/vvyr1u/to_shield_or_not_to_shield/))
- If you survive any charge comfortably, consider calling the bait. Shields are most likely when the throw could KO, the opponent is desperate to flip a bad lead, or they hold a lot of energy. ([r/TheSilphArena tips](https://www.reddit.com/r/TheSilphArena/comments/1cii3yb/tips_on_shielding/))
- Don't lose with shields in your pocket. ([pokemon.com](https://www.pokemon.com/us/features/eight-go-battle-league-lessons-from-the-2022-pokemon-go-world-championships))
- You can trade switch advantage for shield or energy advantage, and shield advantage favors spammy closers. ([PVP IV guide](https://pvpiv.wordpress.com/2020/07/30/gblguide/), [r/PokemonGOBattleLeague](https://www.reddit.com/r/PokemonGOBattleLeague/comments/wdfv3m/3_battling_advantages_you_need_to_win_gbl/))
- Bait only when the nuke is credible ([PvPoke 1.27](https://pvpoke.com/articles/development/developer-notes-1-27-0/), [PVPium baiting](https://www.pvpium.com/guides/shield-baiting-explained)).

### Owner rules (David, 3k+ battles)
- Shield when not shielding could be decisive to the battle, or when shielding would make the battle a lot easier or give a better advantage. Do not shield from panic. It is case by case. **(Owner)**
- Never shield a move that is pure bait. Not everyone will know whether a throw is bait; that takes experience. **(Owner)**
- Catching a charged move on a switch is incredibly useful and popular. People keep a Pokémon alive at very low HP (around 5) to switch in and catch a later hit, or to land faster Fast attacks and KO a slower Fast-move user before it attacks, when the scenario leads to that. **(Owner,** both are reasons he named.) Most of the time the point of saving it is to take a later hit. **(Owner)**
- Near-dead Pokémon are almost never shielded. Saving them is usually so they can take a later hit, not so they can be shielded. Only rare cases warrant shielding them. **(Owner)**
- When you have 2 shields, the opponent always wants them down. A less experienced player may try to strip them with baits; a more experienced player may throw nukes or other hard-hitting moves, which is a net positive for them anyway. After the first shield is already used, spending the last one is much riskier once the opponent has banked energy, because you are then practically defenseless. **(Owner)**
- David will mostly face experienced players, but even experienced players sometimes go off style, so those plays should be prepared for. Winning the majority of battles matters more than the minority. **(Owner)**
- Never assume the person playing (or, later, other people using countercurrent) always knows the correct shield choice. **(Owner)**
- A last-Pokémon lethal can also be a close battle where both sides played perfectly. **(Owner)** He also said that most of the time when it's that close, earlier mistakes led there. That is commentary on how the position arose, not a change to the Case 4 rule (still **S**). **(Owner)**
- The sim should also be prepared for both the meta movesets an opponent will run, and off-meta movesets that are not just plain dumb and have some good use even if niche. Those off-meta movesets belong to the minority area. **(Owner)**

## 5. Case list (S = shield, N = don't, C = compare both)
1. No affordable move can KO, and the hit doesn't flip the matchup → **N** (bait or chip). **(Owner:** never shield pure bait. **Inference:** "doesn't flip the matchup" is the stand-in for "not decisive and not a clear advantage.")
2. Affordable move would KO, and the Pokémon still has a job (wins the matchup, holds energy, is the closer) → **C**. Do not always shield. The throw may still be bait (Owner example: Clodsire can afford Earthquake but throws Acid Spray). **(Owner)**
3. Affordable KO, but your Pokémon is losing anyway and the bench handles their Pokémon → **N** (save shield, a sacrifice). **(Expert)** consensus; David did not restate this case.
4. Last Pokémon and the hit is lethal → **S** (nothing to save it for), unless HP==1. **(Owner:** "4 is correct.") This can also be a perfectly played close battle. **(Owner)**
5. HP == 1 → **N** (a shield faints you anyway). **(Fact)**
6. **Your pending Fast move will KO them, and they throw first.** If the charge is non-lethal → **N** (you survive and your Fast move lands). If it is lethal and HP > 1 → **C**: shielding = you live at HP−1, they faint, and you keep switch and tempo. Not shielding = you faint, your Fast move is cancelled, and they survive at low HP with leftover energy against your next Pokémon (which can often farm them down for an energy lead). There are cases where letting this Pokémon faint is better than bringing in the next one. Pick by full-game outcome. **(Owner,** confirmed by the mechanics.)
7. Heavy self-debuff nuke (Superpower, Close Combat) or a buff move whose effect still applies through a shield → shield only if the damage matters (**C**). The stat change happens anyway. **(Expert / Inference;** not restated by David.)
8. Ambiguous bait vs nuke, both affordable → **C**, valued against the opponent-style mix in §6, not a single default. **(Owner:** case by case, and not everyone can tell bait from nuke.)
9. When you have 2 shields, the opponent always wants them down. **(Owner)** Less experienced players tend to bait; experienced players tend to nuke or throw hard-hitting moves (a net positive for them even if the shield is used). **(Owner)** Once the first shield is gone and the opponent has banked energy, the cost of spending the last shield rises sharply (you are practically defenseless). **(Owner)** Decision: **C** under the weighted style mix in §6. **(Inference:** do not lean N just because you are up a shield, and do not treat "expect baits" as the only 2-shield model. A 1-shield-left lethal throw is also **C** under the same mix, with the higher last-shield cost applied.)
10. Defense debuff or a dangerous fast-move farm-down follows → **C** (PvPoke special-cases this). **(Expert / Inference;** not restated by David.)
11. A swap/catch on the opponent's charged move is a **core** third branch whenever the switch timer is 0 and a bench member can take the hit, including a low-HP Pokémon kept alive for that purpose. Do not limit this branch to bulky resistors. **(Owner:** catching on a switch is incredibly useful and popular, and is a main reason to keep a Pokémon at very low HP.)
12. Form mechanics (Aegislash Shield, Minior Meteor, Cramorant, intact Disguise) → already handled. Keep **C** with the form state carried.
13. Near-dead / low-HP Pokémon: value them primarily as later switch-in absorbers (catch). **(Owner:** most of the time the point of saving them is to take a later hit.) Also value them, when the scenario leads to it, as a faster-Fast-move finisher of a slower Fast-move user. **(Owner:** one of the reasons he named for keeping them at ~5 HP.) Rarely shield them; only in rare cases would you want to. **(Owner)**

## 6. Proposed algorithm
At every shield prompt, branch `{shield, no_shield}` and, when legal, **`swap` / catch as a core branch**. **(Owner** on catch; **Inference** that every close call is solved by playing both ways to the end.) From each child, play the battle **to the end of the 3v3** with the existing deterministic `bank` policies. The metric is win/loss first (PvPoke-style battle rating as tie-break, then remaining-HP fraction). This recurses: nested shield prompts also branch, so the search is a game tree over attacker throws and defender shield/swap choices.

- **Opponent style mix. (Owner)** Weight the mix mainly toward experienced players, because that is who David faces most and because majority wins matter more than the minority. Also include off-style plays (baits, unusual lines), including from experienced players, and report robustness against those separately so a team is not brittle. **(Inference:** exact mix weights are not given; start with a clearly majority-experienced mix and keep the weights visible and adjustable.)
  - Experienced: more likely to throw nukes or hard-hitting moves to strip shields (net positive even if you shield). **(Owner)**
  - Less experienced: more likely to bait to strip shields. **(Owner)**
  - Off-style: experienced players sometimes depart from that pattern. **(Owner)**
- **Opponent moveset pool. (Owner)** Prepare for both the meta movesets opponents will run and off-meta movesets that are not just plain dumb and have some good use, even if niche. The off-meta ones belong to the minority area. **(Inference:** weight the pool mainly toward meta movesets (majority), include viable niche off-meta movesets at minority weight, and exclude movesets with no real use. This is a separate axis from the style mix above: off-meta movesets are not the same thing as off-style plays. Exact weights are not given; keep them visible and adjustable.)
- **Headline metric. (Owner)** Win rate across the weighted mix (the majority), including the majority-weighted moveset pool. **(Inference:** maximin / worst-case over every style or every niche moveset is a useful diagnostic, not the headline score, because David cares more about winning most battles than about the minority. Report robustness against viable off-meta movesets separately, as with off-style plays.)
- **Imperfect play.** Never assume the person using countercurrent always knows the correct shield choice; other people besides David will use it. **(Owner)** Not everyone can tell bait from nuke, and opponents also go off style. **(Owner)** **(Inference:** model imperfect play on both sides, not only optimal or maximin play. The error rates and how they are mixed in are not specified and need confirmation or calibration.)
- **"Pure bait"** definition **(Inference,** David did not define the term): the cheaper move when the defender survives it plus the cycle that follows. The recommended decision is never to shield pure bait **(Owner)**, but the imperfect-play model must allow that a player may fail to recognize it. **(Owner** + **Inference** on the model.)
- **Cost:** each 3v3 has ≤ 4 shield prompts that matter, so with 2–3 branches per prompt that is ≤ 3⁴ = 81 continuations, each ~ms. Bound it:
  1. Memoize on the full state (active indices, HP, energy, stages, shields, switch timers, turn).
  2. Prune branches that can't change the result: if both branches give the same faint order and shield count, keep one.
  3. Cut off at depth 4 shield decisions, then fall back to the current `counterplay` utility.
  4. Run the tree only when the case list says **C**. Cases 1, 4, and 5 are closed-form. Case 13 (rarely shield near-dead) can prune most shield-on-low-HP branches, but do not hard-ban them, since rare cases exist. **(Inference** on the prune.)
  5. Cap at 360 turns as now.
  Expect about 10–80× a single sim per decision. Benchmark it on one cup slice (awake machine) before the full search.

## 7. Unverified / open
- Owner bait/shield probabilities are not measured: logs record no shield presses. The anti-bait threshold, the experienced vs off-style mix weights, and the imperfect-play error rates need calibration, or should be reported as ranges. **(Inference / open)**
- Exact numeric weights for the opponent-style mix, and for meta vs viable off-meta movesets, are not specified. **(Open,** needs David only if a default must be locked before a first search; otherwise start adjustable.)
- Which specific off-meta movesets count as "not just plain dumb and have some good use even if niche" is not enumerated. **(Open / Inference** to use a viability cutoff; confirm the cutoff if a first search needs a locked list.)
- How strongly to model user error vs opponent error is not specified. **(Open)**
- Minior Meteor-to-Core animation length (game data 5.0 s vs a 3.5 s measurement) and whether Keldeo's Sacred Sword becomes Secret Sword in Resolute form are separate open mechanics questions, not shield-policy questions.
