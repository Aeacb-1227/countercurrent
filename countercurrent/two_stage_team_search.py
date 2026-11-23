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
Draws are weighted by occurrence; each distinct opponent is battled once
per own configuration and cached. Score = wins + 0.5 * ties, then wins,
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
from itertools import combinations, product
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]

_STATE = {}


def _init(ruleset, prior_k=None):
    from countercurrent.catalog import Catalog, load_reference_cpm
    from countercurrent.rulesets import ruleset_preflight
    catalog = Catalog.pinned()
    cpms = load_reference_cpm()
    rules = ruleset_preflight(ruleset, catalog=catalog) if ruleset else None
    prior = None
    if prior_k:
        from countercurrent.reserve_prior import ReservePrior
        prior = ReservePrior(catalog, cpms, rules, k=prior_k)
    _STATE.update(catalog=catalog, cpms=cpms, rules=rules, prior=prior)


def _battle(task):
    from countercurrent.experiments import battle_cell, parse_team
    key, own, opponent, own_policy, opponent_policy, cap, replacement = task
    c = _STATE["catalog"]
    try:
        value = battle_cell(c, parse_team(c, own), parse_team(c, opponent), own_policy, opponent_policy,
                            0, "a", cap, _STATE["cpms"], ruleset=_STATE["rules"], own_replacement=replacement,
                            reserve_prior=_STATE["prior"] if replacement == "public_rollout" else None)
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
    return [d["id"] for d in draws], teams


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


class CellStore:
    def __init__(self, path):
        self.path = Path(path)
        self.cells = {}
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.cells[row["key"]] = row["value"]

    def fill(self, tasks, workers, ruleset, prior_k=None):
        todo = [t for t in tasks if t[0] not in self.cells]
        if not todo:
            return 0
        with self.path.open("a") as out:
            if workers <= 1:
                _init(ruleset, prior_k)
                results = map(_battle, todo)
                for key, value in results:
                    self._put(out, key, value)
            else:
                with ProcessPoolExecutor(workers, initializer=_init, initargs=(ruleset, prior_k)) as pool:
                    for key, value in pool.map(_battle, todo, chunksize=4):
                        self._put(out, key, value)
        return len(todo)

    def _put(self, out, key, value):
        self.cells[key] = value
        out.write(json.dumps({"key": key, "value": value}) + "\n")
        out.flush()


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


# Bumped whenever the in-battle replacement/switch choosers change meaning.
CHOOSER_VERSION = 2


