"""Two-stage team search over a declared pool against a fixed draw battery.

Stage A scores every 3-member team from the pool with each of its three
leads, with every declared moveset combination, against the first
``stage_a_draws`` draws. The back line is not a fixed order: after every
faint the engine picks who comes in from public information only (the
``replacement`` policy, default ``public_rollout``). Each (team, lead) keeps
its best moveset combination. Stage B rescores the top ``top`` (team, lead)
configurations against every draw, re-checking every moveset combination.

Nothing is pruned: every configuration's Stage A score is written out, and
the movesets considered for each pool member are listed in the report.
Draws are weighted by occurrence; each distinct opponent gets one cached
score per own configuration. Score = wins + 0.5 * ties, then wins,
then the configuration key (deterministic). Unresolved cells (no result)
count as neither and are reported.

Run ``python -m countercurrent.two_stage_team_search --help``; see
docs/TEAM_SEARCH.md.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from functools import partial
from itertools import combinations, product
import json
import os
from pathlib import Path
import time

from .behavior_range import (BEHAVIOR_RANGE_BASIS, OPPONENT_BEHAVIOR_POLICIES,
                             format_behavior_range, opponent_behavior_range)
from .experiment_cache import dependencies, digest
from .rulesets import require_format_forms, require_released, ruleset_preflight
from .season_overlay import SEASONS

ROOT = Path(__file__).resolve().parents[1]

_WORKER_STATE = None


def _init(state):
    global _WORKER_STATE
    _WORKER_STATE = state


def _battle(task, *, state=None, elapsed_clock_model=None):
    from countercurrent.experiments import battle_cell, parse_team
    key, own, opponent, own_policy, opponent_policy, cap, replacement, opponent_iv_band, *seeds = task
    c, cpms, rules = _WORKER_STATE if state is None else state
    try:
        value = battle_cell(c, parse_team(c, own), parse_team(c, opponent), own_policy, opponent_policy,
                            seeds[0] if seeds else 0, "simultaneous", cap, cpms, ruleset=rules,
                            own_replacement=replacement,
                            opponent_iv_band=opponent_iv_band, elapsed_clock_model=elapsed_clock_model)
        return key, {k: value.get(k) for k in ("utility", "winner", "status", "reason")}
    except ValueError as exc:
        return key, {"utility": None, "winner": None, "status": "rejected", "reason": str(exc)}


def load_pool(path):
    raw = json.loads(Path(path).read_text())
    members = raw["members"]
    ids = [m["species_id"] for m in members]
    if len(members) < 3 or len(set(ids)) != len(ids):
        raise ValueError("Pool needs at least three distinct species")
    for m in members:
        if not m.get("movesets"):
            raise ValueError("Every pool member must list its movesets: " + m["species_id"])
    return raw.get("ruleset"), members


def load_draws(path):
    raw = json.loads(Path(path).read_text())
    draws = raw["draws"]
    teams = {}
    for d in draws:
        if d["id"] in teams and teams[d["id"]] != d["team"]:
            raise ValueError("Draw id reused with a different team: " + d["id"])
        teams[d["id"]] = d["team"]
    return [d["id"] for d in draws], teams, {key: raw[key] for key in ("ruleset", "source", "exceptions") if key in raw}


def member_row(member, moveset):
    row = {k: v for k, v in member.items() if k != "movesets"}
    row.update(fast_move=moveset["fast_move"], charged_moves=list(moveset["charged_moves"]))
    return row


def configurations(members):
    """Every (team, lead, moveset combination). ``order`` is the lead then the
    two back members in pool order; the back order is only the slot layout,
    since the replacement policy chooses who comes in during the battle."""
    for team in combinations(range(len(members)), 3):
        for lead in team:
            order = (lead, *[i for i in team if i != lead])
            for combo in product(*(range(len(members[i]["movesets"])) for i in order)):
                yield team, order, combo


def team_lead(members, order):
    names = [members[i]["species_id"] for i in order]
    return names[0] + " lead; back " + " + ".join(names[1:])


def config_key(members, order, combo):
    return "|".join(f"{members[i]['species_id']}:{j}" for i, j in zip(order, combo))


def own_team(members, order, combo):
    return [member_row(members[i], members[i]["movesets"][j]) for i, j in zip(order, combo)]


def _validate_cell(key, value):
    if (type(key) is not str or not key or type(value) is not dict or
            set(value) != {"utility", "winner", "status", "reason"} or
            type(value["status"]) is not str or type(value["reason"]) is not str or not value["reason"]):
        raise ValueError("Invalid compact battle cell fields")
    status, winner, utility, reason = (value[k] for k in ("status", "winner", "utility", "reason"))
    if status == "resolved":
        outcomes = {"a": 1, "b": 0, None: .5}
        if ((winner is not None and (type(winner) is not str or winner not in outcomes)) or
                reason != "faint" or type(utility) not in (int, float) or utility != outcomes[winner]):
            raise ValueError("Resolved utility must match the battle winner")
    elif (status not in {"incomplete", "unsupported", "rejected"} or winner is not None or utility is not None or
          (status == "incomplete" and reason not in {"turn_cap", "event_cap"})):
        raise ValueError("Incomplete, unsupported and rejected cells must remain unscored")


class CellStore:
    """Single-writer append journal. An interrupted final write can be retried."""

    def __init__(self, path):
        self.path = Path(path)

    def __enter__(self):
        self.cells = {}
        self.recovered_partial_tail = False
        self.out = self.path.open("a+b")
        try:
            try:
                if os.name == "nt":
                    import msvcrt
                    self.out.seek(0)
                    msvcrt.locking(self.out.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self.out.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise ValueError("Cannot lock two-stage cell journal; check for another active search") from exc
            self._read()
        except BaseException:
            self.out.close()
            raise
        return self

    def __exit__(self, *args):
        self.out.close()

    def _read(self):
        self.out.seek(0)
        while True:
            offset = self.out.tell()
            line = self.out.readline()
            if not line:
                return
            if not line.strip():
                continue
            terminated = line.endswith(b"\n")
            try:
                row = json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                if terminated:
                    raise ValueError(f"Corrupt two-stage cell journal at byte {offset}") from exc
                self.out.truncate(offset)
                self.recovered_partial_tail = True
                return
            if type(row) is not dict or set(row) != {"key", "value"}:
                raise ValueError(f"Invalid two-stage cell journal record at byte {offset}")
            try:
                self._check(row["key"], row["value"])
            except ValueError as exc:
                raise ValueError(f"Invalid two-stage cell journal record at byte {offset}: {exc}") from exc
            self.cells[row["key"]] = row["value"]
            if not terminated:
                self.out.write(b"\n")
                self.out.flush()
                return

    def fill(self, tasks, workers, state):
        todo = {}
        for task in tasks:
            key = task[0]
            if key not in self.cells:
                todo.setdefault(key, task)
        if not todo:
            return 0
        if workers <= 1:
            for key, value in map(partial(_battle, state=state), todo.values()):
                self._put(key, value)
        else:
            with ProcessPoolExecutor(workers, initializer=_init, initargs=(state,)) as pool:
                for key, value in pool.map(_battle, todo.values(), chunksize=4):
                    self._put(key, value)
        return len(todo)

    def _check(self, key, value):
        _validate_cell(key, value)
        if key in self.cells and self.cells[key] != value:
            raise ValueError("Conflicting outcomes for the same cell key")

    def _put(self, key, value):
        self._check(key, value)
        if key in self.cells:
            return
        self.out.write((json.dumps({"key": key, "value": value}, allow_nan=False) + "\n").encode())
        self.out.flush()
        self.cells[key] = value


def score(cells, index, ckey, draw_ids):
    counts = Counter(draw_ids)
    w = l = t = u = 0
    for oid, n in counts.items():
        v = cells[index[ckey + "#" + oid]]
        if v["utility"] is None:
            u += n
        elif v["winner"] == "a":
            w += n
        elif v["winner"] == "b":
            l += n
        else:
            t += n
    return dict(W=w, L=l, T=t, unresolved=u, score=w + 0.5 * t)


def rank_key(row):
    return (-row["score"], -row["W"], row["config"])


def cell_key(own, opponent, own_policy, opponent_policy, cap, ruleset, replacement=None, prior=None, *,
             deps=None, opponent_iv_band=False, chance_seed=0):
    """Identify the cell and the catalog, CPMs, engine and prior that resolve it."""
    from dataclasses import replace
    from countercurrent.experiments import POLICIES
    pa = POLICIES[own_policy] if own_policy in POLICIES else None
    if pa is not None and replacement is not None:
        pa = replace(pa, replacement=replacement)
    pb = POLICIES[opponent_policy] if opponent_policy in POLICIES else None
    identity = [own, opponent, own_policy, opponent_policy, asdict(pa) if pa else None,
                asdict(pb) if pb else None, replacement, cap, ruleset, prior, deps]
    if opponent_iv_band:
        identity.append("opponent_iv_band")
    if chance_seed:
        identity.append({"chance_seed": chance_seed})
    return digest(identity)


def _tasks(members, configs, opponent_ids, teams, own_policy, opponent_policy, cap, ruleset, index, replacement,
           prior, deps, opponent_iv_band, *, chance_seed=0):
    for _, order, combo in configs:
        ckey = config_key(members, order, combo)
        own = own_team(members, order, combo)
        for oid in opponent_ids:
            key = cell_key(own, teams[oid], own_policy, opponent_policy, cap, ruleset, replacement, prior,
                           deps=deps, opponent_iv_band=opponent_iv_band, chance_seed=chance_seed)
            index[ckey + "#" + oid] = key
            yield key, own, teams[oid], own_policy, opponent_policy, cap, replacement, opponent_iv_band, chance_seed


def run(pool_path, draws_path, out_dir, *, own_policy="whole_battle", opponent_policy="protect_cheap",
        stage_a_draws=150, top=25, workers=8, cap=900, replacement="public_rollout", prior_k=3,
        opponent_iv_band=False, stress_opponent_policies=(), stress_seeds=(), behavior_range=False,
        season=None, log=print):
    from dataclasses import replace as _replace
    from .catalog import Catalog, load_reference_cpm
    from .experiments import POLICIES, _LOADED_ENGINE_SHA256, policy_names
    policy_names([own_policy], own=True)
    policy_names([opponent_policy])
    stress_opponent_policies = tuple(stress_opponent_policies)
    if stress_opponent_policies:
        policy_names(list(stress_opponent_policies))
    stress_seeds = tuple(stress_seeds)
    if (any(type(seed) is not int or seed < 0 for seed in stress_seeds)
            or len(set(stress_seeds)) != len(stress_seeds)):
        raise ValueError("Stress seeds must be distinct nonnegative integers")
    _replace(POLICIES[own_policy], replacement=replacement)  # validates the replacement id
    if type(prior_k) is not int or prior_k < 0:
        raise ValueError("prior_k must be a nonnegative integer")
    if type(opponent_iv_band) is not bool:
        raise ValueError("opponent_iv_band must be a boolean")
    out_dir = Path(out_dir).resolve()
    if out_dir == ROOT or ROOT in out_dir.parents:
        raise ValueError("Outputs and caches go outside the repository")
    requested_rules, members = load_pool(pool_path)
    draw_ids, teams, provenance = load_draws(draws_path)
    if not 1 <= stage_a_draws <= len(draw_ids) or top < 1:
        raise ValueError("Invalid stage sizes")
    catalog = Catalog.pinned(season=season) if season else Catalog.pinned()
    cpms = load_reference_cpm()
    ruleset = ruleset_preflight(requested_rules if requested_rules is not None else {"format_id": "great-hypothesis"},
                                catalog=catalog)
    if "ruleset" in provenance:
        draw_rules = ruleset_preflight(provenance["ruleset"], catalog=catalog)
        if draw_rules["ruleset_id"] != ruleset["ruleset_id"]:
            raise ValueError("Opponent draw battery ruleset_id must match the pool")
    for label, rows in (("Candidate pool", members),
                        ("Opponent draws", (row for team in teams.values() for row in team))):
        ids = {row["species_id"] for row in rows}
        if ids - catalog.species.keys():
            raise ValueError(f"{label} contains unknown source forms: " + ", ".join(sorted(ids - catalog.species.keys())))
        require_released(catalog, ids, ruleset["eligibility_mode"], context=label)
        require_format_forms(catalog, ids, ruleset, context=label)
    deps = dependencies(catalog)
    if deps["engine_sha256"] != _LOADED_ENGINE_SHA256:
        raise ValueError("Engine files changed after import; restart Python before running the search")
    deps["loaded_cpms_sha256"] = digest(cpms)
    prior_model = None
    if replacement == "public_rollout" and prior_k:
        from .reserve_prior import ReservePrior
        prior_model = ReservePrior(catalog, cpms, ruleset, k=prior_k)
    prior = dict(prior_model.identity, used_for_public_forecast=False) if prior_model is not None else None
    state = catalog, cpms, ruleset
    configs = list(configurations(members))
    pairs = sorted({(team, order) for team, order, _ in configs})
    plan = dict(pool_members=len(members), teams=len({p[0] for p in pairs}), team_leads=len(pairs),
                configurations=len(configs), stage_a_draws=stage_a_draws,
                stage_a_distinct_opponents=len(set(draw_ids[:stage_a_draws])), draws=len(draw_ids),
                distinct_opponents=len(teams), top=min(top, len(pairs)))
    log("PLAN " + json.dumps(plan))
    out_dir.mkdir(parents=True, exist_ok=True)
    with CellStore(out_dir / "cells.jsonl") as store:
        a_ids = draw_ids[:stage_a_draws]
        t0 = time.monotonic()
        index = {}
        new = store.fill(_tasks(members, configs, sorted(set(a_ids)), teams, own_policy, opponent_policy, cap,
                                ruleset, index, replacement, prior, deps, opponent_iv_band), workers, state)
        log(f"STAGE_A new_cells={new} seconds={time.monotonic() - t0:.0f}")
        stage_a = []
        for team, order, combo in configs:
            ckey = config_key(members, order, combo)
            stage_a.append(dict(config=ckey, team_lead=team_lead(members, order),
                                **score(store.cells, index, ckey, a_ids)))
        best_a = {}
        for row in sorted(stage_a, key=rank_key):
            if row["unresolved"] < len(a_ids):
                best_a.setdefault(row["team_lead"], row)
        a_ranked = sorted(best_a.values(), key=rank_key)
        finalists = {r["team_lead"] for r in a_ranked[:top]}
        b_configs = [(t, o, c) for t, o, c in configs
                     if team_lead(members, o) in finalists]
        t0 = time.monotonic()
        new = store.fill(_tasks(members, b_configs, sorted(set(draw_ids)), teams, own_policy, opponent_policy, cap,
                                ruleset, index, replacement, prior, deps, opponent_iv_band), workers, state)
        log(f"STAGE_B new_cells={new} seconds={time.monotonic() - t0:.0f}")
        stage_b = [dict(config=config_key(members, o, c),
                        team_lead=team_lead(members, o),
                        **score(store.cells, index, config_key(members, o, c), draw_ids)) for t, o, c in b_configs]
        best_b = {}
        for row in sorted(stage_b, key=rank_key):
            if row["unresolved"] < len(draw_ids):
                best_b.setdefault(row["team_lead"], row)
        final = sorted(best_b.values(), key=rank_key)
        used = set(index.values())
        rejected = Counter(store.cells[k]["reason"] for k in used if store.cells[k]["status"] == "rejected")
        report = dict(
            status="ranked" if final else "no_resolved_battles",
            plan=plan, own_policy=own_policy, opponent_policy=opponent_policy, cap=cap,
            dependencies=deps, ruleset=ruleset, draw_provenance=provenance,
            recovered_partial_cache_tail=store.recovered_partial_tail,
            own_replacement=replacement, reserve_prior=prior,
            own_policy_fields=asdict(_replace(POLICIES[own_policy], replacement=replacement)),
            opponent_policy_fields=asdict(POLICIES[opponent_policy]),
            movesets_considered={m["species_id"]: [dict(index=j, **ms) for j, ms in enumerate(m["movesets"])]
                                 for m in members},
            stage_a_scored_configurations=len(stage_a), stage_a_team_leads=plan["team_leads"],
            stage_a_ranked_team_leads=len(a_ranked),
            stage_b_configurations=len(stage_b), rejected_cell_reasons=dict(rejected),
            final_ranking=final, stage_a_best_per_team_lead=a_ranked,
            stage_b_all=sorted(stage_b, key=rank_key), stage_a_all=sorted(stage_a, key=rank_key))
        if opponent_iv_band:
            report["opponent_iv_band"] = True
        if behavior_range or stress_opponent_policies or stress_seeds:
            declared = OPPONENT_BEHAVIOR_POLICIES if behavior_range else ()
            policies = tuple(dict.fromkeys((opponent_policy, *declared, *stress_opponent_policies)))
            seeds = stress_seeds or (0,)
            frozen_ids = {row["config"] for row in final}
            frozen = [(t, o, c) for t, o, c in b_configs if config_key(members, o, c) in frozen_ids]
            comparisons = {row["config"]: {} for row in final}
            for policy in policies:
                by_config = {key: {} for key in comparisons}
                for seed in seeds:
                    stress_index = {}
                    new = store.fill(_tasks(members, frozen, sorted(set(draw_ids)), teams, own_policy, policy,
                                            cap, ruleset, stress_index, replacement, prior, deps, opponent_iv_band,
                                            chance_seed=seed), workers, state)
                    log(f"POLICY_STRESS opponent={policy} seed={seed} new_cells={new}")
                    for key in by_config:
                        by_config[key][str(seed)] = score(store.cells, stress_index, key, draw_ids)
                for key, by_seed in by_config.items():
                    outcome = {name: sum(row[name] for row in by_seed.values())
                               for name in ("W", "L", "T", "unresolved", "score")}
                    outcome["score_bounds"] = [outcome["score"], outcome["score"] + outcome["unresolved"]]
                    outcome["by_seed"] = by_seed
                    comparisons[key][policy] = outcome
            draws_per_policy = len(draw_ids) * len(seeds)
            report["policy_stress"] = {
                "policies": list(policies), "draws": len(draw_ids), "seeds": list(seeds),
                "draws_per_policy": draws_per_policy,
                "basis": "Tactical hypotheses replay the same frozen finalists, draws and chance seeds under each policy. Human behavior frequencies are unknown.",
                "finalists": [
                    {"config": key, "by_policy": by_policy,
                     **({"opponent_behavior_range": opponent_behavior_range(
                         {p: row["score_bounds"] for p, row in by_policy.items()}, scale=draws_per_policy)}
                        if len(policies) > 1 else {}),
                     "worst_tested_score_bounds": [min(row["score_bounds"][edge] for row in by_policy.values())
                                                    for edge in (0, 1)]}
                    for key, by_policy in comparisons.items()
                ],
            }
        from .run_search import _save
        _save(out_dir, "report.json", json.dumps(report, indent=1))
        back_line = "fixed in pool order" if replacement == "first" else "chosen in battle"
        lines = ["# Two-stage team search", "", "```", json.dumps(plan), "```", "",
                 f"Own `{own_policy}` (replacement `{replacement}`) vs `{opponent_policy}`. Score = W + 0.5 T over draws.", "",
                 f"| rank | team (lead; back {back_line}) | movesets | W | L | T | unresolved |", "|---|---|---|---|---|---|---|"]
        if season:
            lines[2:2] = [f"Season overlay `{season}`.", ""]
        for i, r in enumerate(final, 1):
            lines.append(f"| {i} | {r['team_lead']} | {r['config'].replace('|', ', ')} | {r['W']} | {r['L']} | {r['T']} | {r['unresolved']} |")
        if not final:
            lines += ["", "No finalist had a resolved battle. See report.json for unresolved and rejected cells."]
        if opponent_iv_band:
            lines += ["", "CP-capped opponents with omitted IVs use the worst result across the sampled IV lineups."]
        if "policy_stress" in report:
            stress = report["policy_stress"]
            lines += ["", "## Opponent policy stress", "", stress["basis"], ""]
            show_range = len(stress["policies"]) > 1
            if show_range:
                lines += [BEHAVIOR_RANGE_BASIS, "", "Policies tested: " + ", ".join(stress["policies"]), "",
                          "| Frozen finalist | Default score bounds | Behavior range (low / typical / high) |",
                          "|---|---|---|"]
            else:
                lines += ["| Frozen finalist | Worst tested score bounds |", "|---|---|"]
            default_by_config = {row["config"]: row for row in final}
            for row in stress["finalists"]:
                lower, upper = row["worst_tested_score_bounds"]
                config = row["config"].replace("|", ", ")
                if show_range:
                    default = default_by_config[row["config"]]
                    point_low = default["score"]
                    point_high = point_low + default["unresolved"]
                    point = f"{point_low:g}–{point_high:g} of {len(draw_ids)}"
                    lines.append(f"| {config} | {point} | {format_behavior_range(row['opponent_behavior_range'])} |")
                else:
                    lines.append(f"| {config} | {lower:g}–{upper:g} of {stress['draws_per_policy']} |")
            lines += ["", "See report.json for wins, losses, ties and unresolved draws under each policy."]
        lines += ["", "Moveset indices refer to `movesets_considered` in report.json."]
        _save(out_dir, "summary.md", "\n".join(lines) + "\n")
        log("DONE " + str(out_dir / "report.json"))
        return report


def export_ml_20261119(path):
    """Write the frozen 600-draw seed-0 Mega Master battery as a draws file."""
    from scripts import team_order_eval_20261119 as T
    from countercurrent.experiments import team_json
    T._init()
    sample = T.sample600()
    teams, exceptions = T.opponent_teams(T.CATALOG, sample)
    draws = [dict(id=s["id"], team=team_json(teams[s["id"]])) for s in sample]
    Path(path).write_text(json.dumps(dict(source="2026-11-19 ML seed-0 600 draws", ruleset=T.RULESET,
                                          exceptions=exceptions, draws=draws), indent=1))
    return len(draws)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", help="run both stages")
    s.add_argument("--pool", required=True, type=Path)
    s.add_argument("--draws", required=True, type=Path)
    s.add_argument("--out-dir", required=True, type=Path)
    s.add_argument("--own-policy", default="whole_battle")
    s.add_argument("--opponent-policy", default="protect_cheap")
    s.add_argument("--stage-a-draws", type=int, default=150)
    s.add_argument("--top", type=int, default=25)
    s.add_argument("--workers", type=int, default=8)
    s.add_argument("--cap", type=int, default=900)
    s.add_argument("--season", choices=SEASONS, help="Apply a reviewed season data overlay")
    s.add_argument("--prior-k", type=int, default=3,
                   help="legacy usage-prior provenance for Master League (0 omits it)")
    s.add_argument("--replacement", default="public_rollout",
                   help="own faint-replacement policy (default public_rollout; 'first' = fixed slot order)")
    s.add_argument("--opponent-iv-band", action="store_true",
                   help="score the worst matchup-line IV variant when a capped opponent omits IVs")
    s.add_argument("--stress-opponent-policy", action="append", default=[],
                   help="replay frozen finalists against this additional policy on the same draws (repeatable)")
    s.add_argument("--stress-seed", action="append", type=int, default=[],
                   help="replay each stress policy with this chance seed (repeatable, default 0)")
    s.add_argument("--behavior-range", action="store_true",
                   help="report low, median and high scores across the documented opponent behavior policies")
    e = sub.add_parser("export-ml-draws", help="write the frozen 2026-11-19 ML 600-draw battery")
    e.add_argument("out", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "export-ml-draws":
        print(export_ml_20261119(a.out), "draws")
        return 0
    report = run(a.pool, a.draws, a.out_dir, own_policy=a.own_policy, opponent_policy=a.opponent_policy,
                 stage_a_draws=a.stage_a_draws, top=a.top, workers=a.workers, cap=a.cap, replacement=a.replacement,
                 prior_k=a.prior_k, opponent_iv_band=a.opponent_iv_band,
                 stress_opponent_policies=a.stress_opponent_policy, stress_seeds=a.stress_seed,
                 behavior_range=a.behavior_range,
                 season=a.season,
                 log=lambda m: print(m, flush=True))
    return 0 if report["status"] == "ranked" else 1


if __name__ == "__main__":
    raise SystemExit(main())
