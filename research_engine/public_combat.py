"""Immutable source envelopes; these never describe hidden equipped builds."""
from dataclasses import dataclass
from math import isfinite

if __package__:
    from .battle_state_core import Move
else:
    from battle_state_core import Move


def attack_priority(own_attack, opposing_attack_range):
    """Classify CMP by unmodified Attack and leave overlapping values open."""
    lower, upper = opposing_attack_range
    if own_attack > upper:
        return "own_first"
    if own_attack < lower:
        return "opponent_first"
    return "uncertain"


@dataclass(frozen=True)
class PublicCombatOptions:
    species_id: str
    attack_range: tuple[float, float]
    defense_range: tuple[float, float]
    max_hp_range: tuple[int, int]
    fast: tuple[Move, ...]
    charged: tuple[Move, ...]
    shadow: bool = False
    mega_multiplier_range: tuple[float, float] = (1.0, 1.0)
    basis: str = 'all_source_IVs_and_legal_half_levels'
    regular_charged_slots: int | None = None

    def __post_init__(self):
        if type(self.species_id) is not str or not self.species_id or type(self.shadow) is not bool:
            raise ValueError('Public source combat identity required')
        for bounds in (self.attack_range, self.defense_range, self.mega_multiplier_range):
            if (type(bounds) is not tuple or len(bounds) != 2 or
                    any(type(v) not in (float, int) or not isfinite(v) or v <= 0 for v in bounds) or
                    bounds[0] > bounds[1]):
                raise ValueError('Public combat bounds must be finite immutable positive pairs')
        if (type(self.max_hp_range) is not tuple or len(self.max_hp_range) != 2 or
                any(type(v) is not int or v < 1 for v in self.max_hp_range) or
                self.max_hp_range[0] > self.max_hp_range[1]):
            raise ValueError('Public HP bounds must be an immutable positive integer pair')
        for moves, fast in ((self.fast, True), (self.charged, False)):
            if (type(moves) is not tuple or not moves or
                    any(not isinstance(m, Move) or m.is_fast != fast or
                        (not fast and not m.is_charged) or m.damage_method for m in moves) or
                    len({m.move_id for m in moves}) != len(moves)):
                raise ValueError('Public combat options require immutable supported source moves')
        if self.regular_charged_slots is not None and (
                type(self.regular_charged_slots) is not int or self.regular_charged_slots not in (1, 2)):
            raise ValueError('Public combat slot limit must be one or two regular charges')
        if type(self.basis) is not str or not self.basis:
            raise ValueError('Public combat envelope needs a declared basis')

    def possible_charged(self, revealed):
        """Constrain regular buttons only when all source-declared slots are known."""
        if self.regular_charged_slots is None:
            return self.charged
        seen = set(revealed)
        regular_seen = sum(move.move_id in seen for move in self.charged if not move.is_mega_move)
        if regular_seen > self.regular_charged_slots:
            return None
        if regular_seen < self.regular_charged_slots:
            return self.charged
        return tuple(move for move in self.charged if move.is_mega_move or move.move_id in seen)
