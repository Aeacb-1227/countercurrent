# David's Mega Master battle notes, received December 1, 2026

These are one player's recalled Mega Master sets from November 20 and 22,
around 2240–2344 at Ace. They were received after the frozen November 19
opponent panel. They are useful as a separate coverage check and as prompts
for controlled replay. They do not establish a ladder rate, authenticate
a turn-by-turn trace or estimate the strength of a team.

## What David reported

On November 20, David named Palkia Origin, Dusk Mane and Best Buddy Mega
Metagross. He reported moving from 2281 to 2237. No lead was stated. On
November 22, he named a Kyurem White lead, Mega Metagross and Palkia Origin.
The notes mark 2253, 2297 and 2344 in the sequence. Those entries are
kept as ratings mentioned in the notes without assigning per-battle ELO.
The opponent order below follows the written order.

| Date and row | Result | Opponents | Reported detail |
| --- | --- | --- | --- |
| Nov 20, 1 | L | Melmetal / Xerneas / Primal Kyogre | |
| Nov 20, 2 | W | Mega Gardevoir / Ho-Oh / Zarude | |
| Nov 20, 3 | L | Mewtwo Y / Ho-Oh / Palkia | |
| Nov 20, 4 | L | Mega Gyarados / Ho-Oh / Palkia | David reports that Fire Blast Palkia decided two losses. The notes associate the explanation with this part of the set. |
| Nov 20, 5 | L | Melmetal / Reshiram / Mega Garchomp | |
| Nov 22, 1 | L | Dusk Mane / Primal Kyogre / Annihilape | |
| Nov 22, 2 | L | Ho-Oh / Zacian / Mewtwo Y | |
| Nov 22, 3 | W | Kyurem White / Mewtwo Y / Zacian | |
| Nov 22, 4 | W | Zekrom / Yveltal / Primal Groudon | |
| Nov 22, 5 | W | Lunala / Mega Garchomp / Zacian | |
| Nov 22, 6 | L | Mewtwo Y / Zekrom / Zacian | 2253 marker. |
| Nov 22, 7 | W | Zacian / Mewtwo Y / Palkia | |
| Nov 22, 8 | W | Dusk Mane / Sacred Sword Keldeo / Ho-Oh | David switched to Metagross on the same turn the opponent switched to Keldeo. |
| Nov 22, 9 | W | Mewtwo X / Zacian / Primal Kyogre | David chose Fusion Flare rather than Ice Burn against the reported Primal Kyogre. This written trio has two Mega/Primal entries under the current modeled team limit. Its form identities need confirmation before team scoring. |
| Nov 22, 10 | W | Zacian / Primal Kyogre / Kyurem Black | |
| Nov 22, 11 | W | Zamazenta / Lugia / Mega Rayquaza | 2297 marker. David's Metagross and Palkia were low and Rayquaza had banked energy. David shielded, then stayed in despite wanting to switch because he did not know Rayquaza's timing. He took Dragon Ascent, hit back with Dragon Breath, let Metagross absorb two attacks and finished with Dragon Breath. |
| Nov 22, 12 | W | Zacian / Kyogre / Mewtwo X | |
| Nov 22, 13 | W | Mewtwo Y / Palkia / Xerneas | |
| Nov 22, 14 | W | Palkia / Primal Kyogre / Zacian | |
| Nov 22, 15 | L | Mega Garchomp / Dialga Origin / unknown | David reported distraction. The third opponent was unreported. |
| Nov 22, 16 | L | Kingambit / Palkia / Mewtwo Y | 2344 marker. David reported lag and a tapped charge that did not register. |
| Nov 22, 17 | L | Kyurem Black / Mewtwo Y / Togekiss | David reported distraction. |

David also recalls several Primal Kyogre, Palkia, Kyurem Black and Melmetal,
and a Mega Charizard X. These undenumerated sightings supply no new battle
rows or denominators. The raw note, structured log, session details, and
opponent-only view are available separately. The opponent-only view keeps
reported names and order but never includes results, rating, or owner teams.
[Raw note](../data/battle_logs/2026-12-01-owner-mega-master.txt) ·
[Battle rows](../data/battle_logs/2026-12-01-owner-mega-master.csv) ·
[Sessions](../data/battle_logs/2026-12-01-owner-mega-master-session.csv) ·
[Opponent-only rows](../data/meta/2026-12-01-owner-mega-master-opponents.csv)

## Checking the research notes

David supplied web summaries without verification. Comparison to the
November pin and the PvPoke implementation supports the following distinctions.

