"""Resumable source-exhaustive *stat* precomputation, separate from strategy.

All 4096 IV triples for each pinned source form, including unreleased forms,
are either CP-eligible at a recorded half-level or explicitly ineligible.
Move/battle outcomes and current cup legality are NOT computed here.

Disk cache entries are atomic and include per-species source/CPM/algorithm
fingerprints; data-shape and payload SHA are checked before reuse.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
from math import isfinite
from pathlib import Path
import json
import sqlite3
import zlib

from .catalog import Catalog, best_legal_level, load_reference_cpm, cpm_for

ALGORITHM_VERSION = "stat-cell-v1"
SPREADS_PER_FORM = 4096
DEFAULT_DB = Path.home() / ".cache" / "countercurrent" / "source_stats.sqlite3"


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def validate_parameters(cp_cap, max_level, cpms):
    if type(cp_cap) is not int or cp_cap < 10:
        raise ValueError("CP cap must be an integer of at least 10")
    if type(max_level) not in (int, float) or not 1 <= max_level <= 55:
        raise ValueError("Maximum level must be within 1..55")
    cpm_for(max_level, cpms)  # Enforces exact half-level and valid CPM indexing.


def partition_digest(species, cpms) -> str:
    """Only dependencies that affect CP/HP/Attack/Defense stats.

    A move change need not rebuild a stat partition. A species' base stat,
    floor, Shedinja dex rule, CPM or formula revision must rebuild it.
    """
    return sha256(_canonical({
        # The original v1 formula incorrectly forced Shedinja to 10 HP at
        # every level. Preserve all unaffected cached species partitions, but
        # invalidate legacy Shedinja cells after restoring the usual minimum-10
        # level/IV-dependent HP rule.
        "algorithm": ("stat-cell-v2-shedinja-hp" if species.get("dex") == 292
                      else ALGORITHM_VERSION),
        "species_id": species["speciesId"],
        "base_stats": species["baseStats"],
        "level_floor": species.get("levelFloor", 1),
        "dex": species.get("dex"),
        "cpms": cpms,
    })).hexdigest()


@dataclass(frozen=True)
class StatPartition:
    species_id: str
    cp_cap: int
    max_level: float
    dependencies_sha256: str
    cells_sha256: str
    cells: tuple[tuple, ...]
    eligible: int

    @property
    def examined(self) -> int:
        return len(self.cells)


def _validate_cells(cells, cp_cap, eligible, *, max_level=55, min_level=1):
    if (type(eligible) is not int or not 0 <= eligible <= SPREADS_PER_FORM or
            type(max_level) not in (int, float) or not 1 <= max_level <= 55 or
            max_level * 2 % 1 != 0):
        raise ValueError("Invalid cached stat partition bounds or eligible count")
    if type(cells) not in (list, tuple) or len(cells) != SPREADS_PER_FORM:
        raise ValueError("Cached stat partition missing one or more IV triples")
    found_eligible = 0
    for expected, row in zip(product(range(16), repeat=3), cells):
        if type(row) not in (tuple, list) or len(row) not in (4, 8):
            raise ValueError("Malformed cached IV cell")
        if any(type(x) is not int for x in row[:3]) or tuple(row[:3]) != expected:
            raise ValueError("Cached IV triple out of order or missing")
        if len(row) == 4:
            if row[3] is not None:
                raise ValueError("Ineligible stat cell must have a null level")
        else:
            level, cp, attack, defense, hp = row[3:]
            if (type(level) not in (int,float) or
                    not min_level <= level <= max_level or level * 2 % 1 != 0 or
                    type(cp) is not int or not 10 <= cp <= cp_cap or
                    type(attack) not in (int,float) or attack <= 0 or
                    (type(attack) is float and not isfinite(attack)) or
                    type(defense) not in (int,float) or defense <= 0 or
                    (type(defense) is float and not isfinite(defense)) or
                    type(hp) is not int or hp < 10):
                raise ValueError("Invalid cached CP-eligible stat cell")
            found_eligible += 1
    if found_eligible != eligible:
        raise ValueError("Cached eligible-count summary does not match cells")


def compute_partition(species, cpms, *, cp_cap=1500, max_level=50.0):
    validate_parameters(cp_cap, max_level, cpms)
    cells = []
    eligible = 0
    floor_too_high = float(species.get("levelFloor", 1)) > max_level
    for ivs in product(range(16), repeat=3):
        value = (None if floor_too_high else
                 best_legal_level(species, ivs, cpms, cp_cap=cp_cap,
                                  max_level=max_level))
        if value is None:
            cells.append((*ivs, None))
        else:
            cells.append((*ivs, value.level, value.cp,
                          value.attack, value.defense, value.hp))
            eligible += 1
    _validate_cells(cells, cp_cap, eligible, max_level=max_level,
                    min_level=species.get("levelFloor", 1))
    return StatPartition(
        species["speciesId"], cp_cap, float(max_level),
        partition_digest(species, cpms), sha256(_canonical(cells)).hexdigest(),
        tuple(cells), eligible)


def cached_legal_spreads(partition: StatPartition, species, cpms, *,
                         cp_cap=1500, max_level=50.0,
                         min_ivs=(0, 0, 0), min_level=None):
    """Read source-verified cached *stats* in the same order as raw IV search.

    Never bypass explicit IV acquisition minimums or a higher minimum level.
    Callers provide an integrity-checked StatPartition from a StatCache lookup.
    """
    from .catalog import BattleStats, check_ivs
    validate_parameters(cp_cap, max_level, cpms)
    check_ivs(min_ivs)
    if (partition.species_id != species["speciesId"] or
            partition.cp_cap != cp_cap or
            partition.max_level != float(max_level) or
            partition.dependencies_sha256 != partition_digest(species, cpms)):
        raise ValueError("Cached stats incompatible with requested source and cap")
    _validate_cells(partition.cells, cp_cap, partition.eligible, max_level=max_level,
                    min_level=species.get("levelFloor", 1))
    if sha256(_canonical(partition.cells)).hexdigest() != partition.cells_sha256:
        raise ValueError("Cached stats failed integrity check")
    floor = float(species.get("levelFloor", 1))
    minimum = floor if min_level is None else float(min_level)
    if minimum < floor:
        raise ValueError("Minimum level cannot override source level floor")
    if minimum > max_level:
        raise ValueError("Minimum level exceeds requested maximum")
    cpm_for(minimum, cpms)
    return tuple(
        BattleStats(partition.species_id, float(row[3]), tuple(row[:3]),
                    row[4], row[5], row[6], row[7])
        for row in partition.cells
        if (row[3] is not None and row[3] >= minimum and
            all(iv >= needed for iv, needed in zip(row[:3], min_ivs)))
    )


class StatCache:
    """Local SQLite cache. Never writes personal roster or battle logs."""

    def __init__(self, filename: str | Path = DEFAULT_DB):
        self.path = Path(filename).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS stat_partitions (
                species_id TEXT NOT NULL,
                cp_cap INTEGER NOT NULL,
                max_level REAL NOT NULL,
                dependencies_sha256 TEXT NOT NULL,
                cells_sha256 TEXT NOT NULL,
                examined INTEGER NOT NULL,
                eligible INTEGER NOT NULL,
                compressed_json BLOB NOT NULL,
                PRIMARY KEY (species_id, cp_cap, max_level)
            )""")
            db.commit()

    def lookup(self, species, cpms, *, cp_cap=1500, max_level=50.0):
        validate_parameters(cp_cap, max_level, cpms)
        digest = partition_digest(species, cpms)
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                """SELECT dependencies_sha256, cells_sha256, examined,
                          eligible, compressed_json FROM stat_partitions
                   WHERE species_id=? AND cp_cap=? AND max_level=?""",
                (species["speciesId"], cp_cap, float(max_level)),
            ).fetchone()
        if row is None or row[0] != digest:
            return None
        declared_hash, count, eligible, compressed = row[1:]
        if type(count) is not int or count != SPREADS_PER_FORM:
            raise ValueError("Cached work count is inconsistent")
        try:
            payload = zlib.decompress(compressed)
            if sha256(payload).hexdigest() != declared_hash:
                raise ValueError("Cached stat payload failed SHA integrity")
            cells = json.loads(payload)
        except (zlib.error, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError("Corrupt stat partition cache") from error
        _validate_cells(cells, cp_cap, eligible, max_level=max_level,
                        min_level=species.get("levelFloor", 1))
        return StatPartition(species["speciesId"], cp_cap, float(max_level),
                             digest, declared_hash,
                             tuple(tuple(x) for x in cells), eligible)

    def save(self, partition: StatPartition):
        _validate_cells(partition.cells, partition.cp_cap, partition.eligible,
                        max_level=partition.max_level)
        data = _canonical(partition.cells)
        if sha256(data).hexdigest() != partition.cells_sha256:
            raise ValueError("Stat partition digest changed before saving")
        with closing(sqlite3.connect(self.path)) as db:
            with db:
                db.execute(
                    """INSERT INTO stat_partitions (
                       species_id, cp_cap, max_level, dependencies_sha256,
                       cells_sha256, examined, eligible, compressed_json
                       ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(species_id, cp_cap, max_level) DO UPDATE SET
                       dependencies_sha256=excluded.dependencies_sha256,
                       cells_sha256=excluded.cells_sha256,
                       examined=excluded.examined,
                       eligible=excluded.eligible,
                       compressed_json=excluded.compressed_json""",
                    (partition.species_id, partition.cp_cap, partition.max_level,
                     partition.dependencies_sha256, partition.cells_sha256,
                     partition.examined, partition.eligible,
                     zlib.compress(data, level=6)),
                )

    def get_or_compute(self, species, cpms, *, cp_cap=1500, max_level=50.0):
        cached = self.lookup(species, cpms, cp_cap=cp_cap,
                             max_level=max_level)
        if cached is not None:
            return cached, "verified_integrity_cache_hit"
        partition = compute_partition(species, cpms, cp_cap=cp_cap,
                                      max_level=max_level)
        self.save(partition)
        return partition, "computed"


def audit_completeness(catalog: Catalog, cpms, cache: StatCache, *,
                       cp_cap=1500, max_level=50.0):
    """Audit every pinned source form including cache SHA, counts, and version.

    Proof of finite *stat input* completion and cache integrity only, not
    independent CP-formula parity or any move/team optimization.
    """
    validate_parameters(cp_cap, max_level, cpms)
    missing = []
    total_eligible = 0
    for species_id, species in sorted(catalog.species.items()):
        partition = cache.lookup(species, cpms, cp_cap=cp_cap,
                                 max_level=max_level)
        if partition is None:
            missing.append(species_id)
        else:
            total_eligible += partition.eligible
    return {
        "status": ("all_source_stat_partitions_cached_integrity_checked"
                   if not missing else "source_stat_partitions_incomplete"),
        "source_forms": len(catalog.species),
        "cached_forms": len(catalog.species) - len(missing),
        "missing_or_stale_forms": missing,
        "iv_cells_per_form": SPREADS_PER_FORM,
        "total_cached_iv_cells": (len(catalog.species) - len(missing)) *
                                 SPREADS_PER_FORM,
        "eligible_cached_spreads": total_eligible,
        "live_legality_verified": False,
        "mechanics_parity_verified": False,
        "strategic_rankings_available": False,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Versioned complete pinned-source IV stat precompute")
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--cap", type=int, default=1500)
    parser.add_argument("--max-level", type=float, default=50.0)
    parser.add_argument("--species", help="One exact source ID for incremental work")
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args(argv)
    catalog = Catalog.pinned()
    cpms = load_reference_cpm()
    cache = StatCache(args.db)
    if not args.audit_only:
        selected = ([args.species] if args.species else sorted(catalog.species))
        for index, species_id in enumerate(selected, 1):
            if species_id not in catalog.species:
                parser.error("Unknown source form " + species_id)
            _, status = cache.get_or_compute(catalog.species[species_id], cpms,
                                             cp_cap=args.cap,
                                             max_level=args.max_level)
            if index % 100 == 0 or index == len(selected):
                print(f"{index}/{len(selected)} forms processed; last={species_id}; {status}")
    report = audit_completeness(catalog, cpms, cache, cp_cap=args.cap,
                                max_level=args.max_level)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
