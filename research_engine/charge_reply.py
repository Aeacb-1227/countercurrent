"""State-based Fast Attack and Charged Attack replies for the shared planner.

The ordinary/no-bait race heuristics are adapted from PvPoke a8c8179,
``src/js/battle/actions/ActionLogic.js`` and ``src/js/pokemon/Pokemon.js``.
PvPoke copyright (c) 2019 pvpoke, MIT (third_party/PVPOKE_LICENSE.txt).
Actual damage, priority, shields and turn transitions belong to the engines.
"""
from dataclasses import dataclass
from math import inf

if __package__:
    from .battle_state_core import ENERGY_CAP
else:
    from battle_state_core import ENERGY_CAP


PVPOKE_STYLE_REPLY = "pvpoke_style_reply"


@dataclass(frozen=True, slots=True)
class ReplyMove:
    move: object
    cost: int
    damage: tuple[int, ...]
    base_damage: int
    self_attack: int
    self_defense: int
    target_attack: int
    target_defense: int
    chance: float

    @property
    def debuffing(self):
        return self.chance >= .5 and (self.self_attack < 0 or self.self_defense < 0)

    @property
    def buffing(self):
        return self.chance == 1 and any((self.self_attack > 0, self.self_defense > 0,
                                         self.target_attack, self.target_defense))

    @property
    def pressure(self):
        boost = max(self.self_attack, -self.target_defense, 0)
        return self.base_damage / self.cost * (1 + 20 * boost * self.chance / self.cost)

    @property
    def projected_attack(self):
        return self.self_attack - self.target_defense if self.chance == 1 else 0


@dataclass(frozen=True, slots=True)
class ReplyOffense:
    attack: float
    max_hp: int
    fast_turns: int
    fast_gain: int
    fast_damage: tuple[int, ...]
    base_fast_damage: int
    moves: tuple[ReplyMove, ...]


@dataclass(frozen=True, slots=True)
class ReplySide:
    offense: ReplyOffense
    hp: int
    energy: int
    pending: int
    shields: int


def _ordered_charge_moves(moves):
    ordered = sorted(moves, key=lambda move: move.cost)
    for index in range(1, len(ordered)):
        first, alternative = ordered[0], ordered[index]
        difference = alternative.cost - first.cost
        if alternative.debuffing:
            continue
        if (difference == 0 and (alternative.chance or alternative.base_damage > first.base_damage)
                or difference <= 10 and first.debuffing and (first.self_attack < 0 or first.cost > 50)
                or difference <= 10 and alternative.buffing and first.pressure - alternative.pressure < .3
                or difference <= 5 and alternative.buffing):
            ordered.append(ordered.pop(0))
    return ordered


def _turns_to_live(side, foe, replies):
    """Project the queued Fast Attack and affordable replies during one fast."""
    ours, theirs = side.offense, foe.offense
    fast = theirs.fast_damage[4]
    cmp = ours.attack >= theirs.attack
    cmp_delay = int(ours.attack > theirs.attack and theirs.fast_turns % ours.fast_turns == 0)
    cheapest = min((move.cost for move in replies), default=inf)
    initial = ((side.hp - fast, min(ENERGY_CAP, foe.energy + theirs.fast_gain))
               if foe.pending else (side.hp, foe.energy))
    pending = [(*initial, foe.pending, side.shields)]
    seen = set()
    earliest = inf
    while pending:
        state = pending.pop()
        if state in seen:
            continue
        seen.add(state)
        hp, energy, turn, shields = state
        if hp > fast and turn > ours.fast_turns + (not cmp):
            continue
        if shields:
            if energy >= cheapest:
                pending.append((hp - 1, energy - cheapest, turn + 1, shields - 1))
        else:
            for move in replies:
                if energy < move.cost:
                    continue
                damage = move.damage[4]
                if damage >= hp:
                    # ActionLogic.js:104–110 applies its CMP allowance to
                    # the running estimate. The battle resolves actual CMP.
                    earliest = min(earliest, turn) + cmp_delay
                    break
                pending.append((hp - damage, energy - move.cost, turn + 1, shields))
        if hp <= fast:
            earliest = min(earliest, turn + theirs.fast_turns)
            break
        pending.append((hp - fast, min(ENERGY_CAP, energy + theirs.fast_gain), turn + theirs.fast_turns, shields))

    if side.hp <= theirs.base_fast_damage * 2 and theirs.fast_turns == 1:
        earliest -= 1
    if side.hp <= theirs.base_fast_damage:
        if foe.pending and theirs.fast_turns > 1:
            earliest = foe.pending - (foe.hp > ours.base_fast_damage)
        elif not foe.pending and theirs.fast_turns <= ours.fast_turns + 1 and foe.hp > ours.base_fast_damage:
            earliest -= 1
    return earliest


