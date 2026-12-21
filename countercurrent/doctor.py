"""Check the bundled data, battle baselines, and local offline workflows."""

import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
import os
import socket
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


ROOT = Path(__file__).resolve().parents[1]
BASELINES = ROOT / "examples/doctor"
PROTECTED = {
    "public_counterplay": "b38cf8ca304043442094f08d93dff37d7e4c02702c87f0e0581f80ad8d551d1f",
    "public_rollout_switch": "9a92c2fb30b5aeb1c75552437afda1778c942e8aed1392d66e9c185c0e79cdca",
}
SMOKE_BUDGET_SECONDS = 5
SMOKE_TIMEOUT_SECONDS = 20
REPLAY_TIMEOUT_SECONDS = 600


def compare(actual, expected, label):
    if actual != expected:
        raise ValueError(f"{label}: expected {expected}, got {actual}")


def game_master():
    from research_engine.source_fact_chain import CPM_PATH, GAMMASTER_PATH, REVIEW_PATH
    from .catalog import Catalog, load_reference_cpm

    record = json.loads(REVIEW_PATH.read_bytes())
    digest = sha256(GAMMASTER_PATH.read_bytes()).hexdigest()
    compare(digest, record["promoted_sha256"], "Game Master SHA-256")
    cpm_digest = sha256(CPM_PATH.read_bytes()).hexdigest()
    compare(cpm_digest, record["cpm_pin"]["sha256"], "CP multiplier SHA-256")
    catalog = Catalog.pinned(source_only=True)
    compare(len(catalog.species), record["source_species_count"], "Game Master species count")
    compare(len(catalog.moves), record["source_move_count"], "Game Master move count")
    compare(catalog.raw["timestamp"], record["source_timestamp"], "Game Master timestamp")
    load_reference_cpm()
    return {"game_master_sha256": digest, "cpm_sha256": cpm_digest,
            "species": len(catalog.species), "moves": len(catalog.moves),
            "timestamp": catalog.raw["timestamp"]}


def protected_report(policy):
    path = BASELINES / f"{policy}.scored-report.json"
    digest = sha256(path.read_bytes()).hexdigest()
    compare(digest, PROTECTED[policy], f"{policy} scored report SHA-256")
    return {"sha256": digest, "mode": "bundled_report"}


