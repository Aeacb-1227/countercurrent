"""Read-only verification of local evidence hashes before analysis."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
from .evidence_vault import EvidenceVault


def audit_vault(root: Path) -> dict:
    """Inspect local vault copies without exporting or modifying evidence."""
    vault = EvidenceVault(root)
    records = vault._read()["records"]
    findings = []
    for record_id, record in sorted(records.items()):
        if record["status"] == "purged":
            state = "purged"
        elif record["kind"] == "external_reference":
            state = "metadata_only"
        else:
            try:
                path = vault._stored_path(record["file_key"])
                digest = sha256(path.read_bytes()).hexdigest()
                state = "verified" if digest == record["digest"] else "changed"
            except (OSError, ValueError, TypeError):
                state = "missing_or_unsafe"
        findings.append({"id": record_id, "integrity": state})
    return {"records": findings}
