"""Bounded throw/coverage-bank/catch-delay comparison, not optimal human play."""
from dataclasses import dataclass
import json

if __package__:
    from .observable_policy import choose_charge, choose_banked_charge, choose_catch_guard
    from .public_battle_history import catch_candidates
    from .public_energy import ChargeWindow, charge_window
    from .battle_state_core import Move
else:
    from observable_policy import choose_charge, choose_banked_charge, choose_catch_guard
    from public_battle_history import catch_candidates
    from public_energy import ChargeWindow, charge_window
    from battle_state_core import Move


@dataclass(frozen=True)
class PublicEndgameDecision:
    move: Move | None
    reason: str
    ready_move: Move | None
    coverage_target_ready: bool
    catchers: tuple[int, ...]
    window: ChargeWindow

    @property
    def catch_delay(self):
        return self.reason == 'catch_delay_without_charge_window'

    def event(self):
        return json.dumps(dict(schema_version=1, action='charged' if self.move else 'fast', reason=self.reason,
                               move_id=self.move.move_id if self.move else None,
                               ready_move_id=self.ready_move.move_id if self.ready_move else None,
                               coverage_target_ready=self.coverage_target_ready,
                               catchers=list(self.catchers), window=self.window.summary()),
                          sort_keys=True, separators=(',', ':'))


def analyze_public_endgame(view, *, already_delayed=False):
    """Compare legal ready throws, coverage banking and a single catch delay.

    Retain all feasible source-charge branches, without assigning weights. If
    any can charge during the delay, prefer a ready throw over spending another
    fast move, including a cheaper ready alternative to an unaffordable banked
    target. This is a conservative race response, not a claim that either move
    is lethal. A fast-only farm-down/survival comparison is not yet modeled.
    """
    own = view.own[view.active]
    window = charge_window(view.public_opponent, view.opponent_move_options, own.fast.turns)
    ready = choose_charge(view)
    banked = choose_banked_charge(view)
    catchers = catch_candidates(view.public_opponent)
    if ready is None:
        move, reason = None, 'no_ready_charge'
    elif window.charge_possible:
        move, reason = banked or ready, 'possible_opponent_charge'
    elif banked is None:
        move, reason = None, 'bank_for_coverage'
    elif choose_catch_guard(view, already_delayed=already_delayed) is None:
        move, reason = None, 'catch_delay_without_charge_window'
    else:
        move, reason = banked, 'coverage_throw'
    return PublicEndgameDecision(move, reason, ready, banked is not None, catchers, window)
