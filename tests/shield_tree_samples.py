"""Reproducible catalog-backed GL fixtures for shield-tree fuzz and timing.

This samples equipment directly from the reviewed catalog and validates each
member through the existing GL adapter. It performs no team optimization.
"""
from collections import Counter
from random import Random

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import Build, modeled_member
from countercurrent.legality import form_admitted
from countercurrent.rulesets import ruleset_preflight, is_mega_form
from research_engine.battle_state_core import SpecialMechanicRequired
from research_engine.ordinary_team_battle import SideState


class Samples:
    def __init__(self):
        self.catalog = Catalog.pinned()
        self.cpms = load_reference_cpm()
        self.rules = ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=self.catalog)
        self.ids = sorted(sid for sid, row in self.catalog.species.items()
                          if form_admitted(row, 'source_released')[0] and not is_mega_form(row))
        self.rejections = Counter()

    def pair(self, index):
        rng = Random(142000 + index)
        members, dexes, builds = [], set(), []
        for _ in range(10000):
            sid = rng.choice(self.ids)
            row = self.catalog.species[sid]
            dex = row.get('dex', sid)
            if dex in dexes:
                continue
            count = min(row.get('maximumChargedSlots', 2), len(row['chargedMoves']))
            build = Build(sid, rng.choice(row['fastMoves']),
                          tuple(sorted(rng.sample(row['chargedMoves'], count))))
            try:
                member = modeled_member(self.catalog, build, self.cpms, ruleset=self.rules)
            except (ValueError, SpecialMechanicRequired) as exc:
                self.rejections[str(exc)] += 1
                continue
            dexes.add(dex)
            members.append(member)
            builds.append(build)
            if len(members) == 6:
                return SideState(tuple(members[:3])), SideState(tuple(members[3:])), builds
        raise AssertionError('unable to construct six legal distinct GL members')
