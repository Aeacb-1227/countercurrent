# Two-stage Great League performance baseline

The [December 1 follow-up](PERF_FOLLOWUP_2026-12-01.md) measures the
decision-work reductions and repeats the protected result checks.

Engine commit `aadd66a6ca51feb886e6fd80c3d222a672a10088`, measured November 30, 2026.
The fixture uses five candidate Pokémon, six distinct opposing teams, and
eight ordered draws. Stage A uses the first five draws and Stage B rechecks
the top eight team-and-lead pairs across the full battery.

## Reproduce

Run from the repository root with Bash and Python 3.12. The fixture fixes every
moveset and the own IVs. Opponent IVs are omitted so the capped search uses its
rank-1 assumption.

```bash
bench_dir=$(mktemp -d "${TMPDIR:-/tmp}/countercurrent-perf.XXXXXX")
python - "$bench_dir" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
rules = {
    "format_id": "great-hypothesis",
    "ruleset_id": "ordinary_great_1500_v1",
    "cp_cap": 1500,
    "eligibility_mode": "source_released",
}

def moves(fast, *charged):
    return {"fast_move": fast, "charged_moves": list(charged)}

def member(species, ivs, *sets):
    return {"species_id": species, "ivs": ivs, "movesets": list(sets)}

def foe(species, fast, *charged):
    return {"species_id": species, **moves(fast, *charged)}

members = [
    member("talonflame", [4, 6, 14], moves("INCINERATE", "FLY", "FLAME_CHARGE")),
    member("toxapex", [1, 9, 14], moves("POISON_JAB", "BRINE", "SLUDGE_WAVE")),
    member("clodsire", [3, 13, 14], moves("POISON_STING", "EARTHQUAKE", "STONE_EDGE"),
           moves("POISON_STING", "SLUDGE_BOMB", "STONE_EDGE")),
    member("altaria", [0, 14, 15], moves("DRAGON_BREATH", "SKY_ATTACK", "MOONBLAST")),
    member("dunsparce", [0, 15, 13], moves("ROLLOUT", "DRILL_RUN", "ROCK_SLIDE")),
]
opponents = {
    "water-steel": [
        foe("gastrodon", "MUD_SLAP", "BODY_SLAM", "EARTH_POWER"),
        foe("corviknight", "SAND_ATTACK", "SKY_ATTACK", "IRON_HEAD"),
        foe("feraligatr_shadow", "SHADOW_CLAW", "HYDRO_CANNON", "ICE_BEAM"),
    ],
    "fighting": [
        foe("primeape", "KARATE_CHOP", "RAGE_FIST", "CLOSE_COMBAT"),
        foe("clodsire", "POISON_STING", "EARTHQUAKE", "STONE_EDGE"),
        foe("dewgong", "ICE_SHARD", "ICY_WIND", "DRILL_RUN"),
    ],
    "flying-bulk": [
        foe("mandibuzz", "SNARL", "FOUL_PLAY", "AERIAL_ACE"),
        foe("quagsire", "MUD_SHOT", "AQUA_TAIL", "STONE_EDGE"),
        foe("sandslash_alolan", "SHADOW_CLAW", "ICE_PUNCH", "DRILL_RUN"),
    ],
    "safe-swap": [
        foe("dunsparce", "ROLLOUT", "DRILL_RUN", "ROCK_SLIDE"),
        foe("azumarill", "BUBBLE", "ICE_BEAM", "PLAY_ROUGH"),
        foe("talonflame", "INCINERATE", "FLY", "FLAME_CHARGE"),
    ],
    "ghost": [
        foe("corsola_galarian", "ASTONISH", "NIGHT_SHADE", "POWER_GEM"),
        foe("pangoro", "KARATE_CHOP", "NIGHT_SLASH", "CLOSE_COMBAT"),
        foe("jumpluff", "FAIRY_WIND", "ACROBATICS", "ENERGY_BALL"),
    ],
    "steel-dragon": [
        foe("registeel", "LOCK_ON", "FOCUS_BLAST", "ZAP_CANNON"),
        foe("ninetales_shadow", "FIRE_SPIN", "WEATHER_BALL_FIRE", "SCORCHING_SANDS"),
        foe("altaria", "DRAGON_BREATH", "SKY_ATTACK", "MOONBLAST"),
    ],
}
draw_order = ["water-steel", "fighting", "flying-bulk", "safe-swap",
              "water-steel", "ghost", "steel-dragon", "ghost"]

def save(filename, payload):
    (path / filename).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

save("pool.json", {"ruleset": rules, "members": members})
save("draws.json", {
    "ruleset": rules,
    "source": "Synthetic Great League performance baseline",
    "draws": [{"id": name, "team": opponents[name]} for name in draw_order],
})
PY
```

