"""Canonical equipment spaces and conservative screening for distinct trios."""
from itertools import permutations, product
from math import prod
from pickle import dump, load

from .experiment_cache import digest
from .opponent_moveset_pool import _viable_moves

VIABILITY_CUTOFF = .10
DEFAULT_LEADERBOARD_SIZE = 10


def enabled(request):
    default = (request.get('mode') == 'search' and request.get('format_id') == 'great'
               and request.get('opponent_source') == 'weighted_evidence')
    value = request.get('best_combo', default)
    if type(value) is not bool:
        raise ValueError('best_combo must be boolean')
    if value and request.get('mode') != 'search':
        raise ValueError('best_combo requires search mode')
    return value


def specimen(build):
    return build.species_id, build.ivs or (), build.level or 0, build.mega_level or 0


def trio_key(team):
    return tuple(sorted(map(specimen, team)))


def kit_key(build):
    return build.fast_move, build.charged_moves


def member_kits(catalog, options, ranking, anchor):
    """Intersect exact-form move-use evidence with already modelable builds."""
    if ranking is None or anchor.get('lock_moves'):
        return options
    source = catalog.species[options[0].species_id]
    moves = ranking.get('moves', {})
    cutoff = VIABILITY_CUTOFF
    fast = set(_viable_moves(moves.get('fastMoves', []), source['fastMoves'], cutoff))
    charged = set(_viable_moves(moves.get('chargedMoves', []), source['chargedMoves'], cutoff))
    if anchor.get('fast_move'):
        fast.add(anchor['fast_move'])
    charged.update(anchor.get('charged_moves', []))
    recommended = ranking.get('moveset') or []
    exact = (recommended[0], tuple(sorted(recommended[1:]))) if recommended else None
    return [b for b in options if kit_key(b) == exact or
            b.fast_move in fast and charged.issuperset(b.charged_moves)]


class Trio:
    def __init__(self, team, kits, fixed):
        self.key = trio_key(team)
        self.id = digest(self.key)
        self.kits = kits
        self.orders = tuple(order for order in permutations(self.key)
                            if all(order[slot][0] == sid for slot, sid in fixed.items()))

    @property
    def combinations(self):
        return len(self.orders) * prod(len(self.kits[key]) for key in self.key)

    def teams(self):
        for order in self.orders:
            yield from product(*(self.kits[key] for key in order))

    def commitments(self, mode, member_charges):
        if mode == 'full_equipment':
            return self.combinations
        power = 2 if mode == 'shield_phases' else 1
        return len(self.orders) * prod(
            sum(((1 << len(member_charges(b))) - 1) ** power for b in self.kits[key])
            for key in self.key)


def rank_key(row):
    lower, upper = row['battery_utility_bounds']
    return -lower, -upper, row['team_id']


def evaluate_trios(trios, *, prepare, pilot, finish, score, leaderboard_size,
                   margin, prune, seeds, scratch):
    """Keep a fixed inter-trio cutoff while screening all viable configurations.

    A trio survives immediately if any configuration's upper reaches the
    cutoff. Its already screened configs then qualify for omission only under
    the within-trio cutoff. Each group's first completion starts that cutoff.
    """
    leaders, alternatives, pruned_trios, pruned_combos, trio_bounds = [], [], [], [], []
    for trio in trios:
        seeds_in_trio = seeds.get(trio.key, set())
        cutoff = (leaders[leaderboard_size - 1]['battery_utility_bounds'][0]
                  if prune and not seeds_in_trio and len(leaders) >= leaderboard_size else None)
        deferred = []
        best = None
        trio_upper = 0.

        def save(row):
            nonlocal best, trio_upper
            trio_upper = max(trio_upper, row['full_battery_optimistic_bound'])
            row['trio_id'] = trio.id
            if best is None or rank_key(row) < rank_key(best):
                row, best = best, row
            if row is not None:
                alternatives.append({k: row[k] for k in
                                     ('trio_id', 'team_id', 'team', 'best_tested_policy',
                                      'battery_utility_bounds', 'full_battery_optimistic_bound',
                                      'total_cells', 'resolved_cells',
                                      'unresolved_reasons', 'policy_results',
                                      'best_tested_charge_allowlists', 'best_tested_charge_phases')
                                     if k in row})

        def complete(line, bound=None):
            nonlocal trio_upper
            if prune and best is not None and line.team not in seeds_in_trio:
                bound = pilot(line) if bound is None else bound
                lower = best['battery_utility_bounds'][0]
                if bound['remaining_cells'] and bound['optimistic_bound'] < lower - margin:
                    trio_upper = max(trio_upper, bound['optimistic_bound'])
                    pruned_combos.append(dict(bound, trio_id=trio.id, cutoff_lower_bound=lower))
                    return
            finish(line)
            save(score(line))

        for team in trio.teams():
            line = prepare(team)
            if cutoff is None:
                complete(line)
                continue
            bound = pilot(line)
            if bound['optimistic_bound'] < cutoff - margin:
                offset = scratch.tell()
                dump(tuple(cell['result'] for cell in line.cells), scratch)
                deferred.append((team, offset, bound))
                continue
            cutoff = None
            # The trio survived. Revisit the deferred configurations in
            # canonical order and use only this trio's own completed scores.
            for pending, offset, earlier_bound in deferred:
                scratch.seek(offset)
                complete(prepare(pending, restored=load(scratch)), earlier_bound)
            deferred.clear()
            complete(line, bound)
        if cutoff is not None:
            trio_upper = max(bound['optimistic_bound'] for _, _, bound in deferred)
            pruned_trios.append(dict(
                trio_id=trio.id, optimistic_bound=trio_upper,
                cutoff_lower_bound=cutoff, combinations=[bound for _, _, bound in deferred],
            ))
        else:
            leaders.append(best)
            leaders.sort(key=rank_key)
        trio_bounds.append(dict(trio_id=trio.id, optimistic_bound=trio_upper,
                                best_tested_lower_bound=best['battery_utility_bounds'][0] if best else None))
        scratch.seek(0)
        scratch.truncate()
    return leaders, dict(other_tested_results=alternatives, pruned_trios=pruned_trios,
                         pruned_combinations=pruned_combos, trio_bounds=trio_bounds)
