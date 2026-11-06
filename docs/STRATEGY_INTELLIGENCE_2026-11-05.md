# Countercurrent Competitive Strategy Library v1
**Research review:** November 5, 2026. **Status:** implementation connected as *source-grounded diagnostic output*, not yet a validated human-response/search engine.

The product remains **joint full-team search**: species/forms, each exact fast and two ordinary charged moves, order, switch and charge policy, evaluated against opposing **complete teams and core structures**. This document is shared project knowledge so tactical requirements do not need to be repeatedly restated in future conversations. This is **not** an instruction to pick unusual Pokémon at all costs, follow one streamer, or rank moveset tags as if they were wins.

## Evidence categories and source hierarchy

| Evidence type | What it can establish | What it cannot establish |
| --- | --- | --- |
| Official 2026 rules | PvP turn and swap/charge resolution facts under the 2026 system | Human choices or actual animation duration in each state |
| Official competition strategy and championship case studies | Skills and team concepts used by serious players | That a named tactic is optimal against current Mega Great opponents |
| Strong-player interviews and live competitive examples | How individual elite players analyze the metagame and use timing | Global rates or causal benefits from a player's quote |
| PvPoke technical articles and team guides (often pre-2026) | Concepts, hypotheses, matchup and equipment comparisons | Full parity with the June 2026 battle engine |
| Community discussions, especially 2026 footage questions | Plausible important timing cases, expert heuristics, failure cases | Calibrated probability of bait, shield, catch, or opponent rating behavior |
| Our local mechanics and future validated replay corpus | Repeatable source-mechanical calculations and, eventually, tested tactical consequences | Independent real-world game parity without verified footage |

### Verified mechanical facts

