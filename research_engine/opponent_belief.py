"""Versioned belief derived only from a public-history snapshot.

Energy stays an interval. Seen moves keep their observed costs. Unseen move
identities and unseen backline species are counts and labels, never guesses.
Legal throw, wait, farm, catch and pivot scores use that belief plus the
player's own state. They are not human probabilities, damage forecasts or a
game-tree search.
"""
from dataclasses import dataclass
from math import isfinite

if __package__:
    from .battle_state_core import ENERGY_CAP, type_effectiveness
    from .observable_policy import PolicyView, typed_power
    from .public_battle_history import PublicSnapshot, catch_candidates
else:
    from battle_state_core import ENERGY_CAP, type_effectiveness
    from observable_policy import PolicyView, typed_power
    from public_battle_history import PublicSnapshot, catch_candidates


BELIEF_SCHEMA_VERSION = 1

# Owner-facing evidence this module does not invent. Ranking stays closed
# while issue #29 is open; the other rows have no supplied observations.
BLOCKED_EVIDENCE = (
    {'id': 'issue_29_independent_mechanics_validation', 'status': 'blocked',
     'eligible_for_strategic_ranking': False,
     'reason': 'Independent 2026 turn, switch and special-mechanics acceptance is still open. No battle result from this belief is a strategic ranking.'},
    {'id': 'permissioned_real_gbl_logs', 'status': 'blocked',
     'reason': 'No permissioned structured GBL log is loaded. Hidden slots are not filled from memory or a sample.'},
    {'id': 'human_execution_rates', 'status': 'blocked',
     'reason': 'No measured rate of missed throws, late switches or miscounts is inferred.'},
    {'id': 'human_decision_calibration', 'status': 'blocked',
     'reason': 'No chronological held-out human decision sample is available, so no most-likely probability is assigned.'},
    {'id': 'current_meta_teams', 'status': 'blocked',
     'reason': 'No dated ladder or usage sample is included. Synthetic fixtures are not meta teams.'},
)

UNKNOWN_NOT_INVENTED = (
    'exact_energy_inside_the_range',
    'unseen_charged_move_identities',
    'unseen_backline_species_moves_and_energy',
    'queued_or_future_actions',
    'human_action_probabilities',
)


@dataclass(frozen=True)
class OpponentBelief:
    schema_version: int
    history_schema_version: int
    turn: int
    active_seen_index: int | None
    active_entry: int
    active_species_id: str | None
    active_types: tuple[str, ...] | None
    active_hp_percent_range: tuple[int, int] | None
    energy_range: tuple[int, int] | None
    energy_basis: str
    seen_fast_moves: tuple[tuple[str, int], ...]
    seen_charged_moves: tuple[tuple[str, int], ...]
    proven_charged_move_ids: tuple[str, ...]
    possible_charged_move_ids: tuple[str, ...]
    unseen_charged_moves_possible: bool
    switch_remaining_range: tuple[int, int]
    switch_status: str
    known_member_ids: tuple[str, ...]
    known_alive_bench_indexes: tuple[int, ...]
    known_fainted_indexes: tuple[int, ...]
    unseen_backline_count: int
    opponent_catch: str
    unknown_not_invented: tuple[str, ...] = UNKNOWN_NOT_INVENTED

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version != BELIEF_SCHEMA_VERSION:
            raise ValueError('Unsupported opponent belief version')
        if type(self.history_schema_version) is not int or self.history_schema_version != 1:
            raise ValueError('Opponent belief requires public history version 1')
        if self.switch_status not in {'unlocked', 'locked', 'uncertain'}:
            raise ValueError('Unknown switch status')
        if self.opponent_catch not in {'impossible', 'uncertain', 'available'}:
            raise ValueError('Unknown opponent catch status')
        if self.unseen_charged_moves_possible is not True or self.unknown_not_invented != UNKNOWN_NOT_INVENTED:
            raise ValueError('Unseen moves and blocked human quantities stay unknown')
        if type(self.unseen_backline_count) is not int or self.unseen_backline_count < 0:
            raise ValueError('Unseen backline count must be a nonnegative integer')


