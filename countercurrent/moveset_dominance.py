"""Drop a moveset only when another moveset is strictly better on paper.

Strictly better means: same or higher damage, same or cheaper energy, same or
better typing against every defender in the type chart, same or better
guaranteed stat changes, and at least one of those is actually better.
A different fast-move duration is kept, because timing can matter even when
damage per turn looks worse. A 50% debuff is kept, because it does not always
land. Nothing here uses usage, ranks, or a meta list.
"""
from __future__ import annotations

from research_engine.battle_state_core import Move, _effect_vectors, type_effectiveness
from research_engine.pinned_pvpoke_scalars import STAB
from research_engine.type_chart import TYPES

_PROFILES = tuple((attack,) for attack in TYPES) + tuple(
    (first, second) for i, first in enumerate(TYPES) for second in TYPES[i + 1:]
)


def _effectiveness(move_type: str) -> tuple[float, ...]:
    return tuple(type_effectiveness(move_type, profile) for profile in _PROFILES)


_EFFECT = {attack: _effectiveness(attack) for attack in TYPES}


def _typing_relation(better_type: str, worse_type: str) -> tuple[bool, bool]:
    """Return (never worse, strictly better somewhere)."""
    if better_type == worse_type:
        return True, False
    left = _EFFECT.get(better_type)
    right = _EFFECT.get(worse_type)
    if left is None or right is None:
        return False, False
    improved = False
    for a, b in zip(left, right):
        if a + 1e-9 < b:
            return False, False
        if a > b + 1e-9:
            improved = True
    return True, improved


def _buff_relation(stronger: Move, weaker: Move) -> tuple[bool, bool]:
    """Guaranteed stage changes only. A fractional chance is not ordered."""
    def axes(move: Move):
        if move.buff_apply_chance == 0:
            return (0, 0, 0, 0)
        if move.buff_apply_chance != 1:
            return None
        self_vec, opp_vec = _effect_vectors(move)
        return (self_vec[0], self_vec[1], opp_vec[0], opp_vec[1])

    left, right = axes(stronger), axes(weaker)
    if left is None or right is None:
        return False, False
    # Higher self stages are better. Lower opponent stages are better.
    pairs = (
        (left[0], right[0], False),
        (left[1], right[1], False),
        (left[2], right[2], True),
        (left[3], right[3], True),
    )
    improved = False
    for a, b, lower_is_better in pairs:
        if lower_is_better:
            if a > b:
                return False, False
            if a < b:
                improved = True
        else:
            if a < b:
                return False, False
            if a > b:
                improved = True
    return True, improved


def charged_dominates(stronger: Move, weaker: Move) -> bool:
    if stronger.damage_method or weaker.damage_method:
        return False
    if not stronger.is_charged or not weaker.is_charged:
        return False
    improved = False
    if stronger.power < weaker.power:
        return False
    if stronger.power > weaker.power:
        improved = True
    if stronger.energy_cost > weaker.energy_cost:
        return False
    if stronger.energy_cost < weaker.energy_cost:
        improved = True
    typing_ok, typing_better = _typing_relation(stronger.move_type, weaker.move_type)
    if not typing_ok:
        return False
    improved = improved or typing_better
    buff_ok, buff_better = _buff_relation(stronger, weaker)
    if not buff_ok:
        return False
    return improved or buff_better


def fast_dominates(stronger: Move, weaker: Move) -> bool:
    if stronger.damage_method or weaker.damage_method:
        return False
    if not stronger.is_fast or not weaker.is_fast:
        return False
    # Different durations change when damage and energy arrive. Keep both.
    if stronger.turns != weaker.turns:
        return False
    improved = False
    if stronger.power < weaker.power:
        return False
    if stronger.power > weaker.power:
        improved = True
    if stronger.energy_gain < weaker.energy_gain:
        return False
    if stronger.energy_gain > weaker.energy_gain:
        improved = True
    typing_ok, typing_better = _typing_relation(stronger.move_type, weaker.move_type)
    if not typing_ok:
        return False
    improved = improved or typing_better
    buff_ok, buff_better = _buff_relation(stronger, weaker)
    if not buff_ok:
        return False
    return improved or buff_better


def _dominated_ids(move_ids, lookup, compare) -> frozenset[str]:
    objects = []
    for move_id in move_ids:
        try:
            objects.append(lookup(move_id))
        except (ValueError, KeyError):
            continue
    drop = set()
    for stronger in objects:
        for weaker in objects:
            if stronger.move_id == weaker.move_id or weaker.move_id in drop:
                continue
            if compare(stronger, weaker):
                drop.add(weaker.move_id)
    return frozenset(drop)


