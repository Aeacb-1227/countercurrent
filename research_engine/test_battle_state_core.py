import math
import unittest

from battle_state_core import (
    CmpTieRequired, Combatant, DEEP_RESISTED, Move, PVP_BONUS, RESISTED, SHADOW_ATTACK,
    STAB, SUPER_EFFECTIVE, SWITCH_CLOCK_TURNS, apply_move_effect, cmp_order, ordinary_damage,
    resolve_charged_exchange, resolve_charged_move, resolve_simultaneous_fast_moves,
    stage_multiplier, type_effectiveness, voluntary_swap,
)


def mon(name="a", atk=120, defense=120, hp=120, energy=100, shields=1, types=("normal",), shadow=False):
    return Combatant(name, tuple(types), atk, defense, hp, hp, energy, shields, shadow=shadow)


class BattleStateCoreTests(unittest.TestCase):
    def test_stage_multipliers_current_formula(self):
        self.assertEqual(stage_multiplier(0),1.0)
        self.assertEqual(stage_multiplier(4),2.0)
        self.assertEqual(stage_multiplier(-4),0.5)
        self.assertAlmostEqual(stage_multiplier(2),1.5)
        self.assertAlmostEqual(stage_multiplier(-2),4/6)

    def test_type_effectiveness_including_immunity_step(self):
        self.assertAlmostEqual(type_effectiveness("water",("fire",)),SUPER_EFFECTIVE)
        self.assertAlmostEqual(type_effectiveness("water",("grass",)),RESISTED)
        self.assertAlmostEqual(type_effectiveness("normal",("ghost",)),DEEP_RESISTED)
        self.assertAlmostEqual(type_effectiveness("water",("fire","rock")),SUPER_EFFECTIVE**2)

    def test_ordinary_damage_exact_floor_formula(self):
        a=mon(types=("water",)); b=mon(types=("fire",))
        m=Move("W", "water", 50, energy_cost=35)
        expected=math.floor(50*STAB*(120/120)*SUPER_EFFECTIVE*1*1*0.5*PVP_BONUS)+1
        self.assertEqual(ordinary_damage(a,b,m),expected)

    def test_shadow_changes_damage_not_cmp_attack(self):
        a=mon(atk=100,types=("normal",),shadow=True); b=mon(atk=105,types=("normal",))
        m=Move("H","normal",50,energy_cost=35)
        self.assertGreater(a.damage_attack,a.attack)
        self.assertEqual(cmp_order(a,b),("b","a"))
        self.assertGreater(ordinary_damage(a,b,m),0)

    def test_shield_reduces_damage_to_one_but_effect_still_applies(self):
        a=mon(energy=100); b=mon(shields=1)
        m=Move("DEBUFF","normal",100,energy_cost=40,buff_apply_chance=1,buff_target="opponent",buffs=(0,-1))
        r=resolve_charged_move(a,b,m,shield=True)
        self.assertEqual(r.damage,1)
        self.assertEqual(r.defender.hp,b.max_hp-1)
        self.assertEqual(r.defender.shields,0)
        self.assertEqual(r.defender.defense_stage,-1)

    def test_chance_effect_requires_explicit_branch(self):
        a=mon(); b=mon()
        m=Move("RNG","normal",50,energy_cost=35,buff_apply_chance=.5,buff_target="self",buffs=(1,0))
        with self.assertRaises(ValueError): resolve_charged_move(a,b,m)
        yes=resolve_charged_move(a,b,m,effect_applies=True)
        no=resolve_charged_move(a,b,m,effect_applies=False)
        self.assertEqual(yes.attacker.attack_stage,1)
        self.assertEqual(no.attacker.attack_stage,0)

    def test_simultaneous_fast_moves_both_land_and_gain_energy(self):
        a=Combatant("a",("normal",),100,100,10,1,0,0)
        b=Combatant("b",("normal",),100,100,10,1,0,0)
        m=Move("F","normal",20,energy_gain=8,turns=1)
        r=resolve_simultaneous_fast_moves(a,m,b,m)
        self.assertTrue(r.a.fainted and r.b.fainted)
        self.assertEqual(r.a.energy,8)
        self.assertEqual(r.b.energy,8)

    def test_cmp_uses_underlying_attack_and_tie_is_explicit_branch(self):
        a=mon(atk=100); b=mon(atk=100)
        with self.assertRaises(CmpTieRequired): cmp_order(a,b)
        self.assertEqual(cmp_order(a,b,tie_breaker="a"),("a","b"))

    def test_first_cmp_ko_prevents_second_charge(self):
        a=Combatant("a",("normal",),130,80,50,50,100,0)
        b=Combatant("b",("normal",),120,80,10,10,100,0)
        nuke=Move("N","normal",200,energy_cost=40)
        r=resolve_charged_exchange(a,nuke,b,nuke)
        self.assertEqual(r.order,("a",))
        self.assertTrue(r.b.fainted)
        self.assertEqual(r.second_damage,0)

    def test_already_fainted_actors_cannot_initiate_or_receive_attacks(self):
        # Distinguish a simultaneous KO (both start alive; both complete)
        # from an impossible new attack from/to a Pokémon at 0 HP.
        live_a, live_b = mon(name="a"), mon(name="b")
        faint_a = live_a.with_hp_delta(-live_a.max_hp)
        faint_b = live_b.with_hp_delta(-live_b.max_hp)
        charged = Move("CHARGED", "normal", 50, energy_cost=35)
        fast = Move("FAST", "normal", 6, energy_gain=8, turns=1)
        for attacker, defender in (
            (faint_a, live_b), (live_a, faint_b),
        ):
            with self.subTest(phase="charged", attacker=attacker.hp,
                              defender=defender.hp):
                with self.assertRaises(ValueError):
                    resolve_charged_move(attacker, defender, charged)
        for a, b in ((faint_a, live_b), (live_a, faint_b)):
            with self.subTest(phase="fast", a=a.hp, b=b.hp):
                with self.assertRaises(ValueError):
                    resolve_simultaneous_fast_moves(a, fast, b, fast)
        with self.assertRaises(ValueError):
            resolve_charged_exchange(faint_a, charged, live_b, charged)

    def test_obstruct_applies_one_stage_to_each_target_not_double_self(self):
        # PvPoke source includes BOTH legacy buffs and explicit target vectors.
        # Treat explicit buffsSelf/buffsOpponent as authoritative for 'both'.
        obstruct = Move.from_gm({
            "moveId": "OBSTRUCT", "type": "dark", "power": 15,
            "energy": 40, "turns": 1,
            "buffs": [0, 1], "buffsSelf": [0, 1],
            "buffsOpponent": [0, -1], "buffTarget": "both",
            "buffApplyChance": "1",
        })
        a = mon(energy=100)
        b = mon(shields=1)
        result = resolve_charged_move(a, b, obstruct, shield=True)
        self.assertEqual(result.attacker.defense_stage, 1)
        self.assertEqual(result.defender.defense_stage, -1)
        self.assertEqual(result.defender.shields, 0)
        self.assertEqual(result.defender.hp, b.hp - 1)
        # Repeated uses stack one stage per actual cast rather than +2.
        again = resolve_charged_move(
            result.attacker.with_energy_delta(40),
            result.defender.with_hp_delta(10), obstruct,
        )
        self.assertEqual(again.attacker.defense_stage, 2)
        self.assertEqual(again.defender.defense_stage, -2)

    def test_both_target_without_explicit_vectors_rejected(self):
        invalid = Move("BOTH", "dark", 15, energy_cost=40,
                       buffs=(0, 1), buff_target="both",
                       buff_apply_chance=1)
        with self.assertRaisesRegex(Exception, "Both-target"):
            resolve_charged_move(mon(), mon(), invalid)

    def test_unknown_types_and_impossible_stats_fail_closed(self):
        for attack, defender in (
            ("madeup", ("fire",)), ("fire", ("madeup",)),
            ("fire", (None,)),
        ):
            with self.subTest((attack, defender)), self.assertRaises(ValueError):
                type_effectiveness(attack, defender)
        # Pinned monotypes use a supported "none" secondary sentinel.
        self.assertAlmostEqual(type_effectiveness("water", ("fire", "none")),
                               SUPER_EFFECTIVE)
        for atk, defense in ((float("nan"), 100), (100, float("inf")),
                             (100, 0), (-2, 100)):
            with self.subTest((atk, defense)), self.assertRaises(ValueError):
                Combatant("invalid", ("normal",), atk, defense, 100, 100)
        for power in (float("nan"), float("inf"), -5):
            with self.subTest(power=power), self.assertRaises(ValueError):
                Move("BAD", "normal", power, energy_cost=35)
        for bad in (
            {"moveId": "BAD", "type": "normal", "power": 10,
             "energyGain": 7, "turns": 0},
            {"moveId": "BAD", "type": "normal", "power": 10,
             "energyGain": 7, "turns": -1},
            {"moveId": "BAD", "type": "normal", "power": 10,
             "energyGain": 7, "turns": 1.5},
            {"moveId": "BAD", "type": "normal", "power": 10,
             "energyGain": 7.5, "turns": 1},
            {"moveId": "BAD", "type": "normal", "power": 10,
             "energy": 35, "turns": 1, "buffs": [1.5, 0]},
            {"moveId": "BAD", "type": "normal", "power": 10,
             "energy": 35, "turns": 1, "isMegaMove": "false"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Move.from_gm(bad)

    def test_unverified_branch_flags_cannot_override_game_rules(self):
        a, b = mon(energy=100), mon(shields=2)
        guaranteed = Move("ICY_WIND_LIKE", "ice", 50, energy_cost=40,
                          buffs=( -1, 0), buff_target="opponent",
                          buff_apply_chance=1)
        no_effect = Move("NORMAL_CHARGE", "normal", 50, energy_cost=40)
        for shield in ("false", 0, 1, None):
            with self.subTest(shield=shield), self.assertRaises(ValueError):
                resolve_charged_move(a, b, no_effect, shield=shield)
        for applied in ("false", 1, 0, []):
            with self.subTest(applied=applied), self.assertRaises(ValueError):
                resolve_charged_move(a, b, guaranteed,
                                     effect_applies=applied)
        with self.assertRaisesRegex(ValueError, "guaranteed"):
            resolve_charged_move(a, b, guaranteed, effect_applies=False)
        with self.assertRaisesRegex(ValueError, "impossible"):
            resolve_charged_move(a, b, no_effect, effect_applies=True)
        self.assertEqual(
            resolve_charged_move(a, b, guaranteed).defender.attack_stage, -1)
        with self.assertRaisesRegex(ValueError, "explicit boolean"):
            voluntary_swap(a, post_charged_queued="false")

    def test_every_pinned_source_move_and_defensive_type_is_valid(self):
        import json
        from pathlib import Path
        source = Path(__file__).resolve().parent.parent / "data" / "pvpoke" / "gamemaster.json"
        catalog = json.loads(source.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(catalog["moves"]), 300)
        self.assertGreaterEqual(len(catalog["pokemon"]), 1500)
        for raw in catalog["moves"]:
            with self.subTest(move=raw["moveId"]):
                move = Move.from_gm(raw)
                self.assertEqual(move.move_id, raw["moveId"])
        for pokemon in catalog["pokemon"]:
            with self.subTest(species=pokemon["speciesId"]):
                monotypes = tuple(pokemon["types"])
                self.assertTrue(1 <= len(monotypes) <= 2)
                for attack_type in (
                    "normal", "fire", "water", "electric", "grass", "ice",
                    "fighting", "poison", "ground", "flying", "psychic",
                    "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy"
                ):
                    self.assertGreater(type_effectiveness(attack_type, monotypes), 0)

    def test_negative_damage_cannot_heal_opponent(self):
        a, b = mon(), mon()
        move = Move("CHARGE", "normal", 70, energy_cost=35)
        for kw in ({"charge_multiplier": -1}, {"mega_move_multiplier": -1},
                   {"charge_multiplier": float("nan")},
                   {"mega_move_multiplier": float("inf")},):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                ordinary_damage(a, b, move, **kw)
        # Undercharge to zero is explicitly representable as minimum damage.
        self.assertEqual(ordinary_damage(a, b, move, charge_multiplier=0), 1)
        with self.assertRaises(ValueError):
            stage_multiplier(0.5)
        with self.assertRaises(ValueError):
            stage_multiplier(True)

    def test_voluntary_swap_cost_and_post_charge_exception(self):
        a=mon()
        x,cost=voluntary_swap(a)
        self.assertEqual(cost,1)
        self.assertEqual(x.switch_cooldown_turns,SWITCH_CLOCK_TURNS)
        b=mon()
        y,cost2=voluntary_swap(b,post_charged_queued=True)
        self.assertEqual(cost2,0)
        self.assertEqual(y.switch_cooldown_turns,SWITCH_CLOCK_TURNS)


if __name__=="__main__": unittest.main()