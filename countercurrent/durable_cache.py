"""Shared battle and prepared-stage cache for the published dashboard.

Local runs keep the existing SQLite file. A published host stores the same
rows in Postgres when DATABASE_URL is set, so a restart does not empty the
cache. The published filesystem under /tmp is not treated as durable.
"""
from __future__ import annotations

import hashlib
import os

from .experiment_cache import ExperimentCache, canonical, decode_cached_payload


class PostgresCache:
    def __init__(self, url):
        import psycopg
        self.url = url
        self.connection = psycopg.connect(url)
        self._ensure_schema()
        self.hits = 0
        self.misses = 0
        self._pending = 0

    def _ensure_schema(self):
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS experiments "
            "(key TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)")
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS prepared "
            "(key TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)")
        self.connection.commit()

    def _rollback(self):
        try:
            self.connection.rollback()
        except Exception:
            pass

    def _read(self, table, key):
        try:
            row = self.connection.execute(
                f"SELECT payload, sha256 FROM {table} WHERE key=%s", (key,)).fetchone()
        except Exception:
            self._rollback()
            raise
        if row is None:
            return None
        payload, checksum = row
        kind = "prepared" if table == "prepared" else "experiment"
        return decode_cached_payload(payload, checksum, kind=kind)

    def get(self, key):
        value = self._read("experiments", key)
        if value is None:
            self.misses += 1
            return None
        self.hits += 1
        return value

    def put(self, key, value):
        if type(value) is not dict:
            raise ValueError("Experiment cache results must be objects")
        payload = canonical(value)
        try:
            self.connection.execute(
                "INSERT INTO experiments (key, payload, sha256) VALUES (%s, %s, %s) "
                "ON CONFLICT (key) DO UPDATE SET payload=EXCLUDED.payload, sha256=EXCLUDED.sha256",
                (key, payload, hashlib.sha256(payload.encode()).hexdigest()))
        except Exception:
            self._rollback()
            raise
        self._pending += 1
        if self._pending >= 32:
            self.flush()

    def get_prepared(self, key):
        return self._read("prepared", key)

    def put_prepared(self, key, value):
        if type(value) is not dict:
            raise ValueError("Prepared cache results must be objects")
        payload = canonical(value)
        try:
            self.connection.execute(
                "INSERT INTO prepared (key, payload, sha256) VALUES (%s, %s, %s) "
                "ON CONFLICT (key) DO UPDATE SET payload=EXCLUDED.payload, sha256=EXCLUDED.sha256",
                (key, payload, hashlib.sha256(payload.encode()).hexdigest()))
        except Exception:
            self._rollback()
            raise
        self.flush()

    def flush(self):
        try:
            self.connection.commit()
        except Exception:
            self._rollback()
            raise
        self._pending = 0

    def close(self):
        self.flush()
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def open_experiment_cache(data_dir):
    url = os.environ.get("DATABASE_URL", "").strip()
    published = bool(os.environ.get("CURSOR_APP_ID", "").strip() or os.environ.get("VERCEL", "").strip())
    if url:
        return PostgresCache(url)
    # Local runs and tests keep SQLite. A published host uses Postgres whenever
    # DATABASE_URL is present, which is the store that survives a restart.
    return ExperimentCache(data_dir / "experiments.sqlite3")
