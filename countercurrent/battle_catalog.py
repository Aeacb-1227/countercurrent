"""Reviewed additions to a pinned feed; never mutate the upstream reference.

PvPoke attaches Return/Frustration at runtime, outside its JSON move pools.
The Python adapter needs explicit equipment identities for those same routes.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

ACCESS_PATH = Path(__file__).resolve().parents[1] / 'data/reference/historical_access.json'


def expand_battle_catalog(raw):
    """Derive battle forms without modifying caller-owned source data."""
    return _expand_owned_battle_catalog(deepcopy(raw))


def _expand_owned_battle_catalog(data):
    """Apply reviewed additions in place to a freshly loaded feed."""
    if data.get('battle_catalog'):
        return data
    review_bytes = ACCESS_PATH.read_bytes()
    review = json.loads(review_bytes)
    original = {p['speciesId']: p for p in data['pokemon']}
    moves = {m['moveId']: m for m in data['moves']}
    for move in review['move_definitions']:
        if move['moveId'] in moves and moves[move['moveId']] != move:
            raise ValueError('Reviewed supplemental move changed; review required: ' + move['moveId'])
        if move['moveId'] not in moves:
            data['moves'].append(deepcopy(move))
            moves[move['moveId']] = move
    additions = []
    for item in review.get('released_form_overrides', []):
        p = original[item['species_id']]
        p['sourceReleasedFlag'] = p['released']
        p['released'] = True
        p['releaseEvidence'] = deepcopy(item['sources'])
    for item in review['retained_move_additions']:
        p = original[item['species_id']]
        mid, slot = item['move_id'], item['slot']
        if mid not in moves:
            raise ValueError('Reviewed historical move definition missing: ' + mid)
        if mid not in p[slot]:
            p[slot].append(mid)
        p.setdefault('legacyMoves', [])
        if mid not in p['legacyMoves']:
            p['legacyMoves'].append(mid)
        p.setdefault('historicalAccess', {})[mid] = deepcopy(item)
    for item in review['reviewed_source_changes']:
        p = original[item['species_id']]
        for key, value in item['fields'].items():
            if p.get(key) not in (item['previous_fields'].get(key), value):
                raise ValueError('Reviewed battle-source field changed; review required: ' + p['speciesId'] + '.' + key)
            p[key] = deepcopy(value)
        p['battleSourceReview'] = item['sources']
    for p in list(original.values()):
        if 'shadow' not in p.get('tags', ()):
            continue
        # A retaining-Frustration specimen and a TM-cleared specimen are
        # distinct equipment choices under the same exact Shadow identity.
        if 'FRUSTRATION' not in p['chargedMoves']:
            p['chargedMoves'].append('FRUSTRATION')
        p.setdefault('historicalAccess', {})['FRUSTRATION'] = {
            'access': 'shadow_capture_or_evolution', 'sources': review['shadow_purified_sources']}
        pure = deepcopy(p)
        pure['speciesId'] = p['speciesId'].removesuffix('_shadow') + '_purified'
        if pure['speciesId'] in original:
            raise ValueError('Purified identifier collides with source form')
        pure['speciesName'] = p['speciesName'].removesuffix(' (Shadow)') + ' (Purified)'
        pure['tags'] = [t for t in p.get('tags', []) if t != 'shadow'] + ['purified']
        pure['chargedMoves'] = [m for m in p['chargedMoves'] if m != 'FRUSTRATION'] + ['RETURN']
        pure['historicalAccess'].pop('FRUSTRATION', None)
        pure['historicalAccess']['RETURN'] = {
            'access': 'purification_retained_move', 'sources': review['shadow_purified_sources']}
        pure['purifiedFrom'] = p['speciesId']
        # Input IVs/levels describe the finished specimen, not pre-purify
        # stats. Do not add +2 again or invent an independent availability floor.
        pure['acquisitionConstraintsVerified'] = False
        family = pure.get('family', {})
        if family.get('parent', '').endswith('_shadow'):
            family['parent'] = family['parent'].removesuffix('_shadow') + '_purified'
        if 'evolutions' in family:
            family['evolutions'] = [s.removesuffix('_shadow') + '_purified' for s in family['evolutions']]
        additions.append(pure)
    # A purified owner can Mega Evolve with Return. Use the shadow pool to
    # avoid granting pre-Shadow, non-Elite legacy attacks to a purified owner.
    for p in list(original.values()):
        if 'mega' not in p.get('tags', ()):
            continue
        base = p['speciesId'].split('_mega')[0].removesuffix('_primal')
        shadow = original.get(base + '_shadow')
        if shadow is None:
            continue
        pure = deepcopy(p)
        pure['speciesId'] += '_purified'
        pure['speciesName'] += ' (Purified)'
        pure['tags'] = [t for t in p.get('tags', []) if t != 'shadoweligible'] + ['purified']
        pure['fastMoves'] = [m for m in p['fastMoves'] if m in shadow['fastMoves']]
        pure['chargedMoves'] = [m for m in p['chargedMoves'] if m in shadow['chargedMoves']] + ['RETURN']
        selected = set(pure['fastMoves'] + pure['chargedMoves'])
        for key in ('eliteMoves', 'legacyMoves'):
            if key in pure:
                pure[key] = [m for m in pure[key] if m in selected]
        pure['released'] = bool(p['released'] and shadow['released'])
        pure['purifiedFrom'] = shadow['speciesId']
        pure['historicalAccess'] = {'RETURN': {'access': 'purification_retained_move',
                                               'sources': review['shadow_purified_sources']}}
        pure['acquisitionConstraintsVerified'] = False
        additions.append(pure)
    data['pokemon'].extend(additions)
    # Smeargle's learned attacks are ordinary once acquired. The copy mechanism
    # constrains acquisition/slots, not the damage/energy battle-state handler.
    original['smeargle']['maximumChargedSlots'] = 1
    original['smeargle']['copyAcquisition'] = 'pinned_copy_allowlists_not_jointly_observed_pairs'
    data['battle_catalog'] = {
        'schema_version': 1, 'review_id': review['review_id'],
        'review_sha256': sha256(review_bytes).hexdigest(),
        'upstream_forms': len(original), 'derived_purified_forms': len(additions),
        'source_boolean_is_live_legality': False,
        'all_historically_obtainable_options_verified': False,
        'all_specimen_acquisition_constraints_verified': False,
    }
    return data
