#!/usr/bin/env python3
"""Generate compact PvPoke reference kits for each WinCon league and Mega edition."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import argparse
import json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "reference" / "pvpoke_reference_kits.json"
BASE = "https://raw.githubusercontent.com/pvpoke/pvpoke/master/src/data/rankings"
SOURCES = {
    "little": "little/overall/rankings-500.json",
    "great": "all/overall/rankings-1500.json",
    "great-mega": "mega/overall/rankings-1500.json",
    "ultra": "all/overall/rankings-2500.json",
    "ultra-mega": "mega/overall/rankings-2500.json",
    "master": "all/overall/rankings-10000.json",
    "master-mega": "mega/overall/rankings-10000.json",
}


def kit_from_row(row):
    moves = [move for move in (row.get("moveset") or ()) if move and move != "none"]
    if len(moves) < 2:
        return None
    kit = {
        "species_id": row["speciesId"],
        "fast_move": moves[0],
        "charged_moves": moves[1:3],
    }
    if len(row.get("moveset") or ()) >= 4:
        kit["mega_level"] = 4
    return kit


def load_rankings(path_or_url):
    if path_or_url.startswith("http"):
        with urlopen(path_or_url, timeout=60) as response:
            raw = response.read()
    else:
        raw = Path(path_or_url).read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def build(local_dir=None):
    formats = {}
    for name, relative in SOURCES.items():
        source = str(Path(local_dir) / relative.replace("/", "_")) if local_dir else f"{BASE}/{relative}"
        rows, digest = load_rankings(source)
        kits = {}
        for row in rows:
            kit = kit_from_row(row)
            if kit:
                kits[kit["species_id"]] = kit
        formats[name] = {
            "source": f"{BASE}/{relative}",
            "sha256": digest,
            "count": len(kits),
            "kits": kits,
        }
    return {
        "schema_version": 1,
        "retrieved": "2027-01-01",
        "note": "Recommended movesets from current PvPoke overall rankings. Mega editions use the Mega ranking files.",
        "formats": formats,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-dir", type=Path, help="Directory of previously downloaded ranking JSON files")
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args(argv)
    payload = build(args.local_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {args.output} ({sum(row['count'] for row in payload['formats'].values())} kits)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