@dataclass(frozen=True)
class ScoredAction:
    kind: str
    move_id: str | None
    switch_to: int | None
    threat_response: int
    plan_value: float
    reason: str

    def __post_init__(self):
        if self.kind not in {'throw', 'wait', 'farm', 'catch', 'pivot'}:
            raise ValueError('Unknown belief action')
        if type(self.threat_response) is not int or not isfinite(self.plan_value):
            raise ValueError('Belief scores must be finite')


@dataclass(frozen=True)
class BeliefDecision:
    schema_version: int
    belief: OpponentBelief
    response_regime: str
    legal_actions: tuple[ScoredAction, ...]
    chosen: ScoredAction
    already_delayed: bool

    def __post_init__(self):
        if self.schema_version != BELIEF_SCHEMA_VERSION or self.response_regime not in {
                'proven_charge', 'available_catch', 'no_positive_threat'}:
            raise ValueError('Unsupported belief decision')
        if not self.legal_actions or self.chosen not in self.legal_actions:
            raise ValueError('Chosen belief action must be one of the legal actions')
        if type(self.already_delayed) is not bool:
            raise ValueError('already_delayed must be an explicit boolean')


def belief_from_public_snapshot(snapshot):
    """Pure function of one immutable public snapshot. Hidden state is not an input."""
    if not isinstance(snapshot, PublicSnapshot):
        raise TypeError('Opponent belief is derived only from a public snapshot')
    active = None if snapshot.active_seen_index is None else snapshot.members[snapshot.active_seen_index]
    energy = None if active is None else active.energy_range
    proven, possible = (), ()
    if active is not None:
        low, high = active.energy_range
        proven = tuple(sorted(move_id for move_id, cost in active.charged_move_costs if low >= cost))
        possible = tuple(sorted(move_id for move_id, cost in active.charged_move_costs if low < cost <= high))
    switch = snapshot.switch_remaining_range
    if switch == (0, 0):
        switch_status = 'unlocked'
    elif switch[0] > 0:
        switch_status = 'locked'
    else:
        switch_status = 'uncertain'
    candidates = catch_candidates(snapshot)
    if not candidates:
        catch = 'impossible'
    elif switch_status == 'unlocked':
        catch = 'available'
    else:
        catch = 'uncertain'
    known_alive = sum(not member.fainted for member in snapshot.members)
    return OpponentBelief(
        BELIEF_SCHEMA_VERSION, snapshot.schema_version, snapshot.turn, snapshot.active_seen_index,
        snapshot.active_entry, None if active is None else active.species_id,
        None if active is None else active.types,
        None if active is None else active.hp_percent_range, energy, snapshot.energy_basis,
        () if active is None else active.fast_move_gains,
        () if active is None else active.charged_move_costs, proven, possible, True, switch, switch_status,
        tuple(member.species_id for member in snapshot.members),
        tuple(member.seen_index for member in snapshot.members
              if not member.fainted and member.seen_index != snapshot.active_seen_index),
        tuple(member.seen_index for member in snapshot.members if member.fainted),
        snapshot.remaining_count - known_alive, catch)


def _clock(view):
    clock = view.own_switch_remaining
    if clock is None:
        return None
    if type(clock) is not int or clock < 0:
        raise ValueError('Own switch clock must be a nonnegative integer or unknown')
    return clock


def _quality(view, belief, move):
    member = view.own[view.active]
    if (view.opponent_shields or view.opponent_disguise_intact or not belief.active_types):
        return -float(move.energy_cost)
    return typed_power(member, move, belief.active_types) / move.energy_cost


def _matchup(view, belief, index):
    """Visible active typing and a fast type only after that fast was seen."""
    member = view.own[index]
    if not belief.active_types:
        return 0.0
    fast_type = view.opponent_fast_type if belief.seen_fast_moves else None
    incoming = type_effectiveness(fast_type, member.types) if fast_type is not None else 1.0
    return (typed_power(member, member.fast, belief.active_types) / member.fast.turns
            * member.hp / member.max_hp / incoming)


def _rank(action):
    return (-action.threat_response, -action.plan_value,
            0 if action.switch_to is None else 1,
            action.switch_to if action.switch_to is not None else -1,
            action.move_id or '', action.kind, action.reason)


