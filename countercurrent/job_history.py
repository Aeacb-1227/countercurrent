"""Private durable asynchronous jobs, with checksum-checked history and recovery."""
from __future__ import annotations

from copy import deepcopy
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import threading

from .experiment_cache import canonical, digest
from .today_log import _private_path

ACTIVE = {'queued', 'running'}
TERMINAL = {'complete', 'failed', 'cancelled', 'interrupted'}
_JOB_ID = re.compile(r'[0-9a-f]{24}\Z')


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def job_id(value):
    if type(value) is not str or not _JOB_ID.fullmatch(value):
        raise ValueError('Job ID must be 24 lowercase hexadecimal characters')
    return value


def validate_record(row):
    fields = {'schema_version', 'job_id', 'status', 'done', 'total', 'result', 'error',
              'cancel_requested', 'operation', 'submitted_dependencies', 'created_at', 'updated_at', 'resume_of'}
    if type(row) is not dict or set(row) != fields or type(row['schema_version']) is not int or row['schema_version'] != 1:
        raise ValueError('Unknown durable job schema')
    job_id(row['job_id'])
    if type(row['status']) is not str or row['status'] not in ACTIVE | TERMINAL:
        raise ValueError('Invalid durable job status')
    if type(row['done']) is not int or row['done'] < 0 or (
            row['total'] is not None and (type(row['total']) is not int or row['total'] < row['done'])):
        raise ValueError('Invalid durable job progress')
    if type(row['cancel_requested']) is not bool:
        raise ValueError('Invalid cancellation flag')
    if row['resume_of'] is not None:
        job_id(row['resume_of'])
    if row['status'] == 'complete':
        if type(row['result']) is not dict or row['error'] is not None:
            raise ValueError('Completed job requires its saved result')
    elif row['result'] is not None:
        raise ValueError('Only completed jobs may contain results')
    if row['status'] in {'failed', 'cancelled', 'interrupted'}:
        if type(row['error']) is not str or not row['error'].strip():
            raise ValueError('Terminal job failure requires an explanation')
    elif row['error'] is not None:
        raise ValueError('Unexpected job error')
    for field in ('created_at', 'updated_at'):
        if type(row[field]) is not str:
            raise ValueError('Job timestamps must be offset-aware ISO strings')
        value = datetime.fromisoformat(row[field])
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError('Job timestamps must be offset-aware ISO strings')
    operation = row['operation']
    op_fields = {'request', 'discovery', 'optimize', 'guided', 'infer_kind', 'execution'}
    if type(operation) is not dict or set(operation) != op_fields or type(operation['request']) is not dict:
        raise ValueError('Invalid saved job operation')
    if operation['discovery'] is not None and type(operation['discovery']) is not dict:
        raise ValueError('Saved discovery must be an object or null')
    flags = [operation[f] for f in ('optimize', 'guided', 'infer_kind', 'execution')]
    if any(type(flag) is not bool for flag in flags) or sum(flags) > 1:
        raise ValueError('Invalid saved job dispatch flags')
    deps = row['submitted_dependencies']
    if type(deps) is not dict or set(deps) != {'catalog_sha256', 'cpm_sha256', 'engine_sha256'} or any(
            type(v) is not str or not re.fullmatch(r'[0-9a-f]{64}', v) for v in deps.values()):
        raise ValueError('Invalid saved job dependencies')
    return row


def _decode(identifier, payload, checksum):
    if type(payload) is not str or type(checksum) is not str:
        raise ValueError('Malformed durable job storage')
    try:
        row = json.loads(payload, parse_constant=lambda x: (_ for _ in ()).throw(ValueError('Nonfinite job JSON')))
        if digest(row) != checksum:
            raise ValueError('Durable job checksum mismatch')
        validate_record(row)
        if row['job_id'] != identifier:
            raise ValueError('Durable job identity mismatch')
        return row
    except (TypeError, KeyError) as exc:
        raise ValueError('Malformed durable job storage') from exc


def public_record(row, *, summary=False):
    names = ('job_id', 'status', 'done', 'total', 'error', 'cancel_requested', 'created_at',
             'updated_at', 'resume_of', 'submitted_dependencies')
    result = {name: deepcopy(row[name]) for name in names}
    if row.get('stage'):
        result['stage'] = row['stage']
    if not summary:
        result['result'] = deepcopy(row['result'])
    return result


