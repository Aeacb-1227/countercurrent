"""Integrity-checked, dependency-bound local research result cache."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from .today_log import _private_path


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def engine_fingerprint():
    root = Path(__file__).resolve().parent.parent
    paths = sorted((root / "research_engine").glob("*.py"))
    # Eligibility and source-team validation also affect the result. Hash every
    # Python module rather than maintaining an incomplete dependency allowlist.
    paths += sorted((root / "countercurrent").glob("*.py"))
    return digest({str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in paths if not p.name.startswith("test_")})


def dependencies(catalog):
    root = Path(__file__).resolve().parent.parent
    return {"catalog_sha256": digest(catalog.raw),
            "cpm_sha256": hashlib.sha256((root / "data/reference/cpms_pvpoke.json").read_bytes()).hexdigest(),
            "engine_sha256": engine_fingerprint()}


class ExperimentCache:
    def __init__(self, path):
        path = _private_path(path)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.connection = sqlite3.connect(path)
        path.chmod(0o600)
        self.connection.execute("CREATE TABLE IF NOT EXISTS experiments "
                                "(key TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)")
        self.hits = 0
        self.misses = 0

    def get(self, key):
        row = self.connection.execute("SELECT payload, sha256 FROM experiments WHERE key=?", (key,)).fetchone()
        if row is None:
            self.misses += 1
            return None
        if hashlib.sha256(row[0].encode()).hexdigest() != row[1]:
            raise ValueError("Corrupted experiment cache; refusing reuse")
        self.hits += 1
        return json.loads(row[0])

    def put(self, key, value):
        payload = canonical(value)
        self.connection.execute("INSERT OR REPLACE INTO experiments VALUES (?, ?, ?)",
                                (key, payload, hashlib.sha256(payload.encode()).hexdigest()))
        self.connection.commit()

    def close(self):
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