def _race(offense, energy, hp, shields, moves):
    """Estimate the outgoing race, considering fast-only finishes and later charges."""
    # States carry the turn, HP, energy, shields and relative Attack stage.
    pending = [(0, hp, energy, shields, 0, ())]
    seen = set()
    for _ in range(500):
        if not pending:
            break
        turn, hp, energy, shields, stage, path = pending.pop(0)
        if hp <= 0:
            return path
        stage = min(4, max(-4, stage))
        key = (hp, energy, shields, stage)
        if key in seen:
            continue
        seen.add(key)
        fast = offense.fast_damage[stage + 4]

        def insert(at, new_hp, new_energy, new_shields, new_stage, new_path, *, waiting=False):
            index = 0
            for index, (earlier, old_hp, old_energy, old_shields, old_stage, _) in enumerate(pending):
                if earlier > at or waiting and earlier == at:
                    break
                if (old_hp <= new_hp and old_energy >= new_energy and old_stage >= new_stage
                        and old_shields <= new_shields):
                    return
            else:
                index = len(pending)
            pending.insert(index, (at, new_hp, new_energy, new_shields, new_stage, new_path))

        nfast = -(-hp // fast)
        insert(turn + nfast * offense.fast_turns, 0, min(ENERGY_CAP, energy + nfast * offense.fast_gain),
               shields, stage, path)
        for move in moves:
            needed = max(0, -(-(move.cost - energy) // offense.fast_gain))
            damage = 1 if shields else move.damage[stage + 4]
            charged_energy = min(ENERGY_CAP, energy + needed * offense.fast_gain)
            insert(turn + needed * offense.fast_turns + 1, hp - damage - needed * fast,
                   charged_energy - move.cost, max(0, shields - 1),
                   stage + move.projected_attack, (*path, move), waiting=bool(needed))
    return ()


def choose_reply(side, foe):
    """Choose a reply independently of the candidate's hidden current intent."""
    offense, other = side.offense, foe.offense
    moves = _ordered_charge_moves(tuple(move for move in offense.moves if move.cost <= ENERGY_CAP))
    ready = [move for move in moves if move.cost <= side.energy]
    if not ready:
        return None
    replies = _ordered_charge_moves(other.moves)
    earliest = _turns_to_live(side, foe, replies)
    wins_cmp = offense.attack >= other.attack
    if earliest < offense.fast_turns or earliest == offense.fast_turns and (
            not wins_cmp or side.hp <= other.base_fast_damage):
        # In an imminent knockout, deal damage while the button is available.
        best = max(reversed(ready), key=lambda move: move.damage[4] * (
            2 if wins_cmp and offense.attack != other.attack and side.energy >= 2 * move.cost else 1))
        return best.move

    if not foe.shields and foe.hp > offense.base_fast_damage:
        for move in ready:
            if not move.debuffing and move.damage[4] >= foe.hp:
                return move.move

    first = moves[0]
    best = first
    for move in moves[1:]:
        difference = move.pressure - best.pressure
        if difference > (.3 if best.buffing else .03):
            best = move
    cycle_damage = best.damage[4] + offense.fast_damage[4] * (-(-best.cost // offense.fast_gain))
    threshold = 1.1 if best.debuffing and best.cost > first.cost and best.pressure < 2 * first.pressure else 2
    if foe.hp > cycle_damage * threshold:
        selected = best
        if best.debuffing:
            for move in moves:
                if not move.debuffing and selected.pressure < 2 * move.pressure:
                    selected = move
        if (selected.debuffing and side.energy + offense.fast_gain <= ENERGY_CAP
                or side.energy < selected.cost):
            return None
        return selected.move

    path = _race(offense, side.energy, foe.hp, foe.shields, moves)
    if path:
        selected = max(path, key=lambda move: move.damage[4])
    else:
        selected = next((move for move in reversed(offense.moves) if move.chance >= .5 and not move.debuffing), None)
        if selected is None:
            return None

    if (not foe.shields and selected.debuffing and selected.cost > 50
            and side.hp > offense.max_hp / 2 and selected.base_damage < .8 * foe.hp):
        selected = first
    if (first.pressure > selected.pressure and (first.cost == selected.cost and not first.debuffing
            or selected.debuffing and not first.debuffing and first.cost <= selected.cost + 10
            or first.buffing and first.cost <= selected.cost + 5
            or foe.shields and not first.debuffing and first.cost <= selected.cost)):
        selected = first
    if not foe.shields and selected.debuffing:
        selected = next((move for move in reversed(moves[1:])
                         if not move.debuffing and move.pressure > selected.pressure), selected)
    if selected.debuffing:
        if not side.shields and side.energy < ENERGY_CAP and replies:
            best_reply = max(replies, key=lambda move: move.pressure)
            if foe.energy >= best_reply.cost and not first.buffing:
                return None
        if (side.energy < ENERGY_CAP // selected.cost * selected.cost
                and (foe.hp > selected.damage[4] or foe.shields)
                and (side.hp > other.base_fast_damage * 2 or other.fast_turns - offense.fast_turns > 1)):
            return None
    return selected.move if side.energy >= selected.cost else None
