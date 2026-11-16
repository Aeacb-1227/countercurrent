import unittest
from dataclasses import replace

from countercurrent.shield_duel import duel, make_fighter
from research_engine.elapsed_clock import (
    AnimationSwitchClock, AnimationTime, CHARGED_ANIMATION_DURATION,
    FORM_CHANGE_ANIMATION_DURATION, AnimationTimingModel, animation_timing_report,
)
from research_engine.ordinary_team_battle import run_battle
from research_engine.special_mechanics_state import AegislashFormStats, AegislashState, MorpekoState
from tests import test_review_r5_owner_mechanics as owner_fixture
FAST, STAY = owner_fixture.FAST, owner_fixture.STAY
from research_engine.battle_state_core import Move


class AnimationIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.fixture = owner_fixture.OwnerConfirmedR5Tests()

    def test_constants_are_measured_and_sensitivity_inputs_are_bounded(self):
        self.assertEqual((CHARGED_ANIMATION_DURATION, FORM_CHANGE_ANIMATION_DURATION), (10.0, 3.5))
        report = animation_timing_report()
        self.assertEqual(report["duration_evidence_label"], "MEASURED")
        self.assertEqual(report["charged_animation_range_ms"], [9600, 10600])
        self.assertEqual(report["form_change_animation_range_ms"], [3100, 3900])
        self.assertEqual(report["charged_measurement_mean_ms"], 10170)
        self.assertEqual(report["measurement_error_ms"], 200)
        self.assertEqual(report["charged_measurement_sequences"], 6)
        self.assertEqual(report["form_measurement_sequences"], 2)
        self.assertFalse(report["live_timing_verified"])
        for name in ("CHARGED_ANIMATION_DURATION", "FORM_CHANGE_ANIMATION_DURATION"):
            evidence = report["duration_evidence"][name]
            self.assertEqual(evidence["label"], "MEASURED")
            self.assertFalse(evidence["official"])
            self.assertEqual(evidence["sources"], report["measurement_sources"])
        for field in ("charged_duration_ms", "form_change_duration_ms"):
            for value in (0, 500, True, 10000.0, -1, 12000):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    AnimationTimingModel(**{field: value})

    def test_independent_clock_exhaustion_and_range_do_not_invent_extra_turns(self):
        clock = AnimationSwitchClock(45000).advance(AnimationTime(charged_animations=2, form_changes=1))
        self.assertFalse(clock.ready)
        self.assertEqual(clock.remaining_ms, 21500)
        self.assertEqual(clock.remaining_range_ms, (19900, 22700))
        ready = clock.advance(AnimationTime(known_ms=21500))
        self.assertEqual(ready.remaining_ms, 0)
        self.assertTrue(ready.ready)
        self.assertEqual(ready.elapsed.charged_animations, 2)

    def test_cmp_counts_two_resolved_animations_but_not_a_cancelled_charge(self):
        charge = Move("TEST_CMP", "normal", 10, energy_cost=35)
        a, b = self.fixture.native_pair(charge)
        b = replace(b, pending_fast=0)
        b = b.replace_member(replace(b.current, charged=(charge,),
                                     combatant=replace(b.current.combatant, energy=35)))
        both = run_battle(a, b, STAY, STAY, max_turns=1)
        self.assertEqual(both.animation_elapsed.charged_animations, 2)
        self.assertEqual(both.animation_elapsed.known_ms, 0)
        ko = Move("TEST_KO", "normal", 10000, energy_cost=35)
        a = a.replace_member(replace(a.current, charged=(ko,),
                                     combatant=replace(a.current.combatant, attack=200)))
        cancelled = run_battle(a, b, STAY, STAY, max_turns=1)
        self.assertEqual(cancelled.animation_elapsed.charged_animations, 1)
        self.assertEqual(cancelled.b.members[0].combatant.energy, 35)

    def test_aegislash_and_morpeko_add_form_time_only_for_real_transitions(self):
        charge = Move("TEST_FORM", "normal", 10, energy_cost=35)
        for special, extra in (
            (MorpekoState(), {}),
            (AegislashState(), {"aegislash_stats": AegislashFormStats(100, 100, 200, 50),
                                "blade_fast": FAST}),
        ):
            with self.subTest(form=type(special).__name__):
                a, b = self.fixture.native_pair(charge)
                a = a.replace_member(replace(a.current, special_state=special, **extra))
                record = run_battle(a, b, STAY, STAY, max_turns=1)
                self.assertEqual(record.animation_elapsed.charged_animations, 1)
                self.assertEqual(record.animation_elapsed.form_changes, 1)
        a, b = self.fixture.native_pair(charge)
        a = a.replace_member(replace(a.current, special_state=AegislashState("blade"),
                                     aegislash_stats=AegislashFormStats(100, 100, 200, 50), blade_fast=FAST))
        unchanged = run_battle(a, b, STAY, STAY, max_turns=1)
        self.assertEqual(unchanged.animation_elapsed.form_changes, 0)

    def test_measured_range_can_change_post_charge_switch_readiness(self):
        charge = Move("TEST_CHARGE", "normal", 10, energy_cost=35)
        a, b = self.fixture.native_pair(charge)
        a = replace(a, switch_clock=20)  # 10 seconds left, between measured endpoints
        after = replace(STAY, switch="after_charge_first")
        low = run_battle(a, b, after, STAY, max_turns=1,
                         animation_timing_model=AnimationTimingModel(charged_duration_ms=9600))
        high = run_battle(a, b, after, STAY, max_turns=1,
                          animation_timing_model=AnimationTimingModel(charged_duration_ms=10600))
        self.assertEqual((low.a.active, high.a.active), (0, 1))
        self.assertEqual(low.a.animation_switch_clock.remaining_ms, 400)
        self.assertEqual(high.a.animation_switch_clock.remaining_ms, 45000)
        self.assertTrue(low.timing["depends_on_measured_durations"])
        self.assertTrue(low.timing["switch_clock_a"]["switch_readiness_sensitive"])
        self.assertEqual((low.turns, high.turns), (1, 1))

    def test_resumed_clock_keeps_its_measured_duration_dependency_without_another_charge(self):
        charge = Move("TEST_CHARGE", "normal", 10, energy_cost=35)
        a, b = self.fixture.native_pair(charge)
        first = run_battle(a, b, STAY, STAY, max_turns=1)
        resumed = run_battle(first.a, first.b, STAY, STAY, max_turns=0)
        self.assertEqual(resumed.animation_elapsed.charged_animations, 0)
        self.assertEqual(resumed.a.animation_switch_clock.elapsed.charged_animations, 1)
        self.assertEqual(resumed.a.animation_switch_clock.remaining_ms, 35000)
        self.assertTrue(resumed.timing["depends_on_measured_durations"])
        self.assertTrue(any(event.startswith("timing:MEASURED:") for event in resumed.events))
        self.assertEqual(resumed.timing["duration_evidence_label"], "MEASURED")
        self.assertEqual(len(resumed.timing["measurement_sources"]), 2)

    def test_experiment_configuration_preserves_measurements_and_separates_cache_entries(self):
        import tempfile
        from pathlib import Path
        from countercurrent.catalog import Catalog
        from countercurrent.experiment_cache import ExperimentCache
        from countercurrent.experiments import experiment_request
        from tests import test_elapsed_clock_integration as fixtures
        catalog = Catalog.pinned()
        with tempfile.TemporaryDirectory() as directory:
            with ExperimentCache(Path(directory) / "timing.sqlite3") as cache:
                request = fixtures.request()
                default = experiment_request(catalog, request, cache=cache)
                misses = cache.misses
                request["animation_timing_model"] = {
                    "charged_duration_ms": 9600, "form_change_duration_ms": 3100,
                }
                low = experiment_request(catalog, request, cache=cache)
                self.assertGreater(cache.misses, misses)
                self.assertEqual(default["animation_timing"]["charged_animation_duration_ms"], 10000)
                self.assertEqual(low["animation_timing"]["charged_animation_duration_ms"], 9600)
                self.assertEqual(low["animation_timing"]["form_change_animation_duration_ms"], 3100)
                self.assertEqual(low["animation_timing"]["duration_evidence_label"], "MEASURED")
                self.assertEqual(len(low["animation_timing"]["measurement_sources"]), 2)
                hits = cache.hits
                repeat = experiment_request(catalog, request, cache=cache)
                self.assertGreater(cache.hits, hits)
                self.assertEqual(repeat["results"], low["results"])
        request["animation_timing_model"] = {"charged_duration_ms": 9599}
        with self.assertRaises(ValueError):
            experiment_request(catalog, request)
        request["animation_timing_model"] = {"form_change_duration_ms": 3500}
        request["elapsed_clock_model"] = {"extra_ms_per_charge": 9000}
        with self.assertRaisesRegex(ValueError, "cannot be combined"):
            experiment_request(catalog, request)

    def test_duel_gulp_missile_is_instant_and_does_not_add_another_charge_animation(self):
        surf = Move("SURF", "water", 10, energy_cost=35)
        charge = Move("TEST_RESPONSE", "normal", 10, energy_cost=35)
        cram = make_fighter("cramorant", ("water", "flying"), 110, 100, 500, False,
                            FAST, (surf,))
        foe = make_fighter("test_foe", ("normal",), 100, 100, 500, False, FAST, (charge,))
        result = duel(cram, foe, turn_cap=1, start_energy_a=35, start_energy_b=35)
        self.assertIn("GULP_MISSILE_ARROKUDA", result.charged_throws_a)
        self.assertEqual(result.switch_clock_a.elapsed.charged_animations, 2)
        self.assertEqual(result.switch_clock_a.elapsed.form_changes, 2)


if __name__ == "__main__":
    unittest.main()
