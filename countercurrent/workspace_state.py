"""Private revisioned roster and selected-team storage, independent of meta data."""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from .catalog import check_ivs
from .experiment_cache import canonical, digest
from .experiments import Build, obj, parse_team, text_id
from .job_history import timestamp
from .roster import load_roster_json
from .strategy_space import validate_allowlists, validate_phases
from .today_log import _private_path

KINDS = ('roster', 'teams')


def empty_value(kind):
    return {'flags': [], 'specimens': []} if kind == 'roster' else []


def validate_value(kind, value, *, catalog=None):
    if kind not in KINDS:
        raise ValueError('Workspace kind must be roster or teams')
    if len(canonical(value).encode()) > 8 * 1024 * 1024:
        raise ValueError('Workspace section exceeds 8 MiB')
    if kind == 'roster':
        load_roster_json(canonical(value))
        return
    # Historical selections remain readable after catalog/engine updates.
    if type(value) is not list or len(value) > 200:
        raise ValueError('Saved teams must be an array of at most 200 selections')
    seen = set()
    for row in value:
        obj(row, {'team_id', 'format_id', 'team', 'title', 'notes', 'source_run_id',
                  'source_dependencies', 'charge_allowlists', 'charge_phases', 'policy'}, {'team_id', 'format_id', 'team'})
        for field in ('team_id', 'format_id', 'source_run_id', 'policy'):
            if field in row: text_id(row[field])
        for field in ('title', 'notes'):
            if field in row and type(row[field]) is not str:
                raise ValueError('Saved title/notes must be strings')
        raw = row['team']
        if type(raw) is not list or len(raw) != 3:
            raise ValueError('Saved selection requires three exact members')
        builds=[]
        for member in raw:
            obj(member, {'species_id', 'fast_move', 'charged_moves', 'ivs', 'level'},
                {'species_id', 'fast_move', 'charged_moves'})
            sid, fast = text_id(member['species_id']), text_id(member['fast_move'])
            charged=member['charged_moves']
            if (type(charged) is not list or not 1 <= len(charged) <= 2 or
                    any(type(mid) is not str or not mid for mid in charged) or len(set(charged))!=len(charged)):
                raise ValueError('Saved charged moves must be one or two distinct exact IDs')
            ivs=member.get('ivs'); level=member.get('level')
            if 'ivs' in member:
                if type(ivs) is not list:raise ValueError('Saved IVs must be an explicit array')
                check_ivs(ivs)
            if 'level' in member and (ivs is None or type(level) not in (int,float) or
                    not 1 <= level <= 50 or level*2 != int(level*2)):
                raise ValueError('Saved effective level requires IVs and a half-level in 1..50')
            builds.append(Build(sid,fast,tuple(sorted(charged)),tuple(ivs) if ivs is not None else None,
                                float(level) if level is not None else None))
        identity=(row['format_id'],row['team_id'])
        if row['team_id'] != digest([b.json() for b in builds]) or identity in seen:
            raise ValueError('Duplicate or inconsistent saved team identity')
        seen.add(identity)
        if 'charge_allowlists' in row and 'charge_phases' in row:
            raise ValueError('Saved selection cannot carry both a static allowlist and shield phases')
        if 'charge_allowlists' in row:validate_allowlists(builds,row['charge_allowlists'])
        if 'charge_phases' in row:validate_phases(builds,row['charge_phases'])
        if 'source_dependencies' in row:
            deps=row['source_dependencies']
            if type(deps) is not dict or set(deps)!={'catalog_sha256','cpm_sha256','engine_sha256'} or any(
                    type(v) is not str or len(v)!=64 or any(c not in '0123456789abcdef' for c in v) for v in deps.values()):
                raise ValueError('Saved source dependencies require three SHA256 values')
        if catalog is not None:parse_team(catalog,raw)


