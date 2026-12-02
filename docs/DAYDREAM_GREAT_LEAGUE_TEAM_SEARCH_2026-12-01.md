# Daydream Destinations Open Great League team search

The companion practice sequence keeps two members and their moves at each
step. [Owner practice path](DAYDREAM_GREAT_LEAGUE_LEARNING_PATH_2026-12-01.md)

## Best tested teams

**Start with Galarian Corsola / Dunsparce / Guzzlord.** It led the main
battery, scored 27 of 36 on the provider cross-check, and still won 34
of 48 when the opponent saved shields for credible threats.
Corsola checks Fighting pressure, Dunsparce absorbs Ghost pressure and threatens Steel and Flying,
and Guzzlord adds Dragon fast damage and Dark pressure without a bait
requirement. Preserve Corsola when a fighter is revealed. If Guzzlord draws a
Fairy, save Dunsparce's energy for neutral damage or later alignment. The
Marowak / Carbink / Dunsparce trio beat it under every tested lead. The
Dunsparce / Florges / Azumarill stress team also won. Fairy plus bulk is a
reason to move away from the Guzzlord line for a set.

| Stage B rank and lead-first team | Search /48 | Provider /36 | Season /8 | Type-aware stay /48 | Bank then throw /48 | Threat shields /48 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1. Galarian Corsola / Dunsparce / Guzzlord | **42 (87.5%)** | 27 | 5 | 34 | 42.5 | 34 |
| 2. Galarian Corsola / Dunsparce / Vigoroth | **41 (85.4%)** | 30 | 6 | 37 | 38 | 28 |
| 3. Galarian Corsola / Dunsparce / Boltund | 40 (83.3%) | 11 | 5 | 34 | 41 | 35 |
| 4. Galarian Corsola / Dunsparce / Eelektrik | 39 (81.3%) | 10 | 4 | 36 | 43 | 36 |
| 5. Galarian Corsola / Dunsparce / Marowak | 38 (79.2%) | 23 | 4 | 33 | 45 | — |
| 6. Galarian Corsola / Dunsparce / Clefable | 37.5 (78.1%) | 24 | **7** | 35.5 | 38 | — |
| 7. Galarian Corsola / Melmetal / Boltund | 37.5 (78.1%) | 11 | 4 | 27.5 | 39.5 | 30 |
| 8. Galarian Corsola / Dunsparce / Alolan Golem | 37 (77.1%) | 17 | 5 | 32 | 43 | — |
| 10. Cramorant / Marowak / Eelektrik | 37 (77.1%) | 29 | 5 | 38 | 44 | 25.5 |

Each distinct trio is shown with its best tested lead and equipment. Rank
10 is the best finalist without Galarian Corsola. The cross-checks reuse the
point policy, and all scores for those panels and the main battery were
unchanged with seed 1. The three policy columns are seed 0 on the main
battery. Type-aware and banking policies spend shields early. The extra
`public_threat_pressure` check allows a shield only when a source-possible
lethal move is publicly affordable, subject to the policy's conservative
fallback for missing information. These are tactical sensitivity checks.
[Exact frozen builds](../examples/daydream-great-league/finalists.json) ·
[Opponent behavior details](OPPONENT_BEHAVIOR_RANGE.md)

- **Vigoroth is competitive with Guzzlord.** One win separates them in the
  main battery, and Vigoroth wins the provider comparison by three. It gives
  up six points to Guzzlord against threat-based shielding. Its Brick Break
  weakens Defense and its Rock Slide helps into fliers, but both Normal
  members need Corsola available against Fighters. The Marowak / Carbink /
  Dunsparce core beat it with Marowak or Carbink leading.
- **Clefable is the coverage option.** Mystical Fire gives the team a
  way to pressure Steel and lower Attack, and Moonblast gives it a direct
  Fighting and Guzzlord answer. It won seven of eight season probes, two
  more than Guzzlord, on a small constructed panel. Annihilape / Carbink /
  Snorlax and the Dunsparce / Florges / Azumarill stress line are checks
  to practice. Save Clefable for the opponent it actually answers.
- **Boltund and Eelektrik are matchup picks.** Their top variants lost
  two-thirds or more of the provider cross-check. Those losses include
  Marowak / Clodsire / Dunsparce and Charjabug / Diggersby / Ursaluna.
  Dig and Aqua Tail let them threaten Ground, but they still need favorable
  alignment against Ground-heavy teams. Cramorant / Marowak / Eelektrik did
  better on the provider sample and has Water, Ground and Electric coverage.
  It fell to 25.5 of 48 against threat-based shielding. Repeated rank changes
  and large panel changes make these situational choices.

