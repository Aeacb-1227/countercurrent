"""Finite static move-use commitments, separate from equipped move slots."""
from itertools import combinations, product

MODES = ('full_equipment', 'all_subsets')


def strategy_mode(request):
    mode = request.get('charge_strategy_mode', 'full_equipment')
    if type(mode) is not str or mode not in MODES:
        raise ValueError('charge_strategy_mode must be full_equipment or all_subsets')
    if 'charge_allowlists' in request:
        if type(request['charge_allowlists']) is not list:
            raise ValueError('charge_allowlists must contain three nonempty distinct move-ID arrays')
        if (mode != 'full_equipment' or request.get('mode') != 'review' or
                request.get('max_candidates', 12) != 1 or request.get('alternatives', [])):
            raise ValueError('Fixed charge_allowlists require a single exact review team and no strategy reselection')
    return mode


def validate_allowlists(team, raw):
    if (type(raw) is not list or len(raw) != 3 or
            any(type(row) is not list or not row or any(type(mid) is not str for mid in row) or
                len(set(row)) != len(row) for row in raw)):
        raise ValueError('charge_allowlists must contain three nonempty distinct move-ID arrays')
    allowed = tuple(tuple(sorted(row)) for row in raw)
    if any(not set(row) <= set(build.charged_moves) for row, build in zip(allowed, team)):
        raise ValueError('Allowed charged moves must be equipped in their corresponding member slot')
    return allowed


def charge_masks(team, mode='full_equipment', fixed=None):
    if type(mode) is not str or mode not in MODES:
        raise ValueError('Unsupported charged-move strategy mode')
    if fixed is not None:
        return (validate_allowlists(team, fixed),)
    full = tuple(build.charged_moves for build in team)
    if mode == 'full_equipment':
        return (full,)
    return tuple(product(*(tuple(subset for size in range(1, len(moves)+1)
                                for subset in combinations(moves, size)) for moves in full)))


def mask_json(mask):
    return [list(moves) for moves in mask]