Each policy gets its own new output directory. Use one worker so cProfile
includes the battle simulation in the calling process. Fix the hash seed and
run the policies sequentially on the same machine. Both use public-rollout
forced replacement and face `protect_cheap`. Their effective own policies
differ in voluntary switching (`counterplay` versus `public_rollout`).

```bash
set -o pipefail
TIMEFORMAT='wall_seconds=%3R'
for bench_policy in public_counterplay public_rollout_switch
do
    {
        time PYTHONHASHSEED=0 python -m cProfile -o "$bench_dir/$bench_policy.prof" \
            -m countercurrent.two_stage_team_search search \
            --pool "$bench_dir/pool.json" --draws "$bench_dir/draws.json" \
            --out-dir "$bench_dir/$bench_policy" --own-policy "$bench_policy" \
            --opponent-policy protect_cheap --stage-a-draws 5 --top 8 \
            --workers 1 --cap 900 --replacement public_rollout --prior-k 0
    } 2>&1 | tee "$bench_dir/$bench_policy.log" || exit 1
done
```

The scored report keeps all Stage A and B scores, ranks, movesets, and rules.
It omits only
`dependencies.engine_sha256`, which changes when the engine source changes.
Compare the scored-report bytes and the rendered summary for the same
policy across revisions. The raw report hash also identifies the exact
baseline file, including its engine fingerprint.

```bash
python - "$bench_dir" <<'PY'
import hashlib
import json
import pstats
import sys
from pathlib import Path

root = Path(sys.argv[1])
for policy in ("public_counterplay", "public_rollout_switch"):
    folder = root / policy
    raw_report = folder / "report.json"
    report = json.loads(raw_report.read_bytes())
    del report["dependencies"]["engine_sha256"]
    scored = json.dumps(report, sort_keys=True, separators=(",", ":"),
                        ensure_ascii=True, allow_nan=False) + "\n"
    scored_report = folder / "scored-report.json"
    scored_report.write_bytes(scored.encode("utf-8"))
    print(policy, "cells", len((folder / "cells.jsonl").read_bytes().splitlines()))
    for path in (raw_report, scored_report, folder / "summary.md"):
        print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
    profile = pstats.Stats(str(root / f"{policy}.prof"))
    for order in (pstats.SortKey.CUMULATIVE, pstats.SortKey.TIME):
        profile.sort_stats(order, pstats.SortKey.NFL).print_stats(20)
PY
```

## Measured results

CPython 3.12.14 on Linux x86-64, Intel Xeon Platinum 8573C. Wall time is the
Bash `time` measurement of the profiled CLI, including startup and output
writes. Time per cell divides that wall time by unique scored battle cells
from the cold run. Both runs resolved all cells. Stage counters matched the
journal row count and cProfile's `_battle` call count. Replaying each journal
regenerated the raw report and summary byte for byte.

| Own policy | Wall (s) | Stage A new cells | Stage B new cells | Total cells | Wall ms per cell |
| --- | ---: | ---: | ---: | ---: | ---: |
| `public_counterplay` | 60.763 | 192 | 26 | 218 | 278.729 |
| `public_rollout_switch` | 195.616 | 192 | 26 | 218 | 897.321 |

The switch run took 3 minutes 15.616 seconds. It spent 150.398 seconds
(76.88% of wall time) inside `public_rollout_switch`, including its callees.
The profile recorded 13,005 nested rollouts, which contribute to wall time
within the outer cells. The counterplay run spent 36.522 seconds (60.11% of
wall time) inside `analyze_public_counterplay`.

### SHA-256 fingerprints

| Input | SHA-256 |
| --- | --- |
| `pool.json` | `ec6eb35d495b3f1be54786604facc263fec27c9a6ab57cc2775927eb64464af8` |
| `draws.json` | `5f611f6f48d0d87516d61714ec771ffc7ca6679365c983b489099d18018b1347` |

