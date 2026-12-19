import copy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache, dependencies
from countercurrent.experiments import (
    experiment_request, parse_team, review_candidates, search_candidates, source_pool,
)
from countercurrent.rulesets import ruleset_preflight


def team():
    return [
        {"species_id": "quagsire", "fast_move": "MUD_SHOT", "charged_moves": ["AQUA_TAIL", "STONE_EDGE"]},
        {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK", "charged_moves": ["ROCK_SLIDE", "SUPER_POWER"]},
        {"species_id": "altaria", "fast_move": "DRAGON_BREATH", "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
    ]


def request():
    return {"mode": "review", "format_id": "great-hypothesis", "team": team(), "max_candidates": 2,
            "scenarios": [{"id": "fictional-mirror", "team": team(), "basis": "hypothesis"}],
            "own_policies": ["protect_cheap"], "opponent_policies": ["protect_cheap"], "seeds": [0]}


class ExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_paired_mirror_has_no_preselected_cmp_advantage(self):
        raw = request()
        mirror = [dict(member, ivs=[0, 15, 15]) for member in raw["team"]]
        raw["team"] = raw["scenarios"][0]["team"] = mirror
        r = experiment_request(self.catalog, raw)
        original = next(x for x in r["results"] if x["team_id"] == r["original_team_id"])
        self.assertEqual(original["battery_utility_bounds"], [.5, .5])
        self.assertEqual(original["paired_delta_bounds_vs_original_same_policy"], [0, 0])
        self.assertFalse(r["human_behavior_model_used"])
        self.assertFalse(r["eligible_for_strategic_ranking"])
        self.assertEqual(r["battery_cells"], 2)

    def test_unfinished_is_unknown_not_tie_or_loss(self):
        raw = request()
        raw["max_turns"] = 1
        r = experiment_request(self.catalog, raw)
        for row in r["results"]:
            self.assertEqual(row["resolved_cells"], 0)
            self.assertEqual(row["battery_utility_bounds"], [0, 1])
        variant = next(x for x in r["results"] if x["team_id"] != r["original_team_id"])
        self.assertEqual(variant["paired_delta_bounds_vs_original_same_policy"], [-1, 1])

    def test_observable_policies_use_cache_and_freeze_without_reselection(self):
        from countercurrent.validation import evaluate_frozen
        raw = request()
        raw["own_policies"] = ["typed_pressure_protect", "typed_pressure_preserve"]
        raw["opponent_policies"] = ["typed_pressure_protect"]
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d) / "adaptive.sqlite") as cache:
            result = experiment_request(self.catalog, raw, cache=cache)
            self.assertEqual(result["battery_cells"], 4)
            with patch("countercurrent.experiments.battle_cell", side_effect=AssertionError("recomputed")):
                reused = experiment_request(self.catalog, raw, cache=cache)
            self.assertEqual(result["results"], reused["results"])
            later = copy.deepcopy(raw["scenarios"])
            later[0]["id"] = "new-fictional-order"
            later[0]["team"] = list(reversed(later[0]["team"]))
            held = evaluate_frozen(self.catalog, result, {"format_id": raw["format_id"],
                "scenarios": later, "opponent_policies": ["typed_pressure_preserve"], "seeds": [0]}, cache=cache)
            frozen = held["results_in_frozen_discovery_order_not_test_ranked"]
            self.assertEqual([(r["team_id"], r["best_tested_policy"]) for r in frozen],
                             [(r["team_id"], r["best_tested_policy"]) for r in result["results"]])
            self.assertFalse(held["eligible_for_strategic_ranking"])

    def test_supported_cramorant_opponent_resolves_without_omission(self):
        raw = request()
        raw["scenarios"][0]["team"][0] = {
            "species_id": "cramorant", "fast_move": "PECK", "charged_moves": ["FLY", "SURF"]}
        r = experiment_request(self.catalog, raw)
        self.assertEqual(r["battery_cells"], 2)
        self.assertTrue(all(x["resolved_cells"] == x['total_cells'] for x in r["results"]))
        self.assertTrue(all(not x["unresolved_reasons"] for x in r["results"]))

    def test_same_dex_forms_cannot_be_team_members(self):
        raw = team()
        raw[1] = {"species_id": "quagsire_shadow", "fast_move": "MUD_SHOT", "charged_moves": ["AQUA_TAIL"]}
        with self.assertRaisesRegex(ValueError, "Pokedex"):
            parse_team(self.catalog, raw)

    def test_cache_reuses_cells_and_changed_moves_do_not_reuse(self):
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d) / "cache.sqlite") as cache:
            first = experiment_request(self.catalog, request(), cache=cache)
            with patch("countercurrent.experiments.battle_cell", side_effect=AssertionError("recomputed")):
                second = experiment_request(self.catalog, request(), cache=cache)
            self.assertEqual(first["results"], second["results"])
            self.assertEqual(second["cache"]["hits"], 2)
            original_hash = dependencies(self.catalog)
            changed = copy.deepcopy(self.catalog.raw)
            next(x for x in changed["moves"] if x["moveId"] == "MUD_SHOT")["power"] += 1
            self.assertNotEqual(original_hash, dependencies(Catalog(changed)))

    def test_cache_corruption_refuses_reuse(self):
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d) / "cache.sqlite") as cache:
            cache.put("a", {"utility": 1})
            cache.connection.execute("UPDATE experiments SET payload='{}' WHERE key='a'")
            cache.connection.commit()
            with self.assertRaisesRegex(ValueError, "Corrupted"):
                cache.get("a")

    def test_cache_key_changes_when_engine_dependency_changes(self):
        original = dependencies(self.catalog)
        read = Path.read_bytes
        def changed(path):
            return read(path) + (b"\n#change" if path.name == "ordinary_team_battle.py" else b"")
        with patch.object(Path, "read_bytes", changed):
            self.assertNotEqual(dependencies(self.catalog)["engine_sha256"], original["engine_sha256"])

    def test_eligibility_and_contract_modules_invalidate_engine_cache(self):
        original = dependencies(self.catalog)["engine_sha256"]
        read = Path.read_bytes
        for filename in ("trait_index.py", "team_coaching_contracts.py", "observable_policy.py"):
            with self.subTest(filename=filename):
                def changed(path):
                    return read(path) + (b"\n#change" if path.name == filename else b"")
                with patch.object(Path, "read_bytes", changed):
                    self.assertNotEqual(dependencies(self.catalog)["engine_sha256"], original)

    def test_cache_cannot_write_private_inputs_into_repo_or_through_symlink(self):
        root = Path(__file__).resolve().parents[1]
        path = root / "forbidden-cache.sqlite3"
        with self.assertRaisesRegex(ValueError, "outside"):
            ExperimentCache(path)
        self.assertFalse(path.exists())
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "link").symlink_to(folder / "real")
            with self.assertRaisesRegex(ValueError, "Symlink"):
                ExperimentCache(folder / "link" / "cache.sqlite3")

    def test_valid_source_slot_without_ordinary_energy_remains_unknown(self):
        changed = copy.deepcopy(self.catalog.raw)
        next(m for m in changed["moves"] if m["moveId"] == "MUD_SHOT")["energyGain"] = 0
        raw = request()
        raw["max_candidates"] = 1
        report = experiment_request(Catalog(changed), raw)
        row = report["results"][0]
        self.assertEqual(row["battery_utility_bounds"], [0, 1])
        self.assertEqual(row["resolved_cells"], 0)

    def test_review_can_replace_a_form_without_duplicating_species(self):
        raw = request()
        raw["candidate_species"] = ["quagsire_shadow"]
        raw["max_candidates"] = 200
        candidates, _ = review_candidates(self.catalog, raw)
        self.assertTrue(any(t[0].species_id == "quagsire_shadow" for t in candidates))
        self.assertTrue(all(len({self.catalog.species[b.species_id]["dex"] for b in t}) == 3
                            for t in candidates))

    def test_cancellation_works_during_candidate_preparation(self):
        with patch("countercurrent.experiments.modeled_member", side_effect=AssertionError("prepared")):
            with self.assertRaises(InterruptedError):
                source_pool(self.catalog, cancelled=lambda: True)

    def test_edited_files_cannot_label_loaded_old_engine_with_new_hash(self):
        with patch("countercurrent.experiments.engine_fingerprint", return_value="changed"):
            with self.assertRaisesRegex(ValueError, "restart"):
                experiment_request(self.catalog, request())

    def test_exact_one_charged_slot_anchor_is_not_silently_upgraded(self):
        raw = {"candidate_species": ["quagsire", "melmetal", "altaria"], "max_candidates": 3,
               "anchors": [{"species_id": "quagsire", "fast_move": "MUD_SHOT",
                            "charged_moves": ["AQUA_TAIL"], "lock_moves": True}]}
        candidates, _ = search_candidates(self.catalog, raw)
        for candidate in candidates:
            anchored = next(b for b in candidate if b.species_id == "quagsire")
            self.assertEqual(anchored.charged_moves, ("AQUA_TAIL",))

    def test_exact_torchic_ivs_leave_equipment_and_order_free(self):
        from countercurrent.adaptive_search import satisfies
        raw = {"candidate_species": ["torchic_shadow", "bronzor", "wynaut"],
               "ruleset_id": "ordinary_little_500_v1", "format_id": "little-hypothesis", "max_candidates": 200,
               "anchors": [{"species_id": "torchic_shadow", "ivs": [15, 15, 15]}]}
        candidates, coverage = search_candidates(self.catalog, raw)
        anchored = [next(b for b in t if b.species_id == "torchic_shadow") for t in candidates]
        self.assertTrue(all(b.ivs == (15, 15, 15) for b in anchored))
        self.assertEqual({b.fast_move for b in anchored}, {"EMBER", "SCRATCH"})
        self.assertEqual(len({b.charged_moves for b in anchored}), 10)
        self.assertTrue(any('FRUSTRATION' in b.charged_moves for b in anchored))
        self.assertEqual({next(i for i,b in enumerate(t) if b.species_id == "torchic_shadow")
                          for t in candidates}, {0, 1, 2})
        self.assertTrue(all(satisfies(t, t, raw["anchors"], []) for t in candidates))
        self.assertIn("explicit_IV_anchors", coverage["iv_assumption"])
        for invalid in ([16,15,15], [15,15], [True,15,15]):
            raw["anchors"][0]["ivs"] = invalid
            with self.assertRaisesRegex(ValueError, "IVs"):
                search_candidates(self.catalog, raw)

    def test_iv_only_anchor_respects_exact_equipment_pool_and_level_validation(self):
        builds = team()
        builds[0]['ivs'] = [15,15,15]
        raw = {'candidate_builds': builds, 'max_candidates': 6,
               'anchors': [{'species_id': 'quagsire', 'ivs': [15,15,15]}]}
        candidates, _ = search_candidates(self.catalog, raw)
        self.assertEqual(len(candidates), 6)
        self.assertTrue(all(next(b for b in t if b.species_id == 'quagsire').json() == builds[0]
                            for t in candidates))
        raw['anchors'][0]['ivs'] = [0,15,15]
        with self.assertRaisesRegex(ValueError, 'no modeled source loadout'):
            search_candidates(self.catalog, raw)
        raw.pop('candidate_builds')
        raw['candidate_species'] = ['quagsire','melmetal','altaria']
        raw['anchors'][0]['level'] = 10.25
        with self.assertRaisesRegex(ValueError, 'half-level'):
            search_candidates(self.catalog, raw)
        raw['anchors'][0].pop('ivs')
        with self.assertRaisesRegex(ValueError, 'requires IVs'):
            search_candidates(self.catalog, raw)

    def test_fixed_level_anchor_collapses_duplicate_source_profiles(self):
        species = {}
        for member in team():
            record = copy.deepcopy(self.catalog.species[member["species_id"]])
            record["fastMoves"] = [member["fast_move"]]
            record["chargedMoves"] = [member["charged_moves"][0]]
            species[member["species_id"]] = record
        catalog = SimpleNamespace(species=species, moves=self.catalog.moves)
        raw = {"format_id": "master-hypothesis", "ruleset_id": "ordinary_master_uncapped_v1",
               "max_candidates": 6,
               "anchors": [{"species_id": "quagsire", "ivs": [15, 15, 15], "level": 50, "slot": 0}]}

        # Fixing Quagsire at level 50 collapses its default and Best Buddy
        # profiles. The other two members may use zero or one buddy boost.
        candidates, coverage = search_candidates(catalog, raw)
        self.assertEqual(len(candidates), 6)
        self.assertEqual(len(set(candidates)), 6)
        self.assertEqual(coverage["modelable_ordered_team_hypotheses"], 6)
        self.assertTrue(coverage["exhaustive_in_declared_modelable_pool"])
        self.assertTrue(all(t[0].species_id == "quagsire" and t[0].level == 50 for t in candidates))

        candidates, coverage = search_candidates(catalog, {**raw, "max_candidates": 20})
        self.assertEqual(len(candidates), 6)
        self.assertEqual(len(set(candidates)), 6)
        self.assertEqual(coverage["modelable_ordered_team_hypotheses"], 6)

    def test_search_exhausts_small_source_pool_exactly(self):
        # Known one-fast/one-charge toy source derived from real source values:
        # exactly 3 distinct species × one loadout, giving six team orders.
        base = self.catalog
        species = {}
        for b in team():
            p = copy.deepcopy(base.species[b["species_id"]])
            p["fastMoves"] = [b["fast_move"]]
            p["chargedMoves"] = [b["charged_moves"][0]]
            species[b["species_id"]] = p
        tiny = SimpleNamespace(species=species, moves=base.moves)
        teams, coverage = search_candidates(tiny, {"max_candidates": 6})
        self.assertIsNone(ruleset_preflight({"format_id": "great-hypothesis"}, catalog=tiny)["release_manifest"])
        self.assertEqual(len(teams), 6)
        self.assertEqual(len(set(teams)), 6)
        self.assertEqual(coverage["modelable_ordered_team_hypotheses"], 6)
        self.assertTrue(coverage["exhaustive_in_declared_modelable_pool"])

    def test_anchored_exact_moves_and_position_survive_search(self):
        raw = {"candidate_species": ["quagsire", "melmetal", "altaria", "dunsparce"],
               "max_candidates": 8, "search_seed": 3,
               "anchors": [{**team()[0], "slot": 1}]}
        a, ca = search_candidates(self.catalog, raw)
        b, cb = search_candidates(self.catalog, raw)
        self.assertEqual(a, b)
        self.assertFalse(ca["exhaustive_in_declared_modelable_pool"])
        for candidate in a:
            self.assertEqual(candidate[1].species_id, "quagsire")
            self.assertEqual(candidate[1].fast_move, "MUD_SHOT")
            self.assertEqual(set(candidate[1].charged_moves), {"AQUA_TAIL", "STONE_EDGE"})

    def test_source_unreleased_is_counted_never_treated_owned(self):
        groups, census = source_pool(self.catalog, ["mewtwo", "cramorant", "quagsire"])
        self.assertEqual(sum(x["source_loadouts"] for x in census),
                         sum(len(self.catalog.move_sets(s, include_one_charge_variants=True))
                             for s in ["mewtwo", "cramorant", "quagsire"]))
        cramorant = next(x for x in census if x["species_id"] == "cramorant")
        self.assertEqual(cramorant["modelable_loadouts"], 20)
        self.assertFalse(cramorant["exceptions"])

    def test_submitted_team_locked_exact_slot_is_unchanged(self):
        raw = request()
        raw["max_candidates"] = 12
        raw["locked_slots"] = [0]
        candidates, report = review_candidates(self.catalog, raw)
        original = parse_team(self.catalog, raw["team"])
        self.assertEqual(candidates[0], original)
        self.assertTrue(all(t[0] == original[0] for t in candidates))
        self.assertTrue(report["original_team_preserved"])

    def test_no_partial_battery_after_budget_error(self):
        raw = request()
        raw["max_battles"] = 1
        with patch("countercurrent.experiments.battle_cell", side_effect=AssertionError("ran")):
            with self.assertRaisesRegex(ValueError, "exceeding"):
                experiment_request(self.catalog, raw)

    def test_cancellation_retains_completed_cache_cells(self):
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d) / "cache.sqlite") as cache:
            completed = [0]
            def progress(done, total):
                completed[0] = done
            with self.assertRaises(InterruptedError):
                experiment_request(self.catalog, request(), cache=cache, progress=progress,
                                   cancelled=lambda: completed[0] >= 1)
            self.assertEqual(cache.connection.execute("SELECT COUNT(*) FROM experiments").fetchone()[0], 1)

    def test_truthy_flags_unknown_fields_or_oracles_are_rejected(self):
        for key, value in [("max_candidates", True), ("seeds", [False]), ("cp_cap", 2500),
                           ("own_policies", ["lethal"]), ("ownership", ["quagsire"]),
                           ("opponent_policies", ["protect_cheap", "protect_cheap"])]:
            with self.subTest(key=key):
                raw = request()
                raw[key] = value
                with self.assertRaises(ValueError):
                    experiment_request(self.catalog, raw)

    def test_negative_nan_or_missing_source_scenario_weight_fails(self):
        for weight in (-1, float("nan"), True, 0):
            raw = request()
            raw["scenarios"][0]["weight"] = weight
            with self.assertRaises(ValueError):
                experiment_request(self.catalog, raw)
        raw = request()
        raw["scenarios"][0]["basis"] = "observed_complete_team"
        with self.assertRaises(ValueError):
            experiment_request(self.catalog, raw)


if __name__ == "__main__":
    unittest.main()
