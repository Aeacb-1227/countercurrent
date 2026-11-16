"""One-vs-one shield duel used by the exhaustive search.

Damage, energy, typing, stat stages, and source move turn counts come from the
same functions as the ordinary battle engine, which read the pinned Game
Master. The choices below are a model, not a recording of human play:

* Shield choices use publicly possible charged moves and the scenario's known
  energy, without reading the queued move. An affordable possible KO is
  shielded; otherwise the throw is called. Missing move knowledge is labeled
  and conservatively shielded. `data/meta` and `data/battle_logs` do not record
  shield presses, so this rule is a model, not a human shield probability.
* ``greedy`` throws as soon as any charged move is ready. With no shields it
  picks the ready move with the most damage. With shields it baits only when
  a lethal higher-energy move is ready. It never waits for a second move, and
  it does not read the classification. This is the older policy.
* ``bank`` reads bait, nuke, coverage, and debuff from
  ``classification_build.charged_move_roles`` (the same formulas as the
  moveset table). It baits when the opponent still has shields, banks toward
  the nuke, coverage, or debuff move when that move is reachable, throws the
  nuke when shields are down or the hit would not be shielded, skips a move
  that only overkills, farms a fast-move knockout, and does not farm into a
  Charged Attack the opponent would win on CMP.
* A stat change listed at 100% always happens. A lower chance moves the stage
  by chance times the printed stages (an expected-value model, not a coin flip).
* Higher Attack throws first. Niantic resolves an exact Attack tie randomly.
  By default every tie evaluates both orders with equal probability; reported
  ratings and numeric state summaries are expected values. Physical outcomes
  remain separate for continuation. An explicit cmp_seed selects one sampled
  branch for a reproducible sensitivity run.
* The duel stops at 360 turns if nobody has fainted. That cap is only here so
  a search can finish. It is not the match clock.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from math import ceil, floor
from random import Random

from research_engine.battle_state_core import (
    ENERGY_CAP, Move, _effect_vectors, type_effectiveness,
)
from research_engine.gamemaster_settings import BUFF_DIVISOR
from research_engine.elapsed_clock import AnimationSwitchClock, AnimationTime, AnimationTimingModel, PVP_TURN_MS, animation_timing_report
from research_engine.special_mechanics_state import MiniorFormStats, MiniorHandler, MiniorState
from research_engine.pinned_pvpoke_scalars import (
    DAMAGE_WINDOW, PVP_BONUS, SHADOW_ATTACK, SHADOW_DEFENSE, STAB,
)

TURN_CAP = 360
FORM_ENTRIES = frozenset({"cramorant", "minior_core"})
_EFF: dict[tuple, float] = {}


def timing_disclosure() -> dict:
    return animation_timing_report()


def stage_factor(stage: float) -> float:
    """Game Master buff divisor, extended to fractional stages for the chance model."""
    divisor = float(BUFF_DIVISOR)
    stage = max(-divisor, min(divisor, float(stage)))
    if stage >= 0:
        return (divisor + stage) / divisor
    return divisor / (divisor - stage)


def effectiveness(attack_type: str, defender_types: tuple[str, ...]) -> float:
    key = (attack_type, defender_types)
    value = _EFF.get(key)
    if value is None:
        value = type_effectiveness(attack_type, defender_types)
        _EFF[key] = value
    return value


def hit_damage(power: float, stab: float, attack: float, defense: float,
               eff: float, attack_stage: int, defense_stage: int,
               shadow_attack: float, shadow_defense: float) -> int:
    raw = (
        power * stab
        * ((attack * shadow_attack * stage_factor(attack_stage))
           / (defense * shadow_defense * stage_factor(defense_stage)))
        * eff * DAMAGE_WINDOW * PVP_BONUS
    )
    return floor(raw) + 1


@dataclass(frozen=True)
class ChargeSpec:
    move_id: str
    power: float
    energy: int
    turns: int
    stab: float
    move_type: str
    self_attack: int
    self_defense: int
    opp_attack: int
    opp_defense: int
    chance: float


@dataclass(frozen=True)
class Fighter:
    species_id: str
    types: tuple[str, ...]
    attack: float
    defense: float
    hp: int
    shadow: bool
    fast_power: float
    fast_gain: int
    fast_turns: int
    fast_stab: float
    fast_type: str
    charges: tuple[ChargeSpec, ...]
    turns_to_first_charge: int
    public_charges: tuple[ChargeSpec, ...] | None = None
    minior_stats: MiniorFormStats | None = None

    @property
    def shadow_attack(self) -> float:
        return SHADOW_ATTACK if self.shadow else 1.0

    @property
    def shadow_defense(self) -> float:
        return SHADOW_DEFENSE if self.shadow else 1.0


def charge_spec(move: Move, species_types) -> ChargeSpec:
    self_vec, opp_vec = _effect_vectors(move)
    return ChargeSpec(
        move.move_id, float(move.power), move.energy_cost, move.turns,
        STAB if move.move_type in species_types else 1.0, move.move_type,
        self_vec[0], self_vec[1], opp_vec[0], opp_vec[1], move.buff_apply_chance,
    )


def make_fighter(species_id: str, types, attack: float, defense: float, hp: int,
                 shadow: bool, fast: Move, charged: tuple[Move, ...], *,
                 public_charged: tuple[Move, ...] | None = None,
                 minior_stats: MiniorFormStats | None = None) -> Fighter:
    if species_id == "minior_core" and minior_stats is None:
        raise ValueError("Minior requires both core and meteor stat lines")
    charges = tuple(charge_spec(move, types) for move in charged)
    public = None if public_charged is None else tuple(charge_spec(move, types) for move in public_charged)
    if public is not None and any(move not in public for move in charges):
        raise ValueError("public move options conflict with equipped charges")
    if public_charged is not None and any(move.damage_method for move in public_charged):
        raise ValueError("public damage bounds require supported charged moves")
    cheapest = min(move.energy_cost for move in charged)
    turns = -(-cheapest // fast.energy_gain) * fast.turns if fast.energy_gain else TURN_CAP
    return Fighter(
        species_id, tuple(types), float(attack), float(defense), int(hp), bool(shadow),
        float(fast.power), fast.energy_gain, fast.turns,
        STAB if fast.move_type in types else 1.0, fast.move_type,
        charges,
        int(turns),
        public,
        minior_stats,
    )


@dataclass(frozen=True)
class DuelResult:
    """Numeric fields are expectations when CMP branches differ.

    Never resume an averaged state: iterate ``outcomes`` for physical states.
    Branch-dependent traces/clocks are retained in those outcomes, not chosen
    arbitrarily for the summary. A mixed winner is None; use win_probability_a.
    """
    winner: str | None
    rating: float
    turns: float
    hp_a: float
    hp_b: float
    reason: str
    effect_model: str
    cmp_ties: float = 0
    charged_throws_a: tuple[str, ...] = ()
    charged_throws_b: tuple[str, ...] = ()
    energy_a: float = 0
    energy_b: float = 0
    shields_left_a: float = 0
    shields_left_b: float = 0
    stages_a: tuple[float, float] = (0.0, 0.0)
    stages_b: tuple[float, float] = (0.0, 0.0)
    form_a: str = ""
    form_b: str = ""
    shield_knowledge_a: str = "unknown_moves_conservative_shield"
    shield_knowledge_b: str = "unknown_moves_conservative_shield"
    timing: dict = field(default_factory=timing_disclosure)
    switch_clock_a: AnimationSwitchClock | None = AnimationSwitchClock()
    switch_clock_b: AnimationSwitchClock | None = AnimationSwitchClock()
    deferred_fast_events: tuple[dict, ...] = ()
    cmp_seed: int | str | None = None
    cmp_tie_winners: tuple[str, ...] = ()
    cmp_tie_handling: str = "expected_value"
    cmp_branches: tuple[dict, ...] = ()
    cmp_outcomes: tuple[tuple[float, DuelResult], ...] = ()

    @property
    def outcomes(self):
        return self.cmp_outcomes or ((1.0, self),)

    @property
    def win_probability_a(self):
        return sum(p for p, result in self.outcomes if result.winner == "a")


def fight_three(order_a, order_b, shields_a: int, shields_b: int, *, policy: str = "bank",
                turn_cap: int = TURN_CAP, animation_timing_model: AnimationTimingModel | None = None,
                cmp_seed: int | str | None = None) -> dict:
    """Forced faint sequence (no voluntary switches). Shared shields carry. A survivor keeps HP, energy, and stages.

    The next Pokémon enters at full HP, empty energy, and zero stages. This is
    the bank-policy duel repeated until a team is out. It is not the full
    switch-clock team battle. Default CMP expectations continue every physical
    outcome separately, then average team results. cmp_seed explicitly selects
    one sampled branch and is forwarded to each duel. Pairings disclose ties.
    """
    if len(order_a) != 3 or len(order_b) != 3:
        raise ValueError("each side needs three fighters")
    state_a = [{"hp": mon.hp, "energy": 0, "stages": (0.0, 0.0), "form": ""} for mon in order_a]
    state_b = [{"hp": mon.hp, "energy": 0, "stages": (0.0, 0.0), "form": ""} for mon in order_b]
    frontier = [(1.0, (state_a, state_b, 0, 0, shields_a, shields_b, AnimationTime()))]
    finished, tied_pairings = [], []
    for pairing_number in range(6):
        following = []
        for probability, state in frontier:
            states_a, states_b, ia, ib, left_a, left_b, elapsed = state
            result = duel(
                order_a[ia], order_b[ib], left_a, left_b, turn_cap=turn_cap, policy=policy,
                start_hp_a=states_a[ia]["hp"], start_hp_b=states_b[ib]["hp"],
                start_energy_a=states_a[ia]["energy"], start_energy_b=states_b[ib]["energy"],
                start_stages_a=states_a[ia]["stages"], start_stages_b=states_b[ib]["stages"],
                start_form_a=states_a[ia]["form"], start_form_b=states_b[ib]["form"],
                animation_timing_model=animation_timing_model, cmp_seed=cmp_seed,
            )
            if result.cmp_ties:
                tied_pairings.append({
                    "pairing": pairing_number + 1, "slots": [ia, ib],
                    "species": [order_a[ia].species_id, order_b[ib].species_id],
                    "reach_probability": probability,
                    "entry_state": {"a": states_a[ia], "b": states_b[ib],
                                    "shields_a": left_a, "shields_b": left_b},
                    "ties": result.cmp_branches, "sampled_winners": result.cmp_tie_winners,
                    "outcomes": _outcome_rows(result.outcomes),
                })
            for branch_probability, physical in result.outcomes:
                next_a, next_b = list(states_a), list(states_b)
                next_a[ia] = {"hp": physical.hp_a, "energy": physical.energy_a,
                              "stages": physical.stages_a, "form": physical.form_a}
                next_b[ib] = {"hp": physical.hp_b, "energy": physical.energy_b,
                              "stages": physical.stages_b, "form": physical.form_b}
                next_ia, next_ib = ia + (physical.hp_a <= 0), ib + (physical.hp_b <= 0)
                next_state = (next_a, next_b, next_ia, next_ib,
                              physical.shields_left_a, physical.shields_left_b,
                              elapsed.plus(physical.switch_clock_a.elapsed))
                weighted = (probability * branch_probability, next_state)
                if (next_ia == 3 or next_ib == 3 or pairing_number == 5
                        or (physical.hp_a > 0 and physical.hp_b > 0)):
                    finished.append(weighted)
                else:
                    following.append(weighted)
        frontier = _merge_outcomes(following)
        if not frontier:
            break
    outcomes = [(p, _team_finish(order_a, order_b, state, animation_timing_model))
                for p, state in _merge_outcomes(finished)]
    result = dict(outcomes[0][1])
    for name in ("rating", "won", "lead_fainted", "comeback", "our_alive", "opp_alive"):
        values = [row[name] for _, row in outcomes]
        result[name] = (values[0] if all(value == values[0] for value in values)
                        else sum(p * row[name] for p, row in outcomes))
    result["timing"] = _expected_timing([(p, row["timing"]) for p, row in outcomes])
    result.update(cmp_tie_handling="expected_value" if cmp_seed is None else "seeded_single_branch",
                  cmp_seed=cmp_seed, cmp_pairings=tied_pairings,
                  cmp_outcomes=[{"probability": p, "result": row} for p, row in outcomes])
    return result


def _team_finish(order_a, order_b, state, animation_timing_model):
    state_a, state_b, _ia, _ib, _left_a, _left_b, elapsed = state
    our_max = sum(mon.hp for mon in order_a)
    opp_max = sum(mon.hp for mon in order_b)
    our_hp = sum(max(0, row["hp"]) for row in state_a)
    opp_hp = sum(max(0, row["hp"]) for row in state_b)
    our_alive = sum(row["hp"] > 0 for row in state_a)
    opp_alive = sum(row["hp"] > 0 for row in state_b)
    if our_alive > 0 and opp_alive == 0:
        rating = 500.0 + 500.0 * (our_hp / our_max)
        won = True
    elif opp_alive > 0 and our_alive == 0:
        rating = 500.0 - 500.0 * (opp_hp / opp_max)
        won = False
    else:
        rating = 500.0 + 250.0 * ((our_hp / our_max) - (opp_hp / opp_max))
        won = our_hp / our_max > opp_hp / opp_max
    return {
        "rating": rating,
        "won": won,
        "lead_fainted": state_a[0]["hp"] <= 0,
        "comeback": state_a[0]["hp"] <= 0 and won,
        "our_alive": our_alive,
        "opp_alive": opp_alive,
        "timing": animation_timing_report(elapsed, animation_timing_model or AnimationTimingModel()),
        "shield_knowledge_a": ("source_possible_affordable_moves"
                               if all(mon.public_charges is not None for mon in order_b)
                               else "unknown_moves_conservative_shield"),
        "shield_knowledge_b": ("source_possible_affordable_moves"
                               if all(mon.public_charges is not None for mon in order_a)
                               else "unknown_moves_conservative_shield"),
    }


def battle_rating(hp_a: int, max_a: int, hp_b: int, max_b: int, winner: str | None) -> float:
    """0 to 1000 from side A's point of view. 500 is an even finish.

    This is a summary of one duel, not a chance of winning on the ladder.
    """
    if winner == "a":
        return 500.0 + 500.0 * (hp_a / max_a)
    if winner == "b":
        return 500.0 - 500.0 * (hp_b / max_b)
    left = hp_a / max_a
    right = hp_b / max_b
    return 500.0 + 250.0 * (left - right)


def _clamp(stage: float) -> float:
    return max(-4.0, min(4.0, float(stage)))


def cmp_attacker_first(attack_a: float, attack_b: float, rng: Random) -> tuple[bool, bool]:
    """Higher Attack goes first. The second value is true on an exact tie.

    Niantic resolves an exact Attack tie randomly. This helper draws an
    explicit single branch; duel() averages both orders unless cmp_seed is set.
    """
    if attack_a > attack_b:
        return True, False
    if attack_b > attack_a:
        return False, False
    return rng.randrange(2) == 0, True


def should_shield(damage: int, hp: int, shields: int) -> bool:
    """Shield a possible lethal bound, independent of the private queued move.

    Battle logs and meta tables in this repo do not record shield presses, so
    this is a model. The caller supplies the largest publicly possible hit
    affordable at the known energy. It is not a measured human shield rate.
    """
    if shields <= 0 or hp <= 0 or damage <= 1:
        return False
    return damage >= hp


def _move_damage(actor, move, attack_stage, opponent, opp_def_stage) -> int:
    return hit_damage(
        move.power, move.stab, actor.attack, opponent.defense,
        effectiveness(move.move_type, opponent.types),
        attack_stage, opp_def_stage, actor.shadow_attack, opponent.shadow_defense,
    )


def _public_shield(actor, energy, attack_stage, opponent, opp_hp, opp_def_stage, shields):
    if actor.public_charges is None:
        return shields > 0 and opp_hp > 0
    damage = max((
        _move_damage(actor, move, attack_stage, opponent, opp_def_stage)
        for move in actor.public_charges if move.energy <= energy
    ), default=0)
    return should_shield(damage, opp_hp, shields)


POLICIES = ("greedy", "bank")


def _fast_hit(attacker, defender, attack_stage, defense_stage) -> int:
    return hit_damage(
        attacker.fast_power, attacker.fast_stab, attacker.attack, defender.defense,
        effectiveness(attacker.fast_type, defender.types),
        attack_stage, defense_stage, attacker.shadow_attack, defender.shadow_defense,
    )


def _ready_scored(actor, energy, attack_stage, opponent, opp_def_stage):
    scored = []
    for move in actor.charges:
        damage = _move_damage(actor, move, attack_stage, opponent, opp_def_stage)
        scored.append((move, damage, move.energy <= energy))
    return scored


def _choose(actor, energy, attack_stage, opponent, opp_hp, opp_def_stage, shields_left):
    ready = [move for move in actor.charges if move.energy <= energy]
    if not ready:
        return None
    scored = [
        (move, _move_damage(actor, move, attack_stage, opponent, opp_def_stage))
        for move in ready
    ]
    if shields_left <= 0:
        return max(scored, key=lambda pair: (pair[1] >= opp_hp, pair[1], -pair[0].energy, pair[0].move_id))[0]
    threats = [pair for pair in scored if pair[1] >= opp_hp]
    baits = [pair for pair in scored if pair[1] < opp_hp and
             any(pair[0].energy < threat[0].energy for threat in threats)]
    if threats and baits:
        return min(baits, key=lambda pair: (pair[0].energy, pair[0].power, pair[0].move_id))[0]
    return max(scored, key=lambda pair: (pair[1] >= opp_hp, pair[1], -pair[0].energy, pair[0].move_id))[0]


def _bank_target(actor, roles, by_id):
    """Which classified move is worth waiting for against this defender."""
    nuke_id = roles["nuke_move"]
    target = nuke_id
    target_damage = by_id[nuke_id][1] if nuke_id in by_id else -1
    for move_id in roles["coverage_moves"]:
        damage = by_id[move_id][1]
        if damage > target_damage:
            target = move_id
            target_damage = damage
    if not roles["bait_move"]:
        for move_id in roles["debuff_moves"]:
            move = by_id[move_id][0]
            if move.energy > by_id[target][0].energy:
                target = move_id
    return target


def _choose_bank(actor, energy, attack_stage, opponent, opp_hp, opp_def_stage,
                 shields_left, actor_hp, opp_energy, actor_def_stage, opp_attack_stage):
    """Throw, bait, or keep farming from the classification roles."""
    from .classification_build import charged_move_roles

    scored = _ready_scored(actor, energy, attack_stage, opponent, opp_def_stage)
    if not scored:
        return None
    by_id = {move.move_id: (move, damage, ready) for move, damage, ready in scored}
    roles = charged_move_roles(actor.charges, actor.types)
    target_id = _bank_target(actor, roles, by_id)
    target, target_damage, target_ready = by_id[target_id]
    ready = [(move, damage) for move, damage, is_ready in scored if is_ready]
    our_fast = _fast_hit(actor, opponent, attack_stage, opp_def_stage)
    their_fast = _fast_hit(opponent, actor, opp_attack_stage, actor_def_stage)
    survive = TURN_CAP if their_fast <= 0 else max(1, ceil(max(actor_hp, 1) / their_fast))
    opp_ready = [
        (move, _move_damage(opponent, move, opp_attack_stage, actor, actor_def_stage))
        for move in opponent.charges if move.energy <= opp_energy
    ]
    opp_ko = max((damage for _move, damage in opp_ready), default=0) >= actor_hp and bool(opp_ready)
    we_win_cmp = actor.attack > opponent.attack

    if our_fast >= opp_hp and not opp_ko:
        return None
    if our_fast > 0 and not opp_ko and actor.fast_gain > 0 and target.energy > energy:
        hits = ceil(opp_hp / our_fast)
        fast_turns = hits * actor.fast_turns
        wait_turns = ceil((target.energy - energy) / actor.fast_gain) * actor.fast_turns
        if fast_turns <= wait_turns and fast_turns <= survive:
            return None

    ko_ready = [(move, damage) for move, damage in ready if damage >= opp_hp]
    if shields_left <= 0 and ko_ready:
        return min(ko_ready, key=lambda pair: (pair[0].energy, -pair[1], pair[0].move_id))[0]

    def reachable(move) -> bool:
        if move.energy <= energy:
            return True
        if actor.fast_gain <= 0 or opp_ko:
            return False
        wait = ceil((move.energy - energy) / actor.fast_gain) * actor.fast_turns
        return wait <= survive

    if opp_ko and we_win_cmp and ko_ready:
        return min(ko_ready, key=lambda pair: (pair[0].energy, -pair[1], pair[0].move_id))[0]
    if opp_ko and not we_win_cmp and ready:
        return max(ready, key=lambda pair: (pair[1] >= opp_hp, pair[1], -pair[0].energy, pair[0].move_id))[0]

    bait_id = roles["bait_move"]
    if shields_left > 0 and bait_id:
        bait, bait_damage, bait_ready = by_id[bait_id]
        if target_ready:
            if (bait_ready and bait.energy < target.energy and
                    _public_shield(actor, energy, attack_stage, opponent,
                                   opp_hp, opp_def_stage, shields_left)):
                return bait
            return target
        if target_damage >= opp_hp and reachable(target):
            return None
        if bait_ready:
            return bait
        if reachable(bait):
            return None
    if target_ready and (shields_left <= 0 or not _public_shield(
        actor, energy, attack_stage, opponent, opp_hp, opp_def_stage, shields_left,
    )):
        return target
    if not target_ready and reachable(target) and (
        roles["bait_raw"] > 0 or target_id in roles["debuff_moves"] or target_id in roles["coverage_moves"]
    ):
        return None
    if ready:
        return max(ready, key=lambda pair: (pair[1] >= opp_hp, pair[1], -pair[0].energy, pair[0].move_id))[0]
    return None


def choose_charged(actor, energy, attack_stage, opponent, opp_hp, opp_def_stage, shields_left,
                   *, policy="greedy", actor_hp=None, opp_energy=0,
                   actor_def_stage=0, opp_attack_stage=0):
    """Pick a charged move, or None to keep using the Fast Attack."""
    if policy not in POLICIES:
        raise ValueError("policy must be greedy or bank")
    if policy == "greedy":
        return _choose(actor, energy, attack_stage, opponent, opp_hp, opp_def_stage, shields_left)
    return _choose_bank(
        actor, energy, attack_stage, opponent, opp_hp, opp_def_stage, shields_left,
        actor.hp if actor_hp is None else actor_hp, opp_energy, actor_def_stage, opp_attack_stage,
    )


def _apply_stages(move, atk_stage, def_stage, opp_atk, opp_def, model: str):
    if move.chance <= 0:
        return atk_stage, def_stage, opp_atk, opp_def, model
    if move.chance < 1:
        model = "expected_value_model"
    factor = move.chance
    return (
        _clamp(atk_stage + factor * move.self_attack),
        _clamp(def_stage + factor * move.self_defense),
        _clamp(opp_atk + factor * move.opp_attack),
        _clamp(opp_def + factor * move.opp_defense),
        model,
    )


class _CMPFork(Exception):
    def __init__(self, state, turn, attack_a, attack_b):
        self.state, self.turn = state, turn
        self.attack_a, self.attack_b = attack_a, attack_b


def _merge_outcomes(weighted):
    """Coalesce identical physical outcomes, without rounding or sampling."""
    merged = {}
    for probability, result in weighted:
        key = repr(result)
        old_probability, _ = merged.get(key, (0.0, result))
        merged[key] = (old_probability + probability, result)
    return tuple(merged.values())


def _outcome_rows(outcomes):
    return [{"probability": p, "result": asdict(result)} for p, result in outcomes]


def _expected_timing(weighted):
    first = weighted[0][1]
    if all(timing == first for _, timing in weighted):
        return first
    report = dict(first)
    # Keep measured settings/provenance, but do not pretend one branch's event
    # counts or readiness describes the whole distribution.
    report["event_counts_known"] = False
    report["elapsed"] = None
    report["depends_on_measured_durations"] = any(
        timing["depends_on_measured_durations"] for _, timing in weighted)
    report["cmp_branch_timings"] = [{"probability": p, "timing": t} for p, t in weighted]
    return report


def _expected_duel(outcomes, branches):
    first = outcomes[0][1]
    numeric = ("rating", "turns", "hp_a", "hp_b", "energy_a", "energy_b",
               "shields_left_a", "shields_left_b", "cmp_ties")
    values = {name: sum(p * getattr(result, name) for p, result in outcomes) for name in numeric}
    for name in ("stages_a", "stages_b"):
        values[name] = tuple(sum(p * getattr(r, name)[i] for p, r in outcomes) for i in (0, 1))
    for name, mixed in (("winner", None), ("reason", "cmp_branch_dependent"),
                        ("charged_throws_a", ()), ("charged_throws_b", ()),
                        ("form_a", "cmp_branch_dependent"), ("form_b", "cmp_branch_dependent"),
                        ("switch_clock_a", None), ("switch_clock_b", None),
                        ("deferred_fast_events", ())):
        value = getattr(first, name)
        values[name] = value if all(getattr(r, name) == value for _, r in outcomes) else mixed
    values["effect_model"] = ("expected_value_model" if any(r.effect_model == "expected_value_model"
                                                         for _, r in outcomes) else first.effect_model)
    return replace(first, **values, timing=_expected_timing([(p, r.timing) for p, r in outcomes]),
                   cmp_seed=None, cmp_tie_winners=(), cmp_tie_handling="expected_value",
                   cmp_branches=tuple(branches), cmp_outcomes=outcomes)


def duel(a: Fighter, b: Fighter, shields_a: int = 0, shields_b: int = 0,
         turn_cap: int = TURN_CAP, policy: str = "greedy",
         start_hp_a: int | None = None, start_hp_b: int | None = None,
         start_energy_a: int = 0, start_energy_b: int = 0,
         start_stages_a: tuple[float, float] = (0.0, 0.0),
         start_stages_b: tuple[float, float] = (0.0, 0.0),
         start_form_a: str = "", start_form_b: str = "",
         start_switch_ms_a: int = 0, start_switch_ms_b: int = 0,
         animation_timing_model: AnimationTimingModel | None = None,
         cmp_seed: int | str | None = None) -> DuelResult:
    """Evaluate both equally likely orders at EVERY exact CMP tie by default.

    Identical continuation states share work. The flat cmp_branches graph
    reports both conditional outcomes and next-tie node IDs, avoiding an
    exponentially duplicated report for mirrors. cmp_outcomes retains weighted
    physical terminal states; only those may continue into another pairing.
    cmp_seed explicitly opts into one reproducible sampled branch instead.
    """
    arguments = dict(locals())
    if cmp_seed is not None:
        return _duel_single(**arguments)
    memo, nodes, node_ids = {}, {}, {}

    def solve(state=None, order=None):
        key = (repr(state), order)
        if key in memo:
            return memo[key]
        try:
            result = _duel_single(**arguments, _resume=state, _cmp_order=order)
            answer = (((1.0, result),), None)
        except _CMPFork as fork:
            state_key = repr(fork.state)
            if state_key not in node_ids:
                node_ids[state_key] = len(node_ids)
            node_id = node_ids[state_key]
            left, next_left = solve(fork.state, True)
            right, next_right = solve(fork.state, False)
            outcomes = _merge_outcomes([(0.5 * p, r) for branch in (left, right) for p, r in branch])
            def branch(rows, next_tie):
                return {"probability": 0.5, "rating": sum(p * r.rating for p, r in rows),
                        "win_probability_a": sum(p for p, r in rows if r.winner == "a"),
                        "outcomes": _outcome_rows(rows), "next_tie": next_tie}
            nodes[node_id] = {"id": node_id, "turn": fork.turn,
                              "attack_a": fork.attack_a, "attack_b": fork.attack_b,
                              "a_first": branch(left, next_left), "b_first": branch(right, next_right)}
            answer = (outcomes, node_id)
        memo[key] = answer
        return answer

    outcomes, root = solve()
    if root is None:
        return outcomes[0][1]
    return _expected_duel(outcomes, [nodes[key] for key in sorted(nodes)])


def _duel_single(a: Fighter, b: Fighter, shields_a: int = 0, shields_b: int = 0,
         turn_cap: int = TURN_CAP, policy: str = "greedy",
         start_hp_a: int | None = None, start_hp_b: int | None = None,
         start_energy_a: int = 0, start_energy_b: int = 0,
         start_stages_a: tuple[float, float] = (0.0, 0.0),
         start_stages_b: tuple[float, float] = (0.0, 0.0),
         start_form_a: str = "", start_form_b: str = "",
         start_switch_ms_a: int = 0, start_switch_ms_b: int = 0,
         animation_timing_model: AnimationTimingModel | None = None,
         cmp_seed: int | str | None = None, *, _resume=None, _cmp_order=None) -> DuelResult:
    """Fight until one side faints. State is local; the fighters are not changed."""
    hp_a = a.hp if start_hp_a is None else int(start_hp_a)
    hp_b = b.hp if start_hp_b is None else int(start_hp_b)
    en_a = int(start_energy_a)
    en_b = int(start_energy_b)
    st_a = (float(start_stages_a[0]), float(start_stages_a[1]))
    st_b = (float(start_stages_b[0]), float(start_stages_b[1]))
    pending_a = pending_b = 0
    if animation_timing_model is not None and type(animation_timing_model) is not AnimationTimingModel:
        raise ValueError("Animation sensitivity requires an AnimationTimingModel")
    timing_model = animation_timing_model or AnimationTimingModel()
    clock_a = AnimationSwitchClock(start_switch_ms_a, timing_model=timing_model)
    clock_b = AnimationSwitchClock(start_switch_ms_b, timing_model=timing_model)
    elapsed = AnimationTime()
    deferred_events = []

    def advance_clock(delta):
        nonlocal clock_a, clock_b, elapsed
        clock_a, clock_b = clock_a.advance(delta), clock_b.advance(delta)
        elapsed = elapsed.plus(delta)
    shields = [shields_a, shields_b]
    effect_model = "guaranteed_only"
    cmp_ties = 0
    tie_rng = Random(cmp_seed) if cmp_seed is not None else None
    tie_winners = []
    turns = 0
    throws_a: list[str] = []
    throws_b: list[str] = []
    from research_engine.special_mechanics_state import CramorantHandler, CramorantState
    gulp = CramorantHandler()

    def _cram(species_id: str, form: str):
        if species_id != "cramorant":
            return None
        return CramorantState(form or "base")

    cram_a = _cram(a.species_id, start_form_a)
    cram_b = _cram(b.species_id, start_form_b)
    minior = MiniorHandler()

    def active_minior(fighter, form):
        if fighter.minior_stats is None:
            return fighter, None
        state = MiniorState(form or "meteor")
        stats = fighter.minior_stats
        attack, defense = ((stats.core_attack, stats.core_defense) if state.form == "core"
                           else (stats.meteor_attack, stats.meteor_defense))
        return replace(fighter, attack=attack, defense=defense), state

    a, minior_a = active_minior(a, start_form_a)
    b, minior_b = active_minior(b, start_form_b)

    def after_damage():
        nonlocal a, b, minior_a, minior_b
        if minior_a is not None:
            state = minior.after_damage(minior_a, hp_a, a.hp)
            if state != minior_a:
                a, minior_a = active_minior(a, state.form)
                advance_clock(AnimationTime(form_changes=1))
        if minior_b is not None:
            state = minior.after_damage(minior_b, hp_b, b.hp)
            if state != minior_b:
                b, minior_b = active_minior(b, state.form)
                advance_clock(AnimationTime(form_changes=1))

    def fast_damage(attacker, defender, def_stage_index):
        return hit_damage(
            attacker.fast_power, attacker.fast_stab, attacker.attack, defender.defense,
            effectiveness(attacker.fast_type, defender.types),
            (st_a if attacker is a else st_b)[0],
            (st_b if attacker is a else st_a)[1],
            attacker.shadow_attack, defender.shadow_defense,
        )

    def throw(attacker, defender, energy, stages, opp_stages, shield_index, hp_defender, thrown,
              actor_hp, opp_energy):
        nonlocal effect_model, hp_a, hp_b, cram_a, cram_b
        move = choose_charged(
            attacker, energy, stages[0], defender, hp_defender, opp_stages[1], shields[shield_index],
            policy=policy, actor_hp=actor_hp, opp_energy=opp_energy,
            actor_def_stage=stages[1], opp_attack_stage=opp_stages[0],
        )
        if move is None:
            return energy, stages, opp_stages, hp_defender, 0
        forms_before = (cram_a, cram_b)
        thrown.append(move.move_id)
        shielded = _public_shield(
            attacker, energy, stages[0], defender, hp_defender, opp_stages[1], shields[shield_index],
        )
        energy = max(0, energy - move.energy)
        raw = _move_damage(attacker, move, stages[0], defender, opp_stages[1])
        if shielded:
            damage = 1
            shields[shield_index] -= 1
        else:
            damage = raw
        hp_defender = max(0, hp_defender - damage)
        stages = (stages[0], stages[1])
        new_atk, new_def, new_opp_atk, new_opp_def, effect_model = _apply_stages(
            move, stages[0], stages[1], opp_stages[0], opp_stages[1], effect_model)
        attacker_is_a = attacker is a
        cram_defender = cram_b if attacker_is_a else cram_a
        if cram_defender is not None:
            cram_defender, missile = gulp.on_incoming_charged(
                cram_defender, actual_shield_used=shielded, incoming_instant=False,
                attacker_max_hp=attacker.hp,
            )
            if attacker_is_a:
                cram_b = cram_defender
            else:
                cram_a = cram_defender
            if missile is not None:
                # The missile hits whoever threw at Cramorant, even if that
                # charge already fainted Cramorant. Stages land on the thrower.
                new_atk = _clamp(new_atk + missile.opponent_attack_delta)
                new_def = _clamp(new_def + missile.opponent_defense_delta)
                if attacker_is_a:
                    hp_a = max(0, hp_a - missile.damage)
                    throws_b.append(missile.move_id)
                else:
                    hp_b = max(0, hp_b - missile.damage)
                    throws_a.append(missile.move_id)
        cram_attacker = cram_a if attacker_is_a else cram_b
        if cram_attacker is not None:
            hp_now = hp_a if attacker_is_a else hp_b
            cram_attacker = gulp.after_own_charged(cram_attacker, move.move_id, hp_now / attacker.hp)
            if attacker_is_a:
                cram_a = cram_attacker
            else:
                cram_b = cram_attacker
        forms_changed = sum(before != after for before, after in
                            zip(forms_before, (cram_a, cram_b)))
        advance_clock(AnimationTime(charged_animations=1, form_changes=forms_changed))
        # A charge is one atomic resolution packet, not a measured 1-turn animation.
        return energy, (new_atk, new_def), (new_opp_atk, new_opp_def), hp_defender, 1

    if _resume is not None:
        (a, b, hp_a, hp_b, en_a, en_b, st_a, st_b, pending_a, pending_b,
         saved_shields, effect_model, cmp_ties, turns, saved_throws_a, saved_throws_b,
         clock_a, clock_b, elapsed, saved_deferred, cram_a, cram_b, minior_a, minior_b) = _resume
        shields = list(saved_shields)
        throws_a, throws_b = list(saved_throws_a), list(saved_throws_b)
        deferred_events = list(saved_deferred)

    while turns < turn_cap and hp_a > 0 and hp_b > 0:
        throw_a = pending_a == 0 and choose_charged(
            a, en_a, st_a[0], b, hp_b, st_b[1], shields[1],
            policy=policy, actor_hp=hp_a, opp_energy=en_b,
            actor_def_stage=st_a[1], opp_attack_stage=st_b[0],
        ) is not None
        throw_b = pending_b == 0 and choose_charged(
            b, en_b, st_b[0], a, hp_a, st_a[1], shields[0],
            policy=policy, actor_hp=hp_b, opp_energy=en_a,
            actor_def_stage=st_b[1], opp_attack_stage=st_a[0],
        ) is not None
        if throw_a or throw_b:
            if throw_a and not throw_b and pending_b == 0:
                pending_b = b.fast_turns
            if throw_b and not throw_a and pending_a == 0:
                pending_a = a.fast_turns
            deferred_a = pending_a > 0 and not throw_a
            deferred_b = pending_b > 0 and not throw_b
            tied = a.attack == b.attack
            if tied and throw_a and throw_b and cmp_seed is None:
                if _cmp_order is None:
                    state = (a, b, hp_a, hp_b, en_a, en_b, st_a, st_b, pending_a, pending_b,
                             tuple(shields), effect_model, cmp_ties, turns, tuple(throws_a), tuple(throws_b),
                             clock_a, clock_b, elapsed, tuple(deferred_events),
                             cram_a, cram_b, minior_a, minior_b)
                    raise _CMPFork(state, turns + 1, a.attack, b.attack)
                a_first, _cmp_order = _cmp_order, None
            elif throw_a and throw_b:
                a_first, tied = cmp_attacker_first(a.attack, b.attack, tie_rng)
            else:
                a_first = throw_a
            if tied and throw_a and throw_b:
                cmp_ties += 1
                if cmp_seed is not None:
                    tie_winners.append("a" if a_first else "b")
            order = ("a", "b") if a_first else ("b", "a")
            spent_a = spent_b = 0
            for who in order:
                if hp_a <= 0 or hp_b <= 0:
                    break
                if who == "a" and throw_a:
                    en_a, st_a, st_b, hp_b, spent_a = throw(
                        a, b, en_a, st_a, st_b, 1, hp_b, throws_a, hp_a, en_b)
                elif who == "b" and throw_b:
                    en_b, st_b, st_a, hp_a, spent_b = throw(
                        b, a, en_b, st_b, st_a, 0, hp_a, throws_b, hp_b, en_a)
                after_damage()
            pending_a = 1 if deferred_a else pending_a
            pending_b = 1 if deferred_b else pending_b
            for label, waiting, hp in (("a", deferred_a, hp_a), ("b", deferred_b, hp_b)):
                if waiting and hp <= 0:
                    deferred_events.append({"side": label, "outcome": "cancelled_by_charge_ko",
                                            "damage": 0, "energy": 0})
            if hp_a > 0 and hp_b > 0 and (pending_a == 1 or pending_b == 1):
                dmg_b = fast_damage(a, b, 1) if pending_a == 1 else 0
                dmg_a = fast_damage(b, a, 0) if pending_b == 1 else 0
                if pending_a == 1:
                    gain = min(ENERGY_CAP, en_a + a.fast_gain) - en_a
                    en_a = min(ENERGY_CAP, en_a + a.fast_gain)
                    hp_b = max(0, hp_b - dmg_b)
                    deferred_events.append({"side": "a", "outcome": "resolved_after_charge",
                                            "damage": dmg_b, "energy": gain})
                if pending_b == 1:
                    gain = min(ENERGY_CAP, en_b + b.fast_gain) - en_b
                    en_b = min(ENERGY_CAP, en_b + b.fast_gain)
                    hp_a = max(0, hp_a - dmg_a)
                    deferred_events.append({"side": "b", "outcome": "resolved_after_charge",
                                            "damage": dmg_a, "energy": gain})
            after_damage()
            if pending_a:
                pending_a -= 1
            if pending_b:
                pending_b -= 1
            turns += 1
            continue
        if pending_a == 0:
            pending_a = a.fast_turns
        if pending_b == 0:
            pending_b = b.fast_turns
        if hp_a > 0 and hp_b > 0 and (pending_a == 1 or pending_b == 1):
            dmg_b = fast_damage(a, b, 1) if pending_a == 1 else 0
            dmg_a = fast_damage(b, a, 0) if pending_b == 1 else 0
            if pending_a == 1:
                en_a = min(ENERGY_CAP, en_a + a.fast_gain)
                hp_b = max(0, hp_b - dmg_b)
            if pending_b == 1:
                en_b = min(ENERGY_CAP, en_b + b.fast_gain)
                hp_a = max(0, hp_a - dmg_a)
        after_damage()
        advance_clock(AnimationTime(known_ms=PVP_TURN_MS))
        if pending_a:
            pending_a -= 1
        if pending_b:
            pending_b -= 1
        turns += 1

    if hp_a > 0 and hp_b <= 0:
        winner, reason = "a", "faint"
    elif hp_b > 0 and hp_a <= 0:
        winner, reason = "b", "faint"
    elif hp_a <= 0 and hp_b <= 0:
        winner, reason = None, "faint"
    else:
        winner, reason = None, "turn_cap"
    return DuelResult(
        winner, battle_rating(hp_a, a.hp, hp_b, b.hp, winner), turns,
        hp_a, hp_b, reason, effect_model, cmp_ties, tuple(throws_a), tuple(throws_b),
        en_a, en_b, shields[0], shields[1], st_a, st_b,
        cram_a.form if cram_a is not None else minior_a.form if minior_a is not None else "",
        cram_b.form if cram_b is not None else minior_b.form if minior_b is not None else "",
        "source_possible_affordable_moves" if b.public_charges is not None else "unknown_moves_conservative_shield",
        "source_possible_affordable_moves" if a.public_charges is not None else "unknown_moves_conservative_shield",
        animation_timing_report(elapsed, timing_model), clock_a, clock_b, tuple(deferred_events),
        cmp_seed, tuple(tie_winners),
        "seeded_single_branch" if cmp_seed is not None else "expected_value",
    )