| Own policy | Output | SHA-256 |
| --- | --- | --- |
| `public_counterplay` | `report.json` | `b1d7404cf33b71192371795203a7ef3d184f5d19e0898e08e0a8a9dbc163a185` |
| `public_counterplay` | `scored-report.json` | `b38cf8ca304043442094f08d93dff37d7e4c02702c87f0e0581f80ad8d551d1f` |
| `public_counterplay` | `summary.md` | `23e4ceb097a353c96512462d3b71ce5ecbc26b9c6a27e09d8a8c75576fe2e6c1` |
| `public_rollout_switch` | `report.json` | `0fe4afa16dbdd25b2100715ae3a400840058a57bfa79fa679ca042bf6e3a66c5` |
| `public_rollout_switch` | `scored-report.json` | `9a92c2fb30b5aeb1c75552437afda1778c942e8aed1392d66e9c185c0e79cdca` |
| `public_rollout_switch` | `summary.md` | `561e499623b3d4a6be8f643df740a32ed25e989373bac6528c2042210cee76b3` |

## cProfile results

Calls are total calls, including recursion. Self time counts work inside
the function body. Cumulative time includes callees and can overlap across
rows. Percentages divide the listed time by the corresponding CLI wall time.

### `public_counterplay`

#### Top 20 by cumulative time

| Rank | Function | Calls | Cumulative (s) | % of wall | Self (s) |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | `<built-in method builtins.exec>` | 631 | 60.668 | 99.84% | 0.041 |
| 2 | `<string>:1 (<module>)` | 1 | 60.668 | 99.84% | 0.000 |
| 3 | `<frozen runpy>:201 (run_module)` | 1 | 60.668 | 99.84% | 0.000 |
| 4 | `<frozen runpy>:65 (_run_code)` | 1 | 60.667 | 99.84% | 0.000 |
| 5 | `countercurrent/two_stage_team_search.py:1 (<module>)` | 1 | 60.667 | 99.84% | 0.000 |
| 6 | `countercurrent/two_stage_team_search.py:361 (main)` | 1 | 60.607 | 99.74% | 0.000 |
| 7 | `countercurrent/two_stage_team_search.py:235 (run)` | 1 | 60.604 | 99.74% | 0.001 |
| 8 | `countercurrent/two_stage_team_search.py:169 (fill)` | 2 | 60.013 | 98.77% | 0.002 |
| 9 | `countercurrent/two_stage_team_search.py:47 (_battle)` | 218 | 59.984 | 98.72% | 0.004 |
| 10 | `countercurrent/experiments.py:881 (battle_cell)` | 218 | 59.937 | 98.64% | 0.007 |
| 11 | `research_engine/ordinary_team_battle.py:1061 (run_battle)` | 218 | 54.773 | 90.14% | 0.010 |
| 12 | `research_engine/ordinary_team_battle.py:1183 (simulate)` | 218 | 54.748 | 90.10% | 0.744 |
| 13 | `research_engine/public_counterplay.py:796 (analyze_public_counterplay)` | 26,907 | 36.522 | 60.11% | 0.093 |
| 14 | `research_engine/public_counterplay.py:746 (analyze)` | 26,700 | 34.854 | 57.36% | 0.394 |
| 15 | `research_engine/public_counterplay.py:615 (worst_continuation)` | 300,345 | 34.177 | 56.25% | 1.022 |
| 16 | `research_engine/public_counterplay.py:534 (branch)` | 300,345 | 29.668 | 48.83% | 0.672 |
| 17 | `research_engine/public_counterplay.py:635 (maximin)` | 745,893 | 27.709 | 45.60% | 0.725 |
| 18 | `research_engine/public_counterplay.py:443 (enemy_replies)` | 320,511 | 22.780 | 37.49% | 1.485 |
| 19 | `stdlib/dataclasses.py:1540 (replace)` | 2,244,070 | 22.102 | 36.37% | 8.988 |
| 20 | `research_engine/ordinary_team_battle.py:1288 (choose)` | 52,912 | 20.353 | 33.50% | 0.106 |

#### Top 20 by self time

