"""Versioned public observations, with conservative inferred energy/cooldowns.

Only the active visible Pokémon enters this interface. No SideState, hidden
bench, exact opposing stats/energy or queued input is retained. Observation
order within the same turn is explicit; a snapshot never backfills a reveal.
Seen move energy amounts stay on the member after the recent-event window
drops the original event. They are observed amounts, not a completed movepool.
"""
from collections import deque
from dataclasses import dataclass, replace


def _integer(value, lo, hi, name):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError('Invalid public ' + name)


def _move_amounts(pairs, seen, label):
    if type(pairs) is not tuple or tuple(sorted(pairs)) != pairs:
        raise ValueError('Public ' + label + ' records must be sorted immutable pairs')
    if len(pairs) != len(seen) or {move_id for move_id, _ in pairs} != set(seen):
        raise ValueError('Public ' + label + ' records must match seen move identities')
    for move_id, amount in pairs:
        if type(move_id) is not str or not move_id:
            raise ValueError('Public ' + label + ' move identity is invalid')
        _integer(amount, 1, 100, label)


@dataclass(frozen=True)
class PublicMember:
    seen_index: int
    species_id: str
    types: tuple[str, ...]
    hp_percent_range: tuple[int, int]
    last_seen_turn: int
    fainted: bool = False
    energy_range: tuple[int, int] = (0, 100)
    fast_moves_seen: tuple[str, ...] = ()
    charged_moves_seen: tuple[str, ...] = ()
    fast_move_gains: tuple[tuple[str, int], ...] = ()
    charged_move_costs: tuple[tuple[str, int], ...] = ()

    def __post_init__(self):
        _integer(self.seen_index, 0, 2, 'first-sighting index')
        _integer(self.last_seen_turn, 0, 100000, 'last observation turn')
        for bounds in (self.hp_percent_range, self.energy_range):
            if type(bounds) is not tuple or len(bounds) != 2:
                raise ValueError('Public ranges must be immutable pairs')
            _integer(bounds[0], 0, 100, 'range lower bound')
            _integer(bounds[1], bounds[0], 100, 'range upper bound')
        if (type(self.species_id) is not str or not self.species_id or
                type(self.fainted) is not bool or self.fainted != (self.hp_percent_range[1] == 0)):
            raise ValueError('Invalid public identity or faint state')
        for values in (self.types, self.fast_moves_seen, self.charged_moves_seen):
            if type(values) is not tuple or any(type(v) is not str or not v for v in values):
                raise ValueError('Public identities/moves must be immutable string tuples')
        _move_amounts(self.fast_move_gains, self.fast_moves_seen, 'fast energy gain')
        _move_amounts(self.charged_move_costs, self.charged_moves_seen, 'charged energy cost')


@dataclass(frozen=True)
class PublicObservation:
    turn: int
    kind: str
    seen_index: int | None
    detail: tuple

    def __post_init__(self):
        _integer(self.turn, 0, 100000, 'event turn')
        if self.seen_index is not None:
            _integer(self.seen_index, 0, 2, 'event identity')
        if (self.kind not in {'reveal', 'entry', 'hp', 'voluntary_switch', 'fast', 'charged'} or
                type(self.detail) is not tuple or any(type(v) not in (str, int) for v in self.detail)):
            raise ValueError('Public events contain only immutable observation scalars')


@dataclass(frozen=True)
class PublicSnapshot:
    schema_version: int
    turn: int
    active_seen_index: int | None
    active_entry: int
    remaining_count: int
    members: tuple[PublicMember, ...]
    switch_remaining_range: tuple[int, int]
    recent_observations: tuple[PublicObservation, ...]
    energy_basis: str = 'inferred_from_observed_completed_moves_with_unknown_initial_energy'
    switch_basis: str = 'inferred_from_observed_voluntary_switches'

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError('Unsupported public history version')
        _integer(self.turn, 0, 100000, 'snapshot turn')
        _integer(self.active_entry, 0, 100000, 'entry sequence')
        _integer(self.remaining_count, 0, 3, 'remaining count')
        if (type(self.members) is not tuple or len(self.members) > 3 or
                any(not isinstance(m, PublicMember) or m.seen_index != i or
                    m.last_seen_turn > self.turn for i, m in enumerate(self.members)) or
                len({m.species_id for m in self.members}) != len(self.members)):
            raise ValueError('Public members must be immutable chronological first sightings')
        if sum(not m.fainted for m in self.members) > self.remaining_count:
            raise ValueError('Public remaining count contradicts known survivors')
        if self.active_seen_index is not None:
            _integer(self.active_seen_index, 0, len(self.members) - 1, 'active sighting')
        if type(self.switch_remaining_range) is not tuple or len(self.switch_remaining_range) != 2:
            raise ValueError('Public cooldown must be an immutable range')
        _integer(self.switch_remaining_range[0], 0, 90, 'cooldown lower bound')
        _integer(self.switch_remaining_range[1], self.switch_remaining_range[0], 90, 'cooldown upper bound')
        if (type(self.recent_observations) is not tuple or len(self.recent_observations) > 64 or
                any(not isinstance(e, PublicObservation) or e.turn > self.turn for e in self.recent_observations)):
            raise ValueError('Public event history cannot contain future or mutable observations')


