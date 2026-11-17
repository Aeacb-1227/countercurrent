"""Compare source-legal equipment within each ordered finalist's team."""

from collections import defaultdict
from dataclasses import replace
from random import Random

from .experiment_cache import digest
from .experiments import parse_team, team_json


def rank_key(row):
    lower, upper = row['battery_utility_bounds']
    return -lower, -upper, row['team_id']


def compare_equipment(catalog, rows, pool, *, per_member, seed, admissible, evaluate):
    equipment = defaultdict(set)
    for builds in pool.values():
        for build in builds:
            equipment[build.species_id].add((build.fast_move, tuple(sorted(build.charged_moves))))
    scores = {row['team_id']: row for row in rows}
    contexts, context_keys, pending, cutoffs = {}, {}, {}, {}
    for row in rows:
        team_id = row['team_id']
        team = parse_team(catalog, row['team'])
        context_keys[team_id] = tuple((b.species_id, b.ivs, b.level, b.mega_level) for b in team)
        slots = []
        for slot, member in enumerate(team):
            variants = []
            for fast, charges in sorted(equipment[member.species_id]):
                if (fast, charges) == (member.fast_move, tuple(sorted(member.charged_moves))):
                    continue
                variant = team[:slot] + (replace(member, fast_move=fast, charged_moves=charges),) + team[slot+1:]
                if admissible(variant):
                    variants.append(variant)
            Random(f'{seed}:{team_id}:{slot}').shuffle(variants)
            # Make room for a comparison that leaves Frustration unequipped.
            # Selection still requires the same simulation objective.
            if 'FRUSTRATION' in member.charged_moves:
                variants.sort(key=lambda t: 'FRUSTRATION' in t[slot].charged_moves)
            tested = []
            for variant in variants[:per_member]:
                identity = digest(team_json(variant))
                context_keys[identity] = context_keys[team_id]
                tested.append(identity)
                if identity not in scores:
                    pending[identity] = variant
                    bound = row['battery_utility_bounds'][0]
                    cutoffs[identity] = min(cutoffs.get(identity, bound), bound)
            slots.append(dict(slot=slot, legal_alternative_count=len(variants), proposal_ids=tested))
        contexts[team_id] = slots

    if pending:
        scores.update((row['team_id'], row) for row in evaluate(list(pending.values()), cutoffs))
    scores_by_context = defaultdict(list)
    for identity, row in scores.items():
        scores_by_context[context_keys[identity]].append(row)
    winners = {}
    comparisons = []
    for team_id, slots in contexts.items():
        selected = min(scores_by_context[context_keys[team_id]], key=rank_key)
        winners[selected['team_id']] = selected
        comparisons.append(dict(discovery_team_id=team_id, selected_team_id=selected['team_id'],
                                slots=slots))
    return sorted(winners.values(), key=rank_key), dict(
        alternatives_per_member=per_member, comparisons=comparisons,
        other_tested_results=sorted((row for identity, row in scores.items() if identity not in winners),
                                    key=rank_key))