| Rank | Function | Calls | Self (s) | % of wall | Cumulative (s) |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | `stdlib/dataclasses.py:1540 (replace)` | 2,244,070 | 8.988 | 14.79% | 22.102 |
| 2 | `<built-in method builtins.getattr>` | 23,563,403 | 2.681 | 4.41% | 2.681 |
| 3 | `<built-in method builtins.any>` | 2,867,434 | 2.176 | 3.58% | 4.746 |
| 4 | `research_engine/battle_state_core.py:191 (__post_init__)` | 554,311 | 1.712 | 2.82% | 2.650 |
| 5 | `research_engine/public_counterplay.py:433 (after_opponent_move)` | 990,754 | 1.687 | 2.78% | 16.551 |
| 6 | `research_engine/public_counterplay.py:443 (enemy_replies)` | 320,511 | 1.485 | 2.44% | 22.780 |
| 7 | `<string>:2 (__hash__)` | 2,606,385 | 1.208 | 1.99% | 1.819 |
| 8 | `research_engine/public_counterplay.py:295 (utility)` | 1,117,137 | 1.185 | 1.95% | 2.932 |
| 9 | `countercurrent/catalog.py:102 (battle_stats)` | 503,342 | 1.058 | 1.74% | 3.805 |
| 10 | `research_engine/public_counterplay.py:253 (incoming_damage)` | 990,754 | 1.034 | 1.70% | 7.345 |
| 11 | `research_engine/public_counterplay.py:615 (worst_continuation)` | 300,345 | 1.022 | 1.68% | 34.177 |
| 12 | `<built-in method builtins.sum>` | 1,259,526 | 0.922 | 1.52% | 1.915 |
| 13 | `research_engine/public_counterplay.py:298 (<genexpr>)` | 4,468,548 | 0.920 | 1.51% | 0.920 |
| 14 | `<built-in method builtins.max>` | 3,361,460 | 0.756 | 1.24% | 0.789 |
| 15 | `research_engine/ordinary_team_battle.py:1183 (simulate)` | 218 | 0.744 | 1.22% | 54.748 |
| 16 | `research_engine/public_battle_history.py:35 (__post_init__)` | 130,020 | 0.735 | 1.21% | 1.622 |
| 17 | `research_engine/public_counterplay.py:635 (maximin)` | 745,893 | 0.725 | 1.19% | 27.709 |
| 18 | `<built-in method builtins.min>` | 1,744,540 | 0.717 | 1.18% | 2.072 |
| 19 | `stdlib/dataclasses.py:1296 (_is_dataclass_instance)` | 2,335,034 | 0.716 | 1.18% | 1.043 |
| 20 | `<built-in method builtins.len>` | 5,697,661 | 0.686 | 1.13% | 0.687 |

### `public_rollout_switch`

#### Top 20 by cumulative time

| Rank | Function | Calls | Cumulative (s) | % of wall | Self (s) |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | `<built-in method builtins.exec>` | 631 | 195.509 | 99.95% | 0.040 |
| 2 | `<string>:1 (<module>)` | 1 | 195.509 | 99.95% | 0.000 |
| 3 | `<frozen runpy>:201 (run_module)` | 1 | 195.509 | 99.95% | 0.000 |
| 4 | `<frozen runpy>:65 (_run_code)` | 1 | 195.509 | 99.95% | 0.000 |
| 5 | `countercurrent/two_stage_team_search.py:1 (<module>)` | 1 | 195.509 | 99.95% | 0.000 |
| 6 | `countercurrent/two_stage_team_search.py:361 (main)` | 1 | 195.465 | 99.92% | 0.000 |
| 7 | `countercurrent/two_stage_team_search.py:235 (run)` | 1 | 195.462 | 99.92% | 0.001 |
| 8 | `countercurrent/two_stage_team_search.py:169 (fill)` | 2 | 194.929 | 99.65% | 0.003 |
| 9 | `countercurrent/two_stage_team_search.py:47 (_battle)` | 218 | 194.900 | 99.63% | 0.004 |
| 10 | `countercurrent/experiments.py:881 (battle_cell)` | 218 | 194.848 | 99.61% | 0.008 |
| 11 | `research_engine/ordinary_team_battle.py:1061 (run_battle)` | 13,223 | 189.728 | 96.99% | 0.409 |
| 12 | `research_engine/ordinary_team_battle.py:1183 (simulate)` | 13,223 | 189.705 | 96.98% | 7.126 |
| 13 | `research_engine/ordinary_team_battle.py:754 (public_rollout_switch)` | 13,753 | 150.398 | 76.88% | 0.070 |
| 14 | `<built-in method builtins.min>` | 2,928,311 | 146.451 | 74.87% | 1.022 |
| 15 | `research_engine/ordinary_team_battle.py:711 (_run_public_rollout)` | 13,005 | 144.857 | 74.05% | 0.054 |
| 16 | `research_engine/ordinary_team_battle.py:774 (<genexpr>)` | 14,054 | 144.590 | 73.92% | 0.065 |
| 17 | `research_engine/ordinary_team_battle.py:771 (<genexpr>)` | 14,054 | 144.285 | 73.76% | 0.016 |
| 18 | `research_engine/ordinary_team_battle.py:577 (_voluntary_target)` | 304,025 | 132.447 | 67.71% | 0.298 |
| 19 | `stdlib/dataclasses.py:1540 (replace)` | 4,750,877 | 68.259 | 34.89% | 19.540 |
| 20 | `research_engine/ordinary_team_battle.py:1344 (observe_public_states)` | 1,216,358 | 37.742 | 19.29% | 4.227 |

