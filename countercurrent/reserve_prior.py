"""Public usage prior for unseen opponent members (forced-replacement model).

Source: ``data/meta/2026-11-06-public-usage-snapshot.csv``, the GO Battle
Log public aggregate captured on 2026-11-06 (sections ``meta`` = species
appearance counts and ``top_cores`` = pair W-L counts, rating floor 0). It
was not used to build the 2026-11-19 600-draw evaluation battery. That
battery comes from GO Battle Log league history (2026-11-03..11-19) and the
Poke Shiori season table, so the two share a site and overlap on
2026-11-03..11-06 of underlying battles, but the prior is a separately
published aggregate and never reads the battery files.

Completion weight for unseen species set U given seen set S (both legal,
at most one Mega in S | U, no species repeated):
    prod_{x in U} meta(x) * prod_{pairs (u, v) in S | U touching U} (1 + core(u, v) / min(meta(u), meta(v)))
Only species listed in the snapshot's ``meta`` section are candidates.
Builds are public: the PvPoke recommended moveset from the pinned rankings
at 15/15/15 level 50 (Mega Level 4 for super-Mega tags), the same public
build assumption the battery uses for opponents.
"""
from __future__ import annotations

import csv
import hashlib
import json
from functools import lru_cache
from io import StringIO
from itertools import combinations
from pathlib import Path

from .legality import form_admitted
from .rulesets import is_mega_form
from .team_coaching_contracts import source_species_key

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data/meta/2026-11-06-public-usage-snapshot.csv"
RANKINGS = {"master": (ROOT / "data/reference/pvpoke_rankings_mega_10000_d02018e.json",
                       "d88abd612aa998599c7ee01aaea4ed5e46b45a708b3171aacf910da9cbe64d2a")}


def snapshot_usage(league: str, raw: bytes | None = None):
    meta, cores = {}, {}
    if raw is None:
        raw = SNAPSHOT.read_bytes()
    for row in csv.DictReader(StringIO(raw.decode("utf-8"))):
        if row["source"] != "GO Battle Log" or row["league"] != league or row["rating_floor"] != "0":
            continue
        if row["section"] == "meta":
            meta[row["pokemon"]] = int(row["value"])
        elif row["section"] == "top_cores":
            u, v = row["pokemon"].split("+")
            w, l = (int(x) for x in row["value"].split("-"))
            cores[frozenset((u, v))] = w + l
    return meta, cores


class ReservePrior:
    def __init__(self, catalog, cpms, ruleset, k=3):
        from .experiments import modeled_member, parse_build
        from research_engine.battle_state_core import SpecialMechanicRequired
        if type(k) is not int or k < 1:
            raise ValueError("Reserve prior requires a positive top-k count")
        league = ruleset["league"]
        if league not in RANKINGS:
            raise ValueError("No public usage prior with public builds for league: " + league)
        usage_raw = SNAPSHOT.read_bytes()
        meta, self.cores = snapshot_usage(league, usage_raw)
        if not meta:
            raise ValueError("Usage snapshot has no rows for league: " + league)
        path, sha = RANKINGS[league]
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("Rankings SHA-256 mismatch")
        rankings = {r["speciesId"]: r for r in json.loads(raw)}
        self.k, self.meta, self.members, self.mega = k, {}, {}, {}
        self.species_keys = {sid: source_species_key(catalog, sid) for sid in catalog.species}
        for sid, count in meta.items():
            if sid not in rankings or sid not in catalog.species:
                continue
            pokemon = catalog.species[sid]
            if not form_admitted(pokemon, ruleset["eligibility_mode"])[0] or count <= 0:
                continue
            moves = rankings[sid]["moveset"]
            charges = [m for m in moves[1:] if m in pokemon["chargedMoves"]][:2]
            row = dict(species_id=sid, fast_move=moves[0], charged_moves=charges, ivs=[15, 15, 15], level=50.0)
            if "supermega" in pokemon.get("tags", ()):
                row["mega_level"] = 4
            try:
                self.members[sid] = modeled_member(catalog, parse_build(catalog, row), cpms, ruleset=ruleset)
            except (ValueError, SpecialMechanicRequired):
                continue
            self.meta[sid] = count
            self.mega[sid] = is_mega_form(pokemon)
        self.catalog = catalog
        self.identity = {"source": SNAPSHOT.name, "sha256": hashlib.sha256(usage_raw).hexdigest(),
                         "rankings_source": path.name, "rankings_sha256": sha, "league": league, "top_k": k}

    def _boost(self, u, v):
        core = self.cores.get(frozenset((u, v)), 0)
        if not core or u not in self.meta or v not in self.meta:
            return 1.0
        return 1.0 + core / min(self.meta[u], self.meta[v])

    @lru_cache(maxsize=4096)
    def completions(self, seen: tuple, unseen: int):
        known = {self.species_keys.get(s, s) for s in seen}
        if len(known) != len(seen):
            return []
        megas_seen = sum(is_mega_form(self.catalog.species[s]) for s in seen if s in self.catalog.species)
        pool = sorted(s for s in self.meta if self.species_keys[s] not in known)
        scored = []
        for combo in combinations(pool, unseen):
            if (len({self.species_keys[s] for s in combo}) != len(combo) or
                    megas_seen + sum(self.mega[x] for x in combo) > 1):
                continue
            weight = 1.0
            for x in combo:
                weight *= self.meta[x]
            for x in combo:
                for y in (*seen, *combo):
                    if y != x and (y in seen or y < x):
                        weight *= self._boost(x, y)
            scored.append((weight, combo))
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [(w, tuple(self.members[x] for x in combo)) for w, combo in scored[:self.k]]

    def __call__(self, seen, unseen):
        return self.completions(tuple(seen), unseen)
