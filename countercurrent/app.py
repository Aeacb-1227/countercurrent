"""Dependency-free, loopback-only Countercurrent dashboard and job runner.

Run with python -m countercurrent.app. Private state stays outside the repository.
No external scripts, analytics, cloud calls, or automatic human-data training.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sqlite3
import shutil
import subprocess
import tempfile
import threading
import webbrowser
from urllib.parse import parse_qs, urlsplit

from .catalog import Catalog
from .guided_search import guided_evaluation
from .decision_timeline import decision_information_sets, replay_from_json
from .experiment_cache import ExperimentCache, dependencies
from .engine_contract import capabilities, normalize_request
from .experiments import obj, text_id
from .learning_report import behavior_report
from .loadout_tradeoffs import compare_loadouts
from .meta_opponent_log import MetaOpponentTeam, import_jsonl as import_meta_jsonl, project_private, read_jsonl as read_meta_jsonl, report as meta_report, unique as unique_meta
from .official_formats import format_window
from .source_audit import audit_source
from .run_search import run_request
from .team_pressure_audit import audit_team_request
from .team_roster_overlay import overlay_request, roster_diagnostics
from .today_log import LoggedBattle, _private_path, append_battle, personal_report, read_log
from .trait_index import search_traits, trait_definitions
from .validation import evaluate_frozen

ASSETS = Path(__file__).resolve().parent / "web"


class Application:
    def __init__(self, data_dir, *, catalog=None):
        self.data_dir = _private_path(Path(data_dir).expanduser() / "battles.private.jsonl").parent
        self.catalog = catalog or Catalog.pinned()
        self.token = secrets.token_urlsafe(32)
        self.jobs = {}
        self.lock = threading.RLock()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="countercurrent")
        self.catalog_data = {
            "species": [{"id": sid, "name": p["speciesName"], "dex": p.get("dex"),
                         "types": p["types"], "fast": p["fastMoves"], "charged": p["chargedMoves"],
                         "elite": p.get("eliteMoves", []), "released_source_flag": p["released"]}
                        for sid, p in sorted(self.catalog.species.items())],
            "moves": [{"id": mid, "name": m.get("name", mid), "type": m["type"],
                       "power": m["power"], "energy": m["energy"], "gain": m["energyGain"],
                       "turns": m["turns"]} for mid, m in sorted(self.catalog.moves.items())],
            "traits": trait_definitions(),
        }

    def close(self):
        with self.lock:
            for job in self.jobs.values():
                job["cancel"].set()
        self.executor.shutdown(wait=True, cancel_futures=True)

    def status(self):
        try:
            formats = format_window(datetime.now().astimezone())
        except ValueError as exc:
            formats = {"status": "outside_reviewed_published_schedule", "reason": str(exc)}
        return {"source": audit_source(self.catalog.raw), "dependencies": dependencies(self.catalog),
                "published_formats": formats, "roster": "empty_until_explicitly_verified",
                "software": "local_research_dashboard", "strategic_ranking_enabled": False,
                "independent_2026_parity_verified": False, "human_population_calibration_verified": False}

    def submit(self, request, *, discovery=None, optimize=False, guided=False, infer_kind=False,
               execution=False):
        # Validate the outer schema now; deeper validation happens in the worker.
        if type(request) is not dict:
            raise ValueError("An experiment request object is required")
        with self.lock:
            if sum(j["status"] in {"queued", "running"} for j in self.jobs.values()) >= 4:
                raise ValueError("Four experiments are already queued or running")
            while len(self.jobs) >= 12:
                old = next((k for k, j in self.jobs.items() if j["status"] not in {"queued", "running"}), None)
                if old is None:
                    break
                del self.jobs[old]
            jid = secrets.token_hex(12)
            self.jobs[jid] = {"status": "queued", "done": 0, "total": None,
                              "cancel": threading.Event(), "result": None, "error": None}
        def work():
            with self.lock:
                job = self.jobs[jid]
                job["status"] = "running"
            def progress(done, total):
                with self.lock:
                    job["done"], job["total"] = done, total
            try:
                if job["cancel"].is_set():
                    raise InterruptedError("Experiment cancelled")
                with ExperimentCache(self.data_dir / "experiments.sqlite3") as cache:
                    if execution:
                        from .execution_sensitivity import evaluate_execution
                        report = evaluate_execution(self.catalog, discovery, request, cache=cache,
                                                    progress=progress, cancelled=job["cancel"].is_set)
                    elif guided and discovery is not None:
                        report = guided_evaluation(self.catalog, discovery, request, cache=cache,
                                                   progress=progress, cancelled=job["cancel"].is_set)
                    elif discovery is None:
                        report = run_request(self.catalog, request,
                                             kind=None if infer_kind else "guided" if guided else "optimize" if optimize else "experiment",
                                             cache=cache, progress=progress, cancelled=job["cancel"].is_set)
                    else:
                        report = evaluate_frozen(self.catalog, discovery, request, cache=cache,
                                                 progress=progress, cancelled=job["cancel"].is_set)
                with self.lock:
                    job.update(status="complete", result=report)
            except InterruptedError as exc:
                with self.lock:
                    job.update(status="cancelled", error=str(exc))
            except sqlite3.Error as exc:
                with self.lock:
                    job.update(status="failed", error="Cache storage error: " + str(exc))
            except (ValueError, TypeError, KeyError) as exc:
                with self.lock:
                    job.update(status="failed", error=str(exc))
            except Exception:
                with self.lock:
                    job.update(status="failed", error="Internal experiment error; inspect the server terminal")
                import traceback
                traceback.print_exc()
        self.executor.submit(work)
        return {"job_id": jid, "status": "queued"}

    def job(self, jid):
        with self.lock:
            if jid not in self.jobs:
                raise ValueError("Unknown or expired job")
            return {k: v for k, v in self.jobs[jid].items() if k != "cancel"}

    def call(self, route, payload):
        if route == "/api/execution-sensitivity":
            obj(payload, {"discovery", "request"}, {"discovery", "request"})
            return self.submit(payload["request"], discovery=payload["discovery"], execution=True)
        if route == "/api/team-builder":
            if type(payload) is not dict or "schema_version" not in payload:
                raise ValueError("The team-builder endpoint requires a versioned request envelope")
            normalize_request(payload)
            return self.submit(payload, infer_kind=True)
        if route == "/api/guided-holdout":
            obj(payload, {"discovery", "request"}, {"discovery", "request"})
            return self.submit(payload["request"], discovery=payload["discovery"], guided=True)
        if route == "/api/guided-search":
            return self.submit(payload, guided=True)
        if route == "/api/optimize":
            return self.submit(payload, optimize=True)
        if route == "/api/experiment":
            return self.submit(payload)
        if route == "/api/holdout":
            obj(payload, {"discovery", "request"}, {"discovery", "request"})
            return self.submit(payload["request"], discovery=payload["discovery"])
        if route == "/api/cancel":
            obj(payload, {"job_id"}, {"job_id"})
            with self.lock:
                self.jobs[text_id(payload["job_id"])]["cancel"].set()
            return {"status": "cancellation_requested"}
        if route == "/api/roster-validate":
            obj(payload, {"roster"}, {"roster"})
            return roster_diagnostics(self.catalog, payload["roster"])
        if route == "/api/roster-overlay":
            return overlay_request(self.catalog, payload)
        if route == "/api/audit":
            return audit_team_request(self.catalog, payload)
        if route == "/api/traits":
            return search_traits(self.catalog, payload)
        if route == "/api/opponent-ensemble":
            from .scenario_ensemble import prepare_ensemble
            return prepare_ensemble(self.catalog, payload)
        if route == "/api/tradeoff":
            return compare_loadouts(self.catalog, payload)
        if route == "/api/replay":
            return decision_information_sets(replay_from_json(payload))
        if route == "/api/behavior":
            return behavior_report(self.catalog, payload)
        if route == "/api/meta-log-import":
            obj(payload, {"records"}, {"records"})
            records = payload["records"]
            if type(records) is not list:
                raise ValueError("Meta import requires an array of complete opponent teams")
            with self.lock:
                return import_meta_jsonl(self.data_dir / "opponents.meta.private.jsonl", records)
        if route == "/api/log":
            obj(payload, {"observed_date", "format_id", "your_team", "your_movesets", "opponents_seen",
                          "result", "rating_before", "notes", "league"},
                {"observed_date", "format_id", "your_team", "opponents_seen", "result"})
            record = {"battle_id": secrets.token_hex(12), "rating_before": None, "notes": "", **payload}
            row = LoggedBattle.from_record(record)
            with self.lock:
                append_battle(self.data_dir / "battles.private.jsonl", row)
            return {"status": "saved_locally", "battle": row.as_record()}
        if route == "/api/log-delete":
            obj(payload, {"battle_id"}, {"battle_id"})
            bid = text_id(payload["battle_id"])
            with self.lock:
                path = self.data_dir / "battles.private.jsonl"
                rows = read_log(path)
                if bid not in {r.battle_id for r in rows}:
                    raise ValueError("Battle ID not found")
                # A crashed deletion must not leave a fixed .tmp filename that
                # prevents every later deletion. mkstemp also creates mode 0600.
                import os
                fd, filename = tempfile.mkstemp(prefix="battle-delete-", suffix=".tmp", dir=path.parent)
                os.close(fd)
                temp = Path(filename)
                try:
                    temp.write_text("".join(json.dumps(r.as_record()) + "\n" for r in rows if r.battle_id != bid))
                    temp.replace(path)
                finally:
                    temp.unlink(missing_ok=True)
            return {"status": "deleted_from_local_log", "backups_and_exports_deleted": False}
        raise ValueError("Unknown API operation")


def make_server(app, port=8765):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            # No private payloads or query strings in access logs.
            pass

        def reply(self, status, data, content_type="application/json; charset=utf-8"):
            body = data if isinstance(data, bytes) else json.dumps(data, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; "
                             "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

        def authorized(self, *, api=False):
            host = self.headers.get("Host", "")
            allowed = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            if host not in allowed:
                self.reply(403, {"error": "Loopback Host required"})
                return False
            origin = self.headers.get("Origin")
            if origin is not None and origin not in {"http://" + h for h in allowed}:
                self.reply(403, {"error": "Same-origin request required"})
                return False
            if api and not secrets.compare_digest(self.headers.get("X-Countercurrent-Token", "").encode(), app.token.encode()):
                self.reply(403, {"error": "Session token required"})
                return False
            return True

        def do_GET(self):
            route = urlsplit(self.path).path
            if not self.authorized(api=route.startswith("/api/")):
                return
            try:
                if route in {"/", "/app.js", "/app.css"}:
                    name = {"/": "index.html", "/app.js": "app.js", "/app.css": "app.css"}[route]
                    types = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript; charset=utf-8",
                             "app.css": "text/css; charset=utf-8"}
                    body = (ASSETS / name).read_bytes().replace(b"__SESSION_TOKEN__", app.token.encode())
                    self.reply(200, body, types[name])
                elif route == "/api/catalog":
                    self.reply(200, app.catalog_data)
                elif route == "/api/status":
                    self.reply(200, app.status())
                elif route == "/api/capabilities":
                    self.reply(200, capabilities(app.catalog))
                elif route.startswith("/api/jobs/"):
                    self.reply(200, app.job(route.rsplit("/", 1)[1]))
                elif route == "/api/meta-log":
                    params = parse_qs(urlsplit(self.path).query)
                    fmt = params.get("format_id", ["great-mega"])[0]
                    league = params.get("league", [None])[0]
                    diagnostics = []
                    with app.lock:
                        imports = read_meta_jsonl(app.data_dir / "opponents.meta.private.jsonl", diagnostics=diagnostics)
                        played = read_log(app.data_dir / "battles.private.jsonl", diagnostics=diagnostics)
                    # Private W/L and the owner team are never copied to the meta output.
                    completed = []
                    for row in played:
                        if row.format_id != fmt:
                            continue
                        try:
                            projected = project_private(row)
                        except ValueError as exc:
                            diagnostics.append({"battle_id": row.battle_id, "reason": str(exc)})
                            continue
                        if projected is not None:
                            completed.append(projected)
                    observations = unique_meta((*[row for row in imports if row.format_id == fmt], *completed))
                    if league is None:
                        leagues = {row.league for row in observations}
                        if len(leagues) > 1:
                            raise ValueError("Multiple leagues use this format; supply an explicit league")
                        league = next(iter(leagues), "great")
                    visible = [row for row in observations if row.league == league]
                    self.reply(200, {"records": [r.as_record() for r in visible],
                                     "summary": meta_report(visible, format_id=fmt, league=league),
                                     "diagnostics": diagnostics})
                elif route == "/api/log":
                    params = parse_qs(urlsplit(self.path).query)
                    fmt = params.get("format_id", ["great-hypothesis"])[0]
                    with app.lock:
                        rows = read_log(app.data_dir / "battles.private.jsonl")
                    self.reply(200, {"records": [r.as_record() for r in rows if r.format_id == fmt],
                                     "report": personal_report(rows, format_id=fmt)})
                else:
                    self.reply(404, {"error": "Not found"})
            except (ValueError, TypeError, KeyError) as exc:
                self.reply(400, {"error": str(exc)})

        def do_POST(self):
            if not self.authorized(api=True):
                return
            try:
                if self.headers.get("Transfer-Encoding"):
                    raise ValueError("Transfer encoding is unsupported")
                if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                    raise ValueError("JSON content type required")
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 8 * 1024 * 1024:
                    raise ValueError("Request must contain 1 byte to 8 MiB")
                body = self.rfile.read(length)
                payload = json.loads(body, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON value")))
                self.reply(200, app.call(urlsplit(self.path).path, payload))
            except (ValueError, TypeError, KeyError, UnicodeDecodeError) as exc:
                self.reply(400, {"error": str(exc)})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    return server


def open_dashboard(url):
    """Open the user's own local dashboard, including in a Termux browser."""
    opener = shutil.which("termux-open-url")
    if opener:
        subprocess.run([opener, url], check=True, timeout=10)
        return True
    return webbrowser.open(url)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Start the local Countercurrent dashboard")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", default=str(Path.home().resolve() / ".local/share/countercurrent"))
    parser.add_argument("--open-browser", action="store_true", help="Open the dashboard in this device's browser")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port must be in 1..65535")
    app = Application(args.data_dir)
    try:
        server = make_server(app, args.port)
    except OSError as exc:
        app.close()
        parser.exit(1, f"Cannot start dashboard: {exc}. Close the previous instance or choose --port 8766.\n")
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"Countercurrent: {url} — Ctrl+C to stop", flush=True)
    if args.open_browser:
        try:
            if not open_dashboard(url):
                print(f"Open {url} in your browser.", flush=True)
        except (OSError, subprocess.SubprocessError) as exc:
            print(f"Could not open the browser: {exc}. Open {url} manually.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