#### Top 20 by self time

| Rank | Function | Calls | Self (s) | % of wall | Cumulative (s) |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | `stdlib/dataclasses.py:1540 (replace)` | 4,750,877 | 19.540 | 9.99% | 68.259 |
| 2 | `<built-in method builtins.any>` | 17,302,997 | 12.904 | 6.60% | 28.385 |
| 3 | `research_engine/public_battle_history.py:35 (__post_init__)` | 1,489,983 | 8.125 | 4.15% | 17.679 |
| 4 | `research_engine/ordinary_team_battle.py:1183 (simulate)` | 13,223 | 7.126 | 3.64% | 189.705 |
| 5 | `research_engine/public_battle_history.py:140 (observe_active)` | 910,021 | 5.701 | 2.91% | 28.956 |
| 6 | `<built-in method builtins.getattr>` | 44,031,698 | 5.364 | 2.74% | 5.364 |
| 7 | `research_engine/ordinary_team_battle.py:379 (_policy_view)` | 767,128 | 4.430 | 2.26% | 23.939 |
| 8 | `research_engine/ordinary_team_battle.py:403 (<genexpr>)` | 3,068,512 | 4.292 | 2.19% | 13.294 |
| 9 | `research_engine/ordinary_team_battle.py:1344 (observe_public_states)` | 1,216,358 | 4.227 | 2.16% | 37.742 |
| 10 | `<built-in method builtins.isinstance>` | 39,971,495 | 4.225 | 2.16% | 4.225 |
| 11 | `research_engine/public_battle_history.py:85 (__post_init__)` | 767,128 | 3.986 | 2.04% | 12.875 |
| 12 | `research_engine/public_battle_history.py:16 (_integer)` | 19,843,915 | 3.534 | 1.81% | 3.534 |
| 13 | `research_engine/ordinary_team_battle.py:163 (remaining)` | 3,402,024 | 3.501 | 1.79% | 5.166 |
| 14 | `research_engine/battle_state_core.py:191 (__post_init__)` | 905,337 | 3.024 | 1.55% | 4.627 |
| 15 | `<built-in method builtins.len>` | 24,262,495 | 2.959 | 1.51% | 2.959 |
| 16 | `research_engine/public_battle_history.py:111 (<genexpr>)` | 13,524,238 | 2.798 | 1.43% | 3.844 |
| 17 | `research_engine/ordinary_team_battle.py:394 (charges)` | 2,301,384 | 2.568 | 1.31% | 3.801 |
| 18 | `research_engine/battle_state_core.py:61 (type_effectiveness)` | 1,082,883 | 2.304 | 1.18% | 3.279 |
| 19 | `research_engine/battle_state_core.py:274 (ordinary_damage)` | 1,051,409 | 2.290 | 1.17% | 7.383 |
| 20 | `research_engine/ordinary_team_battle.py:139 (__post_init__)` | 1,242,841 | 2.121 | 1.08% | 6.966 |

## Candidate speedups

Combined self time sums both profiles. Each candidate is an unverified idea
for preserving the same scored results.

| Hotspot | Combined self (s) | Counterplay % of wall | Rollout switch % of wall | Idea only |
| --- | ---: | ---: | ---: | --- |
| `dataclasses.replace` | 28.527 | 14.79% | 9.99% | Memoize the pure `after_opponent_move` transition within one counterplay model. Key it by the complete immutable position, move, and shield choice so each branch receives the same computed state. |
| `builtins.any` | 15.081 | 3.58% | 6.60% | Use a direct short-circuit loop for the generator-based member checks in `PublicSnapshot.__post_init__`. Preserve check order and the exact predicates and exceptions. |
| `PublicMember.__post_init__` | 8.860 | 1.21% | 4.15% | Cache successful validation of immutable move, type, and stage-range tuples by their exact typed values. Continue validating the current HP, energy, turn, and faint state for each member update. |

