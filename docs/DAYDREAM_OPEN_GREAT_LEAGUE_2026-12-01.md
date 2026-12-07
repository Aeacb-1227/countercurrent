# Daydream Destinations in Open Great League

December 1, 2026. This compares the November 24 battle catalog with the
[published Daydream move update](DAYDREAM_DESTINATIONS_DATA_2026-12-01.md) in
ordinary Open Great League. Both runs use the 1,500 CP cap, a level 50 limit,
stat-product IVs and released forms. The panel uses the first 24 entries in
PvPoke's November 24 Open Great League ranking, with equal weights and fixed
movesets and IVs. Changed moves use their new parameters for both sides in
the Daydream run. [Frozen panel](../data/reference/daydream_open_great_panel.json) ·
[PvPoke ranking source](https://github.com/pvpoke/pvpoke/blob/797820327642f49deb8e9706492090ccac680bc7/src/data/rankings/all/overall/rankings-1500.json)

## Method

Candidates include the 55 highest-ranked PvPoke forms, affected kits from
its top 200, a Shadow Mewtwo Psystrike probe, and all released ordinary forms
with new learnset options. The first pass screened legal two-charge kits at
0–0 and 1–1 shields with the 22 static opponents and one shared seed. The
full 24-opponent pass compared the union of both versions' top two kits per
form wherever legal, so every shortlisted pre-season kit could defend its
place after the patch. This pass used 0–0, 1–1 and 2–2 shields and four
matched seeds when equipped Charged Attacks have fractional effects. Both
sides use fixed policies in both passes. In static duels the policy spends
early shields and favors cheap throws while opposing shields remain. Duels
with dynamic forms use the native engine's protect-and-cheap policy on both
sides, with form transitions active. Scores are mean battle ratings on a
0–1,000 scale. Ranks are within this study's candidate
field. Weights, opponent kits, shield mix and policy are modeling assumptions.
Ladder adoption, team play and opponent adaptation require separate evidence.
[Exhaustive run preflight](OPEN_GREAT_LEAGUE_EXHAUSTIVE_STATUS.md)

```bash
python scripts/daydream_great_league.py --workers 2 --out /tmp/daydream-great-league.json
```

The two runs screened **5,617 and 6,904** kits and scored **301 and 396**
finalist kits respectively. Both ranked the same **135 forms**. Every placed
form has 72 matchup records, one per opponent and shield setting. Identical
scores are ordered by species ID, which can place normal and Purified forms
on adjacent lines.

## Biggest movers

Cramorant held first at **593.9 → 593.5**. Guzzlord rose from ninth to
second (**542.2 → 568.0**) with the same Dragon Tail / Brutal Swing / Crunch
kit. Reverting only its own Brutal Swing from 60 to 55 power against the
December panel cost **21.3 points**. Dunsparce rose from 28th to fifth
(**519.2 → 556.2**) with Astonish / Drill Run / Rock Slide. The 75→70 power,
45→40 energy change gives that kit Rock Slide after four Astonishes instead
of five. Reverting its Rock Slide alone cost **34.0 points**.

| Riser | Rank | Score | Best December kit and what changed |
| --- | ---: | ---: | --- |
| Boltund | 135 → 24 | 324.4 → 536.3 (+211.8) | Volt Switch / Dig / Psychic Fangs. All three are new for Boltund. Keeping the kit and restoring Dig to 50 energy cost 62.2 points in the December panel. |
| Eelektrik | 124 → 38 | 395.0 → 529.1 (+134.1) | Volt Switch / Aqua Tail / Discharge. Volt Switch replaces Acid with heavier same-type damage at the same energy per turn. Aqua Tail gives it a cheap hit into Ground types. |
| Shadow Flaaffy | 130 → 108 | 363.7 → 459.5 (+95.8) | Thunder Shock / Frustration / Trailblaze. Thunder Shock replaced Charge Beam. Ordinary Flaaffy gained 95.4 points with Thunder Shock / Power Gem / Trailblaze. |
| Regirock | 114 → 73 | 409.5 → 495.4 (+85.9) | Lock-On / Earthquake / Meteor Beam. The new Rock charge gives it 120 power and a guaranteed Attack boost. |
| Flamigo | 83 → 19 | 463.8 → 542.7 (+78.8) | Peck / Triple Axel / Upper Hand. Triple Axel is newly available and reaches the same 40-energy threshold as Upper Hand, adding Ice damage and a guaranteed Attack boost. |
| Alolan Golem | 89 → 36 | 457.0 → 530.0 (+72.9) | Volt Switch / Brick Break / Rock Slide. Both charges are new. Reverting Rock Slide to its old stats with the new kit cost 41.7 points. |
| Starmie | 84 → 29 | 462.8 → 533.4 (+70.5) | Psywave / Aqua Jet / Triple Axel. The new Ice move now costs 40, down from 45. Ten Psywaves reach it alongside Aqua Jet. |
| Shadow Staraptor | 103 → 55 | 442.7 → 509.6 (+66.9) | Gust / Blaze Kick / Brave Bird. Its best shortlisted kit uses the newly learned Blaze Kick and drops Heat Wave despite Heat Wave's buff. |

Clefable also reached **#7 (496.8 → 551.1)** with Fairy Wind / Meteor Mash /
Mystical Fire. Litleo reached **#9 (518.3 → 546.8)** with Incinerate / Crunch
/ Swift, using its new 35-energy option. Waterfall took Wartortle to **#11
(498.1 → 546.0)** on Aqua Jet / Hydro Pump. Palossand's Chilling Water /
Earth Power kit gained **19.3 points** with Astonish and moved from 62nd to
60th. Chilling Water adds Water coverage and a guaranteed Attack drop.
Electabuzz gained **5.0 points** and slipped from 122nd
to 126th. Its best finalist retained Low Kick / Thunder Punch / Thunder.

| Faller | Rank | Score | What changed |
| --- | ---: | ---: | --- |
| Unovan Stunfisk | 24 → 103 | 525.3 → 464.6 (−60.7) | Mud Bomb rose from 65 to 75 power and from 45 to 50 energy. Thunder Shock now needs six uses from empty instead of five. The fixed policy can throw Discharge before reaching Mud Bomb. |
| Carbink | 36 → 82 | 515.0 → 487.8 (−27.2) | Rock Throw dropped from five to four energy per use. Reverting Carbink's Rock Throw alone recovered 30.6 points against the December panel. |
| Quagsire | 26 → 72 | 522.0 → 496.0 (−26.0) | The same Mud Bomb threshold change made its old Mud Shot / Acid Spray / Mud Bomb kit repeatedly throw Acid Spray. That kit scored 342.0 in December. Water Gun / Acid Spray / Aqua Tail recovered much of the loss. |
| Shadow Sudowoodo | 88 → 117 | 458.4 → 434.6 (−23.8) | The old Rock Throw kit lost energy pressure. Low Kick / Rock Tomb / Stone Edge recovered 23.1 points over keeping the old kit in December. |
| Shadow Machamp | 96 → 118 | 452.6 → 432.1 (−20.5) | The cheaper, weaker Rock Slide changed damage and throw sequences. Keeping the kit and restoring its own old Rock Slide recovered 17.6 points. |
| Corviknight | 60 → 89 | 488.6 → 482.8 (−5.8) | The larger rank drop reflects room gained by other forms. Its rating against the same Marowak kit fell 70 points after Marowak's Rock Slide changed. Shadow Altaria fell 29 places on a 9.7-point overall loss and lost 227 points against that same Marowak. |

The Shadow Mewtwo probe moved from **131st to 135th**. Psystrike's cost
increase from 45 to 50 makes it a six-Psycho-Cut move from empty. Its old
Psystrike kit lost **67.5 points** when only Psystrike was updated against
the December panel. Changing to Confusion / Ice Beam / Thunderbolt limited
the overall drop to **10.6 points**. The three Storm attacks, Cross Chop and
Synchronoise appeared in none of the best December kits in this field. Their
effects in other leagues need separate comparisons. Drampa gained **21.6
points** and stayed at 104th. Restoring Heat Wave from 85 to 75 power on its
new Fly / Heat Wave kit cost **7.9 points**.

## What changed in the core matchups

At one shield each, these loss-to-win flips also held when the candidate
could plan charge timing and shielding against the same scripted opponent.
Each quoted rating is the fixed-policy average for that matchup. The planner
checks use the respective winning kits, the same four seeds when needed and
`duel(..., plan_for="a")`. For the own-move reversions above, the Daydream
opponent panel and both kits stay fixed while the candidate's single move
uses its November fields.

| Candidate into opponent | Pre-season → Daydream | Main new pressure |
| --- | ---: | --- |
| Boltund into Tinkaton | 291 → 845 | Volt Switch and newly learned Dig. Reverting Dig's cost alone dropped the December rating to 336. |
| Clefable into Corviknight | 230 → 628 | Mystical Fire delivers super-effective damage and lowers Attack. The flip also appeared at 0–0 and 2–2 in the fixed run. |
| Flamigo into Altaria | 340 → 764 | Triple Axel adds super-effective Ice coverage. The fixed run still lost at 0–0 shields. |
| Starmie into Altaria | 303 → 733 | The cheaper Triple Axel drove a flip at all three shield settings in the fixed run. |

Some other flips depended on the policy. Stunfisk's one-shield rating against
Clodsire fell from **686 to 303** when it repeatedly threw Discharge. The
planner waited for Mud Bomb and kept the win (**715 → 709**). The planner
also retained pre-season wins that the fixed run counted as new wins for
Dunsparce against Altaria, Eelektrik against Stunfisk and Guzzlord against
Clodsire. The new moves still improved those one-shield ratings. These
checks support the direction of the gains, while the size of the swings and
the ordinal rankings depend on the modeled decisions and opponent panel.
