"""End-to-end two-stage search checked against brute-force scoring of every team."""
from collections import Counter
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent import two_stage_team_search as S
from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiments import _matchup_specimen_indices, _public_specimen_band, battle_cell, parse_team, team_json
from countercurrent.rulesets import ruleset_preflight
from research_engine.battle_state_core import Combatant, Move, SpecialMechanicRequired, ordinary_damage
from research_engine.ordinary_team_battle import BattleRecord, run_battle

RULESET = dict(format_id="master-mega", ruleset_id="mega_master_uncapped_v1")


def _member(catalog, sid, n, level=50.0):
    sets = catalog.move_sets(sid)[:n]
    return dict(species_id=sid, ivs=[15, 15, 15], level=level,
                movesets=[dict(fast_move=m.fast_move, charged_moves=list(m.charged_moves)) for m in sets])


class TwoStageOpponentIVTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()
        cls.rules = ruleset_preflight({"format_id": "great-hypothesis"}, catalog=cls.catalog)
        cls.team = [
            dict(species_id="altaria", fast_move="DRAGON_BREATH", charged_moves=["SKY_ATTACK"]),
            dict(species_id="registeel", fast_move="LOCK_ON", charged_moves=["FOCUS_BLAST"]),
            dict(species_id="quagsire", fast_move="MUD_SHOT", charged_moves=["AQUA_TAIL"]),
        ]

    def _rank_one(self, species_id):
        pokemon = self.catalog.species[species_id]
        floor = int(2 * pokemon.get("levelFloor", 1))
        ceiling = int(2 * self.rules["automatic_reference_maximum_level"])
        best_legal = []
        for ivs in product(range(16), repeat=3):
            for half_level in range(ceiling, floor - 1, -1):
                stats = battle_stats(pokemon, ivs, half_level / 2, self.cpms)
                if stats.cp <= self.rules["cp_cap"]:
                    best_legal.append(stats)
                    break
        return max(best_legal, key=lambda s: (s.attack * s.defense * s.hp, s.level, s.ivs))

    def _starting_sides(self, opponent):
        with patch("countercurrent.experiments.run_battle", wraps=run_battle) as simulate:
            self._battle(opponent, use_band=False)
        simulate.assert_called_once()
        return simulate.call_args.args[:2]

    def _battle(self, opponent, *, use_band):
        task = ("fixture", self.team, opponent, "protect_cheap", "protect_cheap", 1, "first", use_band)
        return S._battle(task, state=(self.catalog, self.cpms, self.rules))[1]

    def assert_battle_stats(self, member, expected):
        fighter = member.combatant
        self.assertEqual(fighter.species_id, expected.species_id)
        self.assertEqual((fighter.attack, fighter.defense, fighter.max_hp),
                         (expected.attack, expected.defense, expected.hp))

    def test_unlisted_capped_opponents_use_rank_one(self):
        own, foe = self._starting_sides(self.team)
        cases = (("altaria", (0, 14, 15), 29, 1497), ("registeel", (0, 8, 15), 24, 1500))
        for member, (species_id, ivs, level, cp) in zip(foe.members, cases):
            with self.subTest(species=species_id):
                ranked = self._rank_one(species_id)
                self.assertEqual((ranked.ivs, ranked.level, ranked.cp), (ivs, level, cp))
                self.assert_battle_stats(member, ranked)

        reference = battle_stats(self.catalog.species["altaria"], (4, 12, 13), 28.5, self.cpms)
        self.assert_battle_stats(own.members[0], reference)

    def test_explicit_opponent_ivs_and_level_are_preserved(self):
        opponent = [
            {**self.team[0], "ivs": [4, 12, 13], "level": 28},
            {**self.team[1], "ivs": [15, 15, 15]},
            self.team[2],
        ]
        _, foe = self._starting_sides(opponent)
        for member, species_id, ivs, level in (
            (foe.members[0], "altaria", (4, 12, 13), 28),
            (foe.members[1], "registeel", (15, 15, 15), 21),
        ):
            with self.subTest(species=species_id):
                expected = battle_stats(self.catalog.species[species_id], ivs, level, self.cpms)
                self.assert_battle_stats(member, expected)

    def test_inferred_slots_do_not_add_buddy_boosts(self):
        inferred = [
            dict(species_id="chansey", fast_move="POUND", charged_moves=["PSYCHIC"]),
            dict(species_id="wobbuffet", fast_move="COUNTER", charged_moves=["MIRROR_COAT"]),
        ]
        for explicit_buddy in (False, True):
            with self.subTest(explicit_buddy=explicit_buddy):
                opponent = [*inferred, self.team[0]]
                if explicit_buddy:
                    opponent[0] = {**inferred[0], "ivs": [15, 15, 15], "level": 51}
                _, foe = self._starting_sides(opponent)
                for slot, build in enumerate(inferred):
                    expected = battle_stats(
                        self.catalog.species[build["species_id"]], (15, 15, 15),
                        51 if explicit_buddy and slot == 0 else 50, self.cpms)
                    self.assert_battle_stats(foe.members[slot], expected)

    def _band(self, member):
        pokemon = self.catalog.species[member.combatant.species_id]
        band = _public_specimen_band(
            pokemon["speciesId"], tuple(pokemon["baseStats"][k] for k in ("atk", "def", "hp")),
            float(pokemon.get("levelFloor", 1)), self.rules["cp_cap"], self.rules["automatic_reference_maximum_level"], self.cpms)
        return tuple(Combatant(pokemon["speciesId"], member.combatant.types,
                               stats.attack, stats.defense, stats.hp, stats.hp) for stats in band)

    def _expected_line_specimens(self, member, own):
        band = self._band(member)
        kept = {band[0]}
        for rival in own.members:
            for relation in (float.__lt__, float.__eq__, float.__gt__):
                kept.add(next((c for c in band if relation(c.attack, rival.combatant.attack)), band[0]))
            damage_lines = [
                [ordinary_damage(c, rival.combatant, move) for c in band]
                for move in (member.fast, *member.charged)]
            bulk_lines = [
                [(c.hp - 1) // ordinary_damage(rival.combatant, c, move) for c in band]
                for move in (rival.fast, *rival.charged)]
            # Find the highest rank beyond each threshold independently of
            # the production selector's running extremes.
            for values in (*damage_lines, *bulk_lines):
                for threshold in set(values) - {values[0]}:
                    crosses = ((n >= threshold for n in values) if threshold > values[0]
                               else (n <= threshold for n in values))
                    kept.add(next(c for c, crossed in zip(band, crosses) if crossed))
        return kept

    def test_iv_band_keeps_the_highest_ranked_exact_cmp_tie(self):
        own = Combatant("own", ("normal",), 100.0, 100.0, 80, 80)
        band = [Combatant("other", ("normal",), attack, 100.0, 80, 80)
                for attack in (101.0, 100.0, 100.0, 99.0)]
        same_damage = Move("FAST", "normal", 1, energy_gain=3)
        selected = _matchup_specimen_indices(band, (same_damage,), None, own, (same_damage,), None)
        self.assertEqual(selected, [0, 1, 3])

    def test_opt_in_samples_matchup_lines_one_omitted_slot_at_a_time(self):
        opponent = [self.team[0], {**self.team[1], "ivs": [15, 15, 15]}, self.team[2]]
        with patch("countercurrent.experiments.run_battle",
                   side_effect=lambda a, b, *_args, **_kwargs: BattleRecord("a", "faint", 1, a, b, ())) as simulate:
            self.assertEqual(self._battle(opponent, use_band=True)["winner"], "a")

        own, baseline = simulate.call_args_list[0].args[:2]
        seen = {0: {baseline.members[0].combatant}, 2: {baseline.members[2].combatant}}
        for call in simulate.call_args_list[1:]:
            self.assertEqual(call.args[0], own)
            members = call.args[1].members
            changed = [i for i, m in enumerate(members) if m != baseline.members[i]]
            self.assertEqual(len(changed), 1)
            slot, = changed
            self.assertIn(slot, seen)
            self.assertEqual(members[slot].charged, baseline.members[slot].charged)
            self.assertEqual(members[slot].fast, baseline.members[slot].fast)
            seen[slot].add(members[slot].combatant)
        for slot, found in seen.items():
            with self.subTest(slot=slot):
                self.assertGreater(len(found), 1)
                self.assertEqual(found, self._expected_line_specimens(baseline.members[slot], own))
        self.assertEqual(simulate.call_count, sum(map(len, seen.values())) - 1)

    def test_opt_in_scores_worst_with_unknowns_and_stops_on_a_loss(self):
        for samples, expected, n_calls in (
            ([("a", "faint"), (None, "faint")], (None, .5, "resolved"), None),
            ([("a", "faint"), (None, "turn_cap")], (None, None, "incomplete"), None),
            ([("a", "faint"), SpecialMechanicRequired("unsupported line"), ("b", "faint")],
             ("b", 0, "resolved"), 3),
            ([("b", "faint")], ("b", 0, "resolved"), 1),
        ):
            with self.subTest(samples=samples):
                outcomes = iter(samples)

                def simulate(a, b, *_args, **_kwargs):
                    result = next(outcomes, ("a", "faint"))
                    if isinstance(result, Exception):
                        raise result
                    return BattleRecord(*result, 1, a, b, ())

                with patch("countercurrent.experiments.run_battle", side_effect=simulate) as calls:
                    result = self._battle(self.team, use_band=True)
                self.assertEqual((result["winner"], result["utility"], result["status"]), expected)
                if n_calls is not None:
                    self.assertEqual(calls.call_count, n_calls)
                else:
                    self.assertGreater(calls.call_count, 1)

    def test_policy_stress_replays_the_exact_finalist_and_keeps_unknown_bounds(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        members = [{"species_id": row["species_id"],
                    "movesets": [{k: row[k] for k in ("fast_move", "charged_moves")}]} for row in self.team]
        pool, draws, out = (directory / name for name in ("pool.json", "draws.json", "out"))
        pool.write_text(json.dumps({"members": members}))
        draws.write_text(json.dumps({"draws": [{"id": "one", "team": self.team}] * 2}))

        def simulate(key, *, state):
            cell_key, _, _, _, opponent_policy, *_ = key
            if opponent_policy == "protect_cheap" or key[-1] == 1:
                return cell_key, {"winner": "a", "utility": 1, "status": "resolved", "reason": "faint"}
            return cell_key, {"winner": None, "utility": None, "status": "incomplete", "reason": "turn_cap"}

        options = dict(own_policy="protect_cheap", stage_a_draws=1, top=1, workers=1,
                       replacement="first", prior_k=0, log=lambda _: None)
        with patch.object(S, "_battle", side_effect=simulate) as battle:
            baseline = S.run(pool, draws, out, **options)
            battle.reset_mock()
            stress = S.run(pool, draws, out, stress_opponent_policies=("bank_then_throw",), **options)
            self.assertEqual(battle.call_count, 1)
            battle.reset_mock()
            multiple = S.run(pool, draws, out, stress_opponent_policies=("bank_then_throw",),
                             stress_seeds=(0, 1), **options)
            self.assertEqual(battle.call_count, 2)
        self.assertEqual(stress["final_ranking"], baseline["final_ranking"])
        result = stress["policy_stress"]["finalists"][0]
        self.assertEqual(result["config"], baseline["final_ranking"][0]["config"])
        self.assertEqual(result["by_policy"]["protect_cheap"]["score_bounds"], [2, 2])
        self.assertEqual(result["by_policy"]["bank_then_throw"]["unresolved"], 2)
        self.assertEqual(result["worst_tested_score_bounds"], [0, 2])
        self.assertEqual(result["opponent_behavior_range"],
                         {"low": [0, 1], "typical": [.5, 1], "high": [1, 1]})
        self.assertNotIn("policy_stress", baseline)
        self.assertEqual(multiple["final_ranking"], baseline["final_ranking"])
        result = multiple["policy_stress"]["finalists"][0]["by_policy"]["bank_then_throw"]
        self.assertEqual(result["score_bounds"], [2, 4])
        self.assertEqual(result["by_seed"]["1"]["W"], 2)
        self.assertIn("Default score bounds", (out / "summary.md").read_text())
        self.assertIn("back fixed in pool order", (out / "summary.md").read_text())

    def test_opt_in_cli_uses_separate_cells_and_resumes(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        members = [{"species_id": row["species_id"],
                    "movesets": [{k: row[k] for k in ("fast_move", "charged_moves")}]}
                   for row in self.team]
        pool, draws, out = directory / "pool.json", directory / "draws.json", directory / "out"
        pool.write_text(json.dumps({"members": members}))
        draws.write_text(json.dumps({"draws": [{"id": "one", "team": self.team}]}))
        cli = ["search", "--pool", str(pool), "--draws", str(draws), "--out-dir", str(out),
               "--stage-a-draws", "1", "--workers", "1", "--replacement", "first",
               "--prior-k", "0", "--own-policy", "protect_cheap"]
        with patch("countercurrent.experiments.run_battle",
                   side_effect=lambda a, b, *_args, **_kwargs: BattleRecord("a", "faint", 1, a, b, ())) as simulate:
            self.assertEqual(S.main(cli), 0)
            self.assertEqual(simulate.call_count, 3)
            self.assertNotIn("opponent_iv_band", json.loads((out / "report.json").read_bytes()))
            self.assertEqual(S.main(cli + ["--opponent-iv-band"]), 0)
            self.assertGreater(simulate.call_count, 6)
            self.assertTrue(json.loads((out / "report.json").read_bytes())["opponent_iv_band"])
            self.assertEqual(len((out / "cells.jsonl").read_bytes().splitlines()), 6)
            simulate.reset_mock()
            self.assertEqual(S.main(cli + ["--opponent-iv-band"]), 0)
            simulate.assert_not_called()


class TwoStageTeamSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        c = cls.catalog
        cls.members = [_member(c, "kyurem_white", 2), _member(c, "palkia_origin", 1, 51.0),
                       _member(c, "dialga_origin", 1), _member(c, "zacian_crowned_sword", 1)]
        opp = [[dict(species_id=s, fast_move=m.fast_move, charged_moves=list(m.charged_moves), ivs=[15, 15, 15], level=50.0)
                for s, m in ((sid, c.move_sets(sid)[0]) for sid in trio)]
               for trio in (("groudon", "kyogre", "dialga"), ("lugia", "giratina_origin", "mewtwo"))]
        cls.draw_ids = ["o1", "o1", "o2", "o2", "o2"]
        cls.teams = {"o1": opp[0], "o2": opp[1]}
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / "pool.json").write_text(json.dumps(dict(ruleset=RULESET, members=cls.members)))
        (d / "draws.json").write_text(json.dumps(dict(draws=[dict(id=i, team=cls.teams[i]) for i in cls.draw_ids])))
        cls.dir = d
        cls.report = S.run(d / "pool.json", d / "draws.json", d / "out", own_policy="protect_cheap",
                           opponent_policy="protect_cheap", stage_a_draws=2, top=4, workers=1, log=lambda m: None)
        rules, cpms = ruleset_preflight(RULESET, catalog=c), load_reference_cpm()
        from countercurrent.reserve_prior import ReservePrior
        prior = ReservePrior(c, cpms, rules, k=3)
        cls.brute = {}
        for team in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)):
            for lead in team:
                order = (lead, *[i for i in team if i != lead])
                for combo in product(*(range(len(cls.members[i]["movesets"])) for i in order)):
                    own = parse_team(c, [S.member_row(cls.members[i], cls.members[i]["movesets"][j]) for i, j in zip(order, combo)])
                    cls.brute[(order, combo)] = {o: battle_cell(c, own, parse_team(c, t), "protect_cheap", "protect_cheap",
                                                                0, "a", 900, cpms, ruleset=rules,
                                                                own_replacement="public_rollout",
                                                                reserve_prior=prior)["winner"]
                                                 for o, t in cls.teams.items()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _brute_rank(self, ids, allowed=None):
        best = {}
        for (order, combo), res in self.brute.items():
            name = S.team_lead(self.members, order)
            if allowed is not None and name not in allowed:
                continue
            n = Counter(res[o] for o in ids)
            row = dict(config=S.config_key(self.members, order, combo), team_lead=name,
                       W=n["a"], L=n["b"], T=n[None], score=n["a"] + 0.5 * n[None])
            if name not in best or S.rank_key(row) < S.rank_key(best[name]):
                best[name] = row
        return sorted(best.values(), key=S.rank_key)

    def test_stage_a_scores_every_team_order_and_moveset_with_no_cuts(self):
        r = self.report
        self.assertEqual(r["plan"]["teams"], 4)
        self.assertEqual(r["plan"]["team_leads"], 12)
        self.assertEqual(r["own_replacement"], "public_rollout")
        self.assertEqual(r["own_policy_fields"]["replacement"], "public_rollout")
        self.assertEqual(r["reserve_prior"]["top_k"], 3)
        self.assertEqual(r["reserve_prior"]["source"], "2026-11-06-public-usage-snapshot.csv")
        self.assertEqual(r["stage_a_scored_configurations"], len(self.brute))
        self.assertEqual(r["stage_a_team_leads"], 12)
        self.assertEqual({k: len(v) for k, v in r["movesets_considered"].items()},
                         {"kyurem_white": 2, "palkia_origin": 1, "dialga_origin": 1, "zacian_crowned_sword": 1})

    def test_stage_a_ranking_matches_brute_force_on_the_prefix(self):
        want = self._brute_rank(self.draw_ids[:2])
        got = [{k: row[k] for k in ("config", "team_lead", "W", "L", "T", "score")} for row in self.report["stage_a_best_per_team_lead"]]
        self.assertEqual(got, want)

    def test_stage_b_rechecks_movesets_of_the_top_and_matches_brute_force(self):
        finalists = {row["team_lead"] for row in self._brute_rank(self.draw_ids[:2])[:4]}
        want = self._brute_rank(self.draw_ids, finalists)
        got = [{k: row[k] for k in ("config", "team_lead", "W", "L", "T", "score")} for row in self.report["final_ranking"]]
        self.assertEqual(got, want)
        self.assertEqual(self.report["stage_b_configurations"],
                         sum(1 for (o, _c) in self.brute if S.team_lead(self.members, o) in finalists))

    def test_cache_is_reused_and_output_must_be_outside_repo(self):
        again = S.run(self.dir / "pool.json", self.dir / "draws.json", self.dir / "out", own_policy="protect_cheap",
                      opponent_policy="protect_cheap", stage_a_draws=2, top=4, workers=1, log=lambda m: None)
        self.assertEqual(again["final_ranking"], self.report["final_ranking"])
        other = S.run(self.dir / "pool.json", self.dir / "draws.json", self.dir / "out", own_policy="preserve_expensive",
                      opponent_policy="protect_cheap", stage_a_draws=2, top=1, workers=1, log=lambda m: None)
        self.assertEqual(other["own_policy"], "preserve_expensive")
        keys = [S.cell_key([1], [2], p, "protect_cheap", 900, RULESET, "public_rollout") for p in ("protect_cheap", "preserve_expensive")]
        self.assertNotEqual(*keys)
        self.assertNotEqual(S.cell_key([1], [2], "protect_cheap", "protect_cheap", 900, RULESET, "public_rollout"),
                            S.cell_key([1], [2], "protect_cheap", "protect_cheap", 900, RULESET, "first"))
        with self.assertRaises(ValueError):
            S.run(self.dir / "pool.json", self.dir / "draws.json", S.ROOT / "tmp-search", workers=1, log=lambda m: None)

    def test_back_order_in_the_slot_layout_does_not_fix_the_back_line(self):
        c = self.catalog
        rules, cpms = ruleset_preflight(RULESET, catalog=c), load_reference_cpm()
        rows = [S.member_row(self.members[i], self.members[i]["movesets"][0]) for i in (0, 1, 2)]
        events = battle_cell(c, parse_team(c, rows), parse_team(c, self.teams["o2"]), "protect_cheap", "protect_cheap",
                             0, "a", 900, cpms, ruleset=rules, own_replacement="public_rollout")["events"]
        self.assertTrue(any(e.startswith("a:forced_swap:") for e in events))
        with self.assertRaises(ValueError):
            S.run(self.dir / "pool.json", self.dir / "draws.json", self.dir / "bad", replacement="psychic",
                  workers=1, log=lambda m: None)

    def test_public_rollout_switch_is_selectable(self):
        r = S.run(self.dir / "pool.json", self.dir / "draws.json", self.dir / "out-switch", own_policy="public_rollout_switch",
                  opponent_policy="protect_cheap", stage_a_draws=1, top=1, workers=1, log=lambda m: None)
        self.assertEqual(r["own_policy"], "public_rollout_switch")
        self.assertEqual(len(r["final_ranking"]), 1)


class TwoStageAuditRegressions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.pool = self.directory / "pool.json"
        self.draws = self.directory / "draws.json"
        self.members = [_member(self.catalog, sid, 1) for sid in ("kyurem_white", "palkia_origin", "dialga_origin")]
        self.foes = [S.member_row(member, member["movesets"][0]) for member in
                     (_member(self.catalog, sid, 1) for sid in ("groudon", "kyogre", "dialga"))]
        self.write_pool()
        self.write_draws()

    def write_pool(self, **options):
        self.pool.write_text(json.dumps(dict(ruleset=dict(RULESET, **options), members=self.members)))

    def write_draws(self, ids=("one",), **metadata):
        self.draws.write_text(json.dumps(dict(draws=[dict(id=sid, team=self.foes) for sid in ids], **metadata)))

    def search(self, directory="out", **options):
        defaults = dict(own_policy="protect_cheap", replacement="first", stage_a_draws=1, workers=1, log=self.logs.append)
        return S.run(self.pool, self.draws, self.directory / directory, **(defaults | options))

    def test_resume_uses_actual_loaded_catalog(self):
        self.logs = []
        before = self.search()
        changed = deepcopy(self.catalog)
        for row in self.members:
            changed.species[row["species_id"]]["baseStats"] = {"atk": 5, "def": 5, "hp": 10}
        with patch.object(Catalog, "pinned", return_value=changed):
            resumed = self.search()
            fresh = self.search("fresh")
        self.assertNotEqual(before["dependencies"]["catalog_sha256"], resumed["dependencies"]["catalog_sha256"])
        self.assertEqual(resumed["final_ranking"], fresh["final_ranking"])
        self.assertNotEqual(before["final_ranking"], fresh["final_ranking"])

    def test_resume_rejects_semantically_invalid_and_conflicting_cells(self):
        path = self.directory / "corrupt.jsonl"
        win = {"utility": 1, "winner": "a", "status": "resolved", "reason": "faint"}
        loss = {**win, "utility": 0, "winner": "b"}
        for bad in ({**win, "utility": 0}, {**win, "utility": True}, {**win, "winner": []},
                    {**win, "status": "incomplete", "reason": "turn_cap"}, loss):
            with self.subTest(bad=bad):
                data = "".join(json.dumps({"key": "cell", "value": value}) + "\n" for value in (win, bad))
                path.write_text(data)
                with self.assertRaisesRegex(ValueError, "record at byte"):
                    with S.CellStore(path):
                        self.fail("a bad compact outcome entered the store")
                self.assertEqual(path.read_text(), data)
        path.write_text("")
        with S.CellStore(path) as store:
            with self.assertRaisesRegex(ValueError, "utility must match"):
                store._put("cell", {**win, "utility": 0})
            store._put("cell", win)
            store._put("cell", win)
            self.assertEqual(store.cells, {"cell": win})
        self.assertEqual(len(path.read_text().splitlines()), 1)

    def test_resume_repairs_torn_tail_and_deduplicates_calls_not_draws(self):
        self.logs = []
        self.write_draws(("first", "duplicate"))
        before = self.search(stage_a_draws=2, workers=2)
        path = self.directory / "out" / "cells.jsonl"
        complete = path.read_bytes()
        self.assertEqual(len(complete.splitlines()), 3)
        self.assertTrue(all(row["W"] + row["L"] + row["T"] == 2 for row in before["final_ranking"]))
        path.write_bytes(complete + b'{"key":"partial')
        resumed = self.search(stage_a_draws=2)
        self.assertTrue(resumed["recovered_partial_cache_tail"])
        self.assertEqual(complete, path.read_bytes())
        self.assertEqual(before["final_ranking"], resumed["final_ranking"])
        self.assertIn("STAGE_A new_cells=0", "\n".join(self.logs))
        with S.CellStore(path):
            with self.assertRaisesRegex(ValueError, "lock"):
                with S.CellStore(path):
                    self.fail("concurrent writer acquired the journal")
        path.write_bytes(b'{"broken":\n' + complete)
        with self.assertRaisesRegex(ValueError, "Corrupt"):
            self.search(stage_a_draws=2)

    def test_unresolved_and_illegal_teams_are_not_ranked(self):
        self.logs = []
        for case in ("turn_cap", "duplicate_dex"):
            if case == "duplicate_dex":
                self.members[-1] = _member(self.catalog, "kyurem_black", 1)
                self.write_pool()
            report = self.search(case, cap=1 if case == "turn_cap" else 900)
            self.assertEqual(report["status"], "no_resolved_battles")
            self.assertEqual(report["final_ranking"], [])
            self.assertEqual(len(report["stage_a_all"]), 3)
            self.assertEqual(report["stage_a_ranked_team_leads"], 0)
            self.assertTrue(all(row["unresolved"] == 1 for row in report["stage_a_all"]))

    def test_draw_scope_and_both_sides_release_checks(self):
        self.logs = []
        wrong = dict(format_id="great", ruleset_id="ordinary_great_1500_v1")
        self.write_draws(ruleset=wrong)
        with self.assertRaisesRegex(ValueError, "ruleset_id"):
            self.search()
        self.write_draws(ruleset=RULESET, source="fixture", exceptions=[])
        admitted = self.search()
        self.assertEqual(admitted["draw_provenance"]["source"], "fixture")
        self.assertEqual(admitted["ruleset"]["ruleset_id"], RULESET["ruleset_id"])
        for index, (row, label) in enumerate(((self.members[0], "Candidate pool"), (self.foes[0], "Opponent draws"))):
            changed = deepcopy(self.catalog)
            changed.species[row["species_id"]]["released"] = False
            self.write_pool()
            with patch.object(Catalog, "pinned", return_value=changed):
                with self.assertRaisesRegex(ValueError, label + " contains source-unreleased"):
                    self.search()
                self.write_pool(eligibility_mode="source_all")
                self.assertEqual(self.search("explicit-" + str(index))["status"], "ranked")

    def test_little_cup_rejects_ineligible_forms_before_creating_the_journal(self):
        self.logs = []
        little = dict(format_id="little-hypothesis", ruleset_id="ordinary_little_500_v1")
        legal = [_member(self.catalog, name, 1, 5) for name in ("bulbasaur", "charmander", "squirtle")]
        illegal = [_member(self.catalog, "ivysaur", 1, 5), *legal[1:]]
        for pool, foes, label in ((illegal, legal, "Candidate pool"), (legal, illegal, "Opponent draws")):
            with self.subTest(label=label):
                self.members = pool
                self.foes = [S.member_row(member, member["movesets"][0]) for member in foes]
                self.write_pool(**little)
                self.write_draws(ruleset=little)
                with self.assertRaisesRegex(ValueError, label + ".*Little Cup evolution rules: ivysaur"):
                    self.search()
                self.assertFalse((self.directory / "out" / "cells.jsonl").exists())


if __name__ == "__main__":
    unittest.main()