def cell_key(own, opponent, own_policy, opponent_policy, cap, ruleset, replacement=None, prior=None):
    """Cache identity: the full battle inputs, so a changed pool, draw team,
    policy (every field, after the replacement override), cap or ruleset can
    never reuse a stale cell."""
    from dataclasses import asdict, replace as _replace
    from countercurrent.experiments import POLICIES
    pa = POLICIES[own_policy] if own_policy in POLICIES else None
    if pa is not None and replacement is not None:
        pa = _replace(pa, replacement=replacement)
    pb = POLICIES[opponent_policy] if opponent_policy in POLICIES else None
    raw = json.dumps([own, opponent, own_policy, opponent_policy, asdict(pa) if pa else None,
                      asdict(pb) if pb else None, replacement, cap, ruleset, prior, CHOOSER_VERSION], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def _tasks(members, configs, opponent_ids, teams, own_policy, opponent_policy, cap, ruleset, index, replacement,
           prior=None):
    tasks = []
    for team, order, combo in configs:
        ckey = config_key(members, order, combo)
        own = own_team(members, order, combo)
        for oid in opponent_ids:
            key = cell_key(own, teams[oid], own_policy, opponent_policy, cap, ruleset, replacement, prior)
            index[ckey + "#" + oid] = key
            tasks.append((key, own, teams[oid], own_policy, opponent_policy, cap, replacement))
    return tasks


def run(pool_path, draws_path, out_dir, *, own_policy="whole_battle", opponent_policy="protect_cheap",
        stage_a_draws=150, top=25, workers=8, cap=900, replacement="public_rollout", prior_k=3, log=print):
    from dataclasses import replace as _replace
    from countercurrent.experiments import POLICIES
    if own_policy not in POLICIES or opponent_policy not in POLICIES:
        raise ValueError("Unknown policy")
    _replace(POLICIES[own_policy], replacement=replacement)  # validates the replacement id
    out_dir = Path(out_dir).resolve()
    if out_dir == ROOT or ROOT in out_dir.parents:
        raise ValueError("Outputs and caches go outside the repository")
    out_dir.mkdir(parents=True, exist_ok=True)
    ruleset, members = load_pool(pool_path)
    draw_ids, teams = load_draws(draws_path)
    if not 1 <= stage_a_draws <= len(draw_ids) or top < 1:
        raise ValueError("Invalid stage sizes")
    prior = None
    if replacement == "public_rollout" and prior_k:
        from countercurrent.catalog import Catalog, load_reference_cpm
        from countercurrent.reserve_prior import ReservePrior
        from countercurrent.rulesets import ruleset_preflight
        catalog = Catalog.pinned()
        prior = ReservePrior(catalog, load_reference_cpm(), ruleset_preflight(ruleset, catalog=catalog),
                             k=prior_k).identity  # fails early if the league has no public prior
    configs = list(configurations(members))
    pairs = sorted({(team, order) for team, order, _ in configs})
    plan = dict(pool_members=len(members), teams=len({p[0] for p in pairs}), team_leads=len(pairs),
                configurations=len(configs), stage_a_draws=stage_a_draws,
                stage_a_distinct_opponents=len(set(draw_ids[:stage_a_draws])), draws=len(draw_ids),
                distinct_opponents=len(teams), top=min(top, len(pairs)))
    log("PLAN " + json.dumps(plan))
    store = CellStore(out_dir / "cells.jsonl")
    a_ids = draw_ids[:stage_a_draws]
    t0 = time.monotonic()
    index = {}
    new = store.fill(_tasks(members, configs, sorted(set(a_ids)), teams, own_policy, opponent_policy, cap,
                            ruleset, index, replacement, prior), workers, ruleset, prior_k if prior else None)
    log(f"STAGE_A new_cells={new} seconds={time.monotonic() - t0:.0f}")
    stage_a = []
    for team, order, combo in configs:
        ckey = config_key(members, order, combo)
        stage_a.append(dict(config=ckey, team_lead=team_lead(members, order),
                            **score(store.cells, index, ckey, a_ids)))
    best_a = {}
    for row in sorted(stage_a, key=rank_key):
        best_a.setdefault(row["team_lead"], row)
    a_ranked = sorted(best_a.values(), key=rank_key)
    finalists = {r["team_lead"] for r in a_ranked[:top]}
    b_configs = [(t, o, c) for t, o, c in configs
                 if team_lead(members, o) in finalists]
    t0 = time.monotonic()
    new = store.fill(_tasks(members, b_configs, sorted(set(draw_ids)), teams, own_policy, opponent_policy, cap,
                            ruleset, index, replacement, prior), workers, ruleset, prior_k if prior else None)
    log(f"STAGE_B new_cells={new} seconds={time.monotonic() - t0:.0f}")
    stage_b = [dict(config=config_key(members, o, c),
                    team_lead=team_lead(members, o),
                    **score(store.cells, index, config_key(members, o, c), draw_ids)) for t, o, c in b_configs]
    best_b = {}
    for row in sorted(stage_b, key=rank_key):
        best_b.setdefault(row["team_lead"], row)
    final = sorted(best_b.values(), key=rank_key)
    used = set(index.values())
    rejected = Counter(store.cells[k]["reason"] for k in used if store.cells[k]["status"] == "rejected")
    report = dict(
        plan=plan, own_policy=own_policy, opponent_policy=opponent_policy, cap=cap,
        own_replacement=replacement, reserve_prior=prior,
        own_policy_fields=asdict(_replace(POLICIES[own_policy], replacement=replacement)),
        opponent_policy_fields=asdict(POLICIES[opponent_policy]),
        movesets_considered={m["species_id"]: [dict(index=j, **ms) for j, ms in enumerate(m["movesets"])]
                             for m in members},
        stage_a_scored_configurations=len(stage_a), stage_a_team_leads=len(a_ranked),
        stage_b_configurations=len(stage_b), rejected_cell_reasons=dict(rejected),
        final_ranking=final, stage_a_best_per_team_lead=a_ranked,
        stage_b_all=sorted(stage_b, key=rank_key), stage_a_all=sorted(stage_a, key=rank_key))
    if len(stage_a) != len(configs) or len(a_ranked) != len(pairs):
        raise AssertionError("Stage A did not score every configuration")
    (out_dir / "report.json").write_text(json.dumps(report, indent=1))
    lines = ["# Two-stage team search", "", "```", json.dumps(plan), "```", "",
             f"Own `{own_policy}` (replacement `{replacement}`) vs `{opponent_policy}`. Score = W + 0.5 T over draws.", "",
             "| rank | team (lead; back chosen in battle) | movesets | W | L | T | unresolved |", "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(final, 1):
        lines.append(f"| {i} | {r['team_lead']} | {r['config'].replace('|', ', ')} | {r['W']} | {r['L']} | {r['T']} | {r['unresolved']} |")
    lines += ["", "Moveset indices refer to `movesets_considered` in report.json."]
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n")
    log("DONE " + str(out_dir / "report.json"))
    return report


def export_ml_20261119(path):
    """Write the frozen 600-draw seed-0 Mega Master battery as a draws file."""
    sys.path.insert(0, str(ROOT))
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
    s.add_argument("--prior-k", type=int, default=3,
                   help="top-k unseen-member completions from the public usage prior (0 = copy-of-active stand-in)")
    s.add_argument("--replacement", default="public_rollout",
                   help="own faint-replacement policy (default public_rollout; 'first' = fixed slot order)")
    e = sub.add_parser("export-ml-draws", help="write the frozen 2026-11-19 ML 600-draw battery")
    e.add_argument("out", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "export-ml-draws":
        print(export_ml_20261119(a.out), "draws")
        return 0
    run(a.pool, a.draws, a.out_dir, own_policy=a.own_policy, opponent_policy=a.opponent_policy,
        stage_a_draws=a.stage_a_draws, top=a.top, workers=a.workers, cap=a.cap, replacement=a.replacement, prior_k=a.prior_k,
        log=lambda m: print(m, flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