def _reason(kind: str, stronger: Move, weaker: Move) -> str:
    parts = []
    if kind == "fast":
        if stronger.power != weaker.power:
            parts.append(f"power {stronger.power:g} vs {weaker.power:g}")
        if stronger.energy_gain != weaker.energy_gain:
            parts.append(f"energy gain {stronger.energy_gain} vs {weaker.energy_gain}")
        if stronger.turns == weaker.turns:
            parts.append(f"same {stronger.turns}-turn duration")
    else:
        if stronger.power != weaker.power:
            parts.append(f"power {stronger.power:g} vs {weaker.power:g}")
        if stronger.energy_cost != weaker.energy_cost:
            parts.append(f"energy {stronger.energy_cost} vs {weaker.energy_cost}")
    _ok, typing_better = _typing_relation(stronger.move_type, weaker.move_type)
    if typing_better:
        parts.append(f"typing {stronger.move_type} is never worse than {weaker.move_type}")
    _ok, buff_better = _buff_relation(stronger, weaker)
    if buff_better:
        parts.append("guaranteed stat changes are better")
    detail = "; ".join(parts) if parts else "every compared axis is at least as good"
    return f"{weaker.move_id} is strictly worse than {stronger.move_id} ({detail})"


def _dominator(weaker: Move, pool, compare):
    for stronger in pool:
        if stronger.move_id != weaker.move_id and compare(stronger, weaker):
            return stronger
    return None


def pruned_movesets(sets, move_table):
    """Return kept sets and one reason row for each dropped set.

    A set is dropped only when its fast move or one of its charged moves is
    strictly dominated. The reason names the move that dominates it.
    """
    if not sets:
        return (), []
    cache = {}

    def lookup(move_id):
        if move_id not in cache:
            cache[move_id] = Move.from_gm(move_table[move_id])
        return cache[move_id]

    fast_ids = tuple(dict.fromkeys(item.fast_move for item in sets))
    charged_ids = tuple(dict.fromkeys(move for item in sets for move in item.charged_moves))
    fast_pool = [lookup(move_id) for move_id in fast_ids]
    charged_pool = [lookup(move_id) for move_id in charged_ids]
    weak_fast = _dominated_ids(fast_ids, lookup, fast_dominates)
    weak_charged = _dominated_ids(charged_ids, lookup, charged_dominates)
    kept = []
    dropped = []
    for item in sets:
        reasons = []
        if item.fast_move in weak_fast:
            weaker = lookup(item.fast_move)
            stronger = _dominator(weaker, fast_pool, fast_dominates)
            if stronger is not None:
                reasons.append(_reason("fast", stronger, weaker))
        for move_id in item.charged_moves:
            if move_id not in weak_charged:
                continue
            weaker = lookup(move_id)
            stronger = _dominator(weaker, charged_pool, charged_dominates)
            if stronger is not None:
                reasons.append(_reason("charged", stronger, weaker))
        if reasons:
            dropped.append({
                "species_id": item.species_id,
                "fast_move": item.fast_move,
                "charged_moves": list(item.charged_moves),
                "reason": " | ".join(reasons),
            })
        else:
            kept.append(item)
    return tuple(kept), dropped


def prune_movesets(sets, move_table):
    """Return (kept sets, dropped count) for one species."""
    kept, dropped = pruned_movesets(sets, move_table)
    return kept, len(dropped)


def static_panel_score(fast_move: dict, charged_moves: list[dict], species_types) -> float:
    """Pick one opponent moveset per species before any battle is run.

    This is only a tie-break so the matrix has one representative. It is not a
    viability score and it does not remove the other movesets from scoring.
    """
    types = set(species_types)
    fast_turns = fast_move.get("turns") or 1
    fast_power = float(fast_move.get("power") or 0)
    fast_gain = float(fast_move.get("energyGain") or 0)
    fast_stab = STAB if fast_move.get("type") in types else 1.0
    fast = (fast_power * fast_stab / fast_turns) * (fast_gain / fast_turns)
    charged = 0.0
    for move in charged_moves:
        energy = move.get("energy") or 0
        if not energy:
            continue
        stab = STAB if move.get("type") in types else 1.0
        charged += float(move.get("power") or 0) * stab / energy
    return fast + charged