class WorkspaceStore:
    """SQLite transactions prevent two tabs/processes silently overwriting changes."""
    def __init__(self, filename):
        self.path=_private_path(filename)
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)

    def _connect(self):
        connection=sqlite3.connect(self.path,timeout=5)
        try:
            self.path.chmod(0o600)
            connection.execute('BEGIN IMMEDIATE')
            connection.execute('CREATE TABLE IF NOT EXISTS workspace_schema (version INTEGER NOT NULL)')
            versions=connection.execute('SELECT version FROM workspace_schema').fetchall()
            if not versions:
                connection.execute('INSERT INTO workspace_schema VALUES (1)')
            elif versions!=[(1,)]:
                raise ValueError('Unsupported workspace storage version; preserve the database and use a separate data directory')
            connection.execute('CREATE TABLE IF NOT EXISTS workspace (kind TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)')
            return connection
        except BaseException:
            connection.close();raise

    def _read(self, connection, kind):
        if type(kind) is not str or kind not in KINDS:raise ValueError('Workspace kind must be roster or teams')
        record=connection.execute('SELECT payload,sha256 FROM workspace WHERE kind=?',(kind,)).fetchone()
        if record is None:
            return {'schema_version':1,'kind':kind,'revision':0,'saved_at':None,'value':empty_value(kind)}
        payload,checksum=record
        if type(payload) is not str or type(checksum) is not str:raise ValueError('Malformed saved workspace row')
        try:
            value=json.loads(payload,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite workspace JSON')))
        except json.JSONDecodeError as exc:raise ValueError('Malformed saved workspace JSON') from exc
        if digest(value)!=checksum:raise ValueError('Corrupted workspace checksum; stored data were preserved')
        obj(value,{'schema_version','kind','revision','saved_at','value'}, {'schema_version','kind','revision','saved_at','value'})
        if (type(value['schema_version']) is not int or value['schema_version']!=1 or value['kind']!=kind or
                type(value['revision']) is not int or value['revision']<1 or type(value['saved_at']) is not str):
            raise ValueError('Malformed workspace record/version/revision')
        at=datetime.fromisoformat(value['saved_at'])
        if at.tzinfo is None or at.utcoffset() is None:raise ValueError('Workspace timestamp must include timezone')
        validate_value(kind,value['value'])
        return value

    def read(self,kind):
        connection=self._connect()
        try:
            value=self._read(connection,kind);connection.commit();return value
        finally:connection.close()

    def read_all(self):
        # A bad section must not disable the unrelated section or erase its facts.
        result={}
        for kind in KINDS:
            try:result[kind]={'status':'available',**self.read(kind)}
            except ValueError as exc:result[kind]={'status':'unavailable','kind':kind,'revision':None,'value':None,'error':str(exc)}
        return {'schema_version':1,'sections':result,'saved_teams_are_historical_selections':True,
                'saved_dependencies_are_caller_claimed':True,'eligible_for_strategic_ranking':False}

    def save(self,kind,value,*,expected_revision,catalog=None):
        value=deepcopy(value)
        if type(expected_revision) is not int or expected_revision<0:raise ValueError('Expected revision must be a nonnegative integer')
        validate_value(kind,value,catalog=catalog)
        connection=self._connect()
        try:
            previous=self._read(connection,kind)
            if previous['revision']!=expected_revision:
                raise ValueError('Workspace changed in another tab/process; reload before saving. Existing data were preserved.')
            record={'schema_version':1,'kind':kind,'revision':expected_revision+1,'saved_at':timestamp(),'value':value}
            connection.execute('INSERT OR REPLACE INTO workspace VALUES (?,?,?)',(kind,canonical(record),digest(record)))
            connection.commit();return deepcopy(record)
        finally:connection.close()


class PostgresWorkspaceStore:
    """Revisioned roster and selected-team storage in shared Postgres."""
    def __init__(self, url):
        import psycopg
        self.url = url
        self.path = None
        self._psycopg = psycopg

    def _connect(self):
        connection = self._psycopg.connect(self.url)
        try:
            connection.execute('BEGIN')
            connection.execute('CREATE TABLE IF NOT EXISTS workspace_schema (version INTEGER NOT NULL)')
            versions = connection.execute('SELECT version FROM workspace_schema').fetchall()
            if not versions:
                connection.execute('INSERT INTO workspace_schema VALUES (1)')
            elif versions != [(1,)] and versions != [[1]]:
                raise ValueError('Unsupported workspace storage version; preserve the database and use a separate data directory')
            connection.execute('CREATE TABLE IF NOT EXISTS workspace (kind TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL)')
            return connection
        except BaseException:
            connection.close()
            raise

    def _read(self, connection, kind):
        if type(kind) is not str or kind not in KINDS:
            raise ValueError('Workspace kind must be roster or teams')
        record = connection.execute('SELECT payload,sha256 FROM workspace WHERE kind=%s FOR UPDATE', (kind,)).fetchone()
        if record is None:
            return {'schema_version':1,'kind':kind,'revision':0,'saved_at':None,'value':empty_value(kind)}
        payload, checksum = record
        if type(payload) is not str or type(checksum) is not str:
            raise ValueError('Malformed saved workspace row')
        try:
            value = json.loads(payload, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite workspace JSON')))
        except json.JSONDecodeError as exc:
            raise ValueError('Malformed saved workspace JSON') from exc
        if digest(value) != checksum:
            raise ValueError('Corrupted workspace checksum; stored data were preserved')
        obj(value, {'schema_version','kind','revision','saved_at','value'}, {'schema_version','kind','revision','saved_at','value'})
        if (type(value['schema_version']) is not int or value['schema_version'] != 1 or value['kind'] != kind or
                type(value['revision']) is not int or value['revision'] < 1 or type(value['saved_at']) is not str):
            raise ValueError('Malformed workspace record/version/revision')
        at = datetime.fromisoformat(value['saved_at'])
        if at.tzinfo is None or at.utcoffset() is None:
            raise ValueError('Workspace timestamp must include timezone')
        validate_value(kind, value['value'])
        return value

    def read(self, kind):
        connection = self._connect()
        try:
            value = self._read(connection, kind)
            connection.commit()
            return value
        finally:
            connection.close()

    def read_all(self):
        result = {}
        for kind in KINDS:
            try:
                result[kind] = {'status':'available', **self.read(kind)}
            except ValueError as exc:
                result[kind] = {'status':'unavailable','kind':kind,'revision':None,'value':None,'error':str(exc)}
        return {'schema_version':1,'sections':result,'saved_teams_are_historical_selections':True,
                'saved_dependencies_are_caller_claimed':True,'eligible_for_strategic_ranking':False}

    def save(self, kind, value, *, expected_revision, catalog=None):
        value = deepcopy(value)
        if type(expected_revision) is not int or expected_revision < 0:
            raise ValueError('Expected revision must be a nonnegative integer')
        validate_value(kind, value, catalog=catalog)
        connection = self._connect()
        try:
            previous = self._read(connection, kind)
            if previous['revision'] != expected_revision:
                raise ValueError('Workspace changed in another tab/process; reload before saving. Existing data were preserved.')
            record = {'schema_version':1,'kind':kind,'revision':expected_revision+1,'saved_at':timestamp(),'value':value}
            connection.execute(
                'INSERT INTO workspace (kind, payload, sha256) VALUES (%s, %s, %s) '
                'ON CONFLICT (kind) DO UPDATE SET payload=EXCLUDED.payload, sha256=EXCLUDED.sha256',
                (kind, canonical(record), digest(record)))
            connection.commit()
            return deepcopy(record)
        finally:
            connection.close()


def open_workspace_store(data_dir):
    from .shared_store import database_url
    url = database_url()
    if url:
        return PostgresWorkspaceStore(url)
    return WorkspaceStore(Path(data_dir) / 'workspace.sqlite3')


def main(argv=None):
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir',required=True)
    parser.add_argument('--kind',choices=KINDS)
    parser.add_argument('--import-file')
    parser.add_argument('--clear',action='store_true')
    parser.add_argument('--output')
    args=parser.parse_args(argv)
    if args.import_file and args.clear:parser.error('Choose import-file or clear')
    if (args.import_file or args.clear) and not args.kind:parser.error('Mutations require an explicit kind')
    store=WorkspaceStore(Path(args.data_dir)/'workspace.sqlite3')
    if args.import_file or args.clear:
        previous=store.read(args.kind)
        value=json.loads(Path(args.import_file).read_text()) if args.import_file else empty_value(args.kind)
        from .catalog import Catalog
        result=store.save(args.kind,value,expected_revision=previous['revision'],catalog=Catalog.pinned())
    else:result=store.read(args.kind) if args.kind else store.read_all()
    export_value = result['value'] if args.output and args.kind else result
    rendered=json.dumps(export_value,indent=2,allow_nan=False)+'\n'
    if args.output:
        path=_private_path(args.output);path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        path.write_text(rendered,encoding='utf-8');path.chmod(0o600)
    else:print(rendered)
    return 0

if __name__=='__main__':raise SystemExit(main())
