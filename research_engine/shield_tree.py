"""Perfect-information equipment/state shield lookahead over the native 3v3 engine.

The queued attack is deliberately absent from ``solve``. Native battle replays
force a *single* shield commitment across every affordable equipped throw. Replay
prefixes preserve CMP, public history, RNG, fast progress, forms and clocks; no
second battle resolver or global transposition table is maintained here.
"""
from collections import Counter
from dataclasses import asdict, dataclass, replace
from math import isfinite
from hashlib import sha256

if __package__:
    from .battle_state_core import ordinary_damage, effect_probability, _effect_vectors
    from .public_counterplay import assess_public_counterplay_shield
else:
    from battle_state_core import ordinary_damage, effect_probability, _effect_vectors
    from public_counterplay import assess_public_counterplay_shield


@dataclass(frozen=True)
class ShieldTreeConfig:
    max_depth: int = 4
    thrower_model: str = 'experienced'
    epsilon: float = 0.0
    thrower_model_a: str | None = None
    thrower_model_b: str | None = None
    shield_error_rate_a: float = 0.0
    shield_error_rate_b: float = 0.0
    memo: bool = True
    memo_limit: int = 4096
    # Optional heuristic, disabled by default: save shields below this HP share.
    # It can discard a winning line, so every use is counted and reported.
    low_hp_prune_fraction: float = 0.0
    charge_lookahead_turns: int = 8

    def __post_init__(self):
        if type(self.max_depth) is not int or not 0 <= self.max_depth <= 4:
            raise ValueError('max_depth must be an integer in 0..4')
        if type(self.charge_lookahead_turns) is not int or not 1 <= self.charge_lookahead_turns <= 40:
            raise ValueError('charge_lookahead_turns must be an integer in 1..40')
        if self.thrower_model not in {'experienced', 'bait_heavy', 'nuke_heavy'}:
            raise ValueError('unknown thrower_model')
        for name in ('thrower_model_a', 'thrower_model_b'):
            if getattr(self, name) not in {None, 'experienced', 'bait_heavy', 'nuke_heavy'}:
                raise ValueError('unknown side thrower model')
        for name in ('epsilon', 'low_hp_prune_fraction', 'shield_error_rate_a', 'shield_error_rate_b'):
            value = getattr(self, name)
            if type(value) not in (int, float) or not isfinite(value) or not 0 <= value <= 1:
                raise ValueError(name + ' must be a finite fraction in 0..1')
        if type(self.memo) is not bool or type(self.memo_limit) is not int or self.memo_limit < 1:
            raise ValueError('memo must be boolean and memo_limit positive')


def _engine():
    if __package__:
        from . import ordinary_team_battle
    else:
        import ordinary_team_battle
    return ordinary_team_battle


def affordable(actor):
    engine = _engine()
    return tuple(engine._current_charge_move(actor, m) for m in actor.current.charged
                 if engine._current_charge_move(actor, m).energy_cost <= actor.current.combatant.energy)


def damage(actor, defender, move):
    if isinstance(defender.current.special_state, _engine().MimikyuState) and not defender.current.special_state.busted:
        return 1
    # Aegislash transforms before attacking in the native resolver.
    attack = actor.current.combatant
    state = actor.current.special_state
    stats = actor.current.aegislash_stats
    if stats is not None and state.form == 'shield':
        attack = replace(attack, attack=stats.blade_attack, defense=stats.blade_defense)
    return ordinary_damage(attack, defender.current.combatant, move,
                           mega_move_multiplier=actor.current.mega_move_multiplier if move.is_mega_move else None)


