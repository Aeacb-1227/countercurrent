"""Check a candidate Game Master against an announced season move update.

The announcement file (``data/announcements/*.json``) records what the
official stream graphic said. Exact powers are checked exactly. Energy
changes that were announced only as a direction are checked as a direction,
and the exact new number is reported so a reviewer can record it.

Statuses:
  PASS     the candidate matches the announcement
  FAIL     the candidate contradicts the announcement
  PENDING  the candidate still has the old value (data not shipped yet)

Fields the announcement does not mention are compared too. A change there is
reported as UNANNOUNCED for human review and does not fail the check.

Exit code: 0 when every item is PASS, 1 when anything FAILs, 2 when nothing
fails but something is still PENDING.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SPEC = _ROOT / "data/announcements/gbl-season29-2026-12.json"
PINNED_GM = _ROOT / "data/pvpoke/gamemaster.json"
UPSTREAM = "https://raw.githubusercontent.com/pvpoke/pvpoke/master/src/data/gamemaster.min.json"
MOVE_FIELDS = ("type", "power", "energy", "energyGain", "turns", "cooldown",
               "buffs", "buffTarget", "buffApplyChance", "buffsSelf", "buffsOpponent")


def _moves(gm: dict) -> dict:
    return {m["moveId"]: m for m in gm["moves"]}


def _species(gm: dict) -> dict:
    return {p["speciesId"]: p for p in gm["pokemon"]}


def _cmp(direction: str, old, new) -> str:
    if old == new:
        return "PENDING"
    if old is None or new is None:
        return "FAIL"
    ok = new < old if direction == "decrease" else new > old
    return "PASS" if ok else "FAIL"


def check(spec: dict, baseline: dict, candidate: dict) -> dict:
    """Return a report comparing ``candidate`` to ``baseline`` under ``spec``."""
    bm, cm = _moves(baseline), _moves(candidate)
    items = []
    for change in spec["attack_changes"]:
        mid = change["move"]
        old_rec, new_rec = bm.get(mid), cm.get(mid)
        if old_rec is None or new_rec is None:
            items.append({"item": f"{mid}", "status": "FAIL",
                          "detail": "move missing from baseline or candidate"})
            continue
        announced = change["changes"]
        for field, rule in announced.items():
            old, new = old_rec.get(field), new_rec.get(field)
            label = f"{mid}.{field}"
            if "new" in rule:
                if old != rule["old"]:
                    status = "FAIL"
                    detail = f"baseline {old} differs from announced old value {rule['old']}"
                elif new == rule["new"]:
                    status, detail = "PASS", f"{old} -> {new}"
                elif new == old:
                    status, detail = "PENDING", f"still {old}; announced {rule['new']}"
                else:
                    status, detail = "FAIL", f"candidate {new}; announced {rule['new']}"
            else:
                status = _cmp(rule["direction"], old, new)
                detail = f"{old} -> {new} (announced {rule['direction']}; exact value not announced)"
            items.append({"item": label, "status": status, "old": old, "new": new, "detail": detail})
        for field in MOVE_FIELDS:
            if field in announced:
                continue
            old, new = old_rec.get(field), new_rec.get(field)
            if old != new:
                items.append({"item": f"{mid}.{field}", "status": "UNANNOUNCED", "old": old, "new": new,
                              "detail": "changed but not mentioned in the announcement"})

    bs, cs = _species(baseline), _species(candidate)
    for add in spec["learnset_additions"]:
        base = add["species"]
        targets = [base] + ([f"{base}_shadow"] if f"{base}_shadow" in bs or f"{base}_shadow" in cs else [])
        for sid in targets:
            rec = cs.get(sid)
            for slot, key in (("fast", "fastMoves"), ("charged", "chargedMoves")):
                for mid in add.get(slot, []):
                    label = f"{sid}+{mid}"
                    if rec is None:
                        items.append({"item": label, "status": "FAIL", "detail": "species missing from candidate"})
                        continue
                    if mid not in cm:
                        items.append({"item": label, "status": "FAIL", "detail": "move id missing from candidate"})
                        continue
                    if mid in rec.get(key, []):
                        status = "PASS"
                    elif mid in rec.get("eliteMoves", []):
                        status = "FAIL"  # announced as an ordinary addition, shipped as elite-only
                    else:
                        status = "PENDING"
                    items.append({"item": label, "status": status, "detail": f"{slot} move"})

    # Any other move whose battle fields changed between the two files.
    named = {c["move"] for c in spec["attack_changes"]}
    for mid in sorted(set(bm) & set(cm) - named):
        diff = {f: (bm[mid].get(f), cm[mid].get(f)) for f in MOVE_FIELDS if bm[mid].get(f) != cm[mid].get(f)}
        if diff:
            items.append({"item": mid, "status": "UNANNOUNCED", "detail": json.dumps(diff)})

    for mid in sorted(set(cm) - set(bm)):
        items.append({"item": mid, "status": "UNANNOUNCED", "detail": "move added to candidate"})
    for mid in sorted(set(bm) - set(cm)):
        items.append({"item": mid, "status": "UNANNOUNCED", "detail": "move removed from candidate"})
    announced_adds = {}
    for add in spec["learnset_additions"]:
        for sid in (add["species"], f"{add['species']}_shadow"):
            announced_adds[sid] = set(add.get("fast", [])) | set(add.get("charged", []))
    for sid in sorted(set(bs) & set(cs)):
        for key in ("fastMoves", "chargedMoves", "eliteMoves"):
            before, after = set(bs[sid].get(key, [])), set(cs[sid].get(key, []))
            gained = after - before - (announced_adds.get(sid, set()) if key != "eliteMoves" else set())
            lost = before - after
            if gained or lost:
                items.append({"item": f"{sid}.{key}", "status": "UNANNOUNCED",
                              "detail": f"gained {sorted(gained)} lost {sorted(lost)}"})

    counts: dict = {}
    for it in items:
        counts[it["status"]] = counts.get(it["status"], 0) + 1
    return {"spec": spec["id"], "counts": counts, "items": items}


def exit_code(report: dict) -> int:
    c = report["counts"]
    if c.get("FAIL"):
        return 1
    if c.get("PENDING"):
        return 2
    return 0


def load_spec_baseline(spec: dict) -> tuple[dict, str]:
    """Load the frozen pre-season Game Master named by the spec, by git blob, and verify its hash."""
    import subprocess
    want = spec["baseline"]
    raw = None
    if PINNED_GM.exists() and hashlib.sha256(PINNED_GM.read_bytes()).hexdigest() == want["sha256"]:
        raw = PINNED_GM.read_bytes()
    else:
        raw = subprocess.run(["git", "cat-file", "-p", want["git_blob"]], cwd=_ROOT,
                             check=True, capture_output=True).stdout
    sha = hashlib.sha256(raw).hexdigest()
    if sha != want["sha256"]:
        raise SystemExit(f"baseline hash {sha} does not match spec {want['sha256']}")
    return json.loads(raw), sha


def _load(path_or_url: str) -> tuple[dict, str]:
    if path_or_url == "upstream":
        from .source_monitor import fetch_json
        data, raw = fetch_json(UPSTREAM)
        return data, hashlib.sha256(raw).hexdigest()
    raw = Path(path_or_url).read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidate", default="upstream",
                    help="Game Master to check: a file path, or 'upstream' for PvPoke master (default)")
    ap.add_argument("--baseline", default="spec",
                    help="pre-season Game Master: a file path, or 'spec' (default) for the exact git blob the announcement file names")
    ap.add_argument("--spec", default=str(DEFAULT_SPEC))
    ap.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = ap.parse_args(argv)
    spec = json.loads(Path(args.spec).read_text())
    baseline, bsha = load_spec_baseline(spec) if args.baseline == "spec" else _load(args.baseline)
    candidate, csha = _load(args.candidate)
    report = check(spec, baseline, candidate)
    report["baseline_sha256"], report["candidate_sha256"] = bsha, csha
    report["candidate_timestamp"] = candidate.get("timestamp")
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"spec {report['spec']}")
        print(f"baseline sha256 {bsha}  timestamp {baseline.get('timestamp')}")
        print(f"candidate sha256 {csha}  timestamp {candidate.get('timestamp')}")
        for it in report["items"]:
            print(f"{it['status']:<11} {it['item']:<32} {it.get('detail', '')}")
        print("COUNTS " + " ".join(f"{k}={v}" for k, v in sorted(report["counts"].items())))
    return exit_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