def child(code, *args, timeout):
    result = subprocess.run([sys.executable, "-B", "-c", code, *args], cwd=ROOT,
                            env=dict(os.environ, PYTHONHASHSEED="0"),
                            capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    if result.returncode:
        details = (result.stderr or result.stdout).strip().splitlines()
        raise ValueError(details[-1] if details else f"Check subprocess exited {result.returncode}")
    return result.stdout


REPLAY = """
import runpy
import sys
from countercurrent.doctor import guard_network
sys.addaudithook(guard_network)
runpy.run_module('countercurrent.two_stage_team_search', run_name='__main__', alter_sys=True)
"""


def replay_protected(policy):
    with TemporaryDirectory(prefix="countercurrent-doctor-") as directory:
        output = Path(directory) / policy
        child(REPLAY, "search", "--pool", str(BASELINES / "pool.json"),
              "--draws", str(BASELINES / "draws.json"), "--out-dir", str(output),
              "--own-policy", policy, "--opponent-policy", "protect_cheap",
              "--stage-a-draws", "5", "--top", "8", "--workers", "1", "--cap", "900",
              "--replacement", "public_rollout", "--prior-k", "0", timeout=REPLAY_TIMEOUT_SECONDS)
        report = json.loads((output / "report.json").read_bytes())
    compare(report["status"], "ranked", f"{policy} search status")
    del report["dependencies"]["engine_sha256"]
    scored = json.dumps(report, sort_keys=True, separators=(",", ":"),
                        ensure_ascii=True, allow_nan=False) + "\n"
    digest = sha256(scored.encode("utf-8")).hexdigest()
    compare(digest, PROTECTED[policy], f"{policy} replay SHA-256")
    return {"sha256": digest, "mode": "engine_replay"}


def cp_sanity(report):
    specimen = report["specimen"]
    compare(specimen["cp"], 1309, "Pidgeot 0/0/0 L25.5 CP with unfloored stamina")
    compare(specimen["hp"], 131, "Pidgeot battle HP")
    compare(specimen["stat_product"], specimen["attack"] * specimen["defense"] * 131,
            "Pidgeot stat product with floored battle HP")
    compare(specimen["exceeds_cp_cap"], True, "Pidgeot specimen is above 1308 CP")
    compare(report["level_50"]["best"]["level"], 25.0, "Pidgeot best capped level")
    return {"species": "pidgeot", "ivs": [0, 0, 0], "level": 25.5,
            "cp": specimen["cp"], "battle_hp": specimen["hp"], "best_level_under_cap": 25.0}


def guard_network(event, args, *, loopback=None):
    if event in {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty"}:
        raise SystemExit(f"Unexpected process launch: {event}")
    if event.startswith("socket."):
        if loopback is not None:
            if event == "socket.__new__" and args[1:3] == (socket.AF_INET, socket.SOCK_STREAM):
                return
            if event == "socket.bind" and args[1] == ("127.0.0.1", 0):
                return
            if loopback and ((event == "socket.connect" and args[1] == ("127.0.0.1", loopback))
                             or (event == "socket.getaddrinfo" and args[:2] == ("127.0.0.1", loopback))):
                return
        # Avoid exceptions caught as ordinary network failures by application code.
        raise SystemExit(f"Unexpected network event: {event}")


def serve_smoke():
    from contextlib import closing
    from http.client import HTTPConnection
    import re
    from threading import Thread
    from .serve import make_server

    port = 0
    sys.addaudithook(lambda event, args: guard_network(event, args, loopback=port))
    with make_server(0) as server:
        port = server.server_port
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        try:
            def request(path, payload=None, token=None):
                headers = {} if token is None else {"X-Countercurrent-Token": token}
                if payload is not None:
                    headers["Content-Type"] = "application/json"
                with closing(HTTPConnection("127.0.0.1", port, timeout=3)) as conn:
                    conn.request("GET" if payload is None else "POST", path,
                                 body=None if payload is None else json.dumps(payload), headers=headers)
                    response = conn.getresponse()
                    body = response.read()
                    compare(response.status, 200, f"Serve {path} HTTP status")
                    return body

            page = request("/")
            token = re.search(rb'name="countercurrent-token" content="([^"]+)"', page)
            if token is None:
                raise ValueError("Serve page has no session token")
            for path in ("/serve.css", "/serve.js"):
                if not request(path):
                    raise ValueError(f"Serve asset is empty: {path}")
            key = token[1].decode()
            options = json.loads(request("/api/options", token=key))
            if not any(row["id"] == "pidgeot" for row in options["species"]):
                raise ValueError("Serve options are missing the smoke-test Pokémon")
            report = json.loads(request("/api/iv-check",
                                        {"species_id": "pidgeot", "ivs": [0, 0, 0],
                                         "cap": 1308, "level": 25.5}, key))
            return {"routes": ["/", "/serve.css", "/serve.js", "/api/options", "/api/iv-check"],
                    "specimen": report["specimen"],
                    "level_50": {"best": {"level": report["level_50"]["best"]["level"]}}}
        finally:
            server.shutdown()
            thread.join()


def digest_smoke():
    sys.addaudithook(guard_network)
    from . import report_summary

    with redirect_stdout(io.StringIO()) as stdout:
        report_summary.main(["--json"])
    report = json.loads(stdout.getvalue())
    compare(report["schema_version"], 1, "Season digest schema version")
    if not report["baselines"] or not report["season"]["battles"] or not report["trades"]["sample"]:
        raise ValueError("Bundled season digest is missing baseline, battle, or sample trade data")
    return {"baselines": len(report["baselines"]), "battles": report["season"]["battles"]}


def checkup(*, replay=False):
    checks = []

    def check(name, validate):
        start = perf_counter()
        try:
            details = validate()
        except Exception as exc:
            row = {"ok": False, "error": str(exc) or type(exc).__name__}
        else:
            row = {"ok": True, "details": details}
        checks.append(dict(row, name=name, seconds=round(perf_counter() - start, 3)))
        return row.get("details")

    check("game_master", game_master)
    for policy in PROTECTED:
        check(policy, lambda: protected_report(policy))
        if replay:
            check(policy + "_replay", lambda: replay_protected(policy))

    # Each subprocess has its own guard. One unavailable workflow must not mask the other.
    def offline(name):
        code = f"import json; from countercurrent.doctor import {name}_smoke; print(json.dumps({name}_smoke()))"
        return json.loads(child(code, timeout=SMOKE_TIMEOUT_SECONDS))

    start = perf_counter()
    serve = check("serve_offline", lambda: offline("serve"))
    digest = check("season_digest_offline", lambda: offline("digest"))
    elapsed = perf_counter() - start

    def timing():
        if elapsed > SMOKE_BUDGET_SECONDS:
            raise ValueError(f"Offline smoke took {elapsed:.3f}s (budget {SMOKE_BUDGET_SECONDS}s)")
        return {"smoke_seconds": round(elapsed, 3), "budget_seconds": SMOKE_BUDGET_SECONDS}

    if serve is not None:
        check("unfloored_hp_cp", lambda: cp_sanity(serve))
    else:
        checks.append({"name": "unfloored_hp_cp", "ok": False,
                       "error": "Serve did not return an IV report", "seconds": 0})
    if serve is not None and digest is not None:
        check("smoke_timing", timing)
    else:
        checks.append({"name": "smoke_timing", "ok": False,
                       "error": "Both offline workflows must complete successfully", "seconds": 0})
    return {"schema_version": 1, "ok": all(row["ok"] for row in checks), "checks": checks}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="countercurrent doctor", description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print the versioned JSON report")
    parser.add_argument("--failures-only", action="store_true",
                        help="Print only failed checks and the final status in text mode")
    parser.add_argument("--replay-protected", action="store_true",
                        help="Also recompute both protected battle batteries (takes several minutes)")
    args = parser.parse_args(argv)
    report = checkup(replay=args.replay_protected)
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        if not args.failures_only:
            print("Countercurrent doctor")
        for row in report["checks"]:
            if args.failures_only and row["ok"]:
                continue
            status = "PASS" if row["ok"] else "FAIL"
            details = ", ".join(f"{key}={value}" for key, value in row.get("details", {}).items())
            print(f"{status} {row['name']} ({row['seconds']:.3f}s) — {row.get('error', details)}")
        print("All checks passed." if report["ok"] else "One or more checks failed.")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
