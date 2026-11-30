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
from countercurrent.experiments import battle_cell, parse_team, team_json
from countercurrent.rulesets import ruleset_preflight
from research_engine.ordinary_team_battle import run_battle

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
        ceiling = int(2 * self.rules["maximum_level"])
        best_legal = []
        for ivs in product(range(16), repeat=3):
            for half_level in range(ceiling, floor - 1, -1):
                stats = battle_stats(pokemon, ivs, half_level / 2, self.cpms)
                if stats.cp <= self.rules["cp_cap"]:
                    best_legal.append(stats)
                    break
        return max(best_legal, key=lambda s: (s.attack * s.defense * s.hp, s.level, s.ivs))

    def _starting_sides(self, opponent):
        task = ("fixture", self.team, opponent, "protect_cheap", "protect_cheap", 1, "first")
        with patch("countercurrent.experiments.run_battle", wraps=run_battle) as simulate:
            S._battle(task, state=(self.catalog, self.cpms, self.rules))
        simulate.assert_called_once()
        return simulate.call_args.args[:2]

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


if __name__ == "__main__":
    unittest.main()
