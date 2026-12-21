"""Refresh review snapshots or compare two local files without updating any pins."""
from __future__ import annotations

import gzip
from hashlib import sha256
from http.client import HTTPException
import io
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import zlib

from .sync_sources import InvalidSource, game_master, normalize, read_json, require, validate

VERSION = 1
GAME_MASTER = "https://raw.githubusercontent.com/PokeMiners/game_masters/master/latest/latest.json"
CHAMPIONSHIP = "https://raw.githubusercontent.com/pvpoke/pvpoke/master/src/data/groups/championshipseries.json"
SOURCES = ("pokeminers", "gobattlelog", "pokeshiori", "tournament")
LEAGUES = ("great", "great-mega", "ultra", "ultra-mega", "master", "master-mega")
INPUT_ERRORS = (OSError, HTTPException, ValueError, EOFError, zlib.error, RecursionError)


def add_arguments(sub):
    p = sub.add_parser(
        "sync", help="Refresh or compare Game Master and PvP snapshots",
        epilog="Use --diff OLD NEW for snapshots of the same source and scope, two PokeMiners "
               "dumps, or two PvPoke Game Masters. Changes are reported as JSON. Missing cup "
               "rules are marked unavailable. Neither input nor the cache is written.")
    p.add_argument("--diff", "--snapshot-diff", nargs=2, type=Path, metavar=("OLD", "NEW"),
                   help="Compare two local sync snapshots or Game Master files. Always offline, "
                        "read-only. Cup changes describe source filters only.")
    p.add_argument("--cap", type=int,
                   help="CP cap for league-specific PvPoke filters in --diff (default 1500)")
    p.add_argument("--source", choices=SOURCES, action="append",
                   help="Repeat to select feeds. Default includes PokeSHIORI only with --season.")
    p.add_argument("--league", choices=LEAGUES,
                   help="GoBattleLog and PokeSHIORI league (default great)")
    p.add_argument("--season", type=int, help="Include the public PokeSHIORI party table for this season")
    p.add_argument("--event", help="Event slug for a Dracoviz usage export instead of PvPoke's group")
    p.add_argument("--tournament-url", help="Public HTTPS URL of an event usage-stats.json export")
    p.add_argument("--input-dir", type=Path, help="Import local source files in place of all downloads")
    p.add_argument("--cache-dir", type=Path, default=Path("build/sync"))
    p.add_argument("--offline", action="store_true", help="Read only validated cache or explicit local inputs")


def _feeds(args):
    selected = args.source or [s for s in SOURCES if s != "pokeshiori" or args.season is not None]
    if "pokeshiori" in selected or args.season is not None:
        require("pokeshiori" in selected and args.season and args.season > 0,
                "select PokeSHIORI with a positive --season")
    if args.event is not None or args.tournament_url is not None:
        require("tournament" in selected and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", args.event or ""),
                "select tournament and provide a lowercase --event slug")
        require((args.input_dir is None) != (args.tournament_url is None),
                "provide either --tournament-url or --input-dir for an event")
        if args.tournament_url is not None:
            url = urlsplit(args.tournament_url)
            require(url.scheme == "https" and url.hostname and url.port in (None, 443)
                    and not url.fragment and url.username is None,
                    "provide a public HTTPS tournament URL without credentials")
    league = args.league or "great"
    for name in SOURCES:
        if name not in selected:
            continue
        if name == "pokeminers":
            scope, url = {}, GAME_MASTER
        elif name == "gobattlelog":
            scope = {"league": league}
            url = f"https://gobattlelog.com/league_history?league={league}"
        elif name == "pokeshiori":
            scope = {"league": league, "season": args.season, "term": "all"}
            url = ("https://www.poke-shiori.com/en/usage-ranking/party"
                   f"?season={args.season}&league={league.replace('-', '_')}&term=all")
        elif args.event:
            scope, url = {"provider": "dracoviz", "event": args.event}, args.tournament_url
        else:
            scope, url = {"provider": "pvpoke", "group": "championshipseries"}, CHAMPIONSHIP
        yield name, scope, url


def _read(stream, limit):
    raw = stream.read(limit + 1)
    require(len(raw) <= limit, "input too large")
    return raw


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _download(url, limit):
    request = Request(url, headers={"User-Agent": "Countercurrent-Sync/1"})
    with build_opener(_NoRedirect()).open(request, timeout=30) as response:
        require(response.status == 200, "unexpected HTTP status")
        raw = _read(response, limit)
        size = response.getheader("Content-Length")
        require(size is None or int(size) == len(raw), "truncated response")
        return raw


def _records_url(raw, league):
    info = read_json(raw)
    require(isinstance(info, dict) and info.get("status") == "success"
            and isinstance(info.get("records"), str), "invalid history descriptor")
    url = urlsplit(info["records"])
    query = parse_qs(url.query, strict_parsing=True, keep_blank_values=True)
    require(url.scheme == "https" and url.netloc == "vps.gobattlelog.com"
            and url.path == "/records/read.php" and not url.fragment
            and set(query) == {"path", "key"} and query["path"] == [f"{league}/latest.json.gz"]
            and len(query["key"]) == 1 and query["key"][0], "unexpected history link")
    return info["records"]


def _load(name, scope, url, local):
    limit = (64 if name == "pokeminers" else 16) << 20
    if local:
        with local.open("rb") as stream:
            raw = _read(stream, limit)
    else:
        if name == "gobattlelog":
            url = _records_url(_download(url, 65536), scope["league"])
        raw = _download(url, limit)
    if raw.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            raw = _read(stream, limit)
    data = normalize(name, raw, scope)
    validate(name, data, scope)
    return data


