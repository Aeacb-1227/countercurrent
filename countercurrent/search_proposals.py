"""Bounded source-valid local and interacting edits for experimental search."""
from collections import deque
from dataclasses import replace
from itertools import chain, combinations, islice, permutations

from .experiments import check_cancelled, parse_team, species_key


def proposal_strategy(value="random"):
    if type(value) is not str or value not in {"random", "mixed"}:
        raise ValueError("proposal_strategy must be random or mixed")
    return value


def select_parents(catalog, rows, beam):
    """Retain leading parents plus distinct form compositions when available."""
    selected = list(rows[:(beam + 1) // 2])
    signature = lambda row: tuple(sorted(member["species_id"] for member in row["team"]))
    signatures = {signature(row) for row in selected}
    ids = {row["team_id"] for row in selected}
    for row in rows:
        if len(selected) >= beam:
            break
        if signature(row) not in signatures:
            selected.append(row)
            signatures.add(signature(row))
            ids.add(row["team_id"])
    for row in rows:
        if len(selected) >= beam:
            break
        if row["team_id"] not in ids:
            selected.append(row)
            ids.add(row["team_id"])
    return [parse_team(catalog, row["team"]) for row in selected]


def neighborhood(catalog, parent, original, anchors, locks, rng, *, limit, cancelled=None):
    """Interleave move, joint-loadout and order neighbors, bounded per parent."""
    from .adaptive_search import satisfies
    buckets = {"neighborhood_order": [], "neighborhood_fast": [],
               "neighborhood_charged": [], "neighborhood_loadout": []}
    seen = {parent}

    def add(team, kind):
        check_cancelled(cancelled)
        if team not in seen and satisfies(team, original, anchors, locks):
            seen.add(team)
            buckets[kind].append(team)

    for team in permutations(parent):
        add(team, "neighborhood_order")
    free = [i for i in range(3) if i not in locks]
    per_slot = max(1, limit // max(1, len(free)))
    for slot in free:
        check_cancelled(cancelled)
        member = parent[slot]
        anchor = next((a for a in anchors if a["species_id"] == member.species_id), {})
        if anchor.get("lock_moves") or "ivs" in anchor:
            continue
        species = catalog.species[member.species_id]
        fasts = [anchor["fast_move"]] if "fast_move" in anchor else sorted(set(species["fastMoves"]))
        charges = sorted(set(species["chargedMoves"]))
        required = tuple(sorted(anchor.get("charged_moves", [])))
        if len(required) == 2:
            choices = [required]
        elif required:
            choices = [required, *(tuple(sorted((required[0], m))) for m in charges if m != required[0])]
        else:
            choices = list(islice(chain(((m,) for m in charges), combinations(charges, 2)), limit))
        rng.shuffle(fasts)
        rng.shuffle(choices)

        def edited(fast, pair, kind):
            team = list(parent)
            team[slot] = replace(member, fast_move=fast, charged_moves=pair)
            add(tuple(team), kind)

        for fast in fasts[:per_slot]:
            if fast != member.fast_move:
                edited(fast, member.charged_moves, "neighborhood_fast")
        for pair in choices[:per_slot]:
            if pair != member.charged_moves:
                edited(member.fast_move, pair, "neighborhood_charged")
        joint = ((fast, pair) for fast in fasts for pair in choices
                 if fast != member.fast_move and pair != member.charged_moves)
        for fast, pair in islice(joint, per_slot):
            edited(fast, pair, "neighborhood_loadout")
    active = list(buckets)
    rng.shuffle(active)
    for bucket in buckets.values():
        rng.shuffle(bucket)
    result = []
    while active and len(result) < limit:
        kind = active.pop(0)
        if buckets[kind]:
            result.append((buckets[kind].pop(), kind))
        if buckets[kind]:
            active.append(kind)
    return result


def neighborhoods(catalog, parents, original, anchors, locks, rng, *, limit, cancelled=None):
    """Alternate parents rather than spend the entire proposal budget on one."""
    queues = [deque(neighborhood(catalog, parent, original, anchors, locks, rng,
                                limit=limit, cancelled=cancelled)) for parent in parents]
    result = deque()
    while any(queues):
        for parent, queue in zip(parents, queues):
            if queue:
                team, kind = queue.popleft()
                result.append((team, kind, parent))
    return result


def recombine(catalog, parents, rng):
    """Combine evaluated members across parents, possibly changing their order."""
    chosen = [rng.choice(parents) for _ in range(3)]
    team = tuple(parent[slot] for slot, parent in enumerate(chosen))
    if rng.randrange(2):
        team = tuple(rng.sample(team, 3))
    if len({species_key(catalog, member) for member in team}) != 3:
        return None, chosen
    return team, chosen