def choose_belief_action(view, *, already_delayed=False):
    """Pick one legal action. Uncertain branches do not create a positive threat.

    A seen charged move is a proven threat only when the energy lower bound
    covers its observed cost. An opponent catch is positive only when the
    public cooldown is exactly unlocked and a known low-HP bench remains.
    One wait is allowed per caller-supplied delay flag. Equal move quality
    does not farm; that tie is a separate open question.
    """
    if not isinstance(view, PolicyView):
        raise TypeError('Belief actions require an observable policy view')
    if type(already_delayed) is not bool:
        raise ValueError('already_delayed must be an explicit boolean')
    if view.public_opponent is None:
        raise ValueError('Belief actions require the current public snapshot')
    belief = belief_from_public_snapshot(view.public_opponent)
    regime = ('proven_charge' if belief.proven_charged_move_ids else
              'available_catch' if belief.opponent_catch == 'available' else
              'no_positive_threat')
    member = view.own[view.active]
    ready = sorted((move for move in member.charged if move.energy_cost <= member.energy),
                   key=lambda move: (move.energy_cost, move.move_id))
    reachable = [move for move in member.charged
                 if member.energy < move.energy_cost <= ENERGY_CAP and member.fast.energy_gain > 0]
    best_ready = max(ready, key=lambda move: _quality(view, belief, move)) if ready else None
    bank = max(reachable, key=lambda move: _quality(view, belief, move)) if reachable else None
    farm_better = bank is not None and (
        best_ready is None or _quality(view, belief, bank) > _quality(view, belief, best_ready))
    can_spend_time = member.energy + member.fast.energy_gain < ENERGY_CAP and member.hp * 2 > member.max_hp
    clock = _clock(view)
    actions = [ScoredAction('farm', None, None, 0, 0.0, 'continue_fast')]
    for move in ready:
        if regime == 'proven_charge':
            threat, reason = 5, 'throw_answers_proven_charge'
        elif regime == 'available_catch':
            threat, reason = 1, 'throw_into_available_catch'
        else:
            threat, reason = 4, 'throw_ready'
        actions.append(ScoredAction('throw', move.move_id, None, threat,
                                    _quality(view, belief, move), reason))
    if can_spend_time and not already_delayed:
        if regime == 'available_catch' and ready:
            threat, reason = 5, 'wait_for_available_catch'
        else:
            threat, reason = 0, 'wait_without_positive_catch'
        actions.append(ScoredAction('wait', None, None, threat, 0.0, reason))
    if farm_better and can_spend_time:
        threat = 0 if regime == 'proven_charge' else 4 if regime == 'available_catch' else 5
        actions.append(ScoredAction('farm', bank.move_id, None, threat,
                                    _quality(view, belief, bank), 'bank_better_move'))
    if clock == 0:
        for index, bench in enumerate(view.own):
            if index == view.active or bench.hp <= 0:
                continue
            if _matchup(view, belief, index) > 1.5 * _matchup(view, belief, view.active):
                # No ready move on a clearly worse active matchup pivots before farming.
                if regime == 'no_positive_threat' and not ready:
                    threat = 6
                elif regime in {'proven_charge', 'available_catch'}:
                    threat = 3
                else:
                    threat = 0
                actions.append(ScoredAction('pivot', None, index, threat,
                                            _matchup(view, belief, index) - _matchup(view, belief, view.active),
                                            'pivot_matchup' if threat else 'pivot_while_move_ready'))
        sacs = [index for index, bench in enumerate(view.own)
                if index != view.active and bench.hp > 0 and bench.hp * 10 <= bench.max_hp]
        if sacs:
            slot = min(sacs, key=lambda index: (view.own[index].hp / view.own[index].max_hp, index))
            threat = 4 if regime == 'proven_charge' else 0
            actions.append(ScoredAction(
                'catch', None, slot, threat, 0.0,
                'catch_on_proven_charge' if threat else 'catch_without_proven_charge'))
    chosen = min(actions, key=_rank)
    return BeliefDecision(BELIEF_SCHEMA_VERSION, belief, regime, tuple(actions), chosen, already_delayed)