**Exact moves.** Each kit is Fast Attack / first and second Charged Attack.
Galarian Corsola runs **Astonish / Night Shade / Power Gem**. Dunsparce uses
**Rollout / Drill Run / Rock Slide** in every displayed team except rank 5,
where it runs **Astonish / Drill Run / Rock Slide**. Guzzlord uses
**Dragon Tail / Brutal Swing / Crunch**. Vigoroth uses
**Scratch / Brick Break / Rock Slide**. Clefable uses
**Fairy Wind / Mystical Fire / Moonblast**. Boltund uses
**Volt Switch / Dig / Psychic Fangs**, Eelektrik **Volt Switch / Aqua Tail /
Discharge**, and Alolan Golem **Volt Switch / Brick Break / Rock Slide**.
Marowak uses **Mud Slap / Bone Club / Rock Slide**, Melmetal
**Thunder Shock / Double Iron Bash / Dynamic Punch**, and Cramorant
**Peck / Surf / Fly**.

Stage A scored 5,940 gear-and-lead configurations covering all 22 declared
forms. It ranked 4,560 legal trio-and-lead combinations. The 330 rejected
cells were the two Stunfisk forms appearing on the same team. Stage B
rescored 166 configurations across the top 96 trio-and-lead combinations
(93 distinct trios), with zero unresolved draws on the main battery. The
ordinary overlay coverage ledger has 2,037 modelable forms. This search
covered 22 of them. The separate exhaustive cup calculation remains a
different task with a much larger move and opponent space.
[Exhaustive run preflight](OPEN_GREAT_LEAGUE_EXHAUSTIVE_STATUS.md)

## Format and evidence