## Modeling assumptions

The teams and repeated draw weights are synthetic matchup hypotheses for
this benchmark.

## After opponent-move cache

Measured engine commit `8d00ef677d0166f56e2c65700739a236e27bbae3` with the same cold
inputs, commands, and `PYTHONHASHSEED=0`. Both policies resolved all 218 cells
(192 in Stage A and 26 in Stage B). Both scored-report SHA-256 fingerprints
match the baseline above. The rendered summaries and all 218 journal
outcomes per policy also match.

| Own policy | Wall before (s) | Wall after (s) | Wall reduction | Before ms/cell | After ms/cell | Transition cache hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `public_counterplay` | 60.763 | 55.156 | 9.2% | 278.729 | 253.009 | 218,682 / 990,754 (22.07%) |
| `public_rollout_switch` | 195.616 | 123.857 | 36.7% | 897.321 | 568.151 | 124,440 / 565,526 (22.00%) |

The transition cache uses the full position, move, and shield choice within
one counterplay model. Hits are total transition calls minus calls from the
transition to `incoming_damage`, which runs on each miss. The type chart is
immutable, and damage lookup reuses frozen combatants when their stats
already have the requested stages. The switch profile ran 6,523 nested
rollouts, down from 13,005. With one opponent left, the stay and responder
trajectories are equivalent and share one simulation.

## After reusing the counterplay plan and reducing level-search work

Measured engine commit `07b057e3fdb6b773b656340b5c82387446b212e6` with the same
profiled commands, fixture and hash seed. Both policies resolved 218 cold cells
and matched the baseline scored-report bytes, rendered summaries and all cell
outcomes.

| Own policy | After opponent-move cache (s) | New wall (s) | Wall reduction | New ms/cell |
| --- | ---: | ---: | ---: | ---: |
| `public_counterplay` | 55.156 | 41.039 | 25.6% | 188.252 |
| `public_rollout_switch` | 123.857 | 121.825 | 1.6% | 558.830 |

A fresh counterplay profile at `f34def2` took 56.449 s. Reusing the charge
plan for a switch decision at the same pre-action view cut analysis calls
from 26,907 to 17,233 and brought wall time to 46.743 s. The post-charge
switch still analyzes the updated view. Computing only CP at intermediate
levels cut full stat calculations from 503,342 to 74,382 and reduced cumulative
IV-band computation from 4.478 s to 1.644 s in the counterplay profile. The
41.039 s run was 27.3% faster than the fresh starting run. These are
single-run wall times.

## Opt-in opponent IV sampling

Measured `e80130f113a045ed484205c6ebb259dcbdb9c462` with the same fixture, seed,
and search flags. The opt-in run added `--opponent-iv-band` and used a fresh
output directory. The rank-1 default still produced both baseline scored-report
hashes and resolved all 218 cells for each policy. The profiled default switch
rerun took 136.096 s.

For the unprofiled timings, drop `-m cProfile -o "$bench_dir/$bench_policy.prof"`
from the commands in [Reproduce](#reproduce). Run each mode in its own empty
output directory.

| Own policy | Measurement | Default wall (s) | Opt-in wall (s) | Wall ratio | Default cells | Opt-in cells |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `public_counterplay` | cProfile | 42.263 | 769.725 | 18.21× | 218 | 216 |
| `public_counterplay` | Unprofiled | 13.238 | 269.472 | 20.36× | 218 | 216 |
| `public_rollout_switch` | Unprofiled | 44.766 | 1,090.648 | 24.36× | 218 | 218 |

The counterplay profile counted 4,483 top-level battle trajectories with
sampling enabled, up from 218. Stage A scores fell for 16 of 48 configurations,
changing the Stage B shortlist. The opt-in run resolved all 216 cells.
The unprofiled counterplay reports matched the profiled bytes in both modes.
The unprofiled switch run resolved all 218 opt-in cells, and Stage A scores
fell for 18 of 48 configurations. Its default report matched the profiled
default report byte for byte.
