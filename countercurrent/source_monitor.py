"""Versioned, fail-closed upstream PvPoke mechanics checks.

Checks source provenance and structural integrity without asserting the live game is
identical to PvPoke or that a newly indexed Pokémon is released.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

from .source_audit import audit_source
from .cpm_source_monitor import inspect_pinned_cpm_source

UPSTREAM = "https://raw.githubusercontent.com/pvpoke/pvpoke/master/src/data/gamemaster.min.json"
MIN_SPECIES = 1000
MIN_MOVES = 250

def fetch_json(url: str = UPSTREAM, timeout: int = 30) -> tuple[dict, bytes]:
    req = Request(url, headers={"User-Agent": "Countercurrent-SourceMonitor/0.1", "Accept": "application/json"})
    with urlopen(req, timeout=timeout) as resp:
        raw = resp.read(12_000_001)
    if len(raw) > 12_000_000:
        raise ValueError("Input too large; refusing to trust it")
    data = json.loads(raw)
    validate(data)
    return data, raw

def validate(data: dict) -> None:
    if not isinstance(data, dict):
        raise ValueError("Game Master root must be an object")
    pkm = data.get("pokemon")
    moves = data.get("moves")
    if not isinstance(pkm, list) or len(pkm) < MIN_SPECIES:
        raise ValueError("Suspicious Pokémon count; refusing update")
    if not isinstance(moves, list) or len(moves) < MIN_MOVES:
        raise ValueError("Suspicious move count; refusing update")
    pids = [p.get("speciesId") for p in pkm if isinstance(p, dict)]
    mids = [m.get("moveId") for m in moves if isinstance(m, dict)]
    if len(pids) != len(pkm) or any(not isinstance(x, str) or not x for x in pids):
        raise ValueError("Invalid species identifiers")
    if len(mids) != len(moves) or any(not isinstance(x, str) or not x for x in mids):
        raise ValueError("Invalid move identifiers")
    if len(set(pids)) != len(pids) or len(set(mids)) != len(mids):
        raise ValueError("Duplicate identifiers")
    if any(not isinstance(p.get("baseStats"), dict) or not isinstance(p.get("fastMoves"), list) or not isinstance(p.get("chargedMoves"), list) for p in pkm):
        raise ValueError("Missing Pokémon mechanical fields")
    if any(not isinstance(m.get("type"), str) or "power" not in m for m in moves):
        raise ValueError("Missing move mechanical fields")
    audit_source(data)  # full-reference checks and unexplained changes fail closed

def manifest(data: dict, raw: bytes) -> dict:
    return {
        "schema_version": 1,
        "source": UPSTREAM,
        "upstream_timestamp": data.get("timestamp"),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "species_count": len(data["pokemon"]),
        "move_count": len(data["moves"]),
        "note": "PvPoke published game data; not independently certified Niantic live state or player usage.",
    }

def changes(old: dict, new: dict) -> dict:
    def idx(values, key):
        return {r[key]: r for r in values}
    result = {}
    for category, field in (("pokemon","speciesId"), ("moves","moveId")):
        before, after = idx(old[category],field), idx(new[category],field)
        result[category] = {
            "added": sorted(after.keys() - before.keys()),
            "removed": sorted(before.keys() - after.keys()),
            "modified": sorted(k for k in before.keys() & after.keys() if before[k] != after[k]),
        }
    # Monitor all nonrecord top-level sections, including cups, formats,
    # balance/settings and future sections we do not yet know about. Only
    # timestamp/id/title are presentation metadata, not mechanics.
    excluded = {"pokemon", "moves", "timestamp", "id", "title"}
    before = set(old) - excluded
    after = set(new) - excluded
    result["sections"] = {
        "added": sorted(after - before),
        "removed": sorted(before - after),
        "modified": sorted(
            key for key in before & after if old[key] != new[key]
        ),
    }
    return result

def main() -> None:
    ap=argparse.ArgumentParser()
    ap.add_argument("--output", default="build/source-monitor")
    args=ap.parse_args()
    output=Path(args.output)
    output.mkdir(parents=True,exist_ok=True)
    data, raw = fetch_json()
    metadata=manifest(data,raw)
    # A separate pinned CPM table originates from PvPoke's Pokemon.js.
    # Source-code changes are REVIEW SIGNALS, not proof the values changed.
    cpm_source = inspect_pinned_cpm_source()
    metadata["cpm_source"] = cpm_source
    (output/"cpm-source-review.json").write_text(
        json.dumps(cpm_source,indent=2,sort_keys=True)+"\n")
    (output/"integrity-audit.json").write_text(json.dumps(audit_source(data),indent=2,sort_keys=True)+"\n")
    (output/"current-manifest.json").write_text(json.dumps(metadata,indent=2,sort_keys=True)+"\n")
    previous=Path("data/pvpoke/gamemaster.json")
    if previous.is_file():
        old=json.loads(previous.read_text())
        validate(old)
        diff=changes(old,data)
        diff["reference_sources"] = {"cpm_source": cpm_source}
        (output/"diff.json").write_text(json.dumps(diff,indent=2,sort_keys=True)+"\n")
        print(json.dumps({"current":metadata,"diff_counts":{k:{a:len(v) for a,v in diff[k].items()} for k in ("pokemon","moves","sections")},"cpm_source_changed":cpm_source["changed"]},indent=2))
    else:
        print(json.dumps({"current":metadata,"baseline":"NOT PRESENT — comparison deferred"},indent=2))
    (output/"gamemaster.json").write_bytes(raw)

if __name__=="__main__":
    main()
