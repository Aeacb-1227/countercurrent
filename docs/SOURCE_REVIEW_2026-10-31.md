# Reviewed Game Master snapshots — October 31, 2026

This review covers open monitor issues
[#88](https://github.com/Aeacb-1227/countercurrent/issues/88),
[#91](https://github.com/Aeacb-1227/countercurrent/issues/91),
[#92](https://github.com/Aeacb-1227/countercurrent/issues/92),
[#93](https://github.com/Aeacb-1227/countercurrent/issues/93),
[#94](https://github.com/Aeacb-1227/countercurrent/issues/94) and
[#99](https://github.com/Aeacb-1227/countercurrent/issues/99).
It promotes one exact cumulative PvPoke snapshot for the experimental
research engine. It does not certify live rules, move parameters the
announcements omit, Minior's battle conversion, or CPM changes.

The October 12 Zoroark pin remains the predecessor. Its promoted raw
SHA-256 is this review's `previous_sha256`. Reversing the recorded fields
reproduces that file byte for byte. Older bytes stay in Git.

## Promoted snapshot

| Item | Value |
| --- | --- |
| Upstream commit | [`647722667091`](https://github.com/pvpoke/pvpoke/commit/6477226670913974993c1f7c936331d55cd7d893) |
| Raw UTF-8 SHA-256 | `2ab858404ba403a8555cf16aab3e1a426b2688d4e911b8bd1b7531cef6ec7c5a` |
| Source timestamp | 2026-10-29 05:02:09 |
| Forms / moves | 1,752 / 354 |
| Predecessor raw SHA-256 | `b0d532faaba5e81f449ff5af4943ffb419bcaa119e7f75ddaa16334ccb326f55` |

The raw hash is issue #99's monitored snapshot and the `master` Game Master
retrieved on October 31, 2026. PvPoke `master` had no later Game Master or
`Pokemon.js` commit at that retrieval. The machine-readable record is
[data/pvpoke/review-2026-10-31.json](../data/pvpoke/review-2026-10-31.json).

## What each issue changed

Comparisons below are consecutive upstream files, not the monitor's
repeat of every difference against the old pin. Issue bodies list the
cumulative difference from that pin, so later issues repeat earlier species.

### #88 — `a23fb2933000`, raw `c4e712ce…`

[PvPoke commit a23fb293](https://github.com/pvpoke/pvpoke/commit/a23fb293300077028a65da534c73bd6367b7ef9d)
sets `released` from false to true on `bramblin` and `brambleghast`. Stats,
moves, types and reference IVs are unchanged. The `battlefrontiermaster` cup
exclude id list grows. No move records change.

[The Fall Marathon announcement](https://pokemongo.com/news/fall-marathon-buddy-trek-2026)
says Bramblin debuts October 13–19, 2026, through GO Pass tasks, Incense and
Field Research. The retrieved page does not name Brambleghast, moves, stats
or GO Battle League eligibility. The engine keeps both source flags as
third-party booleans. Under `source_released`, both forms become modelable
ordinary Pokémon (12 source loadouts each). They were excluded before this pin.

### #91 — `bdbb22c6888d`, raw `4c7411cf…`

No Pokémon or move records change relative to #88. The formats list replaces
the Mega Color Cup entry with a Fantasy Cup entry. The `fantasy` cup
definition already existed, so format-label rejection of `fantasy` does not
change. `battlefrontiermaster` exclude ids grow again. The battle engine does
not read the formats array. Cup exclude lists affect
`source_cup_filter_audit` for that cup name only.

### #92 — `4db6473487de`, raw `9e0052c5…`

[Commit 4d2908fa](https://github.com/pvpoke/pvpoke/commit/4d2908fac68d882bb6b4bdbbf1123a71fb62da31)
adds Minior form-change metadata. Its message calls the stat change a rough
approximation and says the level formula was still undecided.
[Commit 4db64734](https://github.com/pvpoke/pvpoke/commit/4db6473487de922a61b566f0f4ec02f1d5121bcc)
then changes cup excludes only.

`minior_core` becomes `released: true`, gains `searchPriority: 4`, and sets
its form to `minior_meteor` at `battle_start`. `minior_meteor` stays
`released: false` and changes to `minior_core` at half HP. Its Great League
reference spread changes from level 45.5, IVs 4/14/13, CP 1500 to level 44,
IVs 5/14/13, CP 1485 under the pinned multipliers. Base stats and moves do
not change. `championshipseries` and `laic2027` exclude both Minior ids.

[The Minior announcement](https://pokemongo.com/news/minior-meteor-showers-2026)
says Minior debuts in Meteor Form, has seven core colors, and switches when
health falls below 50 percent: Meteor Form has higher Defense and lower
Attack, and the exposed core has higher Attack and lower Defense. It limits
that switch at first to Team GO Rocket, team leaders and GO Battle League,
and says Minior is not eligible for the 2027 Latin America International
Championships. It does not publish base stats or a CP/level conversion.

The engine does not simulate the switch. Both forms fail closed as
`special_state_adapter_unverified` (12 source loadouts, 0 modelable),
including `source_all`. `searchPriority` is not a candidate filter. The
reference-IV change is stored and is not a battle result, because no battle
is produced. PvPoke's two ids do not represent the seven announced colors,
and `minior_meteor` remains source-unreleased.

The same commit changes `Pokemon.js` from blob `a6a0bfba…` to
`6cd381475cf36dc1e3dbf6a1ce6a9683a3c10097`. The extracted `cpms` array is the
same 109 values as `data/reference/cpms_pvpoke.json`.

### #93 — same Game Master as #92, `Pokemon.js` `38f70320d190`

[Commit 38f70320](https://github.com/pvpoke/pvpoke/commit/38f70320d190e38c2e6c778f572662b4c4e8185d)
edits `Pokemon.js` only. The new blob is
`27040b4e134b70703b1e6947355d27a57a8a0ff8`. The commit message says the Minior
CP and level formulas were implemented as reported by u/Ok_Lobster8494. The
`cpms` array is still identical to the pin. Those formulas are not imported.
The pinned multiplier file and its blob id stay unchanged, so battle CP
results do not change because of this issue.

### #94 — `d98f52174e01`, raw `76da1c34…`

No Pokémon or move records change. Cups `fable` and `halloweenmega` are added,
with formats "Devon Fable Cup" and "Mega Halloween Cup". The
`battlefrontiermaster` exclude list grows again. The `Pokemon.js` blob is
still `27040b4e…`.

`halloweenmega` is source cup metadata. It does not replace ruleset
`mega_halloween_1500_v1`. A format label whose tokens intersect the new cup
name `fable` is now rejected. Battle damage, energy and CPM are unchanged.
Source cup audits can read the new filters and still report them as
unverified.

### #99 — `647722667091`, raw `2ab85840…`

[Commit 64772266](https://github.com/pvpoke/pvpoke/commit/6477226670913974993c1f7c936331d55cd7d893)
adds `chandelure_mega` with `released: false`, tags `mega` and `supermega`,
base stats 335/182/155, and extra charged move `OMINOUS_WIND_PLUS`. It adds
move records `KOWTOW_CLEAVE` (Dark, power 75, energy 40) and
`OMINOUS_WIND_PLUS` (Ghost, power 50, energy 40, 10 percent chance of +1
Attack and +1 Defense, `isMegaMove: true`). No species lists Kowtow Cleave.
`OMINOUS_WIND` changes only `archetype` from `Boost` to `Boost Spam`. Power
45, energy 45 and the 10 percent self +1/+1 buff are unchanged, and
`Move.from_gm` ignores archetype, so existing Ominous Wind battles do not
change. The `Pokemon.js` blob is unchanged from #93.

[The raid-day announcement](https://pokemongo.com/news/chandelure-super-mega-raid-day-2026)
says Mega Chandelure debuts October 31, 2026, 2:00–5:00 p.m. local time, and
that Mega-evolved Chandelure can use Ominous Wind+. In Trainer Battles that
attack is 50 power with a chance to raise Attack and Defense by one stage,
and its power increases with Mega Level. A Global Challenge bonus to that
move's base power does not apply in the GO Battle League. The page does not
state energy cost, buff probability, base stats, or a numeric Mega Level
multiplier. PvPoke's 40 energy and 0.1 chance stay source data. The source
`released` flag stays false; this review does not flip it. Default
`source_released` searches exclude the form. `source_all` with an explicit
Mega ruleset can model it through the existing Mega extra-move path, including
the existing pinned `MEGA_BONUS` table. Those single-precision values are not
binary64 1.1/1.2/1.3, and they are not a Niantic capture. The Global
Challenge bonus is not modeled.

## CPM decision

Observed `Pokemon.js` blobs `6cd38147…` (#92) and `27040b4e…` (#93 onward)
were downloaded on October 31, 2026. Both `var cpms` arrays equal the 109
pinned values. The JavaScript differences are Minior form-level code, not the
shared multiplier table. `data/reference/cpms_pvpoke.json` is unchanged,
including blob `a6a0bfbae03a81b6a0772252908ff1865e9ebdfc`.

## Rollback

Restore `data/pvpoke/gamemaster.json` from the preceding commit and verify
raw SHA-256 `b0d532faaba5e81f449ff5af4943ffb419bcaa119e7f75ddaa16334ccb326f55`.
Leave the CPM file in place. Dependency-bound reports remain historical.
Do not rewrite old cache cells to the new catalog hash
`14d2243ccadec1fb9886cc0e27f78785fc52ee361ff0a75d706b77f787e4c503`.
