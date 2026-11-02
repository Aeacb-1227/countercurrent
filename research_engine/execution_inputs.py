"""Hypothetical input errors, isolated from policy information and game chance.

The controller receives own intended commands, affordable own charged-button IDs
and the turn clock only. It never receives an opponent, game state, future intent,
move mechanics or game RNG.
"""
from dataclasses import dataclass
from random import Random


@dataclass(frozen=True)
class ExecutionProfile:
    charge_delay_turns: int = 0
    miss_charge_probability: float = 0.0
    miss_switch_probability: float = 0.0
    miss_shield_probability: float = 0.0
    wrong_charge_probability: float = 0.0

    def __post_init__(self):
        if type(self.charge_delay_turns) is not int or not 0 <= self.charge_delay_turns <= 20:
            raise ValueError("charge_delay_turns must be an integer in 0..20")
        for name in ('miss_charge_probability', 'miss_switch_probability', 'miss_shield_probability',
                     'wrong_charge_probability'):
            value = getattr(self, name)
            if type(value) not in (int, float) or not 0 <= value <= 1:
                raise ValueError(name + " must be a finite probability in 0..1")


class ExecutionInputs:
    def __init__(self, profile, seed):
        if not isinstance(profile, ExecutionProfile):
            raise ValueError("Explicit ExecutionProfile required")
        if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
            raise ValueError("Execution seed must be an integer in 0..2^31-1")
        self.profile = profile
        self.rng = Random(seed)
        self.pending_charge = None
        self.events = []

    def _miss(self, probability, action, turn):
        if probability > 0 and self.rng.random() < probability:
            self.events.append(f"execution:miss_{action}:turn={turn}")
            return True
        return False

    def charge(self, intended_move_id, own_active, turn):
        if intended_move_id is None:
            self.pending_charge = None
            return False
        if self.profile.charge_delay_turns:
            key = (own_active, intended_move_id)
            if self.pending_charge is None or self.pending_charge[:2] != key:
                self.pending_charge = (*key, turn + self.profile.charge_delay_turns)
                self.events.append(f"execution:charge_delay:turn={turn}:until={self.pending_charge[2]}")
            if turn < self.pending_charge[2]:
                return False
        if self._miss(self.profile.miss_charge_probability, 'charge', turn):
            return False
        self.pending_charge = None
        return True

    def charged_move(self, intended_move_id, ready_move_ids, own_active, turn):
        """Execute an intent, optionally pressing another affordable own button.

        Delay and misses apply first. A wrong press is sampled only when a throw
        survives them and a different affordable button exists. Sorted IDs give
        reproducible choices without knowing move power, typing or the opponent.
        """
        if (type(ready_move_ids) is not tuple or
                any(type(mid) is not str or not mid for mid in ready_move_ids) or
                len(set(ready_move_ids)) != len(ready_move_ids) or
                (intended_move_id is not None and
                 (type(intended_move_id) is not str or intended_move_id not in ready_move_ids))):
            raise ValueError('Charged input requires distinct affordable own move IDs and a legal intent')
        if not self.charge(intended_move_id, own_active, turn):
            return None
        alternatives = sorted(mid for mid in ready_move_ids if mid != intended_move_id)
        if (alternatives and self.profile.wrong_charge_probability > 0 and
                self.rng.random() < self.profile.wrong_charge_probability):
            actual = self.rng.choice(alternatives)
            self.events.append(f'execution:wrong_charge:turn={turn}:intended={intended_move_id}:actual={actual}')
            return actual
        return intended_move_id

    def switch(self, intended_target, turn):
        return intended_target is not None and not self._miss(
            self.profile.miss_switch_probability, 'switch', turn)

    def shield(self, intended, turn):
        return intended and not self._miss(self.profile.miss_shield_probability, 'shield', turn)

    def drain(self):
        events, self.events = self.events, []
        return events
