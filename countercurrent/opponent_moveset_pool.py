"""Bounded niche-loadout sensitivity from pinned PvPoke simulation move uses.

Uses are rankings-generator counts, NOT observed player usage. Relative uses
are a transparent viability proxy, not proof of a useful competitive moveset.
Only exact-form attacks legal in the pinned catalog can enter the pool.
"""
from dataclasses import replace
from hashlib import sha256
from itertools import combinations, product
import json
from math import isfinite, prod
from pathlib import Path

RANKINGS_PATH = Path(__file__).resolve().parent.parent / 'data/pvpoke/rankings-great-overall-2026-11-16.json'
PROVENANCE_PATH = RANKINGS_PATH.with_suffix('.provenance.json')
RANKINGS_URL = 'https://pvpoke.com/data/rankings/all/overall/rankings-1500.json'
DEFAULTS = dict(enabled=False, meta_weight=.75, niche_cutoff=.10, max_per_member=1)


def pool_config(raw=None):
    raw = {} if raw is None else raw
    if type(raw) is not dict or set(raw) - set(DEFAULTS):
        raise ValueError('Unknown opponent_moveset_pool configuration')
    config = {**DEFAULTS, **raw}
    if type(config['enabled']) is not bool:
        raise ValueError('moveset pool enabled must be boolean')
    for name, low, high in [('meta_weight', .5, 1), ('niche_cutoff', 0, 1)]:
        value = config[name]
        if type(value) not in (int, float) or not isfinite(value) or not low < value <= high:
            raise ValueError(name + ' must be a finite fraction above ' + str(low))
    if config['meta_weight'] == 1:
        raise ValueError('Enabled pool requires positive minority mass; use enabled=false to disable')
    if type(config['max_per_member']) is not int or not 1 <= config['max_per_member'] <= 10:
        raise ValueError('max_per_member must be an integer in 1..10')
    return config


def load_rankings():
    payload = RANKINGS_PATH.read_bytes()
    provenance = json.loads(PROVENANCE_PATH.read_text())
    if sha256(payload).hexdigest() != provenance.get('sha256'):
        raise ValueError('Pinned rankings bytes do not match provenance SHA-256')
    rows = json.loads(payload)
    return {row['speciesId']: row for row in rows}


def _viable_moves(rows, legal, cutoff):
    uses = {row['moveId']: row['uses'] for row in rows
            if row.get('moveId') in legal and type(row.get('uses')) in (int, float)
            and isfinite(row['uses']) and row['uses'] > 0}
    top = max(uses.values(), default=0)
    return {move: value / top for move, value in sorted(uses.items()) if value >= top * cutoff}


def recommended_build(catalog, build, ranking):
    """Opponent-only equipment assumption from this exact form's recommendation."""
    from .experiments import parse_build
    if not ranking or not ranking.get('moveset'):
        raise ValueError('No pinned recommended moveset for exact form ' + build.species_id)
    moves = ranking['moveset']
    recommended = replace(build, fast_move=moves[0], charged_moves=tuple(sorted(moves[1:])))
    parse_build(catalog, recommended.json())
    return recommended


def niche_builds(catalog, build, ranking, config):
    source = catalog.species[build.species_id]
    moves = ranking.get('moves', {})
    fast = _viable_moves(moves.get('fastMoves', []), source['fastMoves'], config['niche_cutoff'])
    charged = _viable_moves(moves.get('chargedMoves', []), source['chargedMoves'], config['niche_cutoff'])
    candidates = []
    for f, charges in product(sorted(fast), combinations(sorted(charged), len(build.charged_moves))):
        if (f, charges) == (build.fast_move, tuple(sorted(build.charged_moves))):
            continue
        score = fast[f] * prod(charged[c] for c in charges)
        candidates.append((-score, f, charges))
    candidates.sort()
    return [replace(build, fast_move=f, charged_moves=charges)
            for _, f, charges in candidates[:config['max_per_member']]]


def expand_scenarios(catalog, scenarios, raw=None, *, rankings=None, preselected=False):
    """Preserve total weight; change only one member in each minority variant.

    No viable alternative means the original receives all of its original mass.
    Missing rankings never invent an alternative, including for purified forms.
    """
    config = pool_config(raw)
    info = {**config, 'variants': {}, 'original_scenarios': len(scenarios),
            'meta_basis': 'pinned_exact_form_rankings_moveset_not_caller_equipment',
            'viability_basis': 'relative_pvpoke_rankings_simulation_uses_not_ladder_usage'}
    pinned_rankings = rankings is None
    if config['enabled']:
        rankings = load_rankings() if rankings is None else rankings
        info['source'] = {'path': str(RANKINGS_PATH.relative_to(RANKINGS_PATH.parents[2])),
                          'url': RANKINGS_URL, 'download_date': '2026-11-16',
                          'sha256': sha256(RANKINGS_PATH.read_bytes()).hexdigest(),
                          'license': 'third_party/PVPOKE_LICENSE.txt',
                          'provenance_path': 'data/pvpoke/rankings-great-overall-2026-11-16.provenance.json',
                          'provenance_sha256_verified': pinned_rankings}
    expanded = []
    for sid, team, weight, basis in scenarios:
        variants = []
        missing = []
        if config['enabled'] and not preselected:
            team = tuple(recommended_build(catalog, b, rankings.get(b.species_id)) for b in team)
        if config['enabled']:
            for slot, build in enumerate(team):
                if build.species_id not in rankings:
                    missing.append(build.species_id)
                for alternative in niche_builds(catalog, build, rankings.get(build.species_id, {}), config):
                    members = list(team)
                    members[slot] = alternative
                    variants.append((slot, tuple(members)))
        meta_weight = config['meta_weight'] if variants else 1
        expanded.append((sid, team, weight * meta_weight, basis))
        info['variants'][sid] = dict(kind='meta', original_scenario_id=sid,
                                     relative_weight=meta_weight, missing_rankings=missing)
        for index, (slot, members) in enumerate(variants):
            variant_id = f'{sid}::niche:{slot}:{index}'
            relative = (1 - meta_weight) / len(variants)
            expanded.append((variant_id, members, weight * relative, basis))
            info['variants'][variant_id] = dict(kind='niche', original_scenario_id=sid,
                                               changed_slot=slot, relative_weight=relative,
                                               build=members[slot].json())
    if len({row[0] for row in expanded}) != len(expanded):
        raise ValueError('Expanded moveset-pool scenario ID collision')
    info['expanded_scenarios'] = len(expanded)
    return expanded, info
