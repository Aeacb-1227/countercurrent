"""End-to-end two-stage search checked against brute-force scoring of every team."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
import tempfile
import unittest

from countercurrent import two_stage_team_search as S
from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import battle_cell, parse_team, team_json
from countercurrent.rulesets import ruleset_preflight

RULESET = dict(format_id="master-mega", ruleset_id="mega_master_uncapped_v1")


def _member(catalog, sid, n, level=50.0):
    sets = catalog.move_sets(sid)[:n]
    return dict(species_id=sid, ivs=[15, 15, 15], level=level,
                movesets=[dict(fast_move=m.fast_move, charged_moves=list(m.charged_moves)) for m in sets])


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


if __name__ == "__main__":
    unittest.main()