class PublicHistory:
    """Pure observation consumer; counts are public, exact opposing HP is not."""

    def __init__(self):
        self._members = []
        self._active = None
        self._entry = 0
        self._remaining = 3
        self._ready_at = None
        self._turn = 0
        self._events = deque(maxlen=64)

    def _advance(self, turn):
        _integer(turn, self._turn, 100000, 'observation turn')

    def observe_active(self, species_id, types, hp_percent_range, remaining_count, turn):
        self._advance(turn)
        if (type(species_id) is not str or not species_id or
                type(types) is not tuple or not 1 <= len(types) <= 2 or
                any(type(t) is not str or not t for t in types) or
                type(hp_percent_range) is not tuple or len(hp_percent_range) != 2):
            raise ValueError('Invalid public active observation')
        low, high = hp_percent_range
        _integer(low, 0, 100, 'HP lower bound')
        _integer(high, low, 100, 'HP upper bound')
        _integer(remaining_count, 0, 3, 'remaining count')
        if self._members and remaining_count > self._remaining:
            raise ValueError('Public remaining count cannot increase without a supported revival route')
        known_survivors = sum(not m.fainted for m in self._members if m.species_id != species_id)
        if known_survivors + int(high > 0) > remaining_count:
            raise ValueError('Public remaining count contradicts observed survivors')
        index = next((i for i, p in enumerate(self._members) if p.species_id == species_id), None)
        if index is None:
            if len(self._members) == 3:
                raise ValueError('Public team exceeds three distinct identities')
            index = len(self._members)
            self._members.append(PublicMember(index, species_id, types, hp_percent_range, turn,
                                               fainted=high == 0))
            self._events.append(PublicObservation(turn, 'reveal', index, (species_id,)))
        previous = self._members[index]
        if previous.fainted and high > 0:
            raise ValueError('A fainted public member cannot re-enter')
        if self._active != index:
            self._active = index
            self._entry += 1
            self._events.append(PublicObservation(turn, 'entry', index, (self._entry,)))
        if previous.hp_percent_range != hp_percent_range:
            self._events.append(PublicObservation(turn, 'hp', index, hp_percent_range))
        self._members[index] = replace(previous, types=types, hp_percent_range=hp_percent_range,
                                       last_seen_turn=turn, fainted=high == 0)
        self._remaining = remaining_count
        self._turn = turn

    def observe_voluntary_switch(self, turn):
        self._advance(turn)
        self._ready_at = turn + 90
        self._events.append(PublicObservation(turn, 'voluntary_switch', self._active, (90,)))
        self._turn = turn

    def observe_fast(self, move_id, energy_gain, turn):
        self._advance(turn)
        _integer(energy_gain, 1, 100, 'completed fast energy gain')
        self._observe_move(move_id, 'fast', energy_gain, turn)

    def observe_charge(self, move_id, energy_cost, turn):
        self._advance(turn)
        _integer(energy_cost, 1, 100, 'revealed charge cost')
        self._observe_move(move_id, 'charged', energy_cost, turn)

    def _observe_move(self, move_id, kind, amount, turn):
        if self._active is None or type(move_id) is not str or not move_id:
            raise ValueError('A public move requires a revealed active member')
        member = self._members[self._active]
        low, high = member.energy_range
        if kind == 'fast':
            energy = (min(100, low + amount), min(100, high + amount))
            gains = dict(member.fast_move_gains)
            if move_id in gains and gains[move_id] != amount:
                raise ValueError('Observed fast energy gain changed')
            gains[move_id] = amount
            member = replace(member, energy_range=energy,
                             fast_moves_seen=tuple(sorted(set(member.fast_moves_seen) | {move_id})),
                             fast_move_gains=tuple(sorted(gains.items())))
        else:
            if high < amount:
                raise ValueError('Revealed charge contradicts inferred energy range')
            energy = (max(0, low - amount), high - amount)
            costs = dict(member.charged_move_costs)
            if move_id in costs and costs[move_id] != amount:
                raise ValueError('Observed charged energy cost changed')
            costs[move_id] = amount
            member = replace(member, energy_range=energy,
                             charged_moves_seen=tuple(sorted(set(member.charged_moves_seen) | {move_id})),
                             charged_move_costs=tuple(sorted(costs.items())))
        self._members[self._active] = member
        self._events.append(PublicObservation(turn, kind, self._active, (move_id, amount)))
        self._turn = turn

    def snapshot(self, turn):
        self._advance(turn)
        cooldown = ((0, max(0, 90 - turn)) if self._ready_at is None else
                    (max(0, self._ready_at - turn),) * 2)
        result = PublicSnapshot(1, turn, self._active, self._entry, self._remaining,
                                tuple(self._members), cooldown, tuple(self._events))
        self._turn = turn
        return result


def catch_candidates(snapshot):
    """Known low-HP bench candidates while a healthy active can legally switch.

    This is a conditional tactical opportunity, never a calibrated catch rate.
    Unknown cooldown remains possible, with its uncertainty retained in output.
    """
    if (snapshot is None or snapshot.remaining_count != 2 or
            snapshot.active_seen_index is None or snapshot.switch_remaining_range[0] > 0):
        return ()
    active = snapshot.members[snapshot.active_seen_index]
    if active.fainted or active.hp_percent_range[0] < 50:
        return ()
    return tuple(m.seen_index for m in snapshot.members
                 if m.seen_index != snapshot.active_seen_index and not m.fainted
                 and 0 < m.hp_percent_range[1] <= 10)