def _encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def _snapshot(name, scope, data):
    doc = {"schema_version": VERSION, "source": name, "scope": scope, "data": data}
    return {**doc, "sha256": sha256(_encode(doc)).hexdigest()}


def _filename(name, scope):
    key = sha256(_encode([VERSION, scope])).hexdigest()
    return f"{name}-{key}.json"


def read_snapshot(path, name, scope=None):
    """Check a known feed scope, or verify a discovered snapshot against its filename."""
    require(name in SOURCES, "unknown snapshot source")
    with path.open("rb") as stream:
        raw = _read(stream, 64 << 20)
    doc = read_json(raw)
    require(isinstance(doc, dict), "invalid snapshot")
    if scope is None:
        scope = doc.get("scope")
        require(isinstance(scope, dict) and path.name == _filename(name, scope), "snapshot scope mismatch")
    return _verify(raw, doc, name, scope)


def _verify(raw, doc, name, scope):
    # Explicit diff paths may be renamed archives. Only discovery binds the filename.
    require("data" in doc, "missing snapshot")
    require(raw == _encode(_snapshot(name, scope, doc["data"])), "snapshot mismatch")
    validate(name, doc["data"], scope)
    return doc


def _save(path, doc):
    payload = _encode(doc)
    require(len(payload) <= 64 << 20, "snapshot too large")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with tmp:
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def _sync_one(args, name, scope, url):
    local = None
    if args.input_dir is not None:
        local = args.input_dir / (name + (".html" if name == "pokeshiori" else ".json"))
        scope["origin"] = "import"
    # Bind a fallback to the input location without saving paths or access links.
    origin = str(local.absolute()) if local else url
    scope["origin_sha256"] = sha256(origin.encode()).hexdigest()
    path = args.cache_dir / _filename(name, scope)
    reason = "offline"
    if local or not args.offline:
        try:
            reason = "source unavailable"
            doc = _snapshot(name, scope, _load(name, scope, url, local))
            reason = "snapshot write failed"
            _save(path, doc)
            reason = None
        except InvalidSource as exc:
            reason = str(exc)
        except (ValueError, EOFError, zlib.error, RecursionError, gzip.BadGzipFile):
            reason = "invalid source format"
        except (OSError, HTTPException):
            # Provider errors may contain signed URLs or private record details.
            pass
    if reason:
        try:
            doc = read_snapshot(path, name, scope)
        except INPUT_ERRORS:
            return {"status": "missing", "scope": scope, "reason": reason, "path": str(path)}
    result = {"status": "cached" if reason else "updated", "scope": scope, "path": str(path),
              "sha256": doc["sha256"], "counts": {k: len(v) for k, v in doc["data"].items()
                                                 if isinstance(v, (dict, list))}}
    if reason:
        result["reason"] = reason
    return result


def _comparison_scope(name, scope):
    # The same export at a different location has different provenance.
    identity = dict(scope)
    digest = identity.pop("origin_sha256", None)
    require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest), "invalid origin digest")
    if "origin" in identity:
        require(identity.pop("origin") == "import", "invalid snapshot origin")
    if name == "pokeminers":
        valid = not identity
    elif name == "tournament":
        event = identity.get("event")
        valid = (identity == {"provider": "pvpoke", "group": "championshipseries"} or
                 (isinstance(event, str) and re.fullmatch("[a-z0-9][a-z0-9_-]{0,79}", event)
                  and identity == {"provider": "dracoviz", "event": event}))
    else:
        valid = identity.get("league") in LEAGUES
        if name == "pokeshiori":
            valid = (valid and set(identity) == {"league", "season", "term"}
                     and type(identity["season"]) is int and identity["season"] > 0
                     and identity["term"] == "all")
        else:
            valid = valid and set(identity) == {"league"}
    require(valid, "invalid snapshot scope")
    return identity


def _diff_input(path):
    require(path.is_file(), "expected a local snapshot file")
    with path.open("rb") as stream:
        raw = _read(stream, 64 << 20)
    doc = read_json(raw)
    if isinstance(doc, list):
        data = game_master(doc)
        validate("pokeminers", data, {"origin": "import"})
        return "pokeminers", {}, data
    require(isinstance(doc, dict), "invalid snapshot")
    # Never reinterpret a damaged sync envelope as an unsigned source file.
    envelope = {"data", "scope", "sha256", "source", "schema_version"}
    if {"pokemon", "moves"} <= doc.keys() and envelope.isdisjoint(doc):
        return "pvpoke", {}, doc
    name, scope = doc.get("source"), doc.get("scope")
    require(name in SOURCES and isinstance(scope, dict), "unknown source or missing scope")
    _verify(raw, doc, name, scope)
    return name, _comparison_scope(name, scope), doc["data"]


def run(args):
    if args.diff:
        from .sync_diff import compare
        refresh = (args.input_dir, args.tournament_url, args.league, args.season, args.event)
        require(all(v is None for v in refresh), "refresh options conflict with --diff")
        try:
            before, after = map(_diff_input, args.diff)
            require(not args.source or args.source == [before[0]], "unexpected --source for --diff")
            return compare(before, after, args.cap)
        except InvalidSource:
            raise
        except (ValueError, RecursionError) as exc:
            raise ValueError("invalid snapshot or unsupported rules") from exc
    require(args.cap is None, "--cap requires --diff")
    sources = {name: _sync_one(args, name, scope, url) for name, scope, url in _feeds(args)}
    return {"ok": all(s["status"] != "missing" for s in sources.values()), "sources": sources}
