"""Review-only change detection for the independently pinned CPM provenance.

A changed PvPoke Pokemon.js blob is a possible CPM/level-logic change, NOT proof
that the actual multipliers changed or that Niantic changed live mechanics.
No values are updated or promoted automatically.
"""
from __future__ import annotations

from hashlib import sha1
from math import isfinite
from pathlib import Path
from re import fullmatch
from urllib.request import Request, urlopen
import json

SOURCE_URL = "https://raw.githubusercontent.com/pvpoke/pvpoke/master/src/js/pokemon/Pokemon.js"
SOURCE_REFERENCE = "https://github.com/pvpoke/pvpoke/blob/master/src/js/pokemon/Pokemon.js"
PINNED_CPM_PATH = Path(__file__).resolve().parent.parent / "data/reference/cpms_pvpoke.json"
MAX_SOURCE_BYTES = 2_000_000


def validate_cpm_reference(reference: dict) -> None:
    """Validate the committed 1..55 half-level table and its exact source ID."""
    if type(reference) is not dict:
        raise ValueError("CPM reference must be a JSON object")
    if reference.get("source") != SOURCE_REFERENCE:
        raise ValueError("Unexpected CPM provenance URL")
    version = reference.get("upstream_blob_sha")
    if not isinstance(version, str) or fullmatch(r"[0-9a-f]{40}", version) is None:
        raise ValueError("Invalid pinned CPM source blob SHA")
    if (type(reference.get("level_start")) is not int or
            reference["level_start"] != 1 or
            type(reference.get("level_step")) is not float or
            reference["level_step"] != 0.5):
        raise ValueError("Unsupported CPM level grid")
    values = reference.get("values")
    if type(values) is not list or len(values) != 109:
        raise ValueError("Expected exactly 109 CPM values for levels 1 through 55")
    if any(type(x) not in (int, float) or not isfinite(x) or not 0 < x < 1
           for x in values):
        raise ValueError("Invalid CPM values")
    if any(a >= b for a, b in zip(values, values[1:])):
        raise ValueError("CPM values must increase by half-level")


def git_blob_sha(content: bytes) -> str:
    """GitHub blob SHA-1 is over 'blob {length}\0' followed by exact raw bytes."""
    if type(content) is not bytes or not content:
        raise ValueError("Missing CPM implementation bytes")
    header = b"blob " + str(len(content)).encode("ascii") + b"\0"
    return sha1(header + content).hexdigest()


def compare_cpm_source(reference: dict, source_bytes: bytes) -> dict:
    validate_cpm_reference(reference)
    if len(source_bytes) > MAX_SOURCE_BYTES:
        raise ValueError("CPM implementation exceeds permitted download size")
    current_sha = git_blob_sha(source_bytes)
    pinned_sha = reference["upstream_blob_sha"]
    return {
        "source_url": SOURCE_REFERENCE,
        "pinned_blob_sha": pinned_sha,
        "observed_blob_sha": current_sha,
        "changed": current_sha != pinned_sha,
    }


def fetch_cpm_source(*, timeout: int = 30) -> bytes:
    request = Request(
        SOURCE_URL,
        headers={"User-Agent": "Countercurrent-SourceMonitor/0.1",
                 "Accept": "text/plain"},
    )
    with urlopen(request, timeout=timeout) as response:
        data = response.read(MAX_SOURCE_BYTES + 1)
    if len(data) > MAX_SOURCE_BYTES:
        raise ValueError("CPM implementation exceeds permitted download size")
    return data


def inspect_pinned_cpm_source(path: Path = PINNED_CPM_PATH) -> dict:
    reference = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_cpm_reference(reference)
    return compare_cpm_source(reference, fetch_cpm_source())