def closed_form(actor, defender):
    """Return (shield, case) or None for compare.

    A possible stage effect, special form, or a charge followed by one lethal
    opposing Fast Attack is conservatively a matchup flip. We deliberately do
    not declare longer races safe. Case 6 requires a pending native Fast Attack
    and no possible stage/form change that could stop its KO.
    """
    hp = defender.current.combatant.hp
    if hp <= 1:
        return False, 'case5'
    if not defender.shields:
        return False, 'no_shields'
    moves = affordable(actor)
    if not moves:
        raise ValueError('shield prompt requires an affordable equipped attack')
    lethal = any(damage(actor, defender, m) >= hp for m in moves)
    if len(defender.remaining) == 1 and lethal:
        return True, 'case4'
    if actor.current.special_state is not None or defender.current.special_state is not None:
        return None
    effects = any(effect_probability(m) > 0 and _effect_vectors(m) != ((0, 0), (0, 0)) for m in moves)
    if not lethal and not effects:
        if (defender.pending_fast and ordinary_damage(defender.current.combatant,
                actor.current.combatant, _engine()._fast(defender)) >= actor.current.combatant.hp):
            return False, 'case6'
        next_fast = ordinary_damage(actor.current.combatant, defender.current.combatant,
                                    _engine()._fast(actor))
        if all(damage(actor, defender, m) + next_fast < hp for m in moves):
            return False, 'case1'
    return None


def throw_weights(actor, defender, config):
    """Visible hypothetical weights, not fitted population probabilities.

    Strongest means immediate effective damage (energy cost and ID break ties).
    Every affordable equipped move retains weight. Experienced puts 70% extra
    mass on strongest, nuke-heavy 90%; bait-heavy 80% extra on cheapest.
    """
    moves = affordable(actor)
    if not moves:
        raise ValueError('no affordable throw')
    if config.thrower_model == 'bait_heavy':
        favored = min(moves, key=lambda m: (m.energy_cost, damage(actor, defender, m), m.move_id))
        extra = .8
    else:
        favored = max(moves, key=lambda m: (damage(actor, defender, m), m.energy_cost, m.move_id))
        extra = .7 if config.thrower_model == 'experienced' else .9
    return tuple((m, (1 - extra) / len(moves) + (extra if m == favored else 0)) for m in moves)


def terminal_metric(record):
    """Ordering: outcome, centered team PvPoke-style rating, each side's HP share.

    Caps are unresolved (neutral outcome), never fabricated wins. Rating uses
    damage dealt / total starting maximum HP and own remaining / maximum HP.
    The constant 500 is removed to make the vector antisymmetric for side B.
    """
    def fraction(side):
        return sum(m.combatant.hp for m in side.members) / sum(m.combatant.max_hp for m in side.members)
    a, b = fraction(record.a), fraction(record.b)
    win = (1 if record.winner == 'a' else -1 if record.winner == 'b' else 0)
    return win, 500 * (a - b), a, b


class _Prompt(Exception):
    def __init__(self, actor, defender, label, view, prefix, turn, catches=(), checkpoint=None):
        self.actor, self.defender, self.label = actor, defender, label
        self.view, self.prefix, self.turn = view, tuple(prefix), turn
        self.catches = tuple(catches)
        self.checkpoint = checkpoint


def _average(rows):
    return tuple(sum(weight * value[i] for weight, value in rows) for i in range(len(rows[0][1])))


