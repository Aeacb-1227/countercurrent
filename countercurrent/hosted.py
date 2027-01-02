"""WSGI adapter so Grok Build can host the Countercurrent dashboard.

The local `python -m countercurrent` server stays loopback-only. This module
serves the same pages and API when a published host loads a WSGI `app`.
Private Grok Build sign-in is the outer gate; the dashboard session token
still protects API calls. Battle and pool caches use Postgres when
DATABASE_URL is set, so a host restart does not empty them.
"""
from __future__ import annotations

from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
from urllib.parse import parse_qs

from .app import ASSETS, Application
from .engine_contract import capabilities
from .meta_opponent_log import project_private, read_jsonl as read_meta_jsonl, report as meta_report, unique as unique_meta
from .today_log import personal_report, read_log
from .workspace_state import open_workspace_store

_LOCK = threading.Lock()
_APPLICATION = None
_TOKEN = None

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
}
SECURITY_HEADERS = (
    ("Cache-Control", "no-store"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("Content-Security-Policy",
     "default-src 'self'; script-src 'self'; style-src 'self'; "
     "connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"),
)


def published():
    return bool(os.environ.get("CURSOR_APP_ID", "").strip() or os.environ.get("VERCEL", "").strip())


def data_dir():
    configured = os.environ.get("COUNTERCURRENT_DATA_DIR", "").strip()
    if configured:
        return configured
    if published():
        return "/tmp/countercurrent"
    return str(Path.home().resolve() / ".local/share/countercurrent")


def session_token():
    global _TOKEN
    if _TOKEN is not None:
        return _TOKEN
    seed = (os.environ.get("COUNTERCURRENT_SESSION_SECRET", "").strip()
            or os.environ.get("CURSOR_APP_ID", "").strip())
    if seed:
        _TOKEN = hmac.new(seed.encode(), b"countercurrent-dashboard", sha256).hexdigest()
    else:
        _TOKEN = secrets.token_urlsafe(32)
    return _TOKEN


def application():
    global _APPLICATION
    with _LOCK:
        if _APPLICATION is None:
            loaded = Application(data_dir())
            loaded.token = session_token()
            _APPLICATION = loaded
            if published() and os.environ.get("DATABASE_URL", "").strip():
                import threading
                from .search_prewarm import prewarm_pools
                threading.Thread(target=lambda: prewarm_pools(loaded.catalog, loaded.data_dir),
                                 name="wincon-prewarm", daemon=True).start()
        return _APPLICATION


def reset_application():
    """Close the hosted application. Tests use this between cases."""
    global _APPLICATION, _TOKEN
    with _LOCK:
        if _APPLICATION is not None:
            _APPLICATION.close()
            _APPLICATION = None
        _TOKEN = None


def _json_body(payload):
    return json.dumps(payload, allow_nan=False).encode()


def _reply(start_response, status, payload, content_type="application/json; charset=utf-8"):
    body = payload if isinstance(payload, bytes) else _json_body(payload)
    headers = [("Content-Type", content_type), ("Content-Length", str(len(body))), *SECURITY_HEADERS]
    start_response(f"{status} {_STATUS[status]}", headers)
    return [body]


_STATUS = {
    200: "OK",
    400: "Bad Request",
    403: "Forbidden",
    404: "Not Found",
    405: "Method Not Allowed",
    500: "Internal Server Error",
}


def _header(environ, name):
    return environ.get("HTTP_" + name.upper().replace("-", "_"))


def _authorized(environ, app, *, api):
    origin = _header(environ, "Origin")
    if origin is not None:
        host = _header(environ, "Host") or ""
        origin_host = origin.split("://", 1)[-1] if "://" in origin else ""
        loopback = origin.startswith(("http://127.0.0.1:", "http://localhost:"))
        if not origin_host or (origin_host != host and not loopback):
            return False, (403, {"error": "Same-origin request required"})
    fetch_site = _header(environ, "Sec-Fetch-Site")
    if api and fetch_site not in (None, "same-origin", "none"):
        return False, (403, {"error": "Same-origin request required"})
    if api:
        supplied = _header(environ, "X-Countercurrent-Token") or ""
        try:
            matched = secrets.compare_digest(supplied.encode(), app.token.encode())
        except (TypeError, ValueError):
            matched = False
        if not matched:
            return False, (403, {"error": "Session token required"})
    return True, None


def _read_json(environ):
    if environ.get("HTTP_TRANSFER_ENCODING"):
        raise ValueError("Transfer encoding is unsupported")
    content_type = (environ.get("CONTENT_TYPE") or "").split(";")[0]
    if content_type != "application/json":
        raise ValueError("JSON content type required")
    try:
        length = int(environ.get("CONTENT_LENGTH") or "0")
    except ValueError as exc:
        raise ValueError("Request must contain 1 byte to 8 MiB") from exc
    if not 0 < length <= 8 * 1024 * 1024:
        raise ValueError("Request must contain 1 byte to 8 MiB")
    body = environ["wsgi.input"].read(length)
    return json.loads(body, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON value")))


def _static(route):
    name, content_type = STATIC[route]
    body = (ASSETS / name).read_bytes().replace(b"__SESSION_TOKEN__", session_token().encode())
    return 200, body, content_type


def _get(app, route, query):
    if route in STATIC:
        return _static(route)
    if route == "/api/catalog":
        with app.lock:
            app.refresh_live_catalog()
            return 200, app.catalog_data, None
    if route == "/api/showcase":
        from .showcase import catalog_payload
        return 200, catalog_payload(), None
    if route == "/api/trade-list":
        from .trade_list_dashboard import request_dashboard
        with app.lock:
            return 200, request_dashboard(app.data_dir, None), None
    if route == "/api/storage-review":
        from .storage_review_dashboard import request_dashboard
        with app.lock:
            return 200, request_dashboard(app.data_dir, None, catalog=app.catalog), None
    if route == "/api/best-teams":
        from .site_team_search import latest_results
        params = parse_qs(query)
        fmt = params.get("format", [None])[0]
        mode = params.get("mode", [None])[0]
        return 200, latest_results(app.data_dir, fmt, mode) or {"status": "missing"}, None
    if route == "/api/schedule":
        from .season_schedule import schedule
        return 200, schedule(), None
    if route == "/api/status":
        return 200, app.status(), None
    if route == "/api/capabilities":
        return 200, capabilities(app.catalog), None
    if route == "/api/meta-status":
        from .meta_refresh import meta_status
        return 200, meta_status(app.data_dir), None
    if route == "/api/pattern-profile":
        from .pattern_profile import load_personal_profile
        return 200, load_personal_profile(app.data_dir) or {
            "status": "no_saved_pattern_profile",
            "scope": "personal",
        }, None
    if route == "/api/workspace":
        with app.lock:
            return 200, open_workspace_store(app.data_dir).read_all(), None
    if route == "/api/jobs":
        return 200, app.job_history(), None
    if route.startswith("/api/jobs/"):
        return 200, app.job(route.rsplit("/", 1)[1]), None
    if route == "/api/meta-log":
        params = parse_qs(query)
        fmt = params.get("format_id", ["great-mega"])[0]
        league = params.get("league", [None])[0]
        diagnostics = []
        with app.lock:
            imports = read_meta_jsonl(app.data_dir / "opponents.meta.private.jsonl", diagnostics=diagnostics)
            played = read_log(app.data_dir / "battles.private.jsonl", diagnostics=diagnostics)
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
        return 200, {"records": [r.as_record() for r in visible],
                     "summary": meta_report(visible, format_id=fmt, league=league),
                     "diagnostics": diagnostics}, None
    if route == "/api/log":
        params = parse_qs(query)
        fmt = params.get("format_id", ["great-hypothesis"])[0]
        with app.lock:
            rows = read_log(app.data_dir / "battles.private.jsonl")
        return 200, {"records": [r.as_record() for r in rows if r.format_id == fmt],
                     "report": personal_report(rows, format_id=fmt)}, None
    return 404, {"error": "Not found"}, None


def app(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET").upper()
    route = environ.get("PATH_INFO") or "/"
    query = environ.get("QUERY_STRING") or ""
    try:
        # The publish check opens / with no signed-in viewer and no app database.
        # Serve the dashboard shell before catalog, job history, or Postgres start.
        if method == "GET" and route in STATIC:
            class _PageAuth:
                token = session_token()
            ok, denied = _authorized(environ, _PageAuth, api=False)
            if not ok:
                return _reply(start_response, denied[0], denied[1])
            status, payload, content_type = _static(route)
            return _reply(start_response, status, payload, content_type)
        try:
            loaded = application()
        except Exception as exc:
            return _reply(start_response, 500, {"error": "Dashboard startup failed: " + str(exc)})
        if method == "GET":
            ok, denied = _authorized(environ, loaded, api=route.startswith("/api/"))
            if not ok:
                return _reply(start_response, denied[0], denied[1])
            status, payload, content_type = _get(loaded, route, query)
            if content_type is None:
                return _reply(start_response, status, payload)
            return _reply(start_response, status, payload, content_type)
        if method == "POST":
            ok, denied = _authorized(environ, loaded, api=True)
            if not ok:
                return _reply(start_response, denied[0], denied[1])
            payload = _read_json(environ)
            return _reply(start_response, 200, loaded.call(route, payload))
        return _reply(start_response, 405, {"error": "Method not allowed"})
    except (sqlite3.Error, OSError) as exc:
        return _reply(start_response, 500, {"error": "Private storage error: " + str(exc)})
    except (ValueError, TypeError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return _reply(start_response, 400, {"error": str(exc)})
    except Exception as exc:
        if type(exc).__module__.startswith("psycopg"):
            return _reply(start_response, 500, {"error": "Private storage error: " + str(exc)})
        return _reply(start_response, 500, {"error": "Dashboard request failed"})


application_wsgi = app
