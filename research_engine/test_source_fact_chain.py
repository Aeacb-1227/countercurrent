"""Independent source-to-simulation checks for the pinned PvPoke snapshot.

Expected damage, CP, and type multipliers are written out in this file from
DamageCalculator.js and Pokemon.js at commit c15fb6f7. They are not imported
from the implementation under test. Agreement with that commit is not live
Niantic certification, and the unverified-boundary list stays explicit.
"""
import hashlib
import json
import math
import sys
import unittest
from pathlib import Path

from battle_state_core import (
    MAX_STAGE, MEGA_BONUS, PVP_BONUS, RESISTED, SHADOW_ATTACK, SHADOW_DEFENSE,
    STAB, SUPER_EFFECTIVE, Combatant, DEEP_RESISTED, Move, ordinary_damage,
    resolve_charged_move, stage_multiplier, type_effectiveness,
)
from pinned_pvpoke_scalars import DAMAGE_WINDOW
from live_battle_data_adapter import (
    SHADOW_ATTACK_MULTIPLIER, SHADOW_DEFENSE_MULTIPLIER, STAB_MULTIPLIER,
    LiveBattleDataAdapter,
)
from ordinary_team_battle import MEGA_BONUS as MEMBER_BONUS, Member
from phase_trace_parity import capture_phase
from source_fact_chain import (
    CPM_PATH, DEPENDENCY_CHAIN, GAMMASTER_PATH, PREDECESSOR_REVIEW_PATH,
    REVIEW_PATH, UNVERIFIED_BOUNDARIES, dependency_files_exist,
    load_pinned_gamemaster, slot_census,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from countercurrent.catalog import battle_stats, load_reference_cpm  # noqa: E402
from countercurrent.experiments import modeled_member, parse_build  # noqa: E402
from countercurrent.rulesets import ruleset_preflight  # noqa: E402

# Literals transcribed from DamageCalculator.js, not from pinned_pvpoke_scalars.
LITERAL_BONUS = 1.2999999523162841796875
LITERAL_SUPER = 1.60000002384185791015625
LITERAL_RESISTED = 0.625
LITERAL_DEEP = 0.390625
LITERAL_STAB = 1.2000000476837158203125
LITERAL_SHADOW_ATTACK = 1.2
LITERAL_SHADOW_DEFENSE = 0.83333331
LITERAL_MEGA = (
    1.0,
    1.10000002384185791015625,
    1.2000000476837158203125,
    1.2999999523162841796875,
)

# Defender-centric chart transcribed from DamageCalculator.getTypeTraits.
DEFENDER_TRAITS = {
    "normal": {"resist": set(), "weak": {"fighting"}, "immune": {"ghost"}},
    "fighting": {"resist": {"rock", "bug", "dark"}, "weak": {"flying", "psychic", "fairy"}, "immune": set()},
    "flying": {"resist": {"fighting", "bug", "grass"}, "weak": {"rock", "electric", "ice"}, "immune": {"ground"}},
    "poison": {"resist": {"fighting", "poison", "bug", "fairy", "grass"}, "weak": {"ground", "psychic"}, "immune": set()},
    "ground": {"resist": {"poison", "rock"}, "weak": {"water", "grass", "ice"}, "immune": {"electric"}},
    "rock": {"resist": {"normal", "flying", "poison", "fire"}, "weak": {"fighting", "ground", "steel", "water", "grass"}, "immune": set()},
    "bug": {"resist": {"fighting", "ground", "grass"}, "weak": {"flying", "rock", "fire"}, "immune": set()},
    "ghost": {"resist": {"poison", "bug"}, "weak": {"ghost", "dark"}, "immune": {"normal", "fighting"}},
    "steel": {"resist": {"normal", "flying", "rock", "bug", "steel", "grass", "psychic", "ice", "dragon", "fairy"},
              "weak": {"fighting", "ground", "fire"}, "immune": {"poison"}},
    "fire": {"resist": {"bug", "steel", "fire", "grass", "ice", "fairy"}, "weak": {"ground", "rock", "water"}, "immune": set()},
    "water": {"resist": {"steel", "fire", "water", "ice"}, "weak": {"grass", "electric"}, "immune": set()},
    "grass": {"resist": {"ground", "water", "grass", "electric"}, "weak": {"flying", "poison", "bug", "fire", "ice"}, "immune": set()},
    "electric": {"resist": {"flying", "steel", "electric"}, "weak": {"ground"}, "immune": set()},
    "psychic": {"resist": {"fighting", "psychic"}, "weak": {"bug", "ghost", "dark"}, "immune": set()},
    "ice": {"resist": {"ice"}, "weak": {"fighting", "fire", "steel", "rock"}, "immune": set()},
    "dragon": {"resist": {"fire", "water", "grass", "electric"}, "weak": {"dragon", "ice", "fairy"}, "immune": set()},
    "dark": {"resist": {"ghost", "dark"}, "weak": {"fighting", "fairy", "bug"}, "immune": {"psychic"}},
    "fairy": {"resist": {"fighting", "bug", "dark"}, "weak": {"poison", "steel"}, "immune": {"dragon"}},
}
TYPES = tuple(DEFENDER_TRAITS)


def reference_effectiveness(attack: str, defenders: tuple[str, ...]) -> float:
    multiplier = 1.0
    for defender in defenders:
        if defender == "none":
            continue
        traits = DEFENDER_TRAITS[defender]
        if attack in traits["immune"]:
            multiplier *= LITERAL_DEEP
        elif attack in traits["weak"]:
            multiplier *= LITERAL_SUPER
        elif attack in traits["resist"]:
            multiplier *= LITERAL_RESISTED
    return multiplier


def reference_stage(stage: int) -> float:
    return (4.0 + stage) / 4.0 if stage >= 0 else 4.0 / (4.0 - stage)


def reference_damage(power, attack, defense, effectiveness, *, stab=1.0,
                     charge=1.0, mega=1.0, attack_stage=0, defense_stage=0,
                     shadow_attack=False, shadow_defense=False) -> int:
    used_attack = attack * reference_stage(attack_stage) * (
        LITERAL_SHADOW_ATTACK if shadow_attack else 1.0)
    used_defense = defense * reference_stage(defense_stage) * (
        LITERAL_SHADOW_DEFENSE if shadow_defense else 1.0)
    raw = (power * stab * (used_attack / used_defense) * effectiveness
           * charge * mega * 0.5 * LITERAL_BONUS)
    return math.floor(raw) + 1


def reference_stats(base, ivs, cpm):
    """GO CP/HP floor written out from the published product, plus minimum 10.

    Pinned Pokemon.js calculateCP omits the minimum-10 clamp. Catalog applies it.
    """
    attack_iv, defense_iv, stamina_iv = ivs
    attack = (base["atk"] + attack_iv) * cpm
    defense = (base["def"] + defense_iv) * cpm
    stamina = base["hp"] + stamina_iv
    raw_cp = math.floor((base["atk"] + attack_iv) * math.sqrt(base["def"] + defense_iv)
                        * math.sqrt(stamina) * cpm * cpm / 10)
    return attack, defense, max(10, math.floor(stamina * cpm)), max(10, raw_cp), raw_cp


class SourceFactChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = load_pinned_gamemaster()
        cls.census = slot_census(cls.raw)
        cls.cpms = load_reference_cpm()
        cls.adapter = LiveBattleDataAdapter(cls.raw, cls.cpms)
        cls.review = json.loads(REVIEW_PATH.read_text(encoding="utf-8"))
        cls.predecessor = json.loads(PREDECESSOR_REVIEW_PATH.read_text(encoding="utf-8"))

    def test_dependency_files_and_reviewed_snapshot_identity(self):
        self.assertGreaterEqual(len(DEPENDENCY_CHAIN), 8)
        self.assertEqual(dependency_files_exist(), ())
        self.assertTrue(CPM_PATH.is_file())
        archive = ROOT / "data" / "pvpoke" / "gamemaster-2026-10-29.json"
        archive_sha = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.assertEqual(archive_sha, self.review["promoted_sha256"])
        self.assertEqual(json.loads(archive.read_text())["timestamp"], self.review["source_timestamp"])
        self.assertEqual(self.review["upstream_commit"],
                         "6477226670913974993c1f7c936331d55cd7d893")
        self.assertEqual(self.review["previous_sha256"], self.predecessor["promoted_sha256"])
        self.assertEqual(self.predecessor["upstream_commit"],
                         "c15fb6f7e8613169740d904d6f96baa1824de480")
        self.assertEqual(self.census["sha256"],
                         "1d8cac793e5828ee7f8e5bec784193fcb756a0a9c4fc012b4a07dd378583ca8d")
        self.assertEqual(self.raw["timestamp"], "2026-11-12 03:17:57")
        self.assertEqual((self.census["species_count"], self.census["move_count"]), (1753, 357))
        self.assertFalse(self.review["independent_game_parity_verified"])

    def test_transcribed_scalars_match_the_modules_that_consume_them(self):
        self.assertEqual(PVP_BONUS, LITERAL_BONUS)
        self.assertEqual(SUPER_EFFECTIVE, LITERAL_SUPER)
        self.assertEqual(RESISTED, LITERAL_RESISTED)
        self.assertEqual(DEEP_RESISTED, LITERAL_DEEP)
        self.assertEqual(STAB, LITERAL_STAB)
        self.assertEqual(SHADOW_ATTACK, LITERAL_SHADOW_ATTACK)
        self.assertEqual(SHADOW_DEFENSE, LITERAL_SHADOW_DEFENSE)
        self.assertEqual(MEGA_BONUS, LITERAL_MEGA)
        self.assertEqual(STAB_MULTIPLIER, LITERAL_STAB)
        self.assertEqual(DAMAGE_WINDOW, 0.5)
        self.assertEqual(SHADOW_ATTACK_MULTIPLIER, LITERAL_SHADOW_ATTACK)
        self.assertEqual(SHADOW_DEFENSE_MULTIPLIER, LITERAL_SHADOW_DEFENSE)
        self.assertNotEqual(STAB_MULTIPLIER, 1.2)
        self.assertNotEqual(MEGA_BONUS[1], 1.1)
        self.assertNotEqual(MEGA_BONUS[2], 1.2)
        self.assertNotEqual(MEGA_BONUS[3], 1.3)
        self.assertIs(MEMBER_BONUS, MEGA_BONUS)

    def test_settings_match_party_size_and_stage_divisor(self):
        settings = self.census["settings"]
        self.assertEqual(settings, {"partySize": 3, "maxBuffStages": 4, "buffDivisor": 4})
        self.assertEqual(reference_stage(1), (settings["buffDivisor"] + 1) / settings["buffDivisor"])
        self.assertEqual(reference_stage(settings["maxBuffStages"]), 2.0)
        self.assertEqual(reference_stage(-settings["maxBuffStages"]), 0.5)
        self.assertEqual(MAX_STAGE, settings["maxBuffStages"])
        for stage in range(-settings["maxBuffStages"], settings["maxBuffStages"] + 1):
            self.assertEqual(stage_multiplier(stage), reference_stage(stage))

    def test_move_slots_match_ordinary_fast_and_charged_energy_rules(self):
        exceptional = {(row["species_id"], row["move_id"])
                       for row in self.census["exceptional_fast_slots"]}
        self.assertEqual(exceptional, {("ditto", "TRANSFORM"), ("magearna", "STRUGGLE")})
        self.assertEqual(self.census["fast_turns_present"], (1, 2, 3, 4, 5))
        self.assertEqual(self.census["ordinary_fast_with_buffs"], ())
        self.assertEqual(self.census["nonordinary_charged_slots"], ())
        extra = {(row["species_id"], row["move_id"], row["damage_method"])
                 for row in self.census["extra_non_mega_slots"]}
        self.assertEqual(extra, {
            ("clefable_mega", "MOONBLAST_PLUS", None),
            ("cramorant", "GULP_MISSILE_ARROKUDA", "percentMaxHP"),
            ("cramorant", "GULP_MISSILE_PIKACHU", "percentMaxHP"),
            ("cramorant_gorging", "GULP_MISSILE_PIKACHU", "percentMaxHP"),
            ("cramorant_gulping", "GULP_MISSILE_ARROKUDA", "percentMaxHP"),
        })
        self.assertTrue(self.census["extra_mega_slots"])
        self.assertTrue(all(row["is_mega_move"] for row in self.census["extra_mega_slots"]))

    def test_present_nonboolean_mega_flag_is_rejected_before_use(self):
        base = {"moveId": "EXAMPLE", "type": "normal", "power": 10, "energy": 35, "turns": 1}
        self.assertFalse(Move.from_gm(base).is_mega_move)
        self.assertTrue(Move.from_gm({**base, "isMegaMove": True}).is_mega_move)
        with self.assertRaisesRegex(ValueError, "Mega move flag"):
            Move.from_gm({**base, "isMegaMove": "false"})
        close_combat = next(row for row in self.raw["moves"] if row["moveId"] == "CLOSE_COMBAT")
        self.assertEqual(close_combat["buffApplyChance"], "1")
        self.assertEqual(Move.from_gm(close_combat).buff_apply_chance, 1.0)
        ancient = next(row for row in self.raw["moves"] if row["moveId"] == "ANCIENT_POWER")
        self.assertEqual(ancient["buffApplyChance"], ".1")
        self.assertEqual(Move.from_gm(ancient).buff_apply_chance, 0.1)
        with self.assertRaisesRegex(ValueError, "buff chance"):
            Move.from_gm({**base, "buffApplyChance": True})
        with self.assertRaisesRegex(ValueError, "buff chance"):
            Move.from_gm({**base, "buffApplyChance": "sometimes"})

    def test_every_form_reference_and_fixed_spread_matches_independent_stats(self):
        level_index = round((25 - 1) * 2)
        fixed_cpm = self.cpms[level_index]
        for species in self.raw["pokemon"]:
            base = species["baseStats"]
            level, attack_iv, defense_iv, stamina_iv = species["defaultIVs"]["cp1500"]
            ivs = (attack_iv, defense_iv, stamina_iv)
            cpm = self.cpms[round((level - 1) * 2)]
            attack, defense, hp, cp, raw_cp = reference_stats(base, ivs, cpm)
            self.assertGreaterEqual(raw_cp, 10, species["speciesId"])
            produced = battle_stats(species, ivs, level, self.cpms)
            self.assertEqual((produced.attack, produced.defense, produced.hp, produced.cp),
                             (attack, defense, hp, cp), species["speciesId"])
            reference = self.adapter.reference_stats(species)
            self.assertEqual((reference.attack, reference.defense, reference.hp, reference.cp),
                             (attack, defense, hp, cp), species["speciesId"])
            shadow = "shadow" in species.get("tags", [])
            self.assertEqual(reference.effective_attack,
                             attack * (LITERAL_SHADOW_ATTACK if shadow else 1.0))
            self.assertEqual(reference.effective_defense,
                             defense * (LITERAL_SHADOW_DEFENSE if shadow else 1.0))
            self.assertEqual(reference.stat_product, attack * defense * hp)
            fixed = battle_stats(species, (7, 8, 9), 25, self.cpms)
            expected = reference_stats(base, (7, 8, 9), fixed_cpm)
            self.assertEqual((fixed.attack, fixed.defense, fixed.hp, fixed.cp), expected[:4],
                             species["speciesId"])
        tiny = {"speciesId": "tiny", "baseStats": {"atk": 1, "def": 1, "hp": 1}}
        raw_cp = reference_stats(tiny["baseStats"], (0, 0, 0), self.cpms[0])[4]
        self.assertLess(raw_cp, 10)
        self.assertEqual(battle_stats(tiny, (0, 0, 0), 1, self.cpms).cp, 10)
        self.assertEqual(self.adapter.cp(tiny, 1, (0, 0, 0)), 10)

    def test_type_chart_matches_defender_centric_pvpoke_traits(self):
        mismatches = []
        profiles = [(type_name,) for type_name in TYPES]
        profiles += [(first, "none") for first in TYPES]
        profiles += [(first, second) for first in TYPES for second in TYPES if first != second]
        for attack in TYPES:
            for profile in profiles:
                expected = reference_effectiveness(attack, profile)
                produced = type_effectiveness(attack, profile)
                if produced != expected:
                    mismatches.append((attack, profile, produced, expected))
        self.assertEqual(mismatches[:8], [])
        self.assertEqual(mismatches, [])

    def test_ordinary_damage_matches_transcribed_formula_for_every_ordinary_move(self):
        moves = {move["moveId"]: move for move in self.raw["moves"]}
        checked = 0
        for move_id, source in moves.items():
            if source.get("damageMethod"):
                produced = Move.from_gm(source)
                with self.assertRaises(Exception):
                    ordinary_damage(
                        Combatant("a", ("normal",), 100, 100, 100, 100),
                        Combatant("b", ("normal",), 100, 100, 100, 100),
                        produced)
                continue
            move = Move.from_gm(source)
            neutral_types = ("bug",) if move.move_type != "bug" else ("water",)
            cases = (
                {"types": neutral_types, "stab": 1.0, "shadow": False, "stage": 0},
                {"types": (move.move_type,), "stab": LITERAL_STAB, "shadow": False, "stage": 0},
                {"types": (move.move_type,), "stab": LITERAL_STAB, "shadow": True, "stage": 2},
                {"types": neutral_types, "stab": 1.0, "shadow": False, "stage": -2},
            )
            mega_values = LITERAL_MEGA if move.is_mega_move else (1.0,)
            for mega in mega_values:
                for case in cases:
                    attacker = Combatant("a", case["types"], 150, 100, 200, 200,
                                         shadow=case["shadow"], attack_stage=case["stage"])
                    defender = Combatant("b", ("normal",), 100, 90, 200, 200,
                                         shadow=case["shadow"], defense_stage=case["stage"])
                    expected = reference_damage(
                        move.power, 150, 90,
                        reference_effectiveness(move.move_type, ("normal",)),
                        stab=case["stab"], mega=mega, attack_stage=case["stage"],
                        defense_stage=case["stage"], shadow_attack=case["shadow"],
                        shadow_defense=case["shadow"])
                    produced = ordinary_damage(
                        attacker, defender, move,
                        mega_move_multiplier=mega if move.is_mega_move else None)
                    self.assertEqual(produced, expected, move_id)
            if move.is_charged:
                chance = move.buff_apply_chance
                shielded = resolve_charged_move(
                    Combatant("a", ("normal",), 100, 100, 100, 100, energy=100),
                    Combatant("b", ("normal",), 100, 100, 100, 100, shields=1),
                    move, shield=True,
                    effect_applies=False if 0 < chance < 1 else None,
                    mega_move_multiplier=LITERAL_MEGA[0] if move.is_mega_move else None)
                self.assertEqual(shielded.damage, 1)
                self.assertEqual(shielded.attacker.energy, 100 - move.energy_cost)
            checked += 1
        self.assertGreater(checked, 300)

    def test_nominal_mega_ratio_differs_at_a_floor_boundary_and_is_rejected(self):
        move = Move("BOUNDARY", "normal", 100, energy_cost=50, is_mega_move=True)
        attacker = Combatant("a", ("normal",), 150, 100, 200, 200, energy=50)
        defender = Combatant("b", ("normal",), 100, 90, 200, 200)
        pinned = ordinary_damage(attacker, defender, move, mega_move_multiplier=LITERAL_MEGA[3])
        nominal = reference_damage(100, 150, 90, 1.0, stab=LITERAL_STAB, mega=1.3)
        self.assertEqual(pinned, reference_damage(100, 150, 90, 1.0, stab=LITERAL_STAB,
                                                  mega=LITERAL_MEGA[3]))
        self.assertNotEqual(pinned, nominal)
        self.assertEqual((pinned, nominal), (169, 170))
        fast = Move("FAST", "normal", 1, energy_gain=1, turns=1)
        charged = (Move("ONE", "normal", 10, energy_cost=35), move)
        with self.assertRaisesRegex(Exception, "float32"):
            Member(attacker, fast, charged, mega_third_enabled=True, mega_move_multiplier=1.3)
        with self.assertRaisesRegex(Exception, "float32"):
            Member(attacker, fast, charged, mega_third_enabled=True, mega_move_multiplier=True)
        accepted = Member(attacker, fast, charged, mega_third_enabled=True,
                          mega_move_multiplier=LITERAL_MEGA[3])
        self.assertEqual(accepted.mega_move_multiplier, LITERAL_MEGA[3])

    def test_modeled_mega_member_uses_the_pinned_bonus_table(self):
        from countercurrent.catalog import Catalog
        catalog = Catalog(self.raw)
        rules = ruleset_preflight(
            {"format_id": "mega great", "ruleset_id": "mega_great_1500_v1"},
            catalog=catalog)
        specimen = {"species_id": "greninja_mega", "fast_move": "WATER_SHURIKEN",
                    "charged_moves": ["BRUTAL_SWING", "HYDRO_CANNON"],
                    "ivs": [4, 11, 15], "level": 12.5, "mega_level": 4}
        member = modeled_member(catalog, parse_build(catalog, specimen), self.cpms, ruleset=rules)
        self.assertEqual(member.mega_move_multiplier, LITERAL_MEGA[3])
        default_raw = {key: value for key, value in specimen.items() if key != "mega_level"}
        default = modeled_member(catalog, parse_build(catalog, default_raw), self.cpms, ruleset=rules)
        self.assertEqual(default.mega_move_multiplier, LITERAL_MEGA[2])

    def test_catalog_stats_reach_the_phase_snapshot_unchanged(self):
        species = next(row for row in self.raw["pokemon"] if row["speciesId"] == "venusaur")
        level, attack_iv, defense_iv, stamina_iv = species["defaultIVs"]["cp1500"]
        stats = battle_stats(species, (attack_iv, defense_iv, stamina_iv), level, self.cpms)
        fast = Move.from_gm(next(row for row in self.raw["moves"] if row["moveId"] == "VINE_WHIP"))
        charged = Move.from_gm(next(row for row in self.raw["moves"] if row["moveId"] == "SLUDGE_BOMB"))
        fighter = Combatant("venusaur", tuple(species["types"]), stats.attack, stats.defense,
                            stats.hp, stats.hp)
        other = Combatant("target", ("normal",), 100, 100, 200, 200)
        expected = reference_damage(
            fast.power, stats.attack, 100,
            reference_effectiveness(fast.move_type, ("normal",)),
            stab=LITERAL_STAB)
        self.assertEqual(ordinary_damage(fighter, other, fast), expected)
        from ordinary_team_battle import SideState
        blank = Combatant("bench", ("grass", "poison"), 100, 100, 100, 100)
        side = SideState((
            Member(fighter, fast, (charged,)),
            Member(blank, fast, (charged,)),
            Member(blank, fast, (charged,)),
        ))
        other_side = SideState((
            Member(other, fast, (charged,)),
            Member(blank, fast, (charged,)),
            Member(blank, fast, (charged,)),
        ))
        snapshot = capture_phase("ready", side, other_side, 0)
        stored = snapshot["a"]["members"][0]
        self.assertEqual(stored["attack"], stats.attack)
        self.assertEqual(stored["defense"], stats.defense)
        self.assertEqual(stored["hp"], stats.hp)
        self.assertEqual(stored["fast_move_id"], "VINE_WHIP")

    def test_unverified_boundaries_stay_named_and_open(self):
        identifiers = {row["id"] for row in UNVERIFIED_BOUNDARIES}
        self.assertTrue({
            "live_2026_replay_traces",
            "post_charge_swap_while_own_fast_pending",
            "charge_ko_suppresses_finishing_fast",
            "switch_cooldown_length",
            "cmp_not_in_2026_announcement",
            "exceptional_forms_and_third_slot",
            "bool_isMegaMove_not_a_demonstrated_defect",
            "no_new_gamemaster_promotion",
        } <= identifiers)
        self.assertTrue(all(row["reason"] for row in UNVERIFIED_BOUNDARIES))


if __name__ == "__main__":
    unittest.main()
