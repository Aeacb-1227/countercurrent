import json
import tempfile
import unittest
from random import Random
from contextlib import closing
from dataclasses import replace
from types import SimpleNamespace
from unittest import mock
from pathlib import Path

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent import exhaustive_search
from countercurrent.cup_config import load_cup
from countercurrent.exhaustive_search import run_exhaustive
from countercurrent.experiments import modeled_stats, parse_build
from countercurrent.rulesets import is_mega_form, ruleset_preflight
from research_engine.battle_state_core import SpecialMechanicRequired


def _tiny_cup():
    return {
            "cup_id": "tiny",
            "title": "Tiny test cup",
            "league": "great",
            "cp_cap": 1500,
            "allow_shadows": False,
            "allow_megas": False,
            "rules": [{
                "op": "allow_species_ids",
                "ids": ["venusaur", "blastoise", "charizard"],
            }],
            "sources": [{
                "title": "unit test roster",
                "url": "https://example.invalid/tiny",
                "retrieved": "2026-11-10",
            }],
            "observed_format_ids": [],
            "shield_scenarios": [[0, 0]],
            "team_model": {"strong_pool_size": 3, "top_teams": 3, "top_surprise_teams": 3},
        }


class ExhaustiveSearchTests(unittest.TestCase):
    def test_joint_search_matches_full_product_with_timing_and_observations(self):
        from itertools import permutations, product
        from countercurrent.cup_config import DEFAULT_TEAM_MODEL

        rng = Random(42)
        options = [[exhaustive_search.Loadout(
            f"{sid}{i}", sid, ord(sid), sid, f"{sid}{i}", ("charge",), (), (), False, False,
            20, (0, 15, 15), 1500, i + 2, SimpleNamespace(types=("normal",)),
        ) for i in range(4)] for sid in "abc"]
        kits = [kit for group in options for kit in group]
        panel = (kits[0], kits[1], kits[4], kits[8])
        scenarios = ((1, 1),)
        means = {kit.loadout_id: 900 - index for index, kit in enumerate(kits)}
        table = {}
        for kit in kits:
            for foe in panel:
                value = rng.randrange(1000)
                table[kit.loadout_id, foe.loadout_id, scenarios[0]] = exhaustive_search._Matchup(
                    value, rng.randrange(2, 7), value, value, 1, 0, 0, 1, 0)
        mean, focus = exhaustive_search._lookup_tables(kits, panel, table, scenarios)
        opponents = exhaustive_search._panel_weights(panel)
        observed = ((panel[2], 2), (panel[3], 1))
        for weight in (0, 0.4, 1):
            model = dict(DEFAULT_TEAM_MODEL, timing_weight=25, observed_weight=weight)
            expected = float("-inf")
            for group in product(*options):
                for order in permutations(group):
                    score, _ = exhaustive_search._team_score(order, opponents, 3, mean, focus, model)
                    other, _ = exhaustive_search._team_score(order, observed, 3, mean, focus, model)
                    combined = (1 - weight) * score + weight * other
                    if combined > expected:
                        expected = combined
                        winning_orders = set()
                    if combined == expected:
                        winning_orders.add(tuple(kit.fast for kit in order))
            with mock.patch.object(exhaustive_search, "_resim", return_value=table):
                rows, _, counts = exhaustive_search.build_teams(
                    kits, panel, means, scenarios, model, ("b", "b", "c"))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["score"], expected)
            selected = tuple(member["fast_move"] for member in rows[0]["order"])
            self.assertIn(selected, winning_orders)
            self.assertGreaterEqual(sum(move[1] != "0" for move in selected), 2)
            self.assertLess(counts["teams_scored"], 64)

    def test_joint_coverage_changes_winner_before_top_one_cutoff(self):
        from countercurrent.cup_config import DEFAULT_TEAM_MODEL

        ratings = {"a": (1000, 0, 0), "b": (900, 0, 0), "c": (0, 1000, 0),
                   "d": (0, 0, 700), "b2": (0, 0, 800)}
        kits = [exhaustive_search.Loadout(
            key, key[0], ord(key[0]), key[0], key, ("charge",), (), (), False, False,
            20, (0, 15, 15), 1500, 5, SimpleNamespace(types=("normal",)),
        ) for key in ratings]
        panel = kits[:3]
        means = {key: sum(values) / 3 for key, values in ratings.items()}
        table = {(key, foe.loadout_id, (1, 1)): SimpleNamespace(
            rating=value, turns=10, min_rating=value, max_rating=value, wins=0, losses=0, ties=1, samples=1,
        ) for key, values in ratings.items() for foe, value in zip(panel, values)}
        model = dict(DEFAULT_TEAM_MODEL, top_teams=1, shared_weakness_penalty=0)
        with mock.patch.object(exhaustive_search, "_resim", return_value=table):
            baseline, _, _ = exhaustive_search.build_teams(kits[:-1], panel, means, ((1, 1),), model, ())
            joint, _, _ = exhaustive_search.build_teams(kits, panel, means, ((1, 1),), model, ())
        self.assertEqual({m["fast_move"] for m in baseline[0]["order"]}, {"a", "c", "d"})
        self.assertEqual({m["fast_move"] for m in joint[0]["order"]}, {"a", "b2", "c"})
        self.assertGreater(joint[0]["score"], baseline[0]["score"])
        self.assertAlmostEqual(joint[0]["detail"]["best_answer"], 2800 / 3)

    def test_released_mew_rank_one_uses_reviewed_research_acquisition_bounds(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        config = _tiny_cup()
        config["rules"][0]["ids"] = ["mew"]
        cup_path.write_text(json.dumps(config), encoding="utf-8")
        cup = load_cup(cup_path)
        catalog = Catalog.pinned()
        cpms = load_reference_cpm()
        loadouts, _, _ = exhaustive_search.build_pool(catalog, cup, cpms)
        self.assertTrue(loadouts)
        expected = (16.5, (10, 15, 13), 1499)
        self.assertEqual({(loadout.level, loadout.ivs, loadout.cp) for loadout in loadouts},
                         {expected})

        raw_build = {"species_id": "mew", "fast_move": "SHADOW_CLAW", "charged_moves": ["PSYSHOCK"]}
        species = catalog.species["mew"]
        rules = ruleset_preflight({"format_id": "great-hypothesis"}, catalog=catalog)
        stats = modeled_stats(species, parse_build(catalog, raw_build), cpms, rules, opponent=True)
        self.assertEqual((stats.level, stats.ivs, stats.cp), expected)
        impossible = parse_build(catalog, dict(raw_build, ivs=[0, 10, 13], level=17.5))
        with self.assertRaisesRegex(SpecialMechanicRequired, "reviewed acquisition floor"):
            modeled_stats(species, impossible, cpms, rules)
        with self.assertRaises(SpecialMechanicRequired):
            modeled_stats(species, parse_build(catalog, dict(raw_build, ivs=[10, 10, 10], level=14.5)),
                          cpms, rules)
        source_all = dict(rules, eligibility_mode="source_all")
        self.assertEqual(modeled_stats(species, impossible, cpms, source_all).cp, 1500)

    def test_proc_sampling_changes_cache_identity_and_covers_every_first_roll_interval(self):
        first = exhaustive_search._chance_panel(32, 0)
        second = exhaustive_search._chance_panel(32, 1)
        self.assertEqual(first, exhaustive_search._chance_panel(32, 0))
        self.assertNotEqual(first, second)
        self.assertEqual([int(Random(seed).random() * 32) for seed in first], list(range(32)))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        cup_path.write_text(json.dumps(_tiny_cup()), encoding="utf-8")
        cup = load_cup(cup_path)
        self.assertNotEqual(exhaustive_search._identity(cup, (), (), first),
                            exhaustive_search._identity(cup, (), (), second))

    def test_tiny_cup_scores_teams_and_resumes(self):
        cup = _tiny_cup()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cup_path = root / "cup.json"
            cup_path.write_text(json.dumps(cup), encoding="utf-8")
            meta = root / "meta"
            meta.mkdir()
            first = run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta)
            self.assertGreaterEqual(first["counts"]["loadouts_scored"], 3)
            self.assertGreaterEqual(first["counts"]["dominated_movesets_removed"], 1)
            self.assertTrue(first["best_teams"])
            self.assertEqual(len(first["best_teams"][0]["order"]), 3)
            self.assertTrue(first["confidence"]["not_a_ladder_win_rate"])
            self.assertEqual(first["cup"]["team_model"]["timing_weight"], 0)
            self.assertIn("no switch actions or switch clock", first["confidence"]["switch_clock"])
            self.assertEqual(first["counts"]["panel_species"], 3)
            self.assertEqual(first["counts"]["panel_loadouts"], 6)
            self.assertIn("not a usage ranking", first["surprise_note"])
            with mock.patch.object(exhaustive_search, "_duel_matchup", side_effect=AssertionError):
                second = run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta)
            self.assertEqual(first["best_teams"], second["best_teams"])
            self.assertEqual(first["surprise_teams"], second["surprise_teams"])
            self.assertEqual(second["counts"]["newly_scored"], 0)
            self.assertTrue((root / "out" / "summary.md").is_file())

    def test_changed_move_numbers_do_not_reuse_old_duel_scores(self):
        # A new Game Master can change a move's power without changing any
        # loadout id. The cache must refuse to reuse scores from the old data.
        cup = _tiny_cup()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cup_path = root / "cup.json"
            cup_path.write_text(json.dumps(cup), encoding="utf-8")
            meta = root / "meta"
            meta.mkdir()
            catalog = Catalog.pinned()
            run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta, catalog=catalog)
            changed = catalog.snapshot()
            changed.moves["HYDRO_CANNON"]["power"] += 10
            self.assertIn("HYDRO_CANNON", changed.species["blastoise"]["chargedMoves"])
            with self.assertRaisesRegex(ValueError, "different cup, moveset list, or Game Master"):
                run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta, catalog=changed)
            # The same data still resumes without rescoring.
            again = run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta, catalog=catalog)
            self.assertEqual(again["counts"]["newly_scored"], 0)

    def test_cup_matrix_scores_cramorant_with_a_worker_and_limits_recommendation_scope(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup = _tiny_cup()
        cup["rules"][0]["ids"].append("cramorant")
        cup_path = root / "cup.json"
        cup_path.write_text(json.dumps(cup), encoding="utf-8")
        report = run_exhaustive(cup_path, root / "out", workers=2, chance_samples=1)
        self.assertEqual(report["special_unscored"], [])
        self.assertGreater(report["counts"]["form_aware_loadouts"], 0)
        self.assertEqual(report["counts"]["panel_species"], 4)
        with closing(exhaustive_search.sqlite3.connect(root / "out" / "scores.sqlite")) as db:
            n = db.execute("SELECT count(*) FROM scores WHERE loadout_id LIKE 'cramorant|%'").fetchone()[0]
        self.assertEqual(n, report["counts"]["form_aware_loadouts"])
        self.assertFalse(report["confidence"]["eligible_for_strategic_ranking"])
        summary = (root / "out" / "summary.md").read_text()
        self.assertIn("Form-aware loadouts scored:", summary)
        self.assertIn("exploratory rankings within the modeled panel", summary)

    def test_native_form_route_admits_reviewed_forms_and_changes_the_missile_matchup(self):
        from countercurrent.shield_duel import duel
        from countercurrent.special_adapters import SUPPORTED_ENTRY_FORMS

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        raw = _tiny_cup()
        raw["rules"][0]["ids"] = sorted(SUPPORTED_ENTRY_FORMS | {"altaria"})
        cup_path.write_text(json.dumps(raw), encoding="utf-8")
        cup = load_cup(cup_path)
        catalog, cpms = Catalog.pinned(), load_reference_cpm()
        kits, _, _ = exhaustive_search.build_pool(catalog, cup, cpms)
        self.assertEqual({kit.species_id for kit in kits if kit.fighter.form_member}, SUPPORTED_ENTRY_FORMS)
        cramorant = next(kit.fighter for kit in kits if kit.species_id == "cramorant"
                         and kit.fast == "PECK" and kit.charged == ("SURF",))
        altaria = next(kit.fighter for kit in kits if kit.species_id == "altaria"
                       and kit.fast == "DRAGON_BREATH" and kit.charged == ("SKY_ATTACK",))
        self.assertEqual(duel(replace(cramorant, form_member=None), altaria).winner, "b")
        self.assertEqual(exhaustive_search._duel_matchup(cramorant, altaria, (0, 0)).wins, 1)
        with mock.patch.object(exhaustive_search, "form_duel", wraps=exhaustive_search.form_duel) as native:
            exhaustive_search._duel_matchup(altaria, cramorant, (0, 0))
            native.assert_called_once_with(altaria, cramorant, 0, 0)
        modified = catalog.snapshot()
        modified.species["cramorant"]["formChange"]["trigger"] = "unreviewed"
        kits, skips, _ = exhaustive_search.build_pool(modified, cup, cpms)
        self.assertNotIn("cramorant", {kit.species_id for kit in kits})
        self.assertTrue(any(row["reason"] == "unsupported_form_source_contract" for row in skips))

    def test_changed_duel_engine_does_not_reuse_old_duel_scores(self):
        cup = _tiny_cup()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cup_path = root / "cup.json"
            cup_path.write_text(json.dumps(cup), encoding="utf-8")
            meta = root / "meta"
            meta.mkdir()
            run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta)
            with mock.patch.object(exhaustive_search, "engine_fingerprint", return_value="edited-engine"):
                with self.assertRaisesRegex(ValueError, "different cup, moveset list, or Game Master"):
                    run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta)

    def test_custom_mega_cup_ranks_only_legal_trios(self):
        cup = _tiny_cup()
        cup["allow_megas"] = True
        cup["rules"][0]["ids"] = ["abomasnow_mega", "charizard_mega_y", "venomoth", "sandslash"]
        cup["team_model"]["strong_pool_size"] = 4
        catalog = Catalog.pinned()
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        cup_path.write_text(json.dumps(cup), encoding="utf-8")
        result = run_exhaustive(cup_path, root / "out", catalog=catalog)
        self.assertEqual(len(result["best_teams"]), 2)
        for row in result["best_teams"] + result["surprise_teams"]:
            self.assertEqual(sum(is_mega_form(catalog.species[m["species_id"]]) for m in row["order"]), 1)

    def test_team_reports_fold_only_equivalent_purified_loadouts(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        cup_path.write_text(json.dumps(_tiny_cup()), encoding="utf-8")
        cup = load_cup(cup_path)
        catalog = Catalog.pinned()
        loadouts, _, _ = exhaustive_search.build_pool(catalog, cup, load_reference_cpm())
        normal, water, fire = (next(item for item in loadouts if item.species_id == sid)
                               for sid in ("venusaur", "blastoise", "charizard"))
        purified = replace(normal, loadout_id="purified", species_id="venusaur_purified",
                           name="Venusaur (Purified)", purified=True)
        for candidate, expected in (
            (purified, False),
            (replace(purified, charged=("RETURN",)), True),
            (replace(purified, ivs=(15, 15, 15)), True),
        ):
            with self.subTest(charged=candidate.charged, ivs=candidate.ivs):
                best, _, _ = exhaustive_search.build_teams(
                    (candidate, normal, water, fire), (normal, water, fire),
                    {candidate.loadout_id: 1000}, cup.shield_scenarios, cup.team_model, (),
                )
                members = best[0]["order"]
                retained = [member for member in members if member["purified"]]
                self.assertEqual(bool(retained), expected)
                if retained:
                    self.assertEqual(retained[0]["name"], "Venusaur (Purified)")
                else:
                    self.assertIn("venusaur", [member["species_id"] for member in members])

    def test_multiple_panel_kits_are_scored_with_equal_species_weight(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        cup_path.write_text(json.dumps(_tiny_cup()), encoding="utf-8")
        cup = load_cup(cup_path)
        catalog = Catalog.pinned()
        loadouts, _, _ = exhaustive_search.build_pool(catalog, cup, load_reference_cpm())
        candidates = tuple(item for item in loadouts if item.species_id == "venusaur")
        other = next(item for item in loadouts if item.species_id == "blastoise")
        panel = exhaustive_search.choose_panel(catalog, (*candidates, other))
        first, second, third = panel
        self.assertNotEqual(first.loadout_id, second.loadout_id)
        self.assertEqual((first.species_id, second.species_id, third.species_id),
                         ("venusaur", "venusaur", "blastoise"))
        ratings = dict(zip((item.fighter for item in panel), (100, 300, 1000)))

        def resolve(_a, b, *_shields):
            return SimpleNamespace(rating=ratings[b], winner="a", turns=1)

        with mock.patch.object(exhaustive_search, "duel", side_effect=resolve):
            with closing(exhaustive_search._open_cache(root / "scores.sqlite", "test")) as db, db:
                exhaustive_search.score_pool((other,), panel, cup.shield_scenarios, db, workers=1)
                self.assertEqual(exhaustive_search._means(db)[other.loadout_id], 600)
            table = exhaustive_search._resim((other,), panel, cup.shield_scenarios)
        means, _ = exhaustive_search._lookup_tables((other,), panel, table, cup.shield_scenarios)
        self.assertEqual([means[(other.loadout_id, item.loadout_id)] for item in panel],
                         [100, 300, 1000])

    def test_panel_collapses_only_battle_equivalent_purified_kits(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        cup_path.write_text(json.dumps(_tiny_cup()), encoding="utf-8")
        catalog = Catalog.pinned()
        loadouts, _, _ = exhaustive_search.build_pool(catalog, load_cup(cup_path), load_reference_cpm())
        normal = next(item for item in loadouts if item.species_id == "venusaur")
        pure = replace(normal, loadout_id="twin", species_id="venusaur_purified", purified=True,
                       fighter=replace(normal.fighter, species_id="venusaur_purified"))
        return_kit = replace(pure, loadout_id="return", charged=("RETURN",))
        different_stats = replace(pure, loadout_id="different",
                                  fighter=replace(pure.fighter, attack=pure.fighter.attack + 1))
        self.assertEqual(exhaustive_search.choose_panel(catalog, (normal, pure)), (normal,))
        self.assertEqual(set(exhaustive_search.choose_panel(catalog, (normal, pure, return_kit, different_stats))),
                         {normal, return_kit, different_stats})

    def test_sparse_rows_are_diagnostic_and_a_weak_alternate_kit_stays_visible(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        cup_path.write_text(json.dumps(_tiny_cup()), encoding="utf-8")
        cup = load_cup(cup_path)
        catalog = Catalog.pinned()
        kits, _, _ = exhaustive_search.build_pool(catalog, cup, load_reference_cpm())
        first, alternate = [kit for kit in kits if kit.species_id == "venusaur"][:2]
        water, fire = (next(kit for kit in kits if kit.species_id == sid)
                       for sid in ("blastoise", "charizard"))
        members = (first, water, fire)
        panel = (first, alternate, water)
        scenario = cup.shield_scenarios[0]
        table = {
            (member.loadout_id, foe.loadout_id, scenario): exhaustive_search._Matchup(
                rating=800 if foe == water else 650, turns=12, min_rating=350 if foe == alternate else (800 if foe == water else 650),
                max_rating=950 if foe == alternate else (800 if foe == water else 650), wins=1,
                losses=int(foe == alternate), ties=0,
                samples=2 if foe == alternate else 1, nonwin_turns=12 if foe == alternate else 0,
            ) for member in members for foe in panel
        }
        args = (members, panel, {}, cup.shield_scenarios, cup.team_model)
        with mock.patch.object(exhaustive_search, "_resim", return_value=table):
            baseline, _, _ = exhaustive_search.build_teams(*args, ())
            observed, _, _ = exhaustive_search.build_teams(*args, ("blastoise", "venusaur", "blastoise"))
        self.assertEqual(cup.team_model["observed_weight"], 0)
        self.assertEqual(observed[0]["score"], baseline[0]["score"])
        detail = observed[0]["detail"]
        self.assertAlmostEqual(detail["observed_component"] - baseline[0]["score"], 25)
        weak = detail["weakest_sampled_matchup"]
        self.assertEqual(weak["opponent"], alternate.public())
        self.assertEqual(weak["sampled_rating_range"], [350, 950])
        self.assertEqual((weak["wins"], weak["losses"], weak["unresolved"]), (1, 1, 0))

    def test_observation_counts_keep_resolved_slots_and_deduplicate_battles(self):
        from countercurrent.meta_opponent_log import FIELDS

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        cup = _tiny_cup()
        cup["observed_format_ids"] = ["tiny"]
        cup_path.write_text(json.dumps(cup), encoding="utf-8")
        row = "source,one,2026-11-01,2026-11-01,tiny,great,firsthand,Venusaur,Unresolved Form,Charizard\n"
        (root / "a.csv").write_text(",".join(FIELDS) + "\n" + row)
        (root / "b.csv").write_text(",".join(FIELDS) + "\n" + row)
        report = exhaustive_search.load_observed_species(root, load_cup(cup_path), Catalog.pinned())
        self.assertEqual(report["matched_battles"], 1)
        self.assertEqual(report["lead_counts"], {"venusaur": 1})
        self.assertEqual(report["form_counts"], {"venusaur": 1, "charizard": 1})
        self.assertEqual(report["observed_date_range"], ["2026-11-01", "2026-11-01"])
        self.assertEqual(len(report["unresolved"]), 1)

    def test_completed_loadout_survives_interruption_during_next_loadout(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        cup_path.write_text(json.dumps(_tiny_cup()), encoding="utf-8")
        cup = load_cup(cup_path)
        catalog = Catalog.pinned()
        loadouts, _, _ = exhaustive_search.build_pool(catalog, cup, load_reference_cpm())
        first, second = loadouts[:2]
        scenarios = ((0, 0), (1, 1))
        score = exhaustive_search._score_loadout

        def interrupt(payload):
            if payload[0] == second.loadout_id:
                raise KeyboardInterrupt
            return score(payload)

        path = root / "scores.sqlite"
        with closing(exhaustive_search._open_cache(path, "test")) as db:
            with mock.patch.object(exhaustive_search, "_score_loadout", side_effect=interrupt):
                with self.assertRaises(KeyboardInterrupt):
                    exhaustive_search.score_pool((first, second), (first,), scenarios, db, workers=1)
        with closing(exhaustive_search._open_cache(path, "test")) as db:
            self.assertEqual(exhaustive_search._done_ids(db, 2), {first.loadout_id})
            self.assertEqual(exhaustive_search.score_pool(
                (first, second), (first,), scenarios, db, workers=1,
            ), 1)
            self.assertEqual(exhaustive_search._done_ids(db, 2), {first.loadout_id, second.loadout_id})


if __name__ == "__main__":
    unittest.main()
