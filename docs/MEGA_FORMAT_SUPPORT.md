# Ordinary Mega Evolution and Mega Halloween rulesets

Countercurrent models **ordinary Mega-Evolved battle forms** as pinned PvPoke
forms with their own typing, base stats, CP/IV/level, ordinary fast and charged
moves, and the existing ordinary turn-by-turn 3v3 battle engine.

The [October 30 integration](MEGA_INTEGRATION_2026-10-30.md) adds source-declared
Mega additional attacks and Mega Levels 1–4 to the experimental adapter.
Ordinary equipment still contains one/two Charged Attacks; an eligible source
extra is resolved separately and included in complete move-use strategies,
workload counts and frozen replay. Undeclared or unsupported special routes
still fail closed. Independent live-game parity remains unverified.

## Explicit rulesets

| ruleset_id | CP cap | Mega forms | Other format rules |
| --- | --- | --- | --- |
| `ordinary_great_1500_v1` | 1,500 | prohibited | Standard Great |
| `ordinary_ultra_2500_v1` | 2,500 | prohibited | Standard Ultra |
| `ordinary_master_uncapped_v1` | none | prohibited | Standard Master |
| `mega_great_1500_v1` | 1,500 | at most one per side | Great: Mega Edition |
| `mega_ultra_2500_v1` | 2,500 | at most one per side | Ultra: Mega Edition |
| `mega_master_uncapped_v1` | none | at most one per side | Master: Mega Edition |
| `mega_halloween_1500_v1` | 1,500 | at most one per side | Bug/Poison/Ghost/Dark/Fairy |

The existing Little Cup ruleset remains ordinary and disallows Mega forms.

## Temporary CP downscaling (explicit hypothesis)

Niantic announced that eligible Megas above the capped-league CP limit would
temporarily scale down for the battle. Player reports on October 27 indicate
that the result stays under the appropriate CP cap while retaining the
individual Pokémon's IV-dependent ranking.

For a Mega with **explicit owner IVs and actual level** that exceeds the cap,
Countercurrent now derives the highest half-level at or below that cap,
bounded by the original level, and uses that as the **battle-effective stat
profile** without changing the submitted specimen's level or IVs. Megas below
the cap are not scaled upward. Ordinary Pokémon are never downscaled.
Uncapped Master Mega battles preserve their full level-based stats.

The exact Niantic server-side stat transform has not been independently
verified, so this is a **level-equivalent CP scaling hypothesis**. Its
identifier and the false independent-verification flag are emitted in each
ruleset report. Do not treat this as live parity confirmation.

Official announcement: https://pokemongo.com/news/go-battle-league-twilight-trails
Same-day player reports: https://www.reddit.com/r/TheSilphRoad/comments/1xh3892/level_scaling_for_megas_in_gbl_is_live/


The type check is inclusive: one eligible type suffices, and the Mega form's
types (not its unevolved form's types) are used. The three-member restriction
is evaluated separately for the candidate team and each opponent scenario.
Search sampling, small-space enumeration, adaptive candidate proposals, and
explicit submitted teams all observe the one-Mega restriction.

The format label is an explicit human-readable scope, **not a rule selector**.
Use both matching `ruleset_id` and `format_id`. For example,
`"ruleset_id": "mega_halloween_1500_v1"` and
`"format_id": "mega-halloween-cup-hypothesis"`.

## Example reproducible request

Run this from a checkout, requiring no server:

```bash
python -m countercurrent.run_search --request examples/mega-halloween.json \
  --output-dir /tmp/countercurrent-mega-halloween-001 --top 5
```

This example uses a small **explicit research pool and hypothetical opponents**.
It exercises the implemented rules without purporting to represent today's full
meta, owner collection, live release, move possession, or calibrated win chances.
Remove the declared pool for broader discovery, and replace scenario hypotheses
with reviewed complete-team evidence before drawing practical conclusions.

## Research and limitations

Niantic's published Twilight Trails announcement declares **Mega Halloween Cup:
Great League Edition** for October 27–November 3, 2026: 1,500 CP or lower and
Bug, Poison, Ghost, Dark, or Fairy typing, with Megas eligible.
https://pokemongo.com/news/go-battle-league-twilight-trails

Pinned Mega form reference builds are statistics, not a promise of an
exact independently verified live server CP-scaling result.
Search automatically explores Mega forms; user ownership is a separate overlay.
Independent live mechanics parity, actual cup participation, battle-policy
calibration, independent Mega+ attack verification, and comprehensive Mega roster validation
are still outstanding.