class JobHistory:
    """One application writer; OS lock releases even after process termination."""
    def __init__(self, filename):
        self.path = _private_path(filename)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = threading.RLock()
        self.connection = None
        self._lease = None
        lock_path = _private_path(self.path.with_suffix('.lock'))
        flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0)
        descriptor = os.open(lock_path, flags, 0o600)
        self._lease = os.fdopen(descriptor, 'r+b', buffering=0)
        leased = False
        try:
            if os.name == 'nt':
                import msvcrt
                if os.fstat(descriptor).st_size == 0:
                    self._lease.write(b'0')
                self._lease.seek(0)
                msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            leased = True
            self.connection = sqlite3.connect(self.path, check_same_thread=False)
            self.path.chmod(0o600)
            self.connection.execute('CREATE TABLE IF NOT EXISTS job_schema (version INTEGER NOT NULL)')
            versions = self.connection.execute('SELECT version FROM job_schema').fetchall()
            if not versions:
                self.connection.execute('INSERT INTO job_schema VALUES (1)')
            elif versions != [(1,)]:
                raise ValueError('Unsupported job-history database version')
            self.connection.execute('CREATE TABLE IF NOT EXISTS jobs '
                '(job_id TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)')
            self.connection.commit()
        except (BlockingIOError, PermissionError) as exc:
            self.close()
            if leased:
                raise
            raise ValueError('Another WinCon server already owns this data directory') from exc
        except BaseException:
            self.close()
            raise

    def close(self):
        with self.lock:
            if self.connection is not None:
                self.connection.close()
                self.connection = None
            if self._lease is not None:
                self._lease.close()
                self._lease = None

    def save(self, row, *, new=False):
        validate_record(row)
        payload, checksum = canonical(row), digest(row)
        with self.lock, self.connection:
            self.connection.execute(('INSERT' if new else 'INSERT OR REPLACE') + ' INTO jobs VALUES (?, ?, ?)',
                                    (row['job_id'], payload, checksum))

    def get(self, identifier):
        job_id(identifier)
        with self.lock:
            data = self.connection.execute('SELECT payload, sha256 FROM jobs WHERE job_id=?', (identifier,)).fetchone()
        if data is None:
            raise ValueError('Unknown or deleted job')
        return _decode(identifier, *data)

    def records(self):
        with self.lock:
            rows = self.connection.execute('SELECT job_id, payload, sha256 FROM jobs').fetchall()
        result, diagnostics = [], []
        for identifier, payload, checksum in rows:
            try:
                result.append(_decode(identifier, payload, checksum))
            except ValueError:
                diagnostics.append({'job_id': identifier, 'reason': 'Invalid saved job; excluded from history listing, raw database row retained.'})
        result.sort(key=lambda row: (row['created_at'], row['job_id']), reverse=True)
        return result, diagnostics

    def recover(self):
        records, diagnostics = self.records()
        for row in records:
            if row['status'] in ACTIVE:
                row.update(status='cancelled' if row['cancel_requested'] else 'interrupted',
                           updated_at=timestamp(), error='Previous server stopped before completion; saved inputs and completed cache cells remain.')
                self.save(row)
        return records, diagnostics

    def delete(self, identifier):
        row = self.get(identifier)
        if row['status'] in ACTIVE:
            raise ValueError('Cancel an active job before deleting its saved history')
        with self.lock, self.connection:
            self.connection.execute('DELETE FROM jobs WHERE job_id=?', (identifier,))


class PostgresJobHistory:
    """Checksum-checked job history in shared Postgres."""
    def __init__(self, url):
        import psycopg
        self.url = url
        self.path = None
        self.lock = threading.RLock()
        self.connection = psycopg.connect(url)
        locked = self.connection.execute("SELECT pg_try_advisory_lock(87233401)").fetchone()
        self._owns_lease = bool(locked) and locked[0] is True
        self._lease = self._owns_lease
        published = bool(os.environ.get("CURSOR_APP_ID", "").strip() or os.environ.get("VERCEL", "").strip())
        # A published host can start more than one instance. The first writer
        # keeps the lease; later instances still serve instead of crashing.
        if not self._owns_lease and not published:
            self.close()
            raise ValueError('Another WinCon server already owns this data directory')
        self.connection.execute('CREATE TABLE IF NOT EXISTS job_schema (version INTEGER NOT NULL)')
        versions = self.connection.execute('SELECT version FROM job_schema').fetchall()
        if not versions:
            self.connection.execute('INSERT INTO job_schema VALUES (1)')
        elif versions != [(1,)] and versions != [[1]]:
            raise ValueError('Unsupported job-history database version')
        self.connection.execute('CREATE TABLE IF NOT EXISTS jobs '
            '(job_id TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)')
        self.connection.commit()

    def close(self):
        with self.lock:
            if self.connection is not None:
                try:
                    if getattr(self, "_owns_lease", False):
                        self.connection.execute("SELECT pg_advisory_unlock(87233401)")
                        self.connection.commit()
                except Exception:
                    pass
                self.connection.close()
                self.connection = None

    def save(self, row, *, new=False):
        validate_record(row)
        payload, checksum = canonical(row), digest(row)
        with self.lock:
            try:
                if new:
                    self.connection.execute(
                        'INSERT INTO jobs (job_id, payload, sha256) VALUES (%s, %s, %s)',
                        (row['job_id'], payload, checksum))
                else:
                    self.connection.execute(
                        'INSERT INTO jobs (job_id, payload, sha256) VALUES (%s, %s, %s) '
                        'ON CONFLICT (job_id) DO UPDATE SET payload=EXCLUDED.payload, sha256=EXCLUDED.sha256',
                        (row['job_id'], payload, checksum))
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                raise

    def _read(self, query, params=()):
        with self.lock:
            try:
                rows = self.connection.execute(query, params).fetchall()
                self.connection.commit()
                return rows
            except Exception:
                self.connection.rollback()
                raise

    def get(self, identifier):
        job_id(identifier)
        data = self._read('SELECT payload, sha256 FROM jobs WHERE job_id=%s', (identifier,))
        if not data:
            raise ValueError('Unknown or deleted job')
        return _decode(identifier, *data[0])

    def records(self):
        rows = self._read('SELECT job_id, payload, sha256 FROM jobs')
        result, diagnostics = [], []
        for identifier, payload, checksum in rows:
            try:
                result.append(_decode(identifier, payload, checksum))
            except ValueError:
                diagnostics.append({'job_id': identifier, 'reason': 'Invalid saved job; excluded from history listing, raw database row retained.'})
        result.sort(key=lambda row: (row['created_at'], row['job_id']), reverse=True)
        return result, diagnostics

    def recover(self):
        records, diagnostics = self.records()
        if not getattr(self, "_owns_lease", True):
            return records, diagnostics
        for row in records:
            if row['status'] in ACTIVE:
                row.update(status='cancelled' if row['cancel_requested'] else 'interrupted',
                           updated_at=timestamp(), error='Previous server stopped before completion; saved inputs and completed cache cells remain.')
                self.save(row)
        return records, diagnostics

    def delete(self, identifier):
        row = self.get(identifier)
        if row['status'] in ACTIVE:
            raise ValueError('Cancel an active job before deleting its saved history')
        with self.lock:
            try:
                self.connection.execute('DELETE FROM jobs WHERE job_id=%s', (identifier,))
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                raise