class ShieldTree:
    """One real battle's replay driver; memo lifetime is one actual decision.

    The conservative memo key contains full immutable sides (including moves,
    stages, forms, fast progress and clocks), turn, depth AND replay prefix.
    The prefix pins RNG/public-history/delayed-input state. This trades hit rate
    for correctness when two superficially equal states have different history.
    """
    def __init__(self, replay, config, seed=0):
        self.replay, self.config, self.seed = replay, config, seed
        self.history = []
        self.actual, self.rollout = Counter(), Counter()
        self.memo = {}
        self.last_values = {}
        self.last_blended = None
        self.current_checkpoint = None
        self.replay_history = None

    def checkpoint(self, state):
        history = self.history if self.replay_history is None else self.replay_history
        self.current_checkpoint = (state, tuple(history))

    def choose_charges(self, baseline, choices, replay):
        """Compare simultaneous intentions against the other side's baseline.

        The continuation uses the native scheduler and depth-cap shield model.
        Both choices see the same checkpoint, before either intent is resolved.
        """
        selected = list(baseline)
        checkpoint = self.current_checkpoint
        for i, options in enumerate(choices):
            if not options:
                continue
            values = {}
            for move in (None, *options):
                intent = list(baseline)
                intent[i] = move
                values[move] = self.evaluate(self.history, self.config.max_depth, checkpoint,
                                             replay=lambda hook, state: replay(hook, state, tuple(intent)),
                                             charge_side=i)
            selected[i] = max(values, key=values.get)
            self.actual['charge_opportunities'] += 1
            self.actual['charge_branches'] += len(values)
        return tuple(selected)

    def _mistake(self, choice, defender, label, turn, index, counts):
        """Seeded wrong shield/call, independent of hidden queued move and RNG.

        Counterfactuals share the draw at the same prompt index. HP1 and no
        shields remain physical closed cases. Failed catches become a call.
        """
        rate = getattr(self.config, 'shield_error_rate_' + label)
        if not rate or not defender.shields or defender.current.combatant.hp <= 1:
            return choice
        key = repr((self.seed, label, turn, index, 'shield_error')).encode()
        draw = int.from_bytes(sha256(key).digest()[:8], 'big') / 2**64
        if draw >= rate:
            return choice
        counts['shield_errors'] += 1
        return (not choice[0], None) if choice[1] is None else (False, None)

    def _fallback(self, defender, view, counts):
        counts['cap_fallback'] += 1
        if view is None:
            raise ValueError('outcome_tree depth fallback needs public counterplay view')
        return bool(defender.shields) and assess_public_counterplay_shield(view).shield

    def _closed(self, actor, defender, counts, catches=()):
        result = closed_form(actor, defender)
        if result is not None and catches:
            result = None
        if result is not None:
            counts['closed_form'] += 1
            counts[result[1]] += 1
        return result

    def decide(self, actor, defender, incoming, label, turn, view, catches=()):
        result = self._closed(actor, defender, self.actual, catches)
        catch = None
        if result is not None:
            shield = result[0]
        elif self.config.max_depth == 0:
            shield = self._fallback(defender, view, self.actual)
        else:
            self.actual['tree'] += 1
            self.memo.clear()
            prompt = _Prompt(actor, defender, label, view, self.history, turn, catches, self.current_checkpoint)
            (shield, catch), _ = self.solve(prompt, 0)
        if result is not None or self.config.max_depth == 0:
            shield, catch = self._mistake((shield, catch), defender, label, turn,
                                          len(self.history), self.actual)
        # Only AFTER solving do we retain the real hidden move to reproduce past
        # observations. It is never used in evaluating the current commitment.
        self.replay_history = None
        self.history.append((incoming, shield, catch))
        return incoming, shield, catch

    def evaluate(self, prefix, depth, checkpoint=None, *, replay=None, charge_side=None):
        state, earlier = checkpoint if checkpoint is not None else (None, ())
        history = list(earlier)
        previous_history, previous_checkpoint = self.replay_history, self.current_checkpoint
        self.replay_history = history

        def hook(actor, defender, incoming, label, turn, view, catches=()):
            index = len(history)
            if index < len(prefix):
                move, shield, catch = prefix[index]
                history.append((move, shield, catch))
                return move, shield, catch
            result = self._closed(actor, defender, self.rollout, catches)
            if result is not None:
                shield = result[0]
            elif depth >= self.config.max_depth:
                shield = self._fallback(defender, view, self.rollout)
            else:
                raise _Prompt(actor, defender, label, view, history, turn, catches, self.current_checkpoint)
            shield, catch = self._mistake((shield, None), defender, label, turn,
                                          len(history), self.rollout)
            history.append((incoming, shield, catch))
            return incoming, shield, catch

        self.rollout['replays'] += 1
        try:
            simulate = replay or self.replay
            record = simulate(hook, state) if state is not None else simulate(hook)
        except _Prompt as prompt:
            return self.solve(prompt, depth)[1]
        finally:
            self.replay_history, self.current_checkpoint = previous_history, previous_checkpoint
        self.rollout['terminal_' + record.reason] += 1
        metric = terminal_metric(record)
        if charge_side is None:
            return metric
        own, other = (record.a, record.b) if charge_side == 0 else (record.b, record.a)
        sign = 1 if charge_side == 0 else -1
        energy = lambda side: sum(m.combatant.energy for m in side.members if m.combatant.hp)
        # On equal outcomes and HP prefer retaining shields and energy.
        return (metric[0] * sign, metric[1] * sign,
                own.shields - other.shields, energy(own) - energy(other))

    def solve(self, prompt, depth):
        key = repr((prompt.actor, prompt.defender, prompt.label, prompt.turn, prompt.prefix, prompt.catches, depth))
        if self.config.memo and key in self.memo:
            self.rollout['memo_hits'] += 1
            return self.memo[key]
        self.rollout['tree'] += 1
        closed = closed_form(prompt.actor, prompt.defender)
        choices = [(closed[0], None)] if closed is not None else [(False, None)]
        if closed is None and prompt.defender.shields:
            choices.append((True, None))
        choices.extend((False, target) for target in prompt.catches)
        hp = prompt.defender.current.combatant
        if hp.hp / hp.max_hp <= self.config.low_hp_prune_fraction:
            choices = [choice for choice in choices if not choice[0]]
            self.rollout['low_hp_heuristic_prunes'] += 1
        values = {}
        # The thrower is the opponent of the prompted defender; resolve its
        # side-specific model once and use it for every candidate commitment.
        weights = throw_weights(prompt.actor, prompt.defender, replace(
            self.config, thrower_model=(self.config.thrower_model_b if prompt.label == 'a'
                                       else self.config.thrower_model_a) or self.config.thrower_model))
        for choice in choices:
            shield, catch = choice
            values[choice] = _average([
                (weight, (self.evaluate(prompt.prefix + ((move, shield, catch),), depth + 1, prompt.checkpoint)
                          if prompt.checkpoint is not None else
                          self.evaluate(prompt.prefix + ((move, shield, catch),), depth + 1)))
                for move, weight in weights])
        # Terminal-identical expected metrics need no duplicate candidate in
        # selection. This is post-evaluation pruning, not unproved dominance.
        unique = {}
        for choice, value in values.items():
            if value in unique:
                self.rollout['identical_metric_prunes'] += 1
            else:
                unique[value] = choice
        choices = list(unique.values())
        def perspective(value):
            return ((value[0], value[1], value[2]) if prompt.label == 'a' else
                    (-value[0], -value[1], value[3]))
        best = max(choices, key=lambda choice: perspective(values[choice]))
        best = self._mistake(best, prompt.defender, prompt.label, prompt.turn,
                             len(prompt.prefix), self.actual if depth == 0 else self.rollout)
        # An error may shield a closed-form chip; evaluate that explicit wrong
        # commitment as well, rather than assigning it the correct choice value.
        if best not in values:
            values[best] = _average([(weight, self.evaluate(
                prompt.prefix + ((move, *best),), depth + 1, prompt.checkpoint))
                for move, weight in weights])
        others = [v for s, v in values.items() if s != best]
        value = (_average([(1 - self.config.epsilon, values[best]),
                           (self.config.epsilon, _average([(1 / len(others), v) for v in others]))]) if others else values[best])
        result = best, value
        if depth == 0:
            self.last_values = {str(k): v for k, v in values.items()}
            self.last_blended = value
        if self.config.memo and len(self.memo) < self.config.memo_limit:
            self.memo[key] = result
        return result

    def report(self):
        return {'configuration': asdict(self.config), 'actual': dict(self.actual),
                'rollout': dict(self.rollout), 'last_expected_metrics': self.last_values,
                'last_blended_selected_metric': self.last_blended,
                'assumptions': ['perfect_information_equipment_and_state',
                                'queued_throw_hidden_weighted_affordable_equipment',
                                'deterministic_native_policy_continuations',
                                'epsilon_blends_values_actual_choice_is_deterministic',
                                'seeded_shield_errors_uncalibrated_both_sides',
                                'catch_only_native_precharge_ready_fast_idle_stay_policy_boundary',
                                'catch_conditional_on_throw_boundary_oracle_timing_approximation']}
