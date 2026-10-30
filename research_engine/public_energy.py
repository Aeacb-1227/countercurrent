"""Conservative charge windows from public observations and source move options.

Affordability is not throw intent, damage, a probability or a survival forecast.
The unknown Fast Attack phase permits a completion on the next turn. No hidden
equipped moves, initial energy, pending actions or opposing stats enter here.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class PublicMoveOptions:
    species_id: str
    fast: tuple[tuple[str, int, int], ...]  # ID, gain, duration
    charged: tuple[tuple[str, int], ...]  # ID, cost; all source options

    def __post_init__(self):
        if type(self.species_id) is not str or not self.species_id:
            raise ValueError('Public source identity required')
        for values, size in ((self.fast, 3), (self.charged, 2)):
            if (type(values) is not tuple or not values or
                    any(type(row) is not tuple or len(row) != size or
                        type(row[0]) is not str or not row[0] or
                        type(row[1]) is not int or not 1 <= row[1] <= 100 or
                        size == 3 and (type(row[2]) is not int or row[2] < 1)
                        for row in values) or
                    len({row[0] for row in values}) != len(values)):
                raise ValueError('Public source moves must be complete immutable option tuples')


@dataclass(frozen=True)
class ChargeFeasibility:
    move_id: str | None
    energy_cost: int | None
    now: str
    by_horizon: str


@dataclass(frozen=True)
class ChargeWindow:
    horizon_turns: int
    energy_range: tuple[int, int]
    energy_upper_by_horizon: int
    basis: str
    charges: tuple[ChargeFeasibility, ...]

    @property
    def charge_possible(self):
        return any(row.by_horizon != 'impossible' for row in self.charges)

    def summary(self):
        # Full move rows remain available to callers. Compact saved traces keep
        # distinct costs, not arbitrary truncation of large source move pools.
        return dict(horizon_turns=self.horizon_turns, energy_range=list(self.energy_range),
                    energy_upper_by_horizon=self.energy_upper_by_horizon, basis=self.basis,
                    ready_now_costs=sorted({r.energy_cost for r in self.charges
                                           if r.now != 'impossible' and r.energy_cost is not None}),
                    ready_by_horizon_costs=sorted({r.energy_cost for r in self.charges
                                                  if r.by_horizon != 'impossible' and r.energy_cost is not None}),
                    unknown_charge_option=any(r.move_id is None for r in self.charges))


def charge_window(snapshot, options, horizon_turns):
    """Bound a charge now or before/at the next own Fast Attack completion.

    The opponent can decline to gain energy, so the lower bound never advances.
    The upper bound allows the earliest unseen pending-fast completion, further
    fast completions and an opponent charge at the return boundary (CMP unknown).
    Unseen source moves stay eligible. Missing/conflicting source knowledge
    retains an unknown attack rather than interpreting silence as safety.
    """
    if type(horizon_turns) is not int or horizon_turns < 0:
        raise ValueError('Charge-window horizon must be a nonnegative integer')
    member = (snapshot.members[snapshot.active_seen_index]
              if snapshot is not None and snapshot.active_seen_index is not None else None)
    energy = member.energy_range if member is not None else (0, 100)
    basis = 'source_declared_options_and_public_energy'
    if member is None or options is None or options.species_id != member.species_id:
        basis = 'unknown_source_options'
    elif (not set(member.fast_moves_seen) <= {m[0] for m in options.fast} or
          not set(member.charged_moves_seen) <= {m[0] for m in options.charged} or
          len(member.fast_moves_seen) > 1):
        basis = 'source_observation_conflict'
    if basis != 'source_declared_options_and_public_energy':
        upper = 100 if horizon_turns else energy[1]
        return ChargeWindow(horizon_turns, energy, upper, basis,
                            (ChargeFeasibility(None, None,
                             'possible' if energy[1] else 'impossible',
                             'possible' if upper else 'impossible'),))
    fast = tuple(row for row in options.fast
                 if not member.fast_moves_seen or row[0] in member.fast_moves_seen)
    gain = max(((horizon_turns + duration - 1) // duration) * amount
               for _, amount, duration in fast)
    upper = min(100, energy[1] + gain)

    def status(cost, high):
        return ('impossible' if high < cost else
                'guaranteed_affordable' if energy[0] >= cost else 'possible')

    return ChargeWindow(horizon_turns, energy, upper, basis,
                        tuple(ChargeFeasibility(mid, cost, status(cost, energy[1]), status(cost, upper))
                              for mid, cost in options.charged))
