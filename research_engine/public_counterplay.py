"""Bounded, observable-information opponent-response counterplay research.

Two decision windows with public CMP order branches; NOT full Pokemon GO
game-tree search, human play-rate
calibration, or exact 2026 simultaneous-action parity. Every opponent charge
is selected from public source options + publicly possible energy, never the
queued hidden move/equipment/IV/bench. All three *own* members contribute to
the declared resource utility. Both shields may rationally be preserved.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from functools import cached_property
import json
from math import ceil

if __package__:
    from .battle_state_core import Combatant, Move, SpecialMechanicRequired, ordinary_damage, _effect_vectors
    from .observable_policy import choose_charge, choose_matchup_replacement
    from .public_combat import PublicCombatOptions, attack_priority
    from .public_team_shield import assess_team_reserve_shield
    from .public_shield_threat import PublicShieldDecision
    from .public_survival import incoming_forecast
else:
    from battle_state_core import Combatant, Move, SpecialMechanicRequired, ordinary_damage, _effect_vectors
    from observable_policy import choose_charge, choose_matchup_replacement
    from public_combat import PublicCombatOptions, attack_priority
    from public_team_shield import assess_team_reserve_shield
    from public_shield_threat import PublicShieldDecision
    from public_survival import incoming_forecast

# These are explicit sensitivity weights, NOT calibrated win probabilities.
HP_WEIGHT = 0.65
SURVIVOR_WEIGHT = 0.35
SHIELD_WEIGHT = 0.21
ENERGY_WEIGHT = 0.03
EPS = 1e-9
MAX_BRANCHES = 1500
MAX_BANK_FAST_ATTACKS = 8


class UnresolvedCounterplay(ValueError):
    """A public/source/special-mechanic fact cannot support this approximation."""


@dataclass(frozen=True)
class AbstractPosition:
    """Hypothetical resource projection, not actual enemy private battle state."""
    hp: tuple[int, ...]
    energy: tuple[int, ...]
    active: int
    own_shields: int
    foe_hp: int
    foe_energy_upper: int
    foe_shields: int
    switch_ready: bool
    own_attack_stages: tuple[int, ...]
    own_defense_stages: tuple[int, ...]
    foe_attack_stage: int
    foe_defense_stage: int


@dataclass(frozen=True)
class CandidateResult:
    action: str
    move_id: str | None
    target: int | None
    worst_response: str
    worst_utility: float


@dataclass(frozen=True)
class TimedBankingLine:
    """Conservative no-shield wait, followed by a charge/call comparison.

    These are conditional source bounds and synthetic continuation utilities,
    never a human shield probability or a certified throw/switch deadline.
    """
    target_move_id: str
    throw_move_id: str
    fast_attacks: int
    wait_turns: int
    energy_on_arrival: int
    own_hp_lower: int | None
    target_damage_lower: int | None
    throw_damage_lower: int | None
    called_utility: float | None
    shielded_utility: float | None
    worst_utility: float | None
    selectable: bool
    status: str


@dataclass(frozen=True)
class CounterplayPlan:
    action: str
    move: Move | None
    target: int | None
    reason: str
    candidates: tuple[CandidateResult, ...]
    opponent_switch_status: str
    catch_delay: bool = False
    banking_lines: tuple[TimedBankingLine, ...] = ()
    bank_target_move_id: str | None = None

    def event(self):
        return json.dumps({
            "schema_version": 1,
            "action": self.action,
            "move_id": self.move.move_id if self.move is not None else None,
            "target": self.target,
            "reason": self.reason,
            "candidate_worst_responses": [
                {"action": c.action, "move_id": c.move_id, "target": c.target,
                 "worst_response": c.worst_response, "utility": round(c.worst_utility, 6)}
                for c in self.candidates],
            "opponent_switch_status": self.opponent_switch_status,
            "depth": 2,
            "opponent_intent_hidden": True,
            "human_probabilities_used": False,
            "stage_effects": "enumerated_possible_outcomes_without_probabilities",
            "same_turn_cmp": "public_attack_bounds_both_orders_if_uncertain",
            "queued_charge_energy": "spent_only_if_move_fires",
            "fast_completions_during_charge": "publicly_possible_post_charge_branches",
            "utility_basis": "declared_synthetic_resource_weights_not_win_rate",
            "bank_target_move_id": self.bank_target_move_id,
            "timed_banking_lines": [asdict(line) for line in self.banking_lines],
            "timed_banking_scope": "last_opponent_only_no_shields_spent_during_wait",
            "banking_plan_rechecked_each_decision": True,
        }, sort_keys=True, separators=(",", ":"))


def _damage_at_stages(attacker, defender, move, attack_stage, defense_stage, *,
                      charge_multiplier=1.0, mega_move_multiplier=None):
    if type(attacker) is not Combatant or type(attack_stage) is not int or attack_stage != attacker.attack_stage:
        attacker = replace(attacker, attack_stage=attack_stage)
    if type(defender) is not Combatant or type(defense_stage) is not int or defense_stage != defender.defense_stage:
        defender = replace(defender, defense_stage=defense_stage)
    return ordinary_damage(attacker, defender, move, charge_multiplier=charge_multiplier,
                           mega_move_multiplier=mega_move_multiplier)


@dataclass(frozen=True)
class PublicCounterplayContext:
    view: object
    options: PublicCombatOptions
    fast: tuple[Move, ...]
    charge: tuple[Move, ...]
    foe_max_hp: int
    enemy: Combatant
    target: Combatant
    opponent_switch_status: str
    revealed_options: tuple[PublicCombatOptions | None, ...]
    forced_replacements: bool = False
    # Source-public counterfactuals may already have damaged the former
    # opponent active. Never resurrect its pre-projection HP or energy
    # when it is moved to the known bench.
    sidelined_resources: tuple[tuple[int, int, int], ...] = ()
    _damage: dict = field(default_factory=dict, init=False, repr=False, compare=False)
    _opponent_move_cache: dict[tuple[AbstractPosition, Move, bool], AbstractPosition] = field(
        default_factory=dict, init=False, repr=False, compare=False)
    _continuation_cache: dict[tuple[AbstractPosition, int], tuple[float, int]] = field(
        default_factory=dict, init=False, repr=False, compare=False)

    @classmethod
    def from_view(cls, view, *, forced_replacements=False):
        snapshot = view.public_opponent
        options = view.opponent_combat_options
        if (snapshot is None or snapshot.active_seen_index is None or
                not isinstance(options, PublicCombatOptions) or
                view.opponent_types is None):
            raise UnresolvedCounterplay("missing_public_combat_or_active")
        member = snapshot.members[snapshot.active_seen_index]
        if (member.fainted or member.species_id != options.species_id or
                member.types != view.opponent_types or
                not set(member.fast_moves_seen).issubset(m.move_id for m in options.fast) or
                not set(member.charged_moves_seen).issubset(m.move_id for m in options.charged) or
                len(member.fast_moves_seen) > 1):
            raise UnresolvedCounterplay("contradictory_public_source")
        if (view.opponent_disguise_intact or
                any(m.hp > 0 and (not m.dynamic_form_forecast_supported or
                    not isinstance(m.combatant, Combatant) or m.disguise_intact)
                    for m in view.own)):
            raise UnresolvedCounterplay("special_form_continuation_unknown")
        fast = tuple(m for m in options.fast if
                     not member.fast_moves_seen or m.move_id in member.fast_moves_seen)
        if not fast:
            raise UnresolvedCounterplay("missing_public_fast_options")
        # All source-possible affordable charge effects MUST be modeled or
        # explicitly abstained from. A shield does not necessarily block debuffs.
        # Preserve the ENTIRE source move inventory. A nuke that is not
        # affordable in this window may become affordable after one Fast
        # Attack in the next hypothetical window. Branches, not construction,
        # apply each position's public-energy upper bound.
        charges = tuple(options.charged)
        for move in (*fast, *charges, *(m for o in view.own if o.hp > 0 for m in (o.fast, *o.charged))):
            if move.damage_method:
                raise UnresolvedCounterplay("dynamic_damage_method")
            if move.buff_apply_chance:
                try:
                    _effect_vectors(move)
                except SpecialMechanicRequired:
                    raise UnresolvedCounterplay("unresolved_stage_vector") from None
        foe_max_hp = options.max_hp_range[1]
        enemy = Combatant(member.species_id, member.types, options.attack_range[1],
                          options.defense_range[1], foe_max_hp, foe_max_hp,
                          attack_stage=member.attack_stage_range[1], shadow=options.shadow)
        target = replace(enemy, defense_stage=member.defense_stage_range[1])
        # Only previously observed species may be attached to a source option.
        # The Game Master may contain every possible species, but looking up
        # an unrevealed opponent's actual slot would violate hidden information.
        revealed = view.opponent_revealed_combat_options
        if revealed and len(revealed) != len(snapshot.members):
            raise UnresolvedCounterplay("public_revealed_source_count_conflict")
        if not revealed:
            revealed = tuple(options if p.seen_index == snapshot.active_seen_index
                             else None for p in snapshot.members)
        if any(o is not None and (
                not isinstance(o, PublicCombatOptions) or o.species_id != p.species_id)
                for p, o in zip(snapshot.members, revealed)):
            raise UnresolvedCounterplay("public_revealed_source_identity_conflict")
        alive = [p for p in snapshot.members if not p.fainted]
        known_bench = [p for p in alive if p.seen_index != snapshot.active_seen_index]
        unseen = snapshot.remaining_count - len(alive)
        if unseen < 0:
            raise UnresolvedCounterplay("public_remaining_count_inconsistent")
        can_switch = (snapshot.remaining_count > 1 and
                      snapshot.switch_remaining_range[0] == 0)
        if not can_switch:
            status = "opponent_switch_unavailable_in_public_window"
        elif unseen:
            status = "possible_unknown_opponent_counter_switch_not_scored"
        elif any(revealed[p.seen_index] is None for p in known_bench):
            status = "revealed_counter_switch_source_missing_not_scored"
        elif forced_replacements and any(p.species_id == "mimikyu" for p in known_bench):
            status = "revealed_counter_switch_disguise_unknown_not_scored"
        elif known_bench:
            status = "revealed_counter_switch_publicly_branched"
        else:
            status = "possible_unknown_opponent_counter_switch_not_scored"
        return cls(view, options, fast, charges, foe_max_hp, enemy, target,
                   status, revealed, forced_replacements=forced_replacements)

    def initial(self):
        pub = self.view.public_opponent.members[self.view.public_opponent.active_seen_index]
        return AbstractPosition(
            tuple(m.hp for m in self.view.own),
            tuple(m.energy for m in self.view.own),
            self.view.active, self.view.own_shields,
            max(1, ceil(self.foe_max_hp * pub.hp_percent_range[1] / 100)),
            pub.energy_range[1], self.view.opponent_shields,
            self.view.own_switch_ready,
            tuple(m.combatant.attack_stage if m.combatant else 0 for m in self.view.own),
            tuple(m.combatant.defense_stage if m.combatant else 0 for m in self.view.own),
            pub.attack_stage_range[1], pub.defense_stage_range[1],
        )

    def outgoing_damage(self, pos, move):
        # The context fixes each member's stats and typing. HP, energy and the
        # other two stat stages do not enter the ordinary damage calculation.
        attack, defense = pos.own_attack_stages[pos.active], pos.foe_defense_stage
        key = "outgoing", pos.active, move, attack, defense
        cached = self._damage.get(key)
        if cached is not None:
            return cached
        own = self.view.own[pos.active]
        damage = _damage_at_stages(
            own.combatant, self.target, move, attack, defense,
            charge_multiplier=own.charge_multiplier if move.is_charged else 1.0,
            mega_move_multiplier=own.mega_move_multiplier if move.is_mega_move else None)
        self._damage[key] = damage
        return damage

    def incoming_damage(self, pos, move):
        attack, defense = pos.foe_attack_stage, pos.own_defense_stages[pos.active]
        key = "incoming", pos.active, move, attack, defense
        cached = self._damage.get(key)
        if cached is not None:
            return cached
        damage = _damage_at_stages(
            self.enemy, self.view.own[pos.active].combatant, move, attack, defense,
            mega_move_multiplier=self.options.mega_multiplier_range[1] if move.is_mega_move else None)
        self._damage[key] = damage
        return damage

    def effect_options(self, pos, move, *, own_attacking):
        """Branch publicly possible stage outcomes, including shielded debuffs.

        There are no made-up probabilities. An opponent can choose the worst
        source-consistent effect realization in this bounded maximin.
        """
        self_vec, opp_vec = _effect_vectors(move)
        if not move.buff_apply_chance or (self_vec == (0, 0) and opp_vec == (0, 0)):
            return (("effect_none", pos),)

        def clamp(x):
            return min(4, max(-4, x))

        own_attack = list(pos.own_attack_stages)
        own_defense = list(pos.own_defense_stages)
        if own_attacking:
            own_attack[pos.active] = clamp(own_attack[pos.active] + self_vec[0])
            own_defense[pos.active] = clamp(own_defense[pos.active] + self_vec[1])
            enemy_attack = clamp(pos.foe_attack_stage + opp_vec[0])
            enemy_defense = clamp(pos.foe_defense_stage + opp_vec[1])
        else:
            own_attack[pos.active] = clamp(own_attack[pos.active] + opp_vec[0])
            own_defense[pos.active] = clamp(own_defense[pos.active] + opp_vec[1])
            enemy_attack = clamp(pos.foe_attack_stage + self_vec[0])
            enemy_defense = clamp(pos.foe_defense_stage + self_vec[1])
        applied = replace(pos, own_attack_stages=tuple(own_attack),
                          own_defense_stages=tuple(own_defense),
                          foe_attack_stage=enemy_attack,
                          foe_defense_stage=enemy_defense)
        if move.buff_apply_chance == 1:
            return (("effect_applies", applied),)
        return (("effect_none", pos), ("effect_applies", applied))

    def utility(self, pos):
        # Known enemy active only: unknown enemy bench is never given invented
        # identities/stats. Own bench retains exact HP and energy resources.
        own = sum(HP_WEIGHT * hp / m.max_hp + (SURVIVOR_WEIGHT if hp > 0 else 0)
                  + ENERGY_WEIGHT * en / 100
                  for hp, en, m in zip(pos.hp, pos.energy, self.view.own)
                  if hp > 0 or not self.forced_replacements)
        own += SHIELD_WEIGHT * pos.own_shields
        foe_energy = pos.foe_energy_upper if pos.foe_hp or not self.forced_replacements else 0
        foe = (HP_WEIGHT * pos.foe_hp / self.foe_max_hp
               + (SURVIVOR_WEIGHT if pos.foe_hp > 0 else 0)
               + ENERGY_WEIGHT * foe_energy / 100
               + SHIELD_WEIGHT * pos.foe_shields)
        for term in self._foe_bench_terms:
            foe += term
        return own - foe

    @cached_property
    def _foe_bench_terms(self):
        # Previously revealed living opponents on the BENCH still have
        # resources. If an opponent counter-switches, the active changes,
        # but those resources do not vanish or materialize. Use only known
        # public HP/energy upper envelopes. Keep the terms in observation
        # order so utility accumulates them with the same floating-point steps.
        snapshot = self.view.public_opponent
        sidelined = {seen_index: (hp, energy) for seen_index, hp, energy
                     in self.sidelined_resources}
        terms = []
        for member in snapshot.members:
            if member.seen_index == snapshot.active_seen_index or member.fainted:
                continue
            option = self.revealed_options[member.seen_index]
            if option is None:
                continue
            hp_up, energy_up = sidelined.get(
                member.seen_index,
                (ceil(option.max_hp_range[1] * member.hp_percent_range[1] / 100),
                 member.energy_range[1]))
            if self.forced_replacements and not hp_up:
                continue
            terms.append(HP_WEIGHT * hp_up / option.max_hp_range[1]
                         + (SURVIVOR_WEIGHT if hp_up else 0)
                         + ENERGY_WEIGHT * energy_up / 100)
        return tuple(terms)

    def actions(self, pos):
        if pos.foe_hp == 0:
            return ()
        if pos.hp[pos.active] == 0:
            targets = tuple(i for i, hp in enumerate(pos.hp) if hp > 0)
            if self.forced_replacements and len(targets) > 1 and not self.opponent_reserves_known:
                # With incomplete alignment information, projected choices
                # use the same revealed-matchup fallback as the scheduler.
                projected_view = replace(
                    self.view, active=pos.active,
                    own=tuple(replace(member, hp=hp)
                              for member, hp in zip(self.view.own, pos.hp)))
                targets = (choose_matchup_replacement(projected_view),)
            return tuple(("replace", None, i) for i in targets)
        member = self.view.own[pos.active]
        result = [("fast", None, None)]
        result.extend(("charge", move, None) for move in member.charged
                      if move.energy_cost <= pos.energy[pos.active])
        if pos.switch_ready:
            result.extend(("switch", None, i) for i, hp in enumerate(pos.hp)
                          if i != pos.active and hp > 0)
        return tuple(result)

    def selectable(self, action):
        return action[0] != "switch" or self.opponent_switch_status in {
            "opponent_switch_unavailable_in_public_window",
            "revealed_counter_switch_publicly_branched",
        }

    def cmp_orders(self, pos):
        """Possible *unmodified Attack* priorities from public source ranges.

        Equal Attack is randomly ordered; source ranges spanning our actual
        Attack cannot be collapsed to the unknown opponent's actual IVs.
        Neither attack-stage buffs nor Shadow damage bonuses alter CMP.
        """
        own_attack = self.view.own[pos.active].combatant.attack
        priority = attack_priority(own_attack, self.options.attack_range)
        return ("own_first", "opponent_first") if priority == "uncertain" else (priority,)

    def own_charge_outcomes(self, pos, move, opponent_shields):
        """Spend energy only if our queued Charged Attack actually fires."""
        energy = list(pos.energy)
        energy[pos.active] -= move.energy_cost
        damage = 1 if opponent_shields else self.outgoing_damage(pos, move)
        projected = replace(
            pos, energy=tuple(energy),
            foe_hp=max(0, pos.foe_hp - damage),
            foe_shields=pos.foe_shields - int(opponent_shields))
        return self.effect_options(projected, move, own_attacking=True)

    def opponent_charge_outcomes(self, pos, move, own_shields):
        """Apply the foe's charged attack before any later queued hit."""
        after = self.after_opponent_move(pos, move, own_shields)
        return self.effect_options(after, move, own_attacking=False)

    def simultaneous_charge_outcomes(self, pos, own_move, foe_move,
                                     foe_shield, own_shield, cmp_order):
        """One source-possible simultaneous-Charged-Attack resolution branch.

        The losing CMP throw is cancelled without energy consumption if its
        actor faints to the first throw. Both possible effect outcomes stay
        explicit and effects on a shielded hit still apply.
        """
        label = (
            f"simultaneous_cmp_{cmp_order}:foe_move_{foe_move.move_id}:"
            f"foe_shield{int(foe_shield)}:own_shield{int(own_shield)}")
        results = []
        if cmp_order == "own_first":
            for own_effect, first in self.own_charge_outcomes(
                    pos, own_move, foe_shield):
                if first.foe_hp == 0:
                    results.append((label + ":" + own_effect +
                                    ":foe_charge_canceled_by_ko", first))
                    continue
                for foe_effect, final in self.opponent_charge_outcomes(
                        first, foe_move, own_shield):
                    results.append((label + ":" + own_effect + ":" + foe_effect, final))
        else:
            for foe_effect, first in self.opponent_charge_outcomes(
                    pos, foe_move, own_shield):
                if first.hp[first.active] == 0:
                    results.append((label + ":" + foe_effect +
                                    ":own_charge_canceled_by_ko", first))
                    continue
                for own_effect, final in self.own_charge_outcomes(
                        first, own_move, foe_shield):
                    results.append((label + ":" + foe_effect + ":" + own_effect, final))
        return tuple(results)

    def own_step(self, pos, action):
        kind, move, target = action
        if kind == "replace":
            return replace(pos, active=target), "forced"
        if kind == "switch":
            attack = list(pos.own_attack_stages)
            defense = list(pos.own_defense_stages)
            attack[pos.active] = 0
            defense[pos.active] = 0
            return replace(pos, active=target, switch_ready=False,
                           own_attack_stages=tuple(attack),
                           own_defense_stages=tuple(defense)), "waiting"
        energy = list(pos.energy)
        own = self.view.own[pos.active]
        if kind == "fast":
            damage = self.outgoing_damage(pos, own.fast)
            energy[pos.active] = min(100, energy[pos.active] + own.fast.energy_gain)
            return replace(pos, energy=tuple(energy),
                           foe_hp=max(0, pos.foe_hp - damage)), "waiting"
        if kind == "charge":
            # The opponent may win CMP and KO before this move is fired.
            # Energy must not be charged to an action that never resolves.
            return pos, "charged"
        raise ValueError("unknown bounded action")

    def after_opponent_move(self, pos, move, shield):
        key = pos, move, shield
        cached = self._opponent_move_cache.get(key)
        if cached is not None:
            return cached
        dmg = self.incoming_damage(pos, move)
        hp = list(pos.hp)
        hp[pos.active] = max(0, hp[pos.active] - (1 if shield else dmg))
        foe_energy = (pos.foe_energy_upper - move.energy_cost if move.is_charged
                      else min(100, pos.foe_energy_upper + move.energy_gain))
        after = AbstractPosition(
            hp=tuple(hp), energy=pos.energy, active=pos.active,
            own_shields=pos.own_shields - int(shield), foe_hp=pos.foe_hp,
            foe_energy_upper=foe_energy, foe_shields=pos.foe_shields, switch_ready=pos.switch_ready,
            own_attack_stages=pos.own_attack_stages, own_defense_stages=pos.own_defense_stages,
            foe_attack_stage=pos.foe_attack_stage, foe_defense_stage=pos.foe_defense_stage,
        )
        self._opponent_move_cache[key] = after
        return after

    def enemy_replies(self, pos, mode, own_move=None, *,
                      opponent_shield_commitment=None):
        if pos.foe_hp == 0:
            return (("enemy_active_fainted_next_identity_unknown", pos),)
        if mode == "charged":
            # No source-confirmed intent: the opponent can call or shield our
            # attack *without charging*, OR commit any currently affordable
            # source-possible charged move on the same turn.
            opponent_shields = (False, True) if pos.foe_shields else (False,)
            if opponent_shield_commitment is not None:
                if (type(opponent_shield_commitment) is not bool or
                        opponent_shield_commitment not in opponent_shields):
                    raise ValueError("invalid public opponent shield commitment")
            selected_opponent_shields = (opponent_shields if opponent_shield_commitment is None
                                         else (opponent_shield_commitment,))
            # A non-charging opponent can have an in-flight Fast Attack
            # complete AFTER our Charged Attack. The public record does not
            # certify its exact phase, so retain both no-fast and fast-leak
            # branches. Never credit damage/energy to a fainted opponent.
            replies = []
            for shield in selected_opponent_shields:
                for effect_name, outcome in self.own_charge_outcomes(
                        pos, own_move, shield):
                    prefix = ("opponent_not_charging:foe_shield" +
                              str(int(shield)) + ":" + effect_name)
                    replies.append((prefix + ":no_fast_completion", outcome))
                    if outcome.foe_hp > 0:
                        replies.extend((
                            prefix + ":public_fast_completion_" +
                            fast.move_id + ":" + fast_effect, after
                        ) for fast in self.fast
                          for fast_effect, after in self.effect_options(
                              self.after_opponent_move(outcome, fast, False),
                              fast, own_attacking=False))
            affordable = [move for move in self.charge
                          if move.energy_cost <= pos.foe_energy_upper]
            if affordable:
                # The defender chooses a single shield/call commitment across
                # all unobserved foe move IDs, their possible stat outcomes,
                # both foe-shield responses and all public CMP orders.
                # Choosing a different shield after seeing each hidden move
                # would secretly create an impossible opponent-move oracle.
                commitments = {}
                for shielding in (False, True) if pos.own_shields else (False,):
                    branches = [
                        (foe_shield, outcome)
                        for foe_move in affordable
                        for foe_shield in opponent_shields
                        for order in self.cmp_orders(pos)
                        for outcome in self.simultaneous_charge_outcomes(
                            pos, own_move, foe_move, foe_shield, shielding, order)]
                    commitments[shielding] = branches
                no_shield_worst = min(self.utility(state)
                                      for _, (_, state) in commitments[False])
                use_shield = (pos.own_shields > 0 and
                              min(self.utility(state)
                                  for _, (_, state) in commitments[True]) >
                              no_shield_worst + EPS)
                # Diagnostic call/shield columns must retain the SAME own
                # shield commitment across the opponent's unknown response.
                # In foe-first CMP their later shield choice is still hidden.
                replies.extend(outcome for foe_shield, outcome in commitments[bool(use_shield)]
                               if foe_shield in selected_opponent_shields)
            return tuple(replies)
        # Enemy may continue farming, OR throw any publicly affordable charge.
        result = list(self.opponent_fast_replies(pos))
        affordable = [m for m in self.charge
                      if m.energy_cost <= pos.foe_energy_upper]
        if affordable:
            # Defender commits one shield decision BEFORE the opponent selects
            # a hidden move and an uncertain stage outcome. Not a move oracle.
            shields = {}
            for use_shield in (False, True) if pos.own_shields else (False,):
                projected = [
                    (f"opponent_charge_{move.move_id}_shield{int(use_shield)}:" + effect_name,
                     state)
                    for move in affordable
                    for effect_name, state in self.effect_options(
                        self.after_opponent_move(pos, move, use_shield),
                        move, own_attacking=False)]
                shields[use_shield] = min(projected, key=lambda pair: self.utility(pair[1]))
            selected = shields[False]
            if (pos.own_shields and
                    self.utility(shields[True][1]) > self.utility(selected[1]) + EPS):
                selected = shields[True]
            result.append(selected)
        return tuple(result)

    def opponent_fast_replies(self, pos):
        return tuple((f"opponent_fast_{move.move_id}:" + effect_name, next_pos)
                     for move in self.fast
                     for effect_name, next_pos in self.effect_options(
                         self.after_opponent_move(pos, move, False),
                         move, own_attacking=False))

    def branch(self, pos, action):
        next_pos, kind = self.own_step(pos, action)
        if kind == "forced":
            return (("forced_own_replacement", next_pos),)
        responses = list(self.enemy_replies(
            next_pos, kind, action[1] if kind == "charged" else None))
        if self.forced_replacements and action[0] == "fast" and next_pos.foe_hp == 0:
            # Both Fast Attacks can complete at the same boundary, including
            # a double KO, when the foe's Fast Attack phase is uncertain.
            responses.extend(("possible_simultaneous_" + label, after)
                             for label, after in self.opponent_fast_replies(next_pos))
        if action[0] == "fast" and any(
                m.energy_cost <= pos.foe_energy_upper for m in self.charge):
            # The 2026 turn scheduler may allow a ready opposing Charged Attack
            # before this newly selected Fast Attack completes. The regular
            # branch represents its completed gain/hit; this conservative
            # separate branch deliberately does NOT credit unearned Fast
            # damage or energy. It is an uncertainty bound, not a fabricated
            # exact CMP, queue or animation timeline.
            responses.extend((
                "possible_charge_before_fast_completion:" + label, incoming)
                for label, incoming in self.enemy_replies(pos, "waiting")
                if label.startswith("opponent_charge_"))
        return tuple(responses)

    def revealed_opponent_reserves(self):
        snapshot = self.view.public_opponent
        return tuple(member for member in snapshot.members
                     if not member.fainted and member.seen_index != snapshot.active_seen_index)

    @cached_property
    def opponent_reserves_known(self):
        reserves = self.revealed_opponent_reserves()
        if len(reserves) != self.view.public_opponent.remaining_count - 1:
            return False
        # Validate each potential entrant with the same source and mechanics
        # checks used when a projected knockout actually brings it in.
        try:
            pos = self.initial()
            for member in reserves:
                self.project_opponent_entry(pos, member, forced=True)
        except (SpecialMechanicRequired, ValueError):
            return False
        return True

    def project_opponent_entry(self, pos, member, *, forced):
        """Carry resources into a new matchup using only a public sighting."""
        snapshot = self.view.public_opponent
        outgoing = snapshot.active_seen_index
        option = self.revealed_options[member.seen_index]
        if option is None:
            raise UnresolvedCounterplay("revealed_reserve_source_missing")
        # The active disguise is visible in PolicyView, but bench disguise
        # state is absent from PublicMember.
        if self.forced_replacements and member.species_id == "mimikyu":
            raise UnresolvedCounterplay("revealed_reserve_disguise_unknown")
        prior = {idx: (hp, energy) for idx, hp, energy in self.sidelined_resources}
        incoming_resources = prior.pop(member.seen_index, None)
        if forced:
            members = list(snapshot.members)
            members[outgoing] = replace(members[outgoing], fainted=True,
                                        hp_percent_range=(0, 0), energy_range=(0, 0))
            candidate_snapshot = replace(snapshot, active_seen_index=member.seen_index,
                                         members=tuple(members),
                                         remaining_count=snapshot.remaining_count - 1)
        else:
            prior[outgoing] = (pos.foe_hp, pos.foe_energy_upper)
            candidate_snapshot = replace(snapshot, active_seen_index=member.seen_index,
                                         switch_remaining_range=(90, 90))
        observed_fast = tuple(m.move_type for m in option.fast
                              if m.move_id in member.fast_moves_seen)
        candidate_view = replace(
            self.view, public_opponent=candidate_snapshot, opponent_types=member.types,
            opponent_fast_type=(observed_fast[0] if len(observed_fast) == 1
                                and len(member.fast_moves_seen) == 1 else None),
            opponent_combat_options=option, opponent_shields=pos.foe_shields)
        opponent = replace(
            PublicCounterplayContext.from_view(
                candidate_view, forced_replacements=self.forced_replacements),
            sidelined_resources=tuple(
                (idx, hp, energy) for idx, (hp, energy) in sorted(prior.items())))
        initial = opponent.initial()
        foe_hp, foe_energy = incoming_resources or (initial.foe_hp, initial.foe_energy_upper)
        return opponent, replace(
            pos, foe_hp=foe_hp, foe_energy_upper=foe_energy,
            foe_attack_stage=initial.foe_attack_stage, foe_defense_stage=initial.foe_defense_stage)

    def publicly_revealed_counter_switches(self, pos, action):
        """Branch on a previously revealed survivor reacting to our switch."""
        if (action[0] != "switch" or
                self.opponent_switch_status != "revealed_counter_switch_publicly_branched"):
            return ()
        after, _ = self.own_step(pos, action)
        alternatives = []
        for member in self.revealed_opponent_reserves():
            opponent, projected = self.project_opponent_entry(after, member, forced=False)
            label = f"revealed_counter_switch_seen_{member.seen_index}_{member.species_id}"
            alternatives.append((label, opponent, projected))
        return tuple(alternatives)

    def continue_reply(self, label, pos, depth, budget):
        if not self.forced_replacements or pos.foe_hp > 0 or not any(pos.hp):
            return label, self.maximin(pos, depth, budget)
        snapshot = self.view.public_opponent
        if snapshot.remaining_count == 1:
            return label, self.maximin(pos, depth, budget)
        if not pos.hp[pos.active]:
            # Both players choose replacements before seeing the other's.
            return label + ":simultaneous_replacements_unscored", self.utility(pos)
        if depth <= 0:
            return label + ":replacement_beyond_horizon", self.utility(pos)
        reserves = self.revealed_opponent_reserves()
        if len(reserves) != snapshot.remaining_count - 1:
            return label + ":unseen_forced_replacement_unscored", self.utility(pos)
        try:
            replacements = [(member, *self.project_opponent_entry(pos, member, forced=True))
                            for member in reserves]
        except (SpecialMechanicRequired, ValueError) as error:
            return label + ":forced_replacement_unscored:" + str(error), self.utility(pos)
        self.count_branches(budget, len(replacements))
        # Entry itself consumes no decision window and preserves both switch
        # clocks. Only the following action consumes a window.
        return min(((f"{label}:forced_replacement_seen_{member.seen_index}_{member.species_id}",
                     opponent.maximin(projected, depth, budget))
                    for member, opponent, projected in replacements),
                   key=lambda pair: pair[1])

    @staticmethod
    def count_branches(budget, count):
        budget[0] += count
        if budget[0] > MAX_BRANCHES:
            raise UnresolvedCounterplay("branch_limit")

    def worst_continuation(self, pos, action, depth, budget):
        """Evaluate all replies using the correct newly visible foe source."""
        branches = self.branch(pos, action)
        budget[0] += len(branches)
        if budget[0] > MAX_BRANCHES:
            raise UnresolvedCounterplay("branch_limit")
        possible = ([self.continue_reply(label, next_pos, depth, budget)
                     for label, next_pos in branches] if self.forced_replacements else
                    [(label, self.maximin(next_pos, depth, budget))
                     for label, next_pos in branches])
        known = self.publicly_revealed_counter_switches(pos, action)
        budget[0] += len(known)
        if budget[0] > MAX_BRANCHES:
            raise UnresolvedCounterplay("branch_limit")
        possible.extend((
            label, context.maximin(projected, depth, budget)
        ) for label, context, projected in known)
        if not possible:
            raise UnresolvedCounterplay("no_public_reply")
        return min(possible, key=lambda pair: pair[1])

    def maximin(self, pos, depth, budget):
        if depth <= 0 or pos.foe_hp == 0 or not any(pos.hp):
            return self.utility(pos)
        key = pos, depth
        cached = self._continuation_cache.get(key)
        if cached is not None:
            value, branches = cached
            # Keep the same logical search limit even when work is reused.
            budget[0] += branches
            if budget[0] > MAX_BRANCHES:
                raise UnresolvedCounterplay("branch_limit")
            return value
        possible = self.actions(pos)
        if not possible:
            return self.utility(pos)
        starting_budget = budget[0]
        best = float("-inf")
        for action in possible:
            if self.forced_replacements and not self.selectable(action):
                continue
            _, worst = self.worst_continuation(
                pos, action, depth - (action[0] != "replace"), budget)
            best = max(best, worst)
        self._continuation_cache[key] = best, budget[0] - starting_budget
        return best

    def timed_banking_lines(self):
        """Extend the short horizon to each reachable charged energy threshold.

        The *entire* multi-fast wait pays a source-wide incoming damage bound
        using both Fast Attack durations, public energy and possible charged
        races. No shield is assumed spent during the wait. At the earned
        threshold, compare every equipped affordable throw against BOTH call
        and shield, with the existing public CMP and continuation branches.

        Opponent switching/replacement during a longer wait is not solved.
        Only a publicly established last opposing survivor permits selection.
        Stages during the wait and any exhausted bound remain unknown. Failed
        extensions never discard an already evaluated two-window baseline.
        """
        pos = self.initial()
        own = self.view.own[pos.active]
        if own.fast.energy_gain <= 0:
            return ()
        targets = tuple(move for move in own.charged
                        if pos.energy[pos.active] < move.energy_cost <= 100)
        lines = []
        budget = [0]
        snapshot = self.view.public_opponent
        # A contradictory count must not turn an observed bench into a final
        # opponent. Do not use the actual private team to repair the snapshot.
        only_last_opponent = (snapshot.remaining_count == 1 and
                              sum(not member.fainted for member in snapshot.members) == 1)
        effects_unknown = any(move.buff_apply_chance for move in (
            own.fast, *self.fast, *self.charge))
        for target in targets:
            count = ceil((target.energy_cost - pos.energy[pos.active]) / own.fast.energy_gain)
            turns = count * own.fast.turns
            arrival_energy = min(100, pos.energy[pos.active] + count * own.fast.energy_gain)
            throws = tuple(move for move in own.charged
                           if 0 < move.energy_cost <= arrival_energy)
            status = "bounded_last_opponent_bank"
            forecast = None
            projected = None
            if not only_last_opponent:
                status = "opponent_switch_or_replacement_unresolved"
            elif count > MAX_BANK_FAST_ATTACKS:
                status = "bank_fast_attack_limit"
            elif effects_unknown:
                status = "bank_stage_continuation_unknown"
            else:
                forecast = incoming_forecast(
                    self.view, turns, protect=False, returning_charge=False)
                if forecast.hp_loss_upper is None:
                    status = "bank_survival_unknown:" + forecast.status
                elif not forecast.survives_bound:
                    status = "cannot_exclude_knockout_during_bank"
                else:
                    fast_damage = self.outgoing_damage(pos, own.fast)
                    if count * fast_damage >= pos.foe_hp:
                        # Do not credit fast energy after an already guaranteed
                        # farm-down, or pretend a charge can hit a fainted foe.
                        status = "fast_finish_before_charge_target"
                    else:
                        hp, energy = list(pos.hp), list(pos.energy)
                        hp[pos.active] -= forecast.hp_loss_upper
                        energy[pos.active] = arrival_energy
                        # Ignore charged energy expenditure in this *upper*
                        # envelope. Combining maximum pressure and maximum
                        # remaining energy is pessimistic, never hidden truth.
                        foe_gain = max(ceil(turns / fast.turns) * fast.energy_gain
                                       for fast in self.fast)
                        projected = replace(
                            pos, hp=tuple(hp), energy=tuple(energy),
                            foe_hp=pos.foe_hp - count * fast_damage,
                            foe_energy_upper=min(100, pos.foe_energy_upper + foe_gain))
            for throw in throws:
                values = {}
                row_status = status
                if projected is not None:
                    try:
                        for shielding in (False, True) if projected.foe_shields else (False,):
                            replies = self.enemy_replies(
                                projected, "charged", throw,
                                opponent_shield_commitment=shielding)
                            budget[0] += len(replies)
                            if budget[0] > MAX_BRANCHES:
                                raise UnresolvedCounterplay("branch_limit")
                            values[shielding] = min(
                                self.maximin(after, 1, budget) for _, after in replies)
                    except (UnresolvedCounterplay, SpecialMechanicRequired, ValueError) as error:
                        values = {}
                        row_status = "bank_continuation_unknown:" + str(error)
                lines.append(TimedBankingLine(
                    target.move_id, throw.move_id, count, turns, arrival_energy,
                    (pos.hp[pos.active] - forecast.hp_loss_upper
                     if forecast is not None and forecast.hp_loss_upper is not None else None),
                    self.outgoing_damage(projected, target) if projected is not None else None,
                    self.outgoing_damage(projected, throw) if projected is not None else None,
                    values.get(False), values.get(True),
                    min(values.values()) if values else None,
                    bool(values), row_status))
        return tuple(lines)

    def analyze(self, *, prefer_fast_on_tie=False):
        pos = self.initial()
        replacing = pos.hp[pos.active] == 0 and self.forced_replacements
        if replacing and not self.opponent_reserves_known:
            raise UnresolvedCounterplay("own_replacement_alignment_unresolved")
        budget = [0]
        ranked = []
        for action in self.actions(pos):
            worst_reason, worst = self.worst_continuation(pos, action, 1 + replacing, budget)
            ranked.append((action, CandidateResult(action[0],
                           action[1].move_id if action[1] else None,
                           action[2], worst_reason, worst)))
        if not ranked:
            raise UnresolvedCounterplay("no_legal_candidate")
        # Do not claim an opponent-proof voluntary switch when the opponent
        # might immediately counter-switch into an unrevealed teammate.
        selectable = [item for item in ranked if self.selectable(item[0])]
        if not selectable:
            selectable = ranked
        # On exact ties prefer an attack over a switch, then the cheaper
        # of two charges. A switch veto can favor keeping the banked energy.
        preferred_attack = "fast" if prefer_fast_on_tie else "charge"
        chosen, _ = max(selectable, key=lambda entry: (
            entry[1].worst_utility, entry[0][0] == preferred_attack,
            entry[0][0] in ("charge", "fast"),
            -(entry[0][1].energy_cost if entry[0][1] else 0),
            -(entry[0][2] or 0)))
        banking = () if replacing else self.timed_banking_lines()
        bank = max((line for line in banking if line.selectable),
                   key=lambda line: (line.worst_utility, -line.wait_turns,
                                     line.target_move_id, line.throw_move_id), default=None)
        if bank is not None and bank.worst_utility > max(
                result.worst_utility for _, result in selectable) + EPS:
            # Commit only the next legal Fast Attack. Every following public
            # decision recomputes HP/energy, new reveals and all alternatives.
            return CounterplayPlan(
                "fast", None, None, "bounded_timed_bank_last_opponent",
                tuple(result for _, result in ranked), self.opponent_switch_status,
                banking_lines=banking, bank_target_move_id=bank.target_move_id)
        return CounterplayPlan(
            chosen[0], chosen[1], chosen[2],
            ("bounded_two_decision_public_maximin_forced_replacement" if replacing else
             "bounded_two_decision_public_maximin_counter_switch_unscored"
             if self.opponent_switch_status.startswith("possible_unknown_") else
             "bounded_two_decision_public_maximin_opponent_switch_locked"),
            tuple(result for _, result in ranked),
            self.opponent_switch_status,
            banking_lines=banking,
        )


