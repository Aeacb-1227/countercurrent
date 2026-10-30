"""Finite static move-use commitments, separate from equipped move slots."""
from itertools import combinations, product

MODES = ('full_equipment', 'all_subsets')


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


def mask_count_bound(mode, ruleset):
    if mode != 'all_subsets':
        return 1
    # At most one Mega per team: seven subsets on that member, three on
    # each ordinary two-charge partner. Ordinary formats retain 27.
    return 63 if ruleset.get('mega_forms_supported') or ruleset.get('mega_allowed') else 27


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


def charge_masks(team, mode='full_equipment', fixed=None, *, equipped=None):
    if type(mode) is not str or mode not in MODES:
        raise ValueError('Unsupported charged-move strategy mode')
    if fixed is not None:
        return (validate_allowlists(team, fixed, equipped=equipped),)
    full = equipped if equipped is not None else tuple(build.charged_moves for build in team)
    if mode == 'full_equipment':
        return (full,)
    return tuple(product(*(tuple(subset for size in range(1, len(moves)+1)
                                for subset in combinations(moves, size)) for moves in full)))


def mask_json(mask):
    return [list(moves) for moves in mask]