This is a three-on-three Open Great League study at 1,500 CP on the December 1
Daydream Destinations overlay. Niantic's published opening rotation uses Great
League: Mega Edition. The ordinary-format results below describe a different
field and are useful for practicing ordinary teams and understanding the patch.
[Official rotation](https://pokemongo.com/news/go-battle-league-daydream-destinations) ·
[Reviewed overlay](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md) ·
[Matched one-on-one study](DAYDREAM_OPEN_GREAT_LEAGUE_2026-12-01.md)

The **48-draw search battery** uses historical GO Battle Log Great League
trios from November 10–17. Six repeated source rows cover recurring threats such
as Altaria/Melmetal, Mimikyu and Ground pressure. The first five screen the
pool. The remaining 42 draws come from a count-weighted draw with replacement
among rows with available released ordinary-form reference builds (Python
`Random(20261201).choices`, retaining source row IDs). The six fixed lines
receive one extra test each and one sampled row appears twice. The first listed
opponent starts in the model. That order is a hypothesis, and the published
counts are specific to the contributors and dates.
[Search battery](../examples/daydream-great-league/draws.json) ·
[Source rows](https://github.com/Aeacb-1227/countercurrent/blob/22fe9312125a862873472d1c6d91b39b18bb98a7/data/meta/2026-11-17-gl-gbl-teams.csv) ·
[Source provenance](https://github.com/Aeacb-1227/countercurrent/blob/22fe9312125a862873472d1c6d91b39b18bb98a7/data/meta/2026-11-17-gl-provenance.json)

The **36-draw provider cross-check** uses the first 12 supported, distinct
PokéSHIORI term 10 trios absent from the search battery, in provider count
order. Each trio gets all three leads and equal weight. The source merges
Shadow and regular observations and supplies no lead. Diggersby uses Fire Punch
in place of the reference Return because the mapped form is regular. This
sample covers roughly the same dates as GO Battle Log and may share contributors.
[Cross-check battery](../examples/daydream-great-league/crosscheck-draws.json) ·
[Source rows](https://github.com/Aeacb-1227/countercurrent/blob/22fe9312125a862873472d1c6d91b39b18bb98a7/data/meta/2026-11-17-gl-pokeshiori-term10-teams.csv)

The **eight season stress lines** are constructed teams around the updated
movesets for Boltund, Eelektrik, Flamigo, Starmie, Guzzlord, Dunsparce, Wartortle
and Alolan Golem. They test plausible cores the November usage data could not
capture. Their frequency after the patch is unknown.
[Season stress battery](../examples/daydream-great-league/season-stress-draws.json)

## Search and scoring

The roster-blind pool has 22 non-Shadow forms. It combines 15 high-ranked
December PvPoke forms with seven movers from the matched study. Regular Altaria
is eligible as an opponent and omitted as a candidate per the owner's
preference. The exact pool uses one kit per form plus alternatives on Dunsparce
and Clodsire. The seven added forms use their matched-study kits. The regular
Stunfisk forms share one Pokédex species and the engine rejects drafts that
contain both. The pool gives useful comparisons within a bounded search of
common roles and patch movers. Unexamined forms, partners and equipment remain
open.
[Exact pool](../examples/daydream-great-league/pool.json) ·
[December PvPoke reference equipment](https://github.com/pvpoke/pvpoke/blob/499f7ebcb201b8e615ea2f3423dbdcc1143bbd83/src/data/rankings/all/overall/rankings-1500.json)

Both sides begin with two shields and use `revealed_matchup_protect` for the
point estimate. That policy uses type-aware charges and uses revealed
information for pivots and replacements. The own back slots are listed after
the lead in pool order. Forced replacements are picked during the battle. The
candidate uses the engine's source reference specimen, and each opposing
member with omitted IVs uses the engine's highest-stat-product legal build.
All equipped moves are hypotheses. Elite access and individual owned builds
still require checking in game.
[Policies and specimen rules](TEAM_SEARCH.md) · [Known mechanics limits](END_TO_END_REALITY_AUDIT_2026-12-01.md)

The score is wins plus half a point per tie, divided by the number of draws.
Unresolved results are shown separately. One decisive draw is 2.08 percentage
points on the search battery. Changes of that size and rank reversals under
another policy or panel are close. Scores estimate performance conditional on
these matchups and modeled tactics. There is no representative post-patch
ordinary Great League sample or calibrated ladder win-rate estimate here.

## Reproduce

Run from the repository root and keep output and journals outside the checkout.

```bash
inputs=examples/daydream-great-league
python -m countercurrent.two_stage_team_search search \
  --pool "$inputs/pool.json" --draws "$inputs/draws.json" \
  --out-dir /tmp/daydream-gl-search --season daydream-destinations \
  --own-policy revealed_matchup_protect --opponent-policy revealed_matchup_protect \
  --replacement revealed_matchup --cap 900 --prior-k 0 --workers 2 \
  --stage-a-draws 5 --top 96 \
  --stress-opponent-policy typed_pressure_protect --stress-opponent-policy bank_then_throw
```

The point score and Stage B sort use seed 0. The stress policies use the same
builds and seed. One stays with type-aware attacks and the other stays and
banks energy for stronger charges. These policies spend shields early. The
exact candidate moves and lead are frozen for the separate provider and season checks.

Reproduce the frozen finalist checks with the same scoring cells.

```bash
python -m scripts.daydream_great_league_replay \
  --teams "$inputs/finalists.json" --draws "$inputs/draws.json" \
  --draws "$inputs/crosscheck-draws.json" --draws "$inputs/season-stress-draws.json" \
  --out /tmp/daydream-gl-finalists --seed 0 --seed 1
```

For the threat-shield cells, use the main draw file and
`--opponent-policy public_threat_pressure` at seed 0. All six published
threat-shield lines resolved. The loaded overlay catalog SHA-256 was
`f0b84186c43c0555f69a2136e1155c865f053613ba1f50ff382a3111d6930ae6`.

## Default regression check

Both non-overlay performance fixtures reproduced all 218 cells per policy.
The protected scored-report and summary SHA-256s match the published values.

| Non-overlay fixture | Scored report SHA-256 | Summary SHA-256 |
| --- | --- | --- |
| `public_counterplay` | `b38cf8ca304043442094f08d93dff37d7e4c02702c87f0e0581f80ad8d551d1f` | `23e4ceb097a353c96512462d3b71ce5ecbc26b9c6a27e09d8a8c75576fe2e6c1` |
| `public_rollout_switch` | `9a92c2fb30b5aeb1c75552437afda1778c942e8aed1392d66e9c185c0e79cdca` | `561e499623b3d4a6be8f643df740a32ed25e989373bac6528c2042210cee76b3` |

[Protected fixture and results](PERF_BASELINE.md)
