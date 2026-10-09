"""Local-first evidence vault with explicit training consent and cascading deletion.

Raw recordings are copied ONLY to an explicit, non-repository local path.
No network transport, scraping, or model training occurs in this module.
The local registry is NOT encrypted; use an encrypted disk if required.
"""
from __future__ import annotations

from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
from secrets import token_hex
import json
import os
import shutil
import tempfile

REPO_ROOT = Path(__file__).resolve().parent.parent
KINDS = frozenset({"personal_video", "external_video", "annotation", "external_reference"})
EXTENSIONS = {
    "personal_video": frozenset({".mp4", ".mov", ".mkv", ".webm"}),
    "external_video": frozenset({".mp4", ".mov", ".mkv", ".webm"}),
    "annotation": frozenset({".jsonl", ".json", ".csv"}),
}
PROVENANCE = frozenset({"human_gbl", "tournament", "mixed_human_bot",
                        "self_report", "unknown"})
DEFAULT_DAYS = {"personal_video": 30, "external_video": 30,
                "annotation": 90, "external_reference": 90}


def _valid_date(value: str) -> date:
    if not isinstance(value, str):
        raise ValueError("Expected ISO date string")
    return date.fromisoformat(value)


def _now(today: date | None) -> date:
    if today is None:
        return date.today()
    if type(today) is not date:
        raise ValueError("today must be a calendar date")
    return today


def _allowed_storage(root: Path) -> Path:
    source_root = Path(root).expanduser()
    if source_root.is_symlink():
        raise ValueError("Evidence vault or private storage root must not be a symlink")
    root = source_root.resolve()
    # Defend against accidentally committing source recordings into Countercurrent.
    if root == REPO_ROOT or REPO_ROOT in root.parents:
        raise ValueError("Evidence vault must be outside the Git repository")
    return root


def _file_digest(source: Path) -> str:
    h = sha256()
    with source.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _atomic_json(target: Path, value: dict) -> None:
    fd, temp = tempfile.mkstemp(prefix=".vault-", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp, 0o600)
        os.replace(temp, target)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