| Summary claim | Check |
| --- | --- |
| Higher Attack gets priority, independent of Shadow, buffs, CP, HP and Defense. | The pinned `Battle.js` orders by `stats.atk`. `Pokemon.js` builds that Attack from base plus IV at the level's CPM. Shadow and stages enter the separate damage calculation. The native engine uses the same underlying Attack criterion. |
| Identical Attack is a 50/50 coin flip. | The December 2019 official note specifies random first attacker. PvPoke's current guide also describes randomness. The pinned simulator generally allows both attacks to land on equal Attack, with a special Cramorant condition. The 2026 update and David's sets provide no controlled equal-Attack result. Exact live probability, independence, and the Cramorant mirror remain unverified. |
| A level-51 Best Buddy beats a level-50 mirror. | At identical form, Attack IV and action readiness, the level-51 CPM is higher, so the level-51 specimen goes first on CMP. Different IVs can reverse that comparison. Winning priority does not guarantee a battle win. |
| The December 1 season uses a 50-second switch timer. | The pin's `Player.js` uses 45,000 ms. The latest directly verified official timer statement uses 45 seconds, and the December season announcement does not establish a 50-second change. These November reports contain no timed measurement. A new live measurement would be needed to change the assumption. |
| Immediate switch from a bad lead, bank two to four fast moves before switching, catch on the throw turn, clear self-debuffs, and wait for alignment. | Same-turn catches and stat-stage resets have mechanical support. The pin gives Close Combat and Wild Charge a two-stage self-Defense drop. Stored energy and switch legality permit bank-and-leave scenarios. The exact two-to-four range, timing after cooldown and relative frequency are hypotheses. David's double swap and Rayquaza sequence support testing a subset of these decisions. |
| Protect-the-lead, shield hoarder, first-move flincher, and calculated trader, with calculated trading dominant from Ace or Veteran upward. | The simulator's protect, preserve and public-threat policies can test different decisions. PvPoke's `wouldShield` and bait logic are scripted decisions. David's report contains an endgame shield and uncertainty, with no denominator or evidence that one style dominates a rating band. |
| High-rated players overfarm, dip with stored energy, sac-catch, time throws, use straight nukes against bait-callers, and farm down. | The pin gives the exact costs, effects and Fast Attack lengths. PvPoke's `ActionLogic.js` has energy-farming, conditional bait and knockout forecasts. Public play includes examples of catches, direct strong throws and farming. The frequency, rating trends and sequences that deny a Fast Attack depend on evidence and timing alignment. |
| Ace mostly copies the meta and higher ranks tweak cores and use anti-meta picks or spice. | The Game Master and PvPoke move recommendations provide legal source options and a scripted choice. David's sample reports unfamiliar opponents and a Fire Blast Palkia, but it lacks opponents' ratings, collections, motivations and comparison cohorts. The rating trend remains unverified. |

[Pinned Battle.js](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/battle/Battle.js) ·
[Pinned Pokemon.js](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/pokemon/Pokemon.js) ·
[Pinned Player.js](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/pokemon/Player.js) ·
[Pinned action heuristics](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/js/battle/actions/ActionLogic.js) ·
[Official CMP](https://pokemongo.com/news/combatrebalance-dec2019) ·
[Official 2026 turn mechanics](https://pokemongo.com/news/pvp-updates2026) ·
[Official 45-second confirmation](https://pokemongo.com/news/go-battle-league-precious-paths) ·
[Daydream Destinations](https://pokemongo.com/news/go-battle-league-daydream-destinations) ·
[Public play examples](PUBLIC_PLAYER_EVIDENCE_2026-12-01.md)

## Checking the frozen Mega Master opponent panel

The seeded November 19 panel has 600 draws and 251 distinct ordered
scenarios. David's 22 rows have 65 visible opponent slots and 21 complete
trios. A name is compatible if one of its possible source identities matches.
For plain Palkia, Zacian and Zamazenta the comparison allows regular/Origin
or Hero/Crowned as applicable. The Sacred Sword observation identifies
Ordinary Keldeo in the pin. Other names without a variant qualifier use
the ordinary variant. Counts of written order are conditional, since the
third-party panel includes a contributor whose position semantics are unverified.

- **60 of 65** visible slots have a compatible form somewhere in the panel.
  **18 of 22** rows have matches for every named slot, including the partial
  row, and **21 of 22** have their first written name in some first slot.
- **9 of 21** complete rows have a compatible unordered trio and **3 of 21**
  match the written order. Before drawing, the source aggregate has compatible
  trios for 11 of 21 and compatible order for 8 of 21.
- The enumerated sample's missing names are Annihilape, Keldeo, Mega Gardevoir,
  Togekiss and Zarude. The extra Mega Charizard X sighting also has no slot in
  the drawn panel. Mega Rayquaza is present with Breaking Swipe and Dragon
  Ascent, but the reported Zamazenta / Lugia / Mega Rayquaza trio is absent.
- Neither the panel's Palkia Origin kit nor any drawn kit covers the reported
  Fire Blast Palkia. The pin legally equips Fire Blast on both Palkia forms
  (140 power, 80 energy); the panel uses Palkia Origin with Aqua Tail and
  Spacial Rend. The report does not distinguish Palkia's form when using
  Fire Blast. This is evidence to test an alternate kit with a declared
  assumption, with no evidence for its ladder frequency.

The panel remains frozen. The owner sample is coverage and mechanics
evidence only. The distraction and missed-input rows stay in the factual
log. Their outcomes are excluded from any strength estimate and should be
represented separately as execution sensitivity if modeled. Existing
two-stage draw import never reads this sample. The pinned Dragon Ascent costs
45 energy and lowers the user's Defense one stage. It can be represented
alongside shield, banked energy and switches. The actual endgame lacks
verified Fast Attack, HP, energy, shields, order and input timestamps for
exact playback. The Sacred Sword and Fire Blast uses likewise lack the
contingent decision states needed for action-rate calibration.

[Frozen panel inputs](../data/meta/2026-11-19-ml-provenance.json) ·
[Panel generator](../scripts/team_order_eval_20261119.py) ·
[Execution isolation](EXECUTION_SENSITIVITY.md)

## Reproduced engine gaps

1. Explicit-action replay still runs its older post-charge scheduler. It
   does not block fresh attacks or finish queued Fast Attacks on the same
   turn as the approved native post-charge gate. This can change damage and
   energy in a Rayquaza-like charge, catch or farm sequence.
2. The dated Mega Master evaluation calls the cell API with a literal
   `"a"`. The API formerly ignored it. After `a005a5b` restored explicit
   choice, the dated evaluator can quietly favor its candidate on exact
   Attack ties. It should explicitly use the historical simultaneous
   control.

The [end-to-end audit and trajectory results](END_TO_END_REALITY_AUDIT_2026-12-01.md)
remain the broader source and modeling review.
