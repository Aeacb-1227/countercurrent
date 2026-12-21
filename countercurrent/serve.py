"""Serve a lightweight, local-only Countercurrent workspace."""

import argparse
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
from socketserver import TCPServer
from tempfile import TemporaryDirectory
from threading import Lock

from . import box, box_query, serve_panels
from .catalog import Catalog, check_ivs, cpm_for, load_reference_cpm
from .cup_config import load_cup
from .experiments import BATTLE_CMP_TIE, battle_cell, obj, parse_team, team_json
from .iv_check import LEAGUE_CAPS, iv_check
from .recommend import recommend
from .rulesets import require_format_forms, require_released, ruleset_preflight


ASSETS = Path(__file__).with_name("serve_web")
STATIC = {
    "/": ("index.html", "text/html"),
    "/serve.css": ("serve.css", "text/css"),
    "/serve.js": ("serve.js", "text/javascript"),
}
MAX_BODY = 8 * 1024 * 1024
POST_ROUTES = {"/api/review-log": "review_file",
               "/api/iv-check": "iv", "/api/iv-compare": "compare",
               "/api/recommend": "recommend", "/api/matchup": "matchup"}


class Workspace:
    review_file = staticmethod(serve_panels.review_file)

    def __init__(self):
        self.catalog = Catalog.pinned()
        self.battle_catalog = Catalog.pinned(season=box.SEASON)
        self.cpms = load_reference_cpm()
        self.recommendation_lock = Lock()

        def available(key):
            return ((box.EXAMPLES / "meta" / f"{key}.json").is_file()
                    and (box.EXAMPLES / f"{key}.json").is_file())

        self.formats = tuple(fmt for fmt in box.FORMATS if available(fmt))
        self.cups = tuple(sorted(cup for cup in box_query.PRESETS if cup not in box.FORMATS
                                 and available(cup)))

    def options(self):
        return {
            "formats": list(box.FORMATS), "iv_leagues": list(LEAGUE_CAPS),
            "recommend_formats": self.formats, "cups": self.cups,
            "cup_titles": {key: load_cup(path).title for key, path in sorted(box_query.PRESETS.items())
                           if key in self.formats or key in self.cups},
            "species": [
                {"id": sid, "name": p["speciesName"], "fast": p["fastMoves"], "charged": p["chargedMoves"]}
                for sid, p in sorted(self.catalog.species.items(), key=lambda pair: pair[1]["speciesName"])
            ],
            "matchup_species": [
                {"id": sid, "name": p["speciesName"], "fast": p["fastMoves"], "charged": p["chargedMoves"],
                 "mega_levels": [1, 2, 3] + ([4] if "supermega" in p.get("tags", ())
                                             and len(p.get("extraChargedMoves", ())) == 1 else [])
                 if "mega" in p.get("tags", ()) else []}
                for sid, p in sorted(self.battle_catalog.species.items(), key=lambda pair: pair[1]["speciesName"])
                if p.get("released")
            ],
        }

    def iv(self, data):
        obj(data, {"species_id", "ivs", "league", "cap", "level", "best_buddy", "fast_move", "charged_moves"},
            {"species_id", "ivs"})
        if "cap" in data and "league" in data:
            raise ValueError("Choose either a league or a custom CP cap")
        league = data.get("league", "great")
        if type(league) is not str or league not in LEAGUE_CAPS:
            raise ValueError("Choose a supported IV league")
        cap = data.get("cap", LEAGUE_CAPS[league])
        if "cap" in data and type(cap) is not int:
            raise ValueError("Custom CP cap must be an integer")
        buddy, level = data.get("best_buddy", False), data.get("level")
        charges, fast = data.get("charged_moves", []), data.get("fast_move")
        if type(buddy) is not bool or (level is not None and type(level) not in (int, float)):
            raise ValueError("Best Buddy must be a boolean and specimen level must be numeric")
        if (type(charges) is not list or len(charges) > 2 or any(type(m) is not str for m in charges)
                or (fast is not None and type(fast) is not str)):
            raise ValueError("Supply move IDs for one fast move and up to two charged moves")
        return iv_check(self.catalog, data["species_id"], data["ivs"], cp_cap=cap,
                        best_buddy=buddy, level=level, fast_move=fast, charged_moves=charges)

    def compare(self, data):
        """Apply the same IV check settings to two ordered spreads."""
        if not isinstance(data, dict) or "spreads" not in data or "ivs" in data:
            raise ValueError("Supply spreads instead of ivs")
        settings = data.copy()
        spreads = settings.pop("spreads")
        if type(spreads) is not list or len(spreads) != 2:
            raise ValueError("Supply exactly two IV spreads")
        for ivs in spreads:
            check_ivs(ivs)
        reports = [self.iv(dict(settings, ivs=ivs)) for ivs in spreads]
        for report in reports:
            base_hp = self.catalog.species[report["species_id"]]["baseStats"]["hp"]
            for stats in (report["level_50"]["best"], report.get("level_51", {}).get("best"),
                          report["specimen"]):
                if stats:
                    stats["unfloored_hp"] = (base_hp + stats["ivs"][2]) * cpm_for(stats["level"], self.cpms)
        return {"reports": reports}

    def matchup(self, data):
        obj(data, {"format", "team", "opponent"}, {"format", "team", "opponent"})
        fmt = data["format"]
        if type(fmt) is not str or fmt not in box.FORMATS:
            raise ValueError("Choose a supported matchup format")
        catalog = self.battle_catalog
        rules = ruleset_preflight({"format_id": fmt, "ruleset_id": box.FORMATS[fmt]}, catalog=catalog)
        own, foe = (parse_team(catalog, data[key]) for key in ("team", "opponent"))
        for label, team in (("Your team", own), ("Opponent", foe)):
            species = [member.species_id for member in team]
            require_format_forms(catalog, species, rules, context=label)
            require_released(catalog, species, rules["eligibility_mode"], context=label)
        result = battle_cell(catalog, own, foe, box.POLICY, box.REPLY, 0, BATTLE_CMP_TIE,
                             box.CAP, self.cpms, ruleset=rules, own_replacement="first")
        return {"format": fmt, "team": team_json(own), "opponent": team_json(foe),
                "policy": box.POLICY, "opponent_policy": box.REPLY, "seed": 0,
                "max_turns": box.CAP, "result": result}

    def recommend(self, data):
        obj(data, {"format", "csv", "battle_log"}, {"format", "csv"})
        target, scans, log = data["format"], data["csv"], data.get("battle_log")
        if type(target) is not str or (target not in self.formats and target not in self.cups):
            raise ValueError("Choose a supported recommendation league or bundled cup")
        if type(scans) is not str or not scans.strip() or (log is not None and type(log) is not str):
            raise ValueError("Supply a Poké Genie CSV and optionally a plain-text battle log")
        # Limit one expensive recommendation at a time. The temporary copy
        # lets the existing path-based CLI workflow keep its privacy checks.
        if not self.recommendation_lock.acquire(blocking=False):
            raise RuntimeError("A recommendation is already running. Try again when it finishes.")
        try:
            with TemporaryDirectory(prefix="countercurrent-serve-") as directory:
                root = Path(directory)
                inputs = root / "collection.csv"
                inputs.write_text(scans, encoding="utf-8")
                log_path = None
                if log:
                    log_path = root / "battles.txt"
                    log_path.write_text(log, encoding="utf-8")
                cup = load_cup(box_query.PRESETS[target]) if target in self.cups else None
                fmt = cup.league + ("-mega" if cup.allow_megas else "") if cup else target
                return recommend(inputs, fmt, cup=cup, log=log_path)
        finally:
            self.recommendation_lock.release()


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


class LoopbackHTTPServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer.server_bind resolves the bound address with getfqdn.
        # The local workspace can identify itself by its numeric address.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


def make_server(port=8765, *, workspace=None):
    workspace = workspace if workspace is not None else Workspace()
    token = secrets.token_urlsafe(32)
    options = workspace.options()

    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def log_message(self, fmt, *args):
            pass  # Keep local filenames, selections and uploads out of access logs.

        def reply(self, status, value, media="application/json"):
            body = value if isinstance(value, bytes) else json.dumps(value, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", media + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

        def authorized(self, *, api):
            hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            host, origin = self.headers.get("Host"), self.headers.get("Origin")
            if host not in hosts or (origin is not None and origin != f"http://{host}"):
                self.reply(403, {"error": "Open Countercurrent on the local server origin"})
                return False
            if api and not secrets.compare_digest(self.headers.get("X-Countercurrent-Token", "").encode(),
                                                 token.encode()):
                self.reply(403, {"error": "Session token required. Reload the page."})
                return False
            return True

        def do_GET(self):
            if not self.authorized(api=self.path.startswith("/api/")):
                return
            if self.path == "/api/options":
                self.reply(200, options)
            elif self.path == "/api/review-log":
                self.reply(200, serve_panels.recent_battles())
            elif self.path == "/api/sync-status":
                self.reply(200, serve_panels.snapshot_status())
            elif self.path in STATIC:
                name, media = STATIC[self.path]
                body = (ASSETS / name).read_bytes()
                if self.path == "/":
                    body = body.replace(b"__SESSION_TOKEN__", token.encode())
                self.reply(200, body, media)
            else:
                self.reply(404, {"error": "Not found"})

        def do_POST(self):
            if not self.authorized(api=True):
                return
            if self.path not in POST_ROUTES:
                self.reply(404, {"error": "Not found"})
                return
            if self.headers.get("Transfer-Encoding") or self.headers.get_content_type() != "application/json":
                self.reply(415, {"error": "Send a JSON body with Content-Length"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1:
                    raise ValueError("A JSON body is required")
                if length > MAX_BODY:
                    self.reply(413, {"error": "Request exceeds 8 MiB"})
                    return
                body = self.rfile.read(length)
                if len(body) != length:
                    raise ValueError("Incomplete JSON body")
                payload = json.loads(body.decode("utf-8"), parse_constant=reject_constant)
                result = getattr(workspace, POST_ROUTES[self.path])(payload)
            except TimeoutError:
                self.reply(408, {"error": "Timed out reading request"})
            except (ValueError, TypeError, KeyError, OverflowError, RecursionError, csv.Error) as exc:
                self.reply(400, {"error": str(exc)})
            except OSError:
                self.reply(500, {"error": "A local file could not be read or written"})
            except RuntimeError as exc:
                self.reply(422, {"error": str(exc)})
            else:
                self.reply(200, result)

    return LoopbackHTTPServer(("127.0.0.1", port), Handler)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="countercurrent serve", description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port must be in 1..65535")
    try:
        server = make_server(args.port)
    except OSError as exc:
        parser.exit(1, f"Cannot start Countercurrent: {exc}\n")
    with server:
        print(f"Countercurrent: http://127.0.0.1:{server.server_port} · Ctrl+C to stop", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