class EvidenceVault:
    """Local metadata and bytes. No repository or cloud writes."""

    def __init__(self, root: Path):
        self.root = _allowed_storage(Path(root))
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.root.is_symlink():
            raise ValueError("Symlink vault root not allowed")
        self.directory = self.root / "files"
        # A pre-existing symlink would divert private recordings out of the vault.
        if self.directory.is_symlink():
            raise ValueError("Symlink evidence files directory not allowed")
        self.directory.mkdir(mode=0o700, exist_ok=True)
        self._checked_directory()
        self.registry_path = self.root / "registry.json"
        if not self.registry_path.exists():
            _atomic_json(self.registry_path, {"version": 1, "records": {}})
        self._read()

    def _checked_directory(self):
        if (self.directory.is_symlink() or
                self.directory.resolve() != self.root / "files" or
                not self.directory.is_dir()):
            raise ValueError("Unsafe evidence files directory")

    def _read(self):
        if self.registry_path.is_symlink():
            raise ValueError("Symlink registry not allowed")
        payload = json.loads(self.registry_path.read_text(encoding="utf-8"))
        if (type(payload) is not dict or payload.get("version") != 1 or
                type(payload.get("records")) is not dict):
            raise ValueError("Unrecognized evidence vault registry")
        return payload

    def _write(self, payload):
        _atomic_json(self.registry_path, payload)

    def _checked_parent(self, registry, parent_id):
        if parent_id is None:
            return None
        parent = registry["records"].get(parent_id)
        if parent is None or parent["status"] == "purged":
            raise ValueError("Parent evidence not found or deleted")
        if parent["status"] == "disabled":
            raise ValueError("Cannot derive evidence from disabled source")
        return parent

    @staticmethod
    def _expiry(kind, keep_days, today):
        days = DEFAULT_DAYS[kind] if keep_days is None else keep_days
        if type(days) is not int or not 1 <= days <= 3650:
            raise ValueError("Retention days must be between 1 and 3650")
        return (today + timedelta(days=days)).isoformat()

    @staticmethod
    def _record(kind, provenance, expires_on, parent_id, label):
        return {
            "kind": kind, "provenance": provenance,
            "status": "unreviewed", "allow_analysis": True,
            "allow_training": False, "allow_export": False,
            "expires_on": expires_on, "parent_id": parent_id,
            "label": label, "file_key": None, "digest": None,
            "source_url": None, "rights_confirmed": False,
        }

    def add_file(self, source: Path, *, kind: str, parent_id: str | None = None,
                 provenance: str = "unknown", keep_days: int | None = None,
                 label: str = "", today: date | None = None) -> str:
        if kind not in EXTENSIONS or provenance not in PROVENANCE:
            raise ValueError("Unknown file kind or provenance")
        if kind == "annotation" and not parent_id:
            raise ValueError("Annotations must retain a traceable parent source")
        if kind in {"personal_video", "external_video"} and parent_id:
            raise ValueError("Video roots cannot be derived annotations")
        source = Path(source).expanduser()
        if source.is_symlink() or not source.is_file():
            raise ValueError("Source must be a regular non-symlink file")
        if source.suffix.lower() not in EXTENSIONS[kind]:
            raise ValueError("Unsupported evidence file extension")
        resolved = source.resolve()
        if self.root == resolved or self.root in resolved.parents:
            raise ValueError("Cannot reimport a file stored in the vault")
        registry = self._read()
        parent = self._checked_parent(registry, parent_id)
        if kind == "annotation" and parent is None:
            raise ValueError("Annotation parent required")
        if parent and parent.get("expires_on") <= _now(today).isoformat():
            raise ValueError("Source is expired")
        if kind == "annotation":
            # This field classifies the underlying footage/source, not the
            # quality of the reviewer. Never reclassify mixed/bot or unknown
            # parent footage as independently observed human GBL by deriving
            # an annotation. Defaults inherit without guessing provenance.
            inherited = parent.get("provenance")
            if inherited not in PROVENANCE:
                raise ValueError("Invalid annotation parent provenance")
            if provenance not in ("unknown", inherited):
                raise ValueError("Annotation provenance must match parent source")
            provenance = inherited
        if parent_id is not None:
            # A source whose local bytes were altered or deleted cannot be
            # trusted as the provenance root of a new derived annotation.
            self._require_integrity(registry, parent_id)
        identifier = token_hex(16)
        copied_name = identifier + source.suffix.lower()
        self._checked_directory()
        dest = self.directory / copied_name
        record = self._record(kind, provenance,
                              self._expiry(kind, keep_days, _now(today)),
                              parent_id, label.strip())
        # A copied public video still needs independent rights approval.
        # Local analysis is user's choice; export and training remain disabled.
        copied = False
        try:
            with source.open("rb") as inp, dest.open("xb") as out:
                os.chmod(dest, 0o600)
                shutil.copyfileobj(inp, out, length=1024 * 1024)
            copied = True
            record["file_key"] = copied_name
            record["digest"] = _file_digest(dest)
            registry["records"][identifier] = record
            self._write(registry)
        except BaseException:
            if copied or dest.exists():
                dest.unlink(missing_ok=True)
            raise
        return identifier

    def add_reference(self, *, source_url: str, provenance: str,
                      rights_confirmed: bool = False,
                      label: str = "", keep_days: int | None = None,
                      today: date | None = None) -> str:
        if provenance not in PROVENANCE:
            raise ValueError("Unknown source provenance")
        if not isinstance(source_url, str) or not source_url.startswith("https://"):
            raise ValueError("External reference must be HTTPS")
        if type(rights_confirmed) is not bool:
            raise ValueError("Rights review must be explicit")
        registry = self._read()
        identifier = token_hex(16)
        record = self._record("external_reference", provenance,
                              self._expiry("external_reference", keep_days, _now(today)),
                              None, label.strip())
        record["source_url"] = source_url
        record["rights_confirmed"] = rights_confirmed
        registry["records"][identifier] = record
        self._write(registry)
        return identifier

    def _get(self, payload, record_id):
        record = payload["records"].get(record_id)
        if record is None or record["status"] == "purged":
            raise ValueError("Unknown or purged evidence ID")
        return record

    def modify(self, record_id: str, *, status: str | None = None,
               allow_analysis: bool | None = None,
               allow_training: bool | None = None,
               allow_export: bool | None = None,
               rights_confirmed: bool | None = None,
               keep_days: int | None = None,
               today: date | None = None):
        registry = self._read()
        record = self._get(registry, record_id)
        if status is not None:
            if status not in {"reviewed", "unreviewed", "disabled"}:
                raise ValueError("Invalid review status")
            if record["status"] == "disabled" and status == "reviewed":
                raise ValueError("Disabled records must be explicitly reopened as unreviewed")
            record["status"] = status
        for name, value in (("allow_analysis", allow_analysis),
                            ("allow_training", allow_training),
                            ("allow_export", allow_export),
                            ("rights_confirmed", rights_confirmed)):
            if value is not None:
                if type(value) is not bool:
                    raise ValueError("Permissions must be explicit booleans")
                record[name] = value
        if keep_days is not None:
            record["expires_on"] = self._expiry(record["kind"], keep_days, _now(today))
        self._write(registry)
        return self._effective(registry, record_id, _now(today))

    def _effective(self, registry, record_id, today):
        """Permission is never greater than the least-permissive ancestor."""
        seen = set()
        allowed_analysis = True
        allowed_training = True
        allowed_export = True
        at = record_id
        child_provenance = None
        while at is not None:
            if at in seen:
                raise ValueError("Cyclic parent records")
            seen.add(at)
            r = self._get(registry, at)
            if child_provenance is not None and child_provenance != r.get("provenance"):
                allowed_analysis = allowed_training = allowed_export = False
            child_provenance = r.get("provenance")
            active = (r["status"] == "reviewed" and
                      _valid_date(r["expires_on"]) > today)
            allowed_analysis &= active and r["allow_analysis"]
            allowed_training &= active and r["allow_training"]
            allowed_export &= active and r["allow_export"]
            if r["kind"] in ("external_reference", "external_video"):
                allowed_training &= r["rights_confirmed"]
                allowed_export &= r["rights_confirmed"]
            at = r["parent_id"]
        return {
            "can_analyze": bool(allowed_analysis),
            "can_train": bool(allowed_training),
            "can_export": bool(allowed_export),
        }

    def _integrity_status(self, registry, record_id, cache=None, checking=None):
        """Read-only recursive SHA-256 and ancestry verification.

        Consent and integrity are separate conditions: a reviewed, opted-in
        record is NOT usable if its local bytes or an ancestor changed.
        External references contain no local footage, so only their metadata
        is checked. This does not authenticate an external URL or its owner.
        """
        if cache is None:
            cache = {}
        if checking is None:
            checking = set()
        if record_id in cache:
            return cache[record_id]
        if record_id in checking:
            return "invalid_ancestor"
        row = registry["records"].get(record_id)
        if type(row) is not dict:
            return "invalid_metadata"
        if row.get("status") == "purged":
            return "purged" if set(row) == {"status"} else "invalid_metadata"
        kind = row.get("kind")
        if kind == "external_reference":
            url = row.get("source_url")
            state = ("metadata_only" if isinstance(url, str)
                     and url.startswith("https://")
                     and row.get("file_key") is None
                     and row.get("digest") is None else "invalid_metadata")
        elif kind in EXTENSIONS:
            digest = row.get("digest")
            key = row.get("file_key")
            if (type(digest) is not str or len(digest) != 64
                    or any(c not in "0123456789abcdef" for c in digest)
                    or type(key) is not str
                    or Path(key).suffix.lower() not in EXTENSIONS[kind]):
                state = "invalid_metadata"
            else:
                try:
                    path = self._stored_path(key)
                    if path is None or not path.is_file():
                        state = "missing_or_unsafe"
                    else:
                        state = ("verified" if _file_digest(path) == digest
                                 else "changed")
                except (OSError, ValueError):
                    state = "missing_or_unsafe"
        else:
            state = "invalid_metadata"
        if state in ("verified", "metadata_only"):
            parent_id = row.get("parent_id")
            if (kind == "annotation" and not parent_id or
                    kind != "annotation" and parent_id is not None):
                state = "invalid_metadata"
            elif parent_id is not None:
                parent_state = self._integrity_status(
                    registry, parent_id, cache, checking | {record_id})
                if (parent_state not in ("verified", "metadata_only") or
                        registry["records"].get(parent_id, {}).get("provenance")
                        != row.get("provenance")):
                    state = "invalid_ancestor"
        cache[record_id] = state
        return state

    def _require_integrity(self, registry, record_id):
        state = self._integrity_status(registry, record_id)
        if state not in ("verified", "metadata_only"):
            raise PermissionError("Evidence integrity or ancestry check failed")
        return state

    def audit_integrity(self):
        """Local-only, read-only integrity check; never expose private bytes."""
        registry = self._read()
        cache = {}
        entries = [
            {"id": record_id,
             "integrity": self._integrity_status(registry, record_id, cache)}
            for record_id in sorted(registry["records"])
        ]
        return {
            "records": entries,
            "failed": sum(e["integrity"] not in
                          ("verified", "metadata_only", "purged")
                          for e in entries),
            "warning": ("Integrity checks detect changed local bytes and unsafe "
                        "ancestry, not the authenticity of uploaded recordings. "
                        "No file content was exported."),
        }

    def require_access(self, record_id: str, *, purpose: str,
                       today: date | None = None):
        """Fail-closed gate for future analysis, model training and export.

        Integrations MUST call this before reading bytes or extracting data.
        """
        if purpose not in {"analysis", "training", "export"}:
            raise ValueError("Purpose must be analysis, training, or export")
        registry = self._read()
        allowed = self._effective(registry, record_id, _now(today))
        if not allowed[{"analysis":"can_analyze",
                        "training":"can_train","export":"can_export"}[purpose]]:
            raise PermissionError("Evidence usage denied by source/ancestor consent")
        self._require_integrity(registry, record_id)
        return {"id":record_id,"purpose":purpose,"permitted":True}

    def list_records(self, *, today: date | None = None):
        registry = self._read()
        result = []
        for record_id, record in sorted(registry["records"].items()):
            if record["status"] == "purged":
                result.append({"id": record_id, "status": "purged"})
                continue
            result.append({"id": record_id, **record,
                           "effective": self._effective(registry, record_id, _now(today))})
        return result

    def _stored_path(self, file_key: str | None):
        self._checked_directory()
        if file_key is None:
            return None
        if (not isinstance(file_key, str) or
                file_key != Path(file_key).name or "/" in file_key or
                "\\" in file_key):
            raise ValueError("Unsafe stored evidence path")
        path = self.directory / file_key
        if path.is_symlink() or path.resolve().parent != self.directory.resolve():
            raise ValueError("Unsafe evidence file path")
        return path

    def purge(self, record_id: str):
        """Physically purge registered local copies AND descendant annotations.

        Does not delete third-party originals, separate chat uploads, or copies
        the owner has deliberately exported outside this local vault.
        """
        registry = self._read()
        self._get(registry, record_id)
        descendants = {record_id}
        changed = True
        while changed:
            changed = False
            for key,record in registry["records"].items():
                if record.get("parent_id") in descendants and key not in descendants:
                    descendants.add(key)
                    changed = True
        for identifier in descendants:
            rec = registry["records"][identifier]
            path = self._stored_path(rec.get("file_key"))
            if path is not None:
                path.unlink(missing_ok=True)
            # Keep a non-identifying tombstone to prevent accidental ID reuse;
            # drop labels, URLs, fingerprints and all permission metadata.
            registry["records"][identifier] = {"status": "purged"}
        self._write(registry)
        return sorted(descendants)

    def purge_expired(self, *, today: date | None = None):
        """Delete expired source trees. Safe to call repeatedly."""
        now = _now(today)
        registry = self._read()
        expired = sorted(
            key for key,r in registry["records"].items()
            if r["status"] != "purged" and _valid_date(r["expires_on"]) <= now
        )
        removed = set()
        for identifier in expired:
            if identifier not in removed:
                removed.update(self.purge(identifier))
        return sorted(removed)
