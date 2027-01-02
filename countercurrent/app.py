"""Dependency-free, loopback-only Countercurrent dashboard and job runner.

Run with python -m countercurrent.app. Private state stays outside the repository.
No external scripts, analytics, cloud calls, or automatic human-data training.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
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
import time
import webbrowser
from urllib.parse import parse_qs, urlsplit

from .catalog import Catalog
from .guided_search import guided_evaluation
from .decision_timeline import decision_information_sets, replay_from_json
from .experiment_cache import ExperimentCache, dependencies
from .engine_contract import capabilities, normalize_request
from .experiments import obj, text_id, _LOADED_ENGINE_SHA256
from .learning_report import behavior_report
from .rulesets import is_mega_form
from .loadout_tradeoffs import compare_loadouts
from .meta_opponent_log import import_jsonl as import_meta_jsonl, project_private, read_jsonl as read_meta_jsonl, report as meta_report, unique as unique_meta
from .official_formats import format_window
from .source_audit import audit_source
from .run_search import run_request
from .job_history import ACTIVE, public_record, timestamp, job_id, read_history, open_job_history
from .team_pressure_audit import audit_team_request
from .team_roster_overlay import overlay_request, roster_diagnostics
from .today_log import LoggedBattle, _private_path, append_battle, personal_report, read_log
from .trait_index import search_traits, trait_definitions
from .validation import evaluate_frozen
from .workspace_state import open_workspace_store

ASSETS = Path(__file__).resolve().parent / "web"


def _mega_levels(pokemon):
    if not is_mega_form(pokemon):
        return []
    if "supermega" in pokemon.get("tags", ()) and len(pokemon.get("extraChargedMoves", ())) == 1:
        return [1, 2, 3, 4]
    return [1, 2, 3]


def _catalog_payload(catalog):
    return {
        "species": [{"id": sid, "name": p["speciesName"], "dex": p.get("dex"),
                     "types": p["types"], "fast": p["fastMoves"], "charged": p["chargedMoves"],
                     "mega_levels": _mega_levels(p),
                     "elite": p.get("eliteMoves", []),
                     "legacy": p.get("legacyMoves", []),
                     "released_source_flag": p["released"]}
                    for sid, p in sorted(catalog.species.items())],
        "moves": [{"id": mid, "name": m.get("name", mid), "type": m["type"],
                   "power": m["power"], "energy": m["energy"], "gain": m["energyGain"],
                   "turns": m["turns"]} for mid, m in sorted(catalog.moves.items())],
        "traits": trait_definitions(),
    }


def _storage_errors():
    errors = [sqlite3.Error, OSError]
    try:
        import psycopg
        errors.append(psycopg.Error)
    except ImportError:
        pass
    return tuple(errors)


class Application:
    def __init__(self, data_dir, *, catalog=None):
        self.data_dir = _private_path(Path(data_dir).expanduser() / "battles.private.jsonl").parent
        self._explicit_catalog = catalog is not None
        self.overlay_sha256 = None
        if catalog is None:
            self.catalog = self._load_live_catalog()
        else:
            self.catalog = catalog
        self.loaded_dependencies = dependencies(self.catalog)
        if self.loaded_dependencies["engine_sha256"] != _LOADED_ENGINE_SHA256:
            raise ValueError("Engine files changed since Python import; restart the server in a fresh Python process")
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.RLock()
        self.closed = False
        self.history = open_job_history(self.data_dir)
        try:
            restored, self.history_diagnostics = self.history.recover()
        except BaseException:
            self.history.close()
            raise
        self.jobs = {row["job_id"]: {**row, "cancel": threading.Event()} for row in reversed(restored[:12])}
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="countercurrent")
        self.catalog_data = _catalog_payload(self.catalog)

    def _load_live_catalog(self):
        from .live_catalog import OVERLAY_KEY, load_dashboard_catalog, validate_overlay
        from .shared_store import open_shared_store
        overlay = None
        store = open_shared_store(self.data_dir)
        try:
            saved = store.get(OVERLAY_KEY)
            if saved:
                overlay = validate_overlay(saved)
                self.overlay_sha256 = overlay["sha256"]
        finally:
            store.close()
        return load_dashboard_catalog(overlay)

    def refresh_live_catalog(self):
        if self._explicit_catalog:
            return False
        from .live_catalog import OVERLAY_KEY, validate_overlay
        from .shared_store import open_shared_store
        store = open_shared_store(self.data_dir)
        try:
            saved = store.get(OVERLAY_KEY)
        finally:
            store.close()
        sha = None
        overlay = None
        if saved:
            overlay = validate_overlay(saved)
            sha = overlay["sha256"]
        if sha == self.overlay_sha256:
            return False
        from .live_catalog import load_dashboard_catalog
        self.catalog = load_dashboard_catalog(overlay)
        self.catalog_data = _catalog_payload(self.catalog)
        self.loaded_dependencies = dependencies(self.catalog)
        self.overlay_sha256 = sha
        return True

    def _persist(self, job, **updates):
        record = {k: v for k, v in job.items() if k not in {"cancel", "future", "stage"}}
        record.update(updated_at=timestamp(), **updates)
        self.history.save(record)
        job.update(record)

    def _finish(self, job, status, *, result=None, error=None):
        if status in {"failed", "cancelled", "interrupted"} and not error:
            error = "Experiment ended without an additional error message"
        with self.lock:
            try:
                self._persist(job, status=status, result=result, error=error)
            except (sqlite3.Error, OSError, ValueError) as exc:
                job.update(status="failed", result=None,
                    error="Job history storage error: " + str(exc) + "; saved inputs and completed cache cells may still be recoverable.")

    def close(self):
        with self.lock:
            if self.closed:
                return
            self.closed = True
            for job in self.jobs.values():
                if job["status"] not in ACTIVE:
                    continue
                job["cancel"].set()
                job["cancel_requested"] = True
                if job["status"] == "queued":
                    self._finish(job, "cancelled", error="Server shutdown cancelled a queued job before execution")
                    if job.get("future") is not None:
                        job["future"].cancel()
                else:
                    try:
                        self._persist(job, cancel_requested=True)
                    except (sqlite3.Error, OSError, ValueError):
                        job["cancel_requested"] = True
        try:
            self.executor.shutdown(wait=True, cancel_futures=True)
        finally:
            self.history.close()

    def status(self):
        try:
            formats = format_window(datetime.now().astimezone())
        except ValueError as exc:
            formats = {"status": "outside_reviewed_published_schedule", "reason": str(exc)}
        self.refresh_live_catalog()
        return {"source": audit_source(self.catalog.raw), "dependencies": dependencies(self.catalog),
                "published_formats": formats, "roster": "empty_until_explicitly_verified",
                "software": "local_research_dashboard", "strategic_ranking_enabled": False,
                "independent_2026_parity_verified": False, "human_population_calibration_verified": False}

    def submit(self, request, *, discovery=None, optimize=False, guided=False, infer_kind=False,
               execution=False, resume_of=None):
        # Snapshot inputs before queuing; caller mutation cannot change saved work.
        if type(request) is not dict:
            raise ValueError("An experiment request object is required")
        operation = deepcopy({"request": request, "discovery": discovery, "optimize": optimize,
                              "guided": guided, "infer_kind": infer_kind, "execution": execution})
        with self.lock:
            if self.closed:
                raise ValueError("WinCon server is shutting down; start a new server before submitting")
            self.refresh_live_catalog()
            if dependencies(self.catalog) != self.loaded_dependencies:
                raise ValueError("Engine/data changed since server startup; restart before submitting new work")
            if sum(j["status"] in ACTIVE for j in self.jobs.values()) >= 4:
                raise ValueError("Four experiments are already queued or running")
            while len(self.jobs) >= 12:
                old = next((k for k, j in self.jobs.items() if j["status"] not in ACTIVE), None)
                if old is None:
                    break
                del self.jobs[old]  # Saved history remains retrievable from disk.
            jid = secrets.token_hex(12)
            now = timestamp()
            record = {"schema_version": 1, "job_id": jid, "status": "queued", "done": 0, "total": None,
                      "result": None, "error": None, "cancel_requested": False, "operation": operation,
                      "submitted_dependencies": deepcopy(self.loaded_dependencies), "created_at": now,
                      "updated_at": now, "resume_of": resume_of}
            self.history.save(record, new=True)  # Never overwrite another saved job on an ID collision.
            self.jobs[jid] = {**record, "cancel": threading.Event()}
            job = self.jobs[jid]  # A cancelled queued job may leave the hot cache before its future runs.
            self._launch(job)
            return {"job_id": jid, "status": "queued"}

    def _launch(self, job):
        operation = job["operation"]
        execution = operation["execution"]
        guided = operation["guided"]
        infer_kind = operation["infer_kind"]
        optimize = operation["optimize"]

        def work():
            last_saved = 0.0

            def progress(done, total, stage=None):
                nonlocal last_saved
                with self.lock:
                    job["done"], job["total"] = done, total
                    if stage:
                        job["stage"] = stage
                    elif total:
                        job["stage"] = "battles"
                    now = time.monotonic()
                    if now - last_saved >= 1 or (total is not None and done == total) or stage:
                        self._persist(job)
                        last_saved = now

            progress(0, None, "starting")
            try:
                with self.lock:
                    if job["status"] == "cancelled" or job["cancel"].is_set():
                        if job["status"] != "cancelled":
                            self._finish(job, "cancelled", error="Experiment cancelled before execution")
                        return
                    self._persist(job, status="running")
                if dependencies(self.catalog) != job["submitted_dependencies"]:
                    raise ValueError("Engine/data changed after queueing; restart and prepare a new attempt")
                request, discovery = operation["request"], operation["discovery"]
                from .durable_cache import open_experiment_cache
                with open_experiment_cache(self.data_dir) as cache:
                    if request.get("site_team_search"):
                        from .site_team_search import run_search
                        report = run_search(self.catalog, request, cache=cache,
                                            data_dir=self.data_dir, progress=progress,
                                            cancelled=job["cancel"].is_set)
                    elif execution:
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
                self._finish(job, "complete", result=report)
            except InterruptedError as exc:
                self._finish(job, "cancelled", error=str(exc))
            except sqlite3.Error as exc:
                self._finish(job, "failed", error="Cache storage error or job-history write error: " + str(exc))
            except (ValueError, TypeError, KeyError, OSError) as exc:
                self._finish(job, "failed", error=str(exc))
            except Exception:
                self._finish(job, "failed", error="Internal experiment error; inspect the server terminal")
                import traceback
                traceback.print_exc()

        try:
            job["future"] = self.executor.submit(work)
        except RuntimeError as exc:
            self._finish(job, "failed", error="Job could not be scheduled: " + str(exc))
            raise ValueError("Job could not be scheduled; failed attempt remains in saved history") from exc

    def job(self, jid):
        job_id(jid)
        with self.lock:
            record = self.jobs.get(jid)
            if record is None:
                record = read_history(self.data_dir / "jobs.sqlite3", jid) if self.closed else self.history.get(jid)
            elif record["status"] in ACTIVE:
                future = record.get("future")
                # A hosted worker can disappear between requests. Restart the
                # same saved job instead of leaving the progress bar frozen.
                if future is None or future.done():
                    if record["status"] in ACTIVE and not record["cancel"].is_set():
                        record["stage"] = "restarting"
                        self._launch(record)
            return public_record(record)

    def job_history(self):
        with self.lock:
            if self.closed:
                return read_history(self.data_dir / "jobs.sqlite3")
            records, diagnostics = self.history.records()
            return {"jobs": [public_record(row, summary=True) for row in records],
                    "diagnostics": diagnostics}

    def resume_job(self, jid):
        with self.lock:
            if self.closed:
                raise ValueError("Server is shutting down")
            previous = self.history.get(jid)
            if previous["status"] not in {"failed", "cancelled", "interrupted"}:
                raise ValueError("Only failed, cancelled or interrupted jobs can resume")
            if previous["submitted_dependencies"] != dependencies(self.catalog):
                raise ValueError("Saved job belongs to changed engine/data dependencies; prepare a new request/discovery instead")
            return self.submit(**previous["operation"], resume_of=jid)

    def cancel_job(self, jid):
        job_id(jid)
        with self.lock:
            job = self.jobs.get(jid)
            if job is None:
                row = self.history.get(jid)
                return {"status": row["status"], "cancellation_requested": False}
            if job["status"] not in ACTIVE:
                return {"status": job["status"], "cancellation_requested": False}
            job["cancel"].set()
            if job["status"] == "queued":
                self._persist(job, cancel_requested=True, status="cancelled",
                              error="Experiment cancelled before execution")
                if job.get("future") is not None:
                    job["future"].cancel()
            else:
                self._persist(job, cancel_requested=True)
            return {"status": "cancellation_requested"}

    def delete_job(self, jid):
        with self.lock:
            self.history.delete(jid)
            self.jobs.pop(jid, None)
            return {"status": "deleted_from_local_history", "cached_battle_cells_deleted": False}

    def _parent_request(self, payload):
        obj(payload, {"discovery", "discovery_job_id", "request"}, {"request"})
        if ("discovery" in payload) == ("discovery_job_id" in payload):
            raise ValueError("Supply exactly one discovery object or discovery_job_id")
        if "discovery" in payload:
            return payload["discovery"], payload["request"]
        with self.lock:
            row = self.history.get(payload["discovery_job_id"])
            if row["status"] != "complete" or row["result"].get("status") != "experimental_full_team_comparison":
                raise ValueError("Saved parent job must be a completed discovery comparison")
            return row["result"], payload["request"]

    def call(self, route, payload):
        if self.closed:
            raise ValueError("WinCon server is shutting down")
        self.refresh_live_catalog()
        if route == "/api/workspace-save":
            obj(payload, {"kind", "value", "expected_revision"}, {"kind", "value", "expected_revision"})
            with self.lock:
                self.refresh_live_catalog()
                return open_workspace_store(self.data_dir).save(payload["kind"], payload["value"],
                    expected_revision=payload["expected_revision"], catalog=self.catalog)
        if route in {"/api/job-resume", "/api/job-delete"}:
            obj(payload, {"job_id"}, {"job_id"})
            return self.resume_job(payload["job_id"]) if route == "/api/job-resume" else self.delete_job(payload["job_id"])
        if route == "/api/execution-sensitivity":
            discovery, request = self._parent_request(payload)
            return self.submit(request, discovery=discovery, execution=True)
        if route == "/api/best-teams":
            from .site_team_search import normalize_request as normalize_best_teams
            return self.submit(normalize_best_teams(payload))
        if route == "/api/team-builder":
            if type(payload) is not dict or "schema_version" not in payload:
                raise ValueError("The team-builder endpoint requires a versioned request envelope")
            normalize_request(payload)
            return self.submit(payload, infer_kind=True)
        if route == "/api/guided-holdout":
            discovery, request = self._parent_request(payload)
            return self.submit(request, discovery=discovery, guided=True)
        if route == "/api/guided-search":
            return self.submit(payload, guided=True)
        if route == "/api/optimize":
            return self.submit(payload, optimize=True)
        if route == "/api/experiment":
            return self.submit(payload)
        if route == "/api/holdout":
            discovery, request = self._parent_request(payload)
            return self.submit(request, discovery=discovery)
        if route == "/api/cancel":
            obj(payload, {"job_id"}, {"job_id"})
            return self.cancel_job(payload["job_id"])
        if route == "/api/roster-validate":
            obj(payload, {"roster"}, {"roster"})
            return roster_diagnostics(self.catalog, payload["roster"])
        if route == "/api/roster-overlay":
            return overlay_request(self.catalog, payload)
        if route == "/api/audit":
            return audit_team_request(self.catalog, payload)
        if route == "/api/traits":
            return search_traits(self.catalog, payload)
        if route == "/api/showcase-score":
            from .showcase import score_request
            return score_request(payload)
        if route == "/api/trade-list":
            from .trade_list_dashboard import request_dashboard
            return request_dashboard(self.data_dir, payload)
        if route == "/api/storage-review":
            from .storage_review_dashboard import request_dashboard
            return request_dashboard(self.data_dir, payload, catalog=self.catalog)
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
        if route == "/api/diagnose-log":
            from .meta_resilience import diagnose_and_advise
            if type(payload) is not dict or not isinstance(payload.get("log"), str):
                raise ValueError("diagnose-log requires a pasted log string")
            return diagnose_and_advise(
                payload["log"], team=payload.get("team"), lead=payload.get("lead"),
                fmt=payload.get("format") or payload.get("league") or "great",
                roster=payload.get("roster"), candidates=payload.get("candidates"),
                run_flex=payload.get("run_flex", False),
                min_sample=payload.get("min_sample", 10), catalog=self.catalog,
                persist_profile=payload.get("persist_profile", True),
                data_dir=self.data_dir)
        if route == "/api/flex-swap":
            from .meta_resilience import flex_swap
            if type(payload) is not dict or not payload.get("core"):
                raise ValueError("flex-swap requires a two-Pokémon core")
            return flex_swap(
                core=payload["core"], flex=payload.get("flex"),
                fmt=payload.get("format") or "great", log=payload.get("log"),
                roster=payload.get("roster"), candidates=payload.get("candidates"),
                meta_mode=payload.get("meta_mode") or "blend", catalog=self.catalog)
        if route == "/api/score-core":
            from .meta_resilience import score_core
            if type(payload) is not dict or not payload.get("core"):
                raise ValueError("score-core requires a two-Pokémon core")
            return score_core(
                core=payload["core"], fmt=payload.get("format") or "great",
                log=payload.get("log"), roster=payload.get("roster"),
                candidates=payload.get("candidates"),
                meta_mode=payload.get("meta_mode") or "blend", catalog=self.catalog)
        if route == "/api/meta-update":
            from .meta_refresh import update_meta
            league = None
            offline = False
            if isinstance(payload, dict):
                league = payload.get("league") or None
                offline = bool(payload.get("offline"))
            result = update_meta(self.data_dir, league=league, offline=offline)
            if result.get("catalog_changed"):
                with self.lock:
                    self.refresh_live_catalog()
            if result.get("ok"):
                from .search_prewarm import prewarm_pools
                result["prewarm"] = prewarm_pools(self.catalog, self.data_dir)
            return result
        if route == "/api/pattern-overlay":
            from .pattern_profile import apply_pattern_overlay, load_personal_profile
            profile = payload.get("profile") if isinstance(payload, dict) else None
            profile = profile or load_personal_profile(self.data_dir)
            teams = payload.get("teams") if isinstance(payload, dict) else None
            if not isinstance(teams, list) or not teams:
                raise ValueError("pattern-overlay requires the tested teams")
            return apply_pattern_overlay(
                teams, profile, self.catalog,
                fmt=payload.get("format") or "great")
        if route == "/api/switch-exceptions":
            from .switch_exceptions import switch_exceptions
            if type(payload) is not dict or not payload.get("team"):
                raise ValueError("switch-exceptions requires a complete team")
            own_policies = payload.get("own_policies") or []
            opponent_policies = payload.get("opponent_policies") or []
            return switch_exceptions(
                self.catalog, payload["team"], payload.get("scenarios") or [],
                ruleset_id=payload.get("ruleset_id") or "ordinary_great_1500_v1",
                format_id=payload.get("format_id") or "great-hypothesis",
                own_policy=(payload.get("own_policy")
                            or (own_policies[0] if own_policies else "whole_battle")),
                opponent_policy=(payload.get("opponent_policy")
                                 or (opponent_policies[0] if opponent_policies else "protect_cheap")),
                seed=payload.get("seed", 0))
        if route == "/api/find-cores":
            from .meta_resilience import find_cores
            if type(payload) is not dict or not payload.get("pool"):
                raise ValueError("find-cores requires a declared pool")
            return find_cores(
                pool=payload["pool"], fmt=payload.get("format") or "great",
                log=payload.get("log"), roster=payload.get("roster"),
                meta_mode=payload.get("meta_mode") or "blend", catalog=self.catalog)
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
                elif route == "/api/schedule":
                    from .season_schedule import schedule
                    self.reply(200, schedule())
                elif route == "/api/catalog":
                    with app.lock:
                        app.refresh_live_catalog()
                        self.reply(200, app.catalog_data)
                elif route == "/api/showcase":
                    from .showcase import catalog_payload
                    self.reply(200, catalog_payload())
                elif route == "/api/trade-list":
                    from .trade_list_dashboard import request_dashboard
                    with app.lock:
                        self.reply(200, request_dashboard(app.data_dir, None))
                elif route == "/api/storage-review":
                    from .storage_review_dashboard import request_dashboard
                    with app.lock:
                        self.reply(200, request_dashboard(app.data_dir, None, catalog=app.catalog))
                elif route == "/api/best-teams":
                    from .site_team_search import latest_results
                    params = parse_qs(urlsplit(self.path).query)
                    fmt = params.get("format", [None])[0]
                    mode = params.get("mode", [None])[0]
                    self.reply(200, latest_results(app.data_dir, fmt, mode) or {"status": "missing"})
                elif route == "/api/status":
                    self.reply(200, app.status())
                elif route == "/api/capabilities":
                    self.reply(200, capabilities(app.catalog))
                elif route == "/api/meta-status":
                    from .meta_refresh import meta_status
                    self.reply(200, meta_status(app.data_dir))
                elif route == "/api/pattern-profile":
                    from .pattern_profile import load_personal_profile
                    self.reply(200, load_personal_profile(app.data_dir) or {
                        "status": "no_saved_pattern_profile",
                        "scope": "personal",
                    })
                elif route == "/api/workspace":
                    with app.lock:
                        self.reply(200, open_workspace_store(app.data_dir).read_all())
                elif route == "/api/jobs":
                    self.reply(200, app.job_history())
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
            except _storage_errors() as exc:
                self.reply(500, {"error": "Private storage error: " + str(exc)})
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
            except _storage_errors() as exc:
                self.reply(500, {"error": "Private storage error: " + str(exc)})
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
    parser = argparse.ArgumentParser(description="Start the local WinCon dashboard")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", default=str(Path.home().resolve() / ".local/share/countercurrent"))
    parser.add_argument("--open-browser", action="store_true", help="Open the dashboard in this device's browser")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port must be in 1..65535")
    try:
        app = Application(args.data_dir)
    except (ValueError, sqlite3.Error, OSError) as exc:
        parser.exit(1, f"Cannot open private WinCon storage: {exc}. Use the existing server or a separate --data-dir.\n")
    try:
        server = make_server(app, args.port)
    except OSError as exc:
        app.close()
        parser.exit(1, f"Cannot start dashboard: {exc}. Close the previous instance or choose --port 8766.\n")
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"WinCon: {url} — Ctrl+C to stop", flush=True)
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
