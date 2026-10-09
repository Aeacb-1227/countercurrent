"""Opt-in, local-only evidence archive; does NOT sync recordings to GitHub.

The vault is not encrypted; store it on an encrypted disk if necessary.
Deletion here covers this local vault, NOT external copies or Git history.
"""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
import hashlib
import os
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit
from uuid import uuid4

PROJECT=Path(__file__).resolve().parent.parent
EXTS={"recording":{".mp4",".mov",".mkv",".webm"},
      "derived":{".jsonl",".json",".csv"},
      "external":{".jsonl",".json",".csv",".txt",".md"}}
RIGHTS={"user_provided_with_rights","source_license","public_domain",
        "explicit_permission","terms_permit_cache"}
SOURCE_KINDS={"private_human","human_community","tournament",
              "human_bot_mixed","official","other"}
TTL={"recording":30,"derived":365,"external":30}


def default_root():
    return Path(os.environ.get("COUNTERCURRENT_VAULT",
                str(Path.home()/".local/share/countercurrent-private")))


class Vault:
    def __init__(self, root=None):
        self.root=Path(root or default_root()).expanduser()
        if self.root.is_symlink():
            raise ValueError("Symlinked vault root")
        self.root=self.root.resolve()
        if self.root==PROJECT or PROJECT in self.root.parents:
            raise ValueError("Private evidence cannot live inside Git checkout")
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        if self.root.stat().st_mode & 0o077:
            raise ValueError("Existing vault directory must have private permissions (0700)")
        self.items=self.root/"objects"
        if self.items.is_symlink():
            raise ValueError("Symlinked objects path")
        self.items.mkdir(exist_ok=True,mode=0o700)
        if self.items.stat().st_mode & 0o077:
            raise ValueError("Existing objects directory must have private permissions")
        index=self.root/"index.sqlite3"
        if index.is_symlink():
            raise ValueError("Symlinked index")
        self.db=sqlite3.connect(index)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("""CREATE TABLE IF NOT EXISTS assets(
            id TEXT PRIMARY KEY, kind TEXT, ext TEXT, sha256 TEXT, bytes INTEGER,
            created TEXT, expires TEXT, parent TEXT REFERENCES assets(id),
            origin TEXT, rights TEXT, url TEXT)""")
        self.db.commit()
        index.chmod(0o600)

    def __enter__(self): return self
    def __exit__(self,*_): self.db.close()

    def add(self, path, *, kind, origin, rights, permission_confirmed=False,
            url=None, parent=None, days=None, forever=False, now=None):
        if kind not in EXTS or origin not in SOURCE_KINDS or rights not in RIGHTS:
            raise ValueError("Unrecognized evidence classification")
        if permission_confirmed is not True:
            raise ValueError("Explicit storage-rights confirmation required")
        if kind=="recording" and origin!="private_human":
            raise ValueError("External recordings require a separate permissioned ingestion path")
        if kind=="external" and not url:
            raise ValueError("External evidence requires provenance URL")
        if url:
            parsed=urlsplit(url)
            if parsed.scheme!="https" or not parsed.netloc or parsed.username or parsed.password:
                raise ValueError("Use credential-free HTTPS provenance URLs")
        source=Path(path)
        if source.is_symlink() or not source.is_file():
            raise ValueError("Source must be a regular file, not a symlink")
        ext=source.suffix.lower()
        if ext not in EXTS[kind]:
            raise ValueError("Unsupported source extension for evidence category")
        if forever and days is not None:
            raise ValueError("Specify either retention days or forever")
        period=TTL[kind] if days is None else days
        if not forever and (type(period) is not int or not 1<=period<=36500):
            raise ValueError("Invalid retention period")
        instant=now or datetime.now(timezone.utc)
        if instant.tzinfo is None:
            raise ValueError("Timestamps must include timezone")
        if parent:
            existing=self.db.execute("SELECT expires FROM assets WHERE id=?",(parent,)).fetchone()
            if existing is None:
                raise ValueError("Unknown parent evidence")
            if existing[0] is not None and datetime.fromisoformat(existing[0])<=instant:
                raise ValueError("Cannot attach data to expired source evidence")
        expiry=None if forever else (instant+timedelta(days=period)).isoformat()
        asset_id=uuid4().hex
        target=self.items/(asset_id+ext)
        hasher=hashlib.sha256()
        try:
            with source.open("rb") as src, target.open("xb") as dst:
                target.chmod(0o600)
                while block:=src.read(1024*1024):
                    dst.write(block)
                    hasher.update(block)
            with self.db:
                self.db.execute("INSERT INTO assets VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (asset_id,kind,ext,hasher.hexdigest(),target.stat().st_size,
                     instant.isoformat(),expiry,parent,origin,rights,url))
        except BaseException:
            target.unlink(missing_ok=True)
            raise
        return asset_id

    def records(self):
        cols=("id","kind","ext","sha256","bytes","created","expires",
              "parent","origin","rights","url")
        return [dict(zip(cols,row)) for row in self.db.execute(
                   "SELECT * FROM assets ORDER BY created,id")]

    def delete(self, asset_id):
        """Delete local asset and every locally registered derived descendant."""
        if not self.db.execute("SELECT 1 FROM assets WHERE id=?",(asset_id,)).fetchone():
            raise KeyError("Unknown local asset")
        pending=[asset_id]
        found=set()
        while pending:
            current=pending.pop()
            if current in found: continue
            found.add(current)
            pending.extend(x[0] for x in self.db.execute(
                "SELECT id FROM assets WHERE parent=?",(current,)))
        # Delete descendants before parents: SQLite foreign keys are enabled.
        ordered=[]
        def visit(node):
            for (child,) in self.db.execute("SELECT id FROM assets WHERE parent=?",(node,)):
                visit(child)
            ordered.append(node)
        visit(asset_id)
        # Abort before modifying anything if any registered path is unsafe.
        paths=[]
        for current in ordered:
            ext=self.db.execute("SELECT ext FROM assets WHERE id=?",(current,)).fetchone()[0]
            target=self.items/(current+ext)
            if target.is_symlink():
                raise ValueError("Symlinked asset path")
            paths.append(target)
        for target in paths:
            target.unlink(missing_ok=True)
        with self.db:
            for current in ordered:
                self.db.execute("DELETE FROM assets WHERE id=?",(current,))
        return len(ordered)

    def prune(self, *, now=None):
        """Expiry is enforced when explicitly called, not by a background daemon."""
        instant=now or datetime.now(timezone.utc)
        if instant.tzinfo is None: raise ValueError("Timezone required")
        expired=[x["id"] for x in self.records() if x["expires"] is not None
                 and datetime.fromisoformat(x["expires"])<=instant]
        total=0
        for asset_id in expired:
            if self.db.execute("SELECT 1 FROM assets WHERE id=?",(asset_id,)).fetchone():
                total+=self.delete(asset_id)
        return total
