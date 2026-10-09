"""Local evidence hash and ancestry audit; no content is exported."""
from hashlib import sha256
from pathlib import Path
from .evidence_vault import EvidenceVault, EXTENSIONS

GOOD = {"verified", "metadata_only"}


def audit_vault(root):
    root = Path(root).expanduser()
    if not (root / "registry.json").is_file() or not (root / "files").is_dir():
        raise ValueError("Existing vault required")
    vault = EvidenceVault(root)
    records = vault._read()["records"]
    states = {}

    def check(key, seen):
        if key in states:
            return states[key]
        if key in seen:
            return "cycle"
        row = records[key]
        if type(row) is not dict:
            state = "invalid"
        elif row.get("status") == "purged":
            state = "purged"
        elif row.get("kind") == "external_reference":
            url = row.get("source_url")
            state = "metadata_only" if isinstance(url, str) and url.startswith("https://") else "invalid"
        elif row.get("kind") in EXTENSIONS:
            digest = row.get("digest")
            if not isinstance(digest, str) or len(digest) != 64:
                state = "invalid_digest"
            else:
                try:
                    path = vault._stored_path(row.get("file_key"))
                    h = sha256()
                    with path.open("rb") as stream:
                        for block in iter(lambda: stream.read(1048576), b""):
                            h.update(block)
                    state = "verified" if h.hexdigest() == digest else "changed"
                except (OSError, ValueError, TypeError, AttributeError):
                    state = "missing_or_unsafe"
        else:
            state = "invalid"
        if state in GOOD and row.get("parent_id") is not None:
            parent = row["parent_id"]
            if parent not in records or check(parent, seen | {key}) not in GOOD:
                state = "invalid_ancestor"
        states[key] = state
        return state

    for key in records:
        check(key, set())
    rows = [{"id": k, "integrity": states[k]} for k in sorted(states)]
    return {"records": rows, "failed": sum(x["integrity"] not in GOOD | {"purged"} for x in rows)}
