"""Shared documents for published WinCon state.

Local and offline runs keep a SQLite file in the private data directory.
When DATABASE_URL is set, the same documents live in Postgres so one Update
meta click refreshes every user and a host restart does not drop the overlay.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import threading
import time

from .experiment_cache import canonical
from .today_log import _private_path


def database_url():
    return os.environ.get("DATABASE_URL", "").strip()


def _checksum(payload):
    return hashlib.sha256(payload.encode()).hexdigest()


def _decode(payload, checksum, *, kind):
    if type(payload) is not str or type(checksum) is not str:
        raise ValueError(f"Malformed shared {kind} row")
    if _checksum(payload) != checksum:
        raise ValueError(f"Corrupted shared {kind}; refusing reuse")
    try:
        value = json.loads(payload, parse_constant=lambda _: (_ for _ in ()).throw(
            ValueError(f"Nonfinite shared {kind} JSON")))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed shared {kind} JSON") from exc
    if type(value) is not dict:
        raise ValueError(f"Shared {kind} must be an object")
    return value


class SqliteSharedStore:
    def __init__(self, filename):
        self.path = _private_path(filename)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = threading.RLock()
        self.connection = sqlite3.connect(self.path, check_same_thread=False, timeout=5)
        self.path.chmod(0o600)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS documents "
            "(key TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)")
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS locks "
            "(name TEXT PRIMARY KEY, owner TEXT NOT NULL, expires_at REAL NOT NULL)")
        self.connection.commit()

    def get(self, key):
        with self.lock:
            row = self.connection.execute(
                "SELECT payload, sha256 FROM documents WHERE key=?", (key,)).fetchone()
        if row is None:
            return None
        return _decode(*row, kind=key)

    def put(self, key, value):
        if type(value) is not dict:
            raise ValueError("Shared documents must be objects")
        payload = canonical(value)
        with self.lock, self.connection:
            self.connection.execute(
                "INSERT OR REPLACE INTO documents VALUES (?, ?, ?)",
                (key, payload, _checksum(payload)))

    def try_lock(self, name, owner, ttl_seconds):
        now = time.time()
        expires = now + float(ttl_seconds)
        with self.lock, self.connection:
            row = self.connection.execute(
                "SELECT owner, expires_at FROM locks WHERE name=?", (name,)).fetchone()
            if row and row[1] > now and row[0] != owner:
                return False
            self.connection.execute(
                "INSERT OR REPLACE INTO locks VALUES (?, ?, ?)", (name, owner, expires))
            return True

    def unlock(self, name, owner):
        with self.lock, self.connection:
            self.connection.execute(
                "DELETE FROM locks WHERE name=? AND owner=?", (name, owner))

    def close(self):
        with self.lock:
            self.connection.close()


class PostgresSharedStore:
    def __init__(self, url):
        import psycopg
        self.connection = psycopg.connect(url)
        self.lock = threading.RLock()
        with self.lock:
            self.connection.execute(
                "CREATE TABLE IF NOT EXISTS wincon_documents "
                "(key TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)")
            self.connection.execute(
                "CREATE TABLE IF NOT EXISTS wincon_locks "
                "(name TEXT PRIMARY KEY, owner TEXT NOT NULL, expires_at DOUBLE PRECISION NOT NULL)")
            self.connection.commit()

    def _rollback(self):
        try:
            self.connection.rollback()
        except Exception:
            pass

    def get(self, key):
        with self.lock:
            try:
                row = self.connection.execute(
                    "SELECT payload, sha256 FROM wincon_documents WHERE key=%s", (key,)).fetchone()
            except Exception:
                self._rollback()
                raise
        if row is None:
            return None
        return _decode(*row, kind=key)

    def put(self, key, value):
        if type(value) is not dict:
            raise ValueError("Shared documents must be objects")
        payload = canonical(value)
        with self.lock:
            try:
                self.connection.execute(
                    "INSERT INTO wincon_documents (key, payload, sha256) VALUES (%s, %s, %s) "
                    "ON CONFLICT (key) DO UPDATE SET payload=EXCLUDED.payload, sha256=EXCLUDED.sha256",
                    (key, payload, _checksum(payload)))
                self.connection.commit()
            except Exception:
                self._rollback()
                raise

    def try_lock(self, name, owner, ttl_seconds):
        now = time.time()
        expires = now + float(ttl_seconds)
        with self.lock:
            try:
                self.connection.execute("BEGIN")
                row = self.connection.execute(
                    "SELECT owner, expires_at FROM wincon_locks WHERE name=%s FOR UPDATE",
                    (name,)).fetchone()
                if row and row[1] > now and row[0] != owner:
                    self.connection.commit()
                    return False
                self.connection.execute(
                    "INSERT INTO wincon_locks (name, owner, expires_at) VALUES (%s, %s, %s) "
                    "ON CONFLICT (name) DO UPDATE SET owner=EXCLUDED.owner, expires_at=EXCLUDED.expires_at",
                    (name, owner, expires))
                self.connection.commit()
                return True
            except Exception:
                self._rollback()
                raise

    def unlock(self, name, owner):
        with self.lock:
            try:
                self.connection.execute(
                    "DELETE FROM wincon_locks WHERE name=%s AND owner=%s", (name, owner))
                self.connection.commit()
            except Exception:
                self._rollback()
                raise

    def close(self):
        with self.lock:
            self.connection.close()


def open_shared_store(data_dir):
    url = database_url()
    if url:
        return PostgresSharedStore(url)
    return SqliteSharedStore(Path(data_dir) / "shared.sqlite3")


def utc_now():
    return datetime.now(timezone.utc).isoformat()
