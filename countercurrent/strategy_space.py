"""Finite move-use commitments, separate from equipped move slots.

`all_subsets` is one static subset for the whole battle. `shield_phases` is
two subsets per member: one while a public shield, intact Disguise, or absent
target remains, and one after that. Neither mode is optimal human play.
"""
from itertools import combinations, product

MODES = ('full_equipment', 'all_subsets', 'shield_phases')


def battle_charge_moves(catalog, team, *, ruleset):
    """Resolve attacks actually available in battle, including source Mega extras.

    Use the battle adapter so strategy search cannot invent or omit an attack
    independently of the mechanics route. Imports are local to avoid a cycle.
    """
    from .catalog import load_reference_cpm
    from .experiments import modeled_member
    from research_engine.battle_state_core import SpecialMechanicRequired
    cpms = load_reference_cpm()
    resolved = []
    for build in team:
        if not catalog.species[build.species_id].get('extraChargedMoves'):
            resolved.append(build.charged_moves)
            continue
        try:
            member = modeled_member(catalog, build, cpms, ruleset=ruleset)
        except SpecialMechanicRequired:
            # Preserve review's explicit unknown-result contract. The battle
            # adapter still rejects this route and contributes unscored bounds;
            # ordinary declared slots here are only a finite workload inventory.
            resolved.append(build.charged_moves)
        else:
            resolved.append(tuple(sorted(m.move_id for m in member.charged)))
    return tuple(resolved)


def nonempty_subsets(moves):
    return tuple(subset for size in range(1, len(moves) + 1) for subset in combinations(moves, size))


def mask_count_bound(mode, ruleset):
    if mode == 'full_equipment':
        return 1
    mega = bool(ruleset.get('mega_forms_supported') or ruleset.get('mega_allowed'))
    # At most one Mega per team. A 3-attack member has 7 nonempty subsets.
    # Shield phases square that choice (49) and ordinary 2-attack partners have 9.
    if mode == 'all_subsets':
        return 63 if mega else 27
    if mode == 'shield_phases':
        return 3969 if mega else 729
    raise ValueError('Unsupported charged-move strategy mode')


def _fixed_commitment_request(request):
    if (request.get('charge_strategy_mode', 'full_equipment') != 'full_equipment' or
            request.get('mode') != 'review' or request.get('max_candidates', 12) != 1 or
            request.get('alternatives', [])):
        raise ValueError('Fixed charge commitments require a single exact review team and no strategy reselection')


def strategy_mode(request):
    mode = request.get('charge_strategy_mode', 'full_equipment')
    if type(mode) is not str or mode not in MODES:
        raise ValueError('charge_strategy_mode must be full_equipment, all_subsets, or shield_phases')
    if 'charge_allowlists' in request and 'charge_phases' in request:
        raise ValueError('Fixed charge allowlists and shield-phase commitments cannot be combined')
    if 'charge_allowlists' in request:
        if type(request['charge_allowlists']) is not list:
            raise ValueError('charge_allowlists must contain three nonempty distinct move-ID arrays')
        _fixed_commitment_request(request)
    if 'charge_phases' in request:
        if type(request['charge_phases']) is not list:
            raise ValueError('charge_phases must contain three shielded/open move pairs')
        _fixed_commitment_request(request)
    return mode


def validate_allowlists(team, raw, *, equipped=None):
    if (type(raw) is not list or len(raw) != 3 or
            any(type(row) is not list or not row or any(type(mid) is not str for mid in row) or
                len(set(row)) != len(row) for row in raw)):
        raise ValueError('charge_allowlists must contain three nonempty distinct move-ID arrays')
    allowed = tuple(tuple(sorted(row)) for row in raw)
    full = equipped if equipped is not None else tuple(build.charged_moves for build in team)
    if any(not set(row) <= set(moves) for row, moves in zip(allowed, full)):
        raise ValueError('Allowed charged moves must be equipped in their corresponding member slot')
    return allowed


def validate_phases(team, raw, *, equipped=None):
    if (type(raw) is not list or len(raw) != 3 or
            any(type(slot) is not dict or set(slot) != {'shielded', 'open'} for slot in raw)):
        raise ValueError('charge_phases must contain three shielded/open move pairs')
    full = equipped if equipped is not None else tuple(build.charged_moves for build in team)
    rows = []
    for slot, moves in zip(raw, full):
        pair = []
        for key in ('shielded', 'open'):
            chosen = slot[key]
            if (type(chosen) is not list or not chosen or any(type(mid) is not str for mid in chosen) or
                    len(set(chosen)) != len(chosen) or not set(chosen) <= set(moves)):
                raise ValueError('Each shield phase must be a nonempty subset of that member\'s equipped charged moves')
            pair.append(tuple(sorted(chosen)))
        rows.append(tuple(pair))
    return tuple(rows)


def charge_masks(team, mode='full_equipment', fixed=None, *, equipped=None, fixed_phases=None):
    if type(mode) is not str or mode not in MODES:
        raise ValueError('Unsupported charged-move strategy mode')
    if fixed is not None and fixed_phases is not None:
        raise ValueError('Fixed charge allowlists and shield-phase commitments cannot be combined')
    if fixed_phases is not None:
        return (validate_phases(team, fixed_phases, equipped=equipped),)
    if fixed is not None:
        return (validate_allowlists(team, fixed, equipped=equipped),)
    full = equipped if equipped is not None else tuple(build.charged_moves for build in team)
    if mode == 'full_equipment':
        return (full,)
    subsets = [nonempty_subsets(moves) for moves in full]
    if mode == 'all_subsets':
        return tuple(product(*subsets))
    return tuple(product(*(tuple((left, right) for left in rows for right in rows) for rows in subsets)))


def mask_json(mask):
    return [list(moves) for moves in mask]


def is_phase_commitment(commitment):
    return (type(commitment) is tuple and len(commitment) == 3 and
            all(type(row) is tuple and len(row) == 2 and all(type(part) is tuple for part in row)
                for row in commitment))


def phase_json(commitment):
    return [{'shielded': list(left), 'open': list(right)} for left, right in commitment]


def describe_commitment(commitment, full):
    """Cache identity for one commitment.

    Equal shielded/open phases collapse to a static allowlist so they reuse
    ordinary restricted-move battle rows. Full equipment omits the cache key.
    """
    if is_phase_commitment(commitment):
        equal = all(left == right for left, right in commitment)
        static_moves = tuple(left for left, _right in commitment) if equal else None
        phases = phase_json(commitment)
    else:
        static_moves = commitment
        phases = None
    if static_moves is None:
        identity = {'charge_phases': phases}
        cache = {'charge_phases': phases}
        kwargs = {'charge_phases': commitment}
        label = {'charge_phases': phases}
    else:
        listed = mask_json(static_moves)
        identity = {'charge_allowlists': listed}
        cache = {} if static_moves == full else {'charge_allowlists': listed}
        kwargs = {} if static_moves == full else {'charge_allowlists': static_moves}
        label = {'charge_allowlists': listed}
        if phases is not None:
            label = {'charge_phases': phases, 'charge_allowlists': listed}
    if is_phase_commitment(commitment):
        width = sum(len(set(left) | set(right)) for left, right in commitment)
    else:
        width = sum(len(row) for row in commitment)
    return {'cache': cache, 'kwargs': kwargs, 'label': label, 'identity': identity,
            'width': width, 'static_moves': static_moves}
