"""Read classification tables written by classification_build.

The files are cup-scoped. A later team builder can join on cup id and species
id. This loader does not score battles and does not fill missing cups.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data" / "classification"


def load_index(root: Path = ROOT) -> dict:
    path = Path(root) / "index.json"
    if not path.is_file():
        raise FileNotFoundError("No classification index at " + str(path))
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != 1 or type(payload.get("leagues")) is not dict:
        raise ValueError("Unsupported classification index")
    return payload


def folder_for_cup(cup_id: str, root: Path = ROOT) -> Path:
    index = load_index(root)
    matches = [name for name, row in index["leagues"].items() if row.get("cup_id") == cup_id]
    if len(matches) != 1:
        raise KeyError(f"Classification cup {cup_id!r} matched {matches}")
    return Path(root) / matches[0]


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_species_stats(cup_id: str, root: Path = ROOT) -> list[dict]:
    return _rows(folder_for_cup(cup_id, root) / "species_stats.csv")


def load_moveset_roles(cup_id: str, root: Path = ROOT) -> list[dict]:
    return _rows(folder_for_cup(cup_id, root) / "moveset_roles.csv")


def load_dominated(cup_id: str, root: Path = ROOT) -> list[dict]:
    return _rows(folder_for_cup(cup_id, root) / "dominated_movesets.csv")
