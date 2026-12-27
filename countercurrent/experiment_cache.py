"""Integrity-checked, dependency-bound local research result cache."""
from __future__ import annotations

import hashlib
import json
from math import isfinite
import sqlite3
from pathlib import Path

from .today_log import _private_path


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


# Dashboard and job-server modules do not change battle scores. Hashing them
# would throw away a warm cache after a UI-only deploy.
_SERVER_MODULES = frozenset({
    "app.py", "hosted.py", "serve.py", "__main__.py", "job_history.py",
    "workspace_state.py",
})


def engine_fingerprint():
    root = Path(__file__).resolve().parent.parent
    paths = sorted((root / "research_engine").glob("*.py"))
    paths += [path for path in sorted((root / "countercurrent").glob("*.py"))
              if path.name not in _SERVER_MODULES]
    paths.append(root / 'data/reference/historical_access.json')
    return digest({str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in paths if not p.name.startswith("test_")})


def dependencies(catalog):
    root = Path(__file__).resolve().parent.parent
    return {"catalog_sha256": digest(catalog.raw),
            "cpm_sha256": hashlib.sha256((root / "data/reference/cpms_pvpoke.json").read_bytes()).hexdigest(),
            "engine_sha256": engine_fingerprint()}


def validate_battle_result(value, *, max_turns):
    """Check the cell protocol separately from byte integrity or game parity."""
    base = {"status", "reason", "utility", "events", "eligible_for_strategic_ranking"}
    if type(value) is not dict or type(value.get("status")) is not str:
        raise ValueError("Battle result must be an object with an explicit status")
    status = value["status"]
    expected = base if status == "unsupported" else base | {"winner", "turns", "remaining_hp"}
    if status not in {"resolved", "incomplete", "unsupported"} or set(value) != expected:
        raise ValueError("Battle result fields/status do not match the supported cell protocol")
    if (type(value["reason"]) is not str or not value["reason"] or
            value["eligible_for_strategic_ranking"] is not False or
            type(value["events"]) is not list or any(type(event) is not str for event in value["events"])):
        raise ValueError("Invalid battle reason/events or unsupported strategic eligibility claim")
    if status == "unsupported":
        if value["utility"] is not None or value["events"]:
            raise ValueError("Unsupported battle cells cannot carry scored utility or executed events")
        return value
    if (type(value["turns"]) is not int or not 0 <= value["turns"] <= max_turns or
            type(value["remaining_hp"]) is not dict or set(value["remaining_hp"]) != {"a", "b"} or
            any(type(row) is not list or len(row) != 3 or
                any(type(hp) is not int or hp < 0 for hp in row) for row in value["remaining_hp"].values())):
        raise ValueError("Battle cells require bounded integer turns and two three-member nonnegative HP arrays")
    if status == "incomplete":
        if value["utility"] is not None or value["winner"] is not None or value["reason"] not in {"turn_cap", "event_cap"}:
            raise ValueError("Incomplete battle cells must remain unscored with a terminal cap reason")
        return value
    utility = value["utility"]
    alive_a, alive_b = (any(hp > 0 for hp in value["remaining_hp"][side]) for side in ("a", "b"))
    winner = "a" if alive_a and not alive_b else "b" if alive_b and not alive_a else None
    expected_utility = 1 if winner == "a" else 0 if winner == "b" else .5
    if (value["reason"] != "faint" or alive_a and alive_b or
            value["winner"] != winner or type(utility) not in (int, float) or not isfinite(utility) or
            utility != expected_utility):
        raise ValueError("Resolved battle utility/winner must match the terminal faint/HP state and 0/0.5/1 scale")
    return value


def cached_battle_result(cache, key, *, max_turns):
    if cache is None:
        return None
    value = cache.get(key)
    if value is None:
        return None
    try:
        return validate_battle_result(value, max_turns=max_turns)
    except ValueError as exc:
        raise ValueError("Corrupted or incompatible cached battle result: " + str(exc) +
                         "; use a fresh cache. Existing records were not changed.") from exc


class ExperimentCache:
    def __init__(self, path):
        path = _private_path(path)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.connection = sqlite3.connect(path)
        path.chmod(0o600)
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("CREATE TABLE IF NOT EXISTS experiments "
                                "(key TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)")
        self.connection.execute("CREATE TABLE IF NOT EXISTS prepared "
                                "(key TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)")
        self.hits = 0
        self.misses = 0
        self._pending = 0

    def get(self, key):
        row = self.connection.execute("SELECT payload, sha256 FROM experiments WHERE key=?", (key,)).fetchone()
        if row is None:
            self.misses += 1
            return None
        if type(row[0]) is not str or type(row[1]) is not str:
            raise ValueError("Corrupted experiment cache row types; refusing reuse")
        if hashlib.sha256(row[0].encode()).hexdigest() != row[1]:
            raise ValueError("Corrupted experiment cache; refusing reuse")
        def invalid_constant(value):
            raise ValueError("Corrupted experiment cache: nonfinite JSON number; refusing reuse")
        try:
            value = json.loads(row[0], parse_constant=invalid_constant)
        except json.JSONDecodeError as exc:
            raise ValueError("Corrupted experiment cache JSON; refusing reuse") from exc
        if type(value) is not dict:
            raise ValueError("Corrupted experiment cache: result must be a JSON object; refusing reuse")
        self.hits += 1
        return value

    def put(self, key, value):
        if type(value) is not dict:
            raise ValueError("Experiment cache results must be objects")
        payload = canonical(value)
        self.connection.execute("INSERT OR REPLACE INTO experiments VALUES (?, ?, ?)",
                                (key, payload, hashlib.sha256(payload.encode()).hexdigest()))
        self._pending += 1
        if self._pending >= 32:
            self.flush()

    def get_prepared(self, key):
        row = self.connection.execute("SELECT payload, sha256 FROM prepared WHERE key=?", (key,)).fetchone()
        if row is None:
            return None
        if type(row[0]) is not str or type(row[1]) is not str:
            raise ValueError("Corrupted prepared-cache row types; refusing reuse")
        if hashlib.sha256(row[0].encode()).hexdigest() != row[1]:
            raise ValueError("Corrupted prepared cache; refusing reuse")
        value = json.loads(row[0])
        if type(value) is not dict:
            raise ValueError("Corrupted prepared cache: result must be a JSON object; refusing reuse")
        return value

    def put_prepared(self, key, value):
        if type(value) is not dict:
            raise ValueError("Prepared cache results must be objects")
        payload = canonical(value)
        self.connection.execute("INSERT OR REPLACE INTO prepared VALUES (?, ?, ?)",
                                (key, payload, hashlib.sha256(payload.encode()).hexdigest()))
        self.flush()

    def flush(self):
        self.connection.commit()
        self._pending = 0

    def close(self):
        self.flush()
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