def open_job_history(data_dir):
    from .shared_store import database_url
    url = database_url()
    if url:
        return PostgresJobHistory(url)
    return JobHistory(Path(data_dir) / 'jobs.sqlite3')


def read_history(filename, identifier=None):
    """Read-only snapshot usable while a server owns the writer lease."""
    from .shared_store import database_url
    url = database_url()
    if url:
        history = PostgresJobHistory.__new__(PostgresJobHistory)
        import psycopg
        history.url = url
        history.path = None
        history.lock = threading.RLock()
        history.connection = psycopg.connect(url)
        history._lease = None
        try:
            if identifier is not None:
                return public_record(history.get(identifier))
            records, diagnostics = history.records()
            return {'jobs': [public_record(row, summary=True) for row in records],
                    'diagnostics': diagnostics}
        finally:
            history.connection.close()
    path = _private_path(filename)
    if not path.is_file():
        raise ValueError('No saved job-history database at this data directory')
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as connection:
        if connection.execute('SELECT version FROM job_schema').fetchall() != [(1,)]:
            raise ValueError('Unsupported job-history database version')
        if identifier is not None:
            job_id(identifier)
            rows = connection.execute('SELECT job_id, payload, sha256 FROM jobs WHERE job_id=?', (identifier,)).fetchall()
            if not rows:
                raise ValueError('Unknown or deleted job')
            return _decode(*rows[0])
        rows = connection.execute('SELECT job_id, payload, sha256 FROM jobs').fetchall()
    result, diagnostics = [], []
    for row in rows:
        try:
            result.append(public_record(_decode(*row), summary=True))
        except ValueError:
            diagnostics.append({'job_id': row[0], 'reason': 'Invalid saved job; raw row retained.'})
    result.sort(key=lambda row: (row['created_at'], row['job_id']), reverse=True)
    return {'jobs': result, 'diagnostics': diagnostics}


def main(argv=None):
    import argparse
    import sys
    from .run_search import _save
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', default=str(Path.home() / '.local/share/countercurrent'))
    parser.add_argument('--job', help='Exact saved job ID; omit to list history summaries')
    parser.add_argument('--export-dir', help='New private directory outside Git; requires --job')
    args = parser.parse_args(argv)
    if args.export_dir and not args.job:
        parser.error('--export-dir requires --job')
    try:
        row = read_history(Path(args.data_dir) / 'jobs.sqlite3', args.job)
        if args.export_dir:
            target = _private_path(Path(args.export_dir) / 'job.json').parent
            target.mkdir(mode=0o700, parents=True, exist_ok=False)
            render = lambda value: json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n'
            _save(target, 'job.json', render(row))
            _save(target, 'request.json', render(row['operation']['request']))
            if row['operation']['discovery'] is not None:
                _save(target, 'discovery.json', render(row['operation']['discovery']))
            if row['result'] is not None:
                _save(target, 'report.json', render(row['result']))
            print('Exported saved job to ' + str(target))
        else:
            print(json.dumps(row, indent=2, sort_keys=True, allow_nan=False))
        return 0
    except (ValueError, sqlite3.Error, OSError) as exc:
        print('Job history error: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
