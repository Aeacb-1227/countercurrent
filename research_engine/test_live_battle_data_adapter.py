import json
import unittest

from live_battle_data_adapter import (
    DEFENSIVE_TYPE_COMBINATIONS,
    LiveBattleDataAdapter,
    parse_cpms,
    type_relation,
)


CPMS_JS = "var cpms = [0.1, 0.2, 0.3, 0.4, 0.5];"


def fixture_gm():
    moves = [
        {"moveId":"FAST_A","type":"water","power":3,"energyGain":9,"turns":3},
        {"moveId":"FAST_B","type":"normal","power":4,"energyGain":8,"turns":2},
        {"moveId":"CHARGE_A","type":"water","power":50,"energy":35,"turns":1},
        {"moveId":"CHARGE_B","type":"ice","power":90,"energy":55,"turns":1},
        {"moveId":"ONLY","type":"normal","power":70,"energy":50,"turns":1},
    ]
    base = {
        "speciesName":"Fixture",
        "types":["water","none"],
        "baseStats":{"atk":100,"def":100,"hp":100},
        "defaultIVs":{"cp1500":[2,0,0,0]},
        "released":True,
    }
    a = dict(base, speciesId="fixture", fastMoves=["FAST_A","FAST_B"], chargedMoves=["CHARGE_A","CHARGE_B"])
    b = dict(base, speciesId="single", fastMoves=["FAST_A","FAST_B"], chargedMoves=["ONLY"])
    dup = dict(base, speciesId="dup", fastMoves=["FAST_A"], chargedMoves=["ONLY"], tags=["duplicate"])
    banned = dict(base, speciesId="banned", fastMoves=["FAST_A"], chargedMoves=["ONLY"])
    return {"pokemon":[a,b,dup,banned],"moves":moves,"greatLeagueIneligible":["banned"]}