1. Each PvP turn lasts 0.5 seconds; Fast Attack energy/damage registers at turn completion, and attacks may take 1–5 turns.
2. Charged Attacks now start on the following turn. Charged effects resolve before the pending Fast Attack that finishes during that Charged Attack.
3. Voluntary swaps normally cost one PvP turn. Forced replacement and swaps queued during the end-of-Charged sequence cost zero turns; swaps resolve before damage.
4. An active voluntary switch initiates a 45-second switch clock. The **real-time switch clock continues during Charged Attack animations**, which a one-turn-only simulation does not reproduce. See issue [#119](https://github.com/Aeacb-1227/countercurrent/issues/119); exact real elapsed seconds for every charged sequence and any game-specific exceptions still require independent trace/footage validation.

**Source:** [Niantic: Strengthening the Foundations of Trainer Battles (June 2026)](https://pokemongo.com/news/pvp-updates2026), [Bulbapedia's switch cooldown description](https://bulbapedia.bulbagarden.net/wiki/Trainer_Battle_(GO)). Independent community questions [October 2026](https://www.reddit.com/r/TheSilphArena/comments/1xdqjam/0_turn_switch_after_opponent_throws_charged_attack/) suggest that zero-turn end-of-charge swaps are available to **both** sides, not just the attacker, but more traces are needed to establish every sub-case.

### How top competitors actually think

- Niantic's [World Championships advanced tactics](https://pokemongo.com/news/pokemon-go-world-championship-2023-pvp-advanced) explicitly highlights energy management and Charged Attack timing.
- A [2025 World Championships highlights analysis](https://pokemongohub.net/post/article/pokemon-world-championships-2025-go-day-2-highlights/) describes top-level overfarming and tight timing, including a concrete demonstration by Mihir. The event is an example, not a statistical sample.
- In the [2026 champion spotlight](https://www.pokemon.com/uk/features/champions-spotlight-learn-more-about-pokemon-go-superstar-p4t0m4n), decorated player P4T0M4N emphasizes analyzing likely meta structures rather than uncritical repetition, and describes preferring oppressive damage with Shadow Beedrill/Shadow Drapion into an expected field. These are *his* preferences and actual team choices, not a universal optimal template.
- [Official Play! Pokémon team construction guidance](https://www.pokemon.com/us/features/team-construction-tips-for-pokemon-go-competitive-play) discusses complementary cores, counters to predicted meta picks, and multiple plausible lines rather than only isolated matchup ranks. These are particularly important when S6P3 is eventually implemented.
- [PvPoke's complete team guide](https://pvpoke.com/articles/strategy/ultimate-guide-to-team-building/) stresses core complements, pivot safety, shield/bait consistency and alternative energy states. It explicitly warns that default zero-energy simulations miss different switch and energy positions.
- [PvPoke's tournament strategy guide](https://pvpoke.com/articles/strategy/tournament-guide/) explains safe-switch counterplay, ABB lures and how bench pressure in S6P3 differs from blind GBL. ABB is **not inherently bad**; it is bad when the predicted counter does not get trapped or when the opponent has redundant answers.

### November 6 public credible-threat policy increment

The first deliberately bounded shield rule is implemented in
[PUBLIC_NUKE_SHIELD_2026-11-06.md](PUBLIC_NUKE_SHIELD_2026-11-06.md).
It checks publicly possible energy and source-wide lethal Charged Attacks
against own exact HP; it will not "fear" a nuke that the opponent cannot yet
afford. It uses no hidden actual thrown move. Unlike `protect`, it may call
an early nonlethal throw; unlike oracle `lethal`, it cannot know which charge
the opponent selected. Missing contradictory evidence conservatively shields.
It remains vulnerable to late cheap baits, public source superset uncertainty,
status/debuff and teamwide endgame consequences; no human probabilities,
best-response equilibrium or live win-rate calibration is claimed. Compare
the new policy against existing `protect`/`preserve` in *entire 3v3*
batteries and preserve frozen holdouts.

### Practical strategy register — conditional rather than universal

**Owner clarification (November 6):** a threatening bank must fit the actual
race and preserve team progress/alignment. With shields up, build enough energy
for a meaningful nuke before treating a cheaper move as a credible bait. A
claim that a bait is worthwhile needs evidence about shielding and a viable
called-bait continuation. These are planning requirements, not owner choices
between unconditional rules. The
[timed banking checkpoint](TIMED_BANKING_2026-11-06.md) implements a bounded
last-opponent comparison with separate call/shield results; it does not supply
human shield probabilities or solve longer midgame alignment.

| Strategy | Use it when | Failure to model / poor habit |
| --- | --- | --- |
| **Count energy and moves** | Opposing Fast Attack and plausible charged move pool are known or bounded | Assume exact energy/moves not revealed; overfarm into lethal charge |
| **Time charged attacks** | A move can be thrown near a favorable opponent Fast Attack boundary | Auto-throw as soon as energy available or wait through lethal exposure; reusing old pre-2026 animation assumptions |
| **Bank energy** | A charged attack can be preserved for the opponent's next team member | Leaving a member to faint later with unspent energy |
| **Overfarm** | One extra Fast Attack improves the 3v3 endgame without conceding a critical move | Overfarming at 100 energy or while losing CMP/fast damage race |
| **Debuff against shields / switching** | Stage drops may matter even through shields, especially if the victim stays for several Fast Attacks | Opponent switches to clear stages; a cheaper or damaging alternate move may be better when the victim can leave |
| **Self-debuff then switch** | A powerful self-debuffing charge can be followed by a legally ready swap to clear penalties | Switch is locked, opponent attacks before escape, or the replacement is easily countered |
| **Bait/nuke mix** | The *actual expensive move* is plausibly reachable, dangerous and cheaper move's no-shield outcome is acceptable | Automatic cheap bait, fake nuke prior to sufficient energy, or assuming opponents shield all charged attacks |
| **Call a bait** | A no-shield line preserves teamwide win condition under plausible nuke outcomes | Calling because 'that move is always a bait' without considering KO threshold |
| **Shield prioritization** | The saved member's energy, alignment or shield value is necessary to win the whole battle | Shielding any painful hit automatically; also refusing shields merely to conserve them |
| **Catch / post-charge swap** | Own switch clock and opponent attack window allow it; incoming teammate can bear the hit | Assuming 90 half-second battle turns fully model Charged Attack animation; catch as if opponent's hidden throw is visible |
| **Safe switch** | The pivot can escape, extract a shield, or advance alignment under the expected counter-switch | A pivot that only works if the opponent stays in |
| **ABB or lure** | First B lures the relevant counter and second B exploits its removal | Double weaknesses with no effective lure, no spare counter, or no recovery plan |
| **Counter-preparation** | Public evidence supports opposing full team cores and anti-meta reactions | Countering a single popular species while the other two teammates sweep |
| **Move novelty** | Exact nonstandard move confers a measured edge despite strong opponent counterplay | Rarity bonus or default moveset restrictions |
| **Adaptive team order** | Different leads substantially change whole-team exposure and backline plan | Locking a single order because of isolated lead rank |
| **Win-condition sacrifice** | Losing a member buys enough energy or alignment to enable the actual closer | Saving every Pokémon or every shield without a path to victory |

**Community evidence limitations:** [December 2025 Ace-to-Expert discussion](https://www.reddit.com/r/TheSilphArena/comments/1ppahqb/tips_for_all_levels_of_ace_through_expert/) covers energy counting and overfarm; a [2023 bait discussion](https://www.reddit.com/r/TheSilphArena/comments/13802bq) reports that repeated baiting often becomes predictable at higher Elo, but is a *single player's report*. Another [2026 move-timing thread](https://www.reddit.com/r/TheSilphArena/comments/1uk0mvv/charged_move_timing_question/) suggests the old optimal count guidance still applies with caveats; no guarantee for every new rule edge case follows. These guide the **adversarial tests**; they must not be converted into population frequencies. For stat-stage counterplay, [Niantic's 2019 update](https://pokemongo.com/news/combatrebalance-dec2019) explicitly confirms switching clears Attack/Defense stage changes; [Smogon's PvP analysis](https://www.smogon.com/articles/pokemon-go-stay-home) discusses the value of debuffs that apply through shields. Re-evaluate the effects against current 2026 rules and move data before making tactical claims.

## Mechanical strategies built in the first increment

The implementation is `countercurrent/strategy_intelligence.py`, tested by `tests/test_strategy_intelligence.py`, and referenced by `team_characteristics.describe_team`. All experimental full-team results that call that descriptor now expose `results[].team_characteristics.strategic_playbook` in their JSON output. This is **attached to the ordered complete trio**; no individual-fact value is used as a shortcut to auto-rank species.

1. `strategy_library()`: 18 durable, cited strategies, divided into conditional strong tools versus common failures. It is a taxonomy, not a numerical skill model.
2. `charge_timing_windows(fast_turns, fast_energy_gain, cost, opponent_fast_turns, ...)`: uses the **actual equipped Fast/Charged Attack source timings and energy costs**. It shows earliest charged availability, overfarm options, and the position relative to opponent's 1–5 turn Fast Attack phase. Unless supplied, an aligned start is explicitly *hypothetical*. This does **not** certify a safe throw or a battle win; phase resets and unseen moves invalidate the default.
3. `bait_credibility(...)`: rejects the idea that a cheap throw has a credible expensive-move threat before sufficient energy, checks potential lethal payoff only when supplied actual target damage/HP, and **always returns unknown opponent shield probability** rather than fabricating one.
4. `post_charge_switch_window(...)`: explicitly requires the **real measured elapsed seconds** of the Charged Attack sequence to determine whether the 45-second real-time clock may have expired; otherwise it returns `unknown`. It does not assume each charged sequence equals half a second.
5. `analyze_complete_team_strategy(...)`: returns precise fast/charged energy diagnostics, potential threat-cost pairs, member ordering, and **complete-team adversarial stress cases**: opponent never shields obvious baits, counter-switches the pivot, banks energy, or removes the planned lure. It never changes a match outcome or claims validated win odds.

Tests enforce credible-energy gates, synchronization phase handling, real elapsed clock handling, three exact source builds, and lack of fabricated shield probabilities.

## What must be implemented next — not already working

1. **Clock parity / event time:** maintain independent real-time elapsed and PvP turn counters with timestamped footage and bounded uncertainty, including two-sided post-charge swaps, form changes, and charge animation; see [#119](https://github.com/Aeacb-1227/countercurrent/issues/119), [mechanics parity #29](https://github.com/Aeacb-1227/countercurrent/issues/29).
2. **Decision search:** add legal observable-state actions for each member and source move, opponent possible energy ranges, bait/nuke calls, overfarm, undercharge, shield, catch and switch. Search contingent game trees with regret against adversarial responses; candidate move changes must reopen teammates and order. No hidden future info.
3. **Population calibration:** gather permitted, deduplicated public decision traces with league, format, date, score/rating cohort, source build, shields, opponent revealed moves, and uncertain hidden states; use training/heldout split, Brier/log loss vs simple baseline. Refuse confidence if data is inadequate. Do **not** copy personal battle records into a public repo.
4. **Candidate ranking:** compare complete teams in a fixed opponent battery, freeze policy before holdout and inspect worst-case counterplay. No speed/tempo bonus until proven by full battle and real timing; report which policy and timeline wins and loses.
5. **Mobile UI:** explain the full team: exact moveset order, practical switch-clock and shield decision tree, first charge timing, threatening nuke energy, pivot and failed-bait fallback. Interactive tactic reports can help on Pixel/Android without requiring a shell.

## Nonclaims

There is currently **no verified global optimal team**, no calibrated rating-2200 shield predictor, no real-video timing parity for every 2026 interaction, and no proof that a specific rarely-used move will make experienced opponents shield. Newly integrated diagnostics are **research and training inputs**, not a replacement for simulation, expert play, or validated team recommendations.