def analyze_public_counterplay(view, *, forced_replacements=False, prefer_fast_on_tie=False) -> CounterplayPlan:
    """Choose charge / one Fast Attack / legal swap by public two-step maximin."""
    try:
        return PublicCounterplayContext.from_view(
            view, forced_replacements=forced_replacements).analyze(prefer_fast_on_tie=prefer_fast_on_tie)
    except (UnresolvedCounterplay, SpecialMechanicRequired, ValueError) as error:
        # When unsupported source detail arises, fail to a clearly labeled
        # existing action instead of manufacturing confident best responses.
        if forced_replacements and view.own[view.active].hp == 0:
            return CounterplayPlan(
                "replace", None, choose_matchup_replacement(view),
                "unknown_public_continuation_baseline:" + str(error), (), "unresolved")
        baseline = choose_charge(view)
        return CounterplayPlan(
            "charge" if baseline else "fast", baseline, None,
            "unknown_public_continuation_baseline:" + str(error),
            (), "unresolved",
        )


def assess_public_counterplay_shield(view, *, forced_replacements=False):
    """One shield commitment vs all legal source threats; follow with own action.

    The defender's shield/call decision NEVER depends on the *actual* queued
    move. Worst-case attacker chooses from source-wide affordable moves, then
    defender may take its best legal next action. No guessed move probabilities.
    """
    base = assess_team_reserve_shield(view)
    if (view.own_shields == 0 or base.reason in {
            "fainted", "intact_disguise_absorbs_first_charge",
            "shield_chip_would_faint_active"}):
        return base
    try:
        context = PublicCounterplayContext.from_view(view, forced_replacements=forced_replacements)
        pos = context.initial()
        legal = tuple(move for move in context.charge
                      if move.energy_cost <= pos.foe_energy_upper)
        if not legal:
            return base
        if len(legal) > 16:
            raise UnresolvedCounterplay("unbounded_source_charged_options")
        budget = [0]
        values = {}
        for shielding in (False, True):
            outcomes = []
            for move in legal:
                projected = context.after_opponent_move(pos, move, shielding)
                outcomes.extend(context.maximin(next_pos, 1, budget)
                                for _, next_pos in context.effect_options(
                                    projected, move, own_attacking=False))
            values[shielding] = min(outcomes)
        use = values[True] > values[False] + EPS
        return PublicShieldDecision(use, "counterplay_maximin_shield" if use else
                                    "counterplay_maximin_call",
                                    base.energy_range, base.credible_lethal_moves,
                                    knowledge_status="public_source_two_step_maximin_not_human_calibration")
    except (UnresolvedCounterplay, SpecialMechanicRequired, ValueError):
        return replace(base, reason="counterplay_unresolved_keep_public_reserve:" + base.reason)