class AdapterTests(unittest.TestCase):
    def test_type_space_is_171(self):
        self.assertEqual(len(DEFENSIVE_TYPE_COMBINATIONS), 171)

    def test_type_relations_include_deep_resistance(self):
        self.assertLess(type_relation("normal", ("ghost",)), 0)
        self.assertGreater(type_relation("water", ("fire",)), 0)
        self.assertEqual(type_relation("water", ("grass","ground")), 0)

    def test_immunity_style_resistance_offsets_dual_type_weakness(self):
        # GO immunity-like interactions count as two resisted steps (0.390625),
        # not one (0.625). A secondary weakness does not cancel them.
        for attacking, defenders in (
            ("ground", ("flying", "rock")),
            ("electric", ("ground", "water")),
            ("dragon", ("fairy", "dragon")),
            ("poison", ("steel", "grass")),
        ):
            with self.subTest(attack=attacking, defenders=defenders):
                self.assertEqual(type_relation(attacking, defenders), -1)
        self.assertEqual(type_relation("fire", ("steel", "water")), 0)

    def test_every_type_relation_agrees_with_exact_damage_multiplier(self):
        # Independently implemented damage-path multiplication is the
        # reference: relation-only scoring must not invent neutral coverage.
        from battle_state_core import type_effectiveness
        for attack in (
            "normal", "fire", "water", "electric", "grass", "ice",
            "fighting", "poison", "ground", "flying", "psychic", "bug",
            "rock", "ghost", "dragon", "dark", "steel", "fairy",
        ):
            for defenders in DEFENSIVE_TYPE_COMBINATIONS:
                with self.subTest(attack=attack, defenders=defenders):
                    multiplier = type_effectiveness(attack, defenders)
                    expected = (1 if multiplier > 1.000001 else
                                -1 if multiplier < 0.999999 else 0)
                    self.assertEqual(type_relation(attack, defenders), expected)

    def test_cpms_parse(self):
        self.assertEqual(parse_cpms(CPMS_JS), (0.1,0.2,0.3,0.4,0.5))

    def test_symbolic_type_relation_rejects_impossible_type_profiles(self):
        # Unknown type IDs, zero typings and repeated typings are not a
        # neutral Pokémon GO matchup. The numerical damage path rejects
        # unknown types instead of silently inventing source coverage.
        for attack, defenses in (
            ("stellar", ("fire",)),
            ("water", ("stellar",)),
            ("water", ()),
            ("water", ("none",)),
            ("water", ("fire", "fire")),
            ("water", ("none", "fire")),
            ("water", "fire"),
        ):
            with self.subTest(attack=attack, defenses=defenses):
                with self.assertRaises(ValueError):
                    type_relation(attack, defenses)
        self.assertEqual(type_relation("water", ("fire", "none")), 1)

    def test_cpm_rejects_non_half_levels_and_coercible_invalid_inputs(self):
        adapter = LiveBattleDataAdapter(fixture_gm(), parse_cpms(CPMS_JS))
        self.assertEqual(adapter.cpm(1.0), 0.1)
        self.assertEqual(adapter.cpm(1.5), 0.2)
        for level in (1.25, 1.75, True, "1.5", float("nan"),
                      float("inf"), 0.5, 4.0):
            with self.subTest(level=level), self.assertRaises(ValueError):
                adapter.cpm(level)

    def test_cp_rejects_out_of_range_and_fractional_ivs(self):
        adapter = LiveBattleDataAdapter(fixture_gm(), parse_cpms(CPMS_JS))
        species = fixture_gm()["pokemon"][0]
        self.assertEqual(adapter.cp(species, 1, (0, 0, 0)), 10)
        for ivs in ((16, 0, 0), (-1, 0, 0), (0, 0.5, 0),
                    (True, 0, 0), (0, "15", 0), (0, 0)):
            with self.subTest(ivs=ivs), self.assertRaises(ValueError):
                adapter.cp(species, 1.0, ivs)
        with self.assertRaises(ValueError):
            adapter.cp(species, 1.25, (0, 0, 0))

    def test_broad_gate_removes_duplicate_and_explicit_ban(self):
        ad = LiveBattleDataAdapter(fixture_gm(), parse_cpms(CPMS_JS))
        u, audit = ad.broad_gl_universe()
        self.assertEqual([x["speciesId"] for x in u], ["fixture","single"])
        self.assertEqual(audit.released, 4)
        self.assertEqual(audit.released_non_synthetic, 3)
        self.assertEqual(audit.explicit_gl_ineligible_overlap, 1)

    def test_single_charge_fallback_is_executable_set(self):
        ad = LiveBattleDataAdapter(fixture_gm(), parse_cpms(CPMS_JS))
        u, _ = ad.broad_gl_universe()
        aud = ad.enumeration_audit(u)
        self.assertEqual(aud.two_charged_sets, 2)  # two fasts x one charged pair
        self.assertEqual(aud.one_charged_fallback_sets, 2)
        self.assertEqual(aud.total_executable_ordinary_sets, 4)
        self.assertEqual(aud.single_charged_entries, 1)

    def test_record_derivation_has_exact_mechanical_fields(self):
        ad = LiveBattleDataAdapter(fixture_gm(), parse_cpms(CPMS_JS))
        u, _ = ad.broad_gl_universe()
        rec = ad.derive_mechanical_record(u[0], "FAST_A", ("CHARGE_A","CHARGE_B"))
        self.assertEqual(rec.fast_dpt, 1.0)
        self.assertEqual(rec.fast_ept, 3.0)
        self.assertEqual(rec.first_pressure_fast_moves, 4)
        self.assertEqual(rec.first_pressure_turns, 12)
        self.assertGreaterEqual(rec.wall_fraction, 0)
        self.assertLessEqual(rec.wall_fraction, 1)
        self.assertFalse(rec.requires_state_simulator)

    def test_obstruct_dual_target_is_both_buff_and_debuff(self):
        # PvPoke's OBSTRUCT has redundant legacy 'buffs' and the actual
        # explicit buffsSelf/buffsOpponent vectors, with buffTarget='both'.
        gm = fixture_gm()
        gm["moves"].append({
            "moveId": "OBSTRUCT", "type": "dark", "power": 15,
            "energy": 40, "turns": 1, "buffApplyChance": "1",
            "buffTarget": "both", "buffs": [0, 1],
            "buffsSelf": [0, 1], "buffsOpponent": [0, -1],
        })
        gm["pokemon"][0]["chargedMoves"].append("OBSTRUCT")
        adapter = LiveBattleDataAdapter(gm, parse_cpms(CPMS_JS))
        rec = adapter.derive_mechanical_record(
            gm["pokemon"][0], "FAST_A", ("OBSTRUCT", "CHARGE_A")
        )
        self.assertTrue(rec.guaranteed_self_buff)
        self.assertTrue(rec.guaranteed_opponent_debuff)
        self.assertFalse(rec.self_debuff_present)
        self.assertEqual(adapter._buff_vectors(gm["moves"][-1]),
                         ((0.0, 1.0), (0.0, -1.0)))

    def test_static_calibration_preserves_direction(self):
        ad = LiveBattleDataAdapter(fixture_gm(), parse_cpms(CPMS_JS))
        u, _ = ad.broad_gl_universe()
        records = list(ad.iter_mechanical_records(u, static_only=False))
        cal = ad.calibrate_static_features(records)
        vals = [cal.normalized_static_features(r) for r in records]
        for v in vals:
            self.assertTrue(0 <= v["neutral_pressure"] <= 1)
            self.assertTrue(0 <= v["cashout_reliability"] <= 1)
            self.assertTrue(0 <= v["farm_risk"] <= 1)
            self.assertTrue(0 <= v["execution_burden"] <= 1)

    def test_special_routes_partition_before_enumeration(self):
        gm = fixture_gm()
        special = dict(gm["pokemon"][0], speciesId="mimikyu")
        gm["pokemon"].append(special)
        ad = LiveBattleDataAdapter(gm, parse_cpms(CPMS_JS))
        u, _ = ad.broad_gl_universe()
        static, routed = ad.partition_static_and_special(u)
        self.assertIn("mimikyu", [x["speciesId"] for x in routed])
        self.assertNotIn("mimikyu", [x["speciesId"] for x in static])

    def test_cup_filter_or_includes_and_excludes(self):
        gm = fixture_gm()
        gm["cups"] = [{
            "name":"test",
            "include":[{"filterType":"type","values":["water"]},{"filterType":"id","values":["banned"]}],
            "exclude":[{"filterType":"id","values":["single"]}],
        }]
        ad = LiveBattleDataAdapter(gm, parse_cpms(CPMS_JS))
        # Use released records before broad explicit-GL ban to isolate cup-filter semantics.
        got = ad.apply_cup_rules(gm["pokemon"], ad.cup_by_name("test"))
        self.assertEqual([x["speciesId"] for x in got], ["fixture","dup","banned"])

    def test_league_scoped_exclusion(self):
        gm = fixture_gm()
        cup={"include":[],"exclude":[{"filterType":"id","values":["fixture"],"leagues":[2500]}]}
        ad = LiveBattleDataAdapter(gm, parse_cpms(CPMS_JS))
        gl = ad.apply_cup_rules(gm["pokemon"], cup, league_cp=1500)
        ul = ad.apply_cup_rules(gm["pokemon"], cup, league_cp=2500)
        self.assertIn("fixture", [x["speciesId"] for x in gl])
        self.assertNotIn("fixture", [x["speciesId"] for x in ul])


    def test_species_balanced_calibration_is_invariant_to_duplicate_movesets(self):
        ad = LiveBattleDataAdapter(fixture_gm(), parse_cpms(CPMS_JS))
        u, _ = ad.broad_gl_universe()
        records = list(ad.iter_mechanical_records(u, static_only=False))
        base = ad.calibrate_static_features(records)
        # Repeating one species' records must not change its one-vote envelope.
        repeated = records + [r for r in records if r.species_id == "fixture"] * 50
        again = ad.calibrate_static_features(repeated)
        self.assertEqual(base, again)

    def test_farm_risk_is_not_cashout_inverse(self):
        ad = LiveBattleDataAdapter(fixture_gm(), parse_cpms(CPMS_JS))
        u, _ = ad.broad_gl_universe()
        p = next(x for x in u if x["speciesId"] == "fixture")
        a = ad.derive_mechanical_record(p, "FAST_A", ("CHARGE_A", "CHARGE_B"))
        b = ad.derive_mechanical_record(p, "FAST_B", ("CHARGE_A", "CHARGE_B"))
        # The proxy explicitly includes immediate fast pressure, so two sets can have
        # different farm exposure beyond first-charge timing/bulk alone.
        self.assertNotEqual(a.farm_risk_raw, b.farm_risk_raw)
        self.assertGreater(a.cashout_margin_raw, 0)
        self.assertGreater(b.cashout_margin_raw, 0)

    def test_calibration_is_species_balanced_not_moveset_weighted(self):
        ad = LiveBattleDataAdapter(fixture_gm(), parse_cpms(CPMS_JS))
        u, _ = ad.broad_gl_universe()
        records = list(ad.iter_mechanical_records(u, static_only=False))
        cal = ad.calibrate_static_features(records)
        # Two species/forms in the fixture -> two envelope values, despite four movesets.
        self.assertEqual(len(cal.neutral_pressure_sorted), 2)
        self.assertEqual(len(cal.cashout_margin_sorted), 2)


if __name__ == "__main__":
    unittest.main()