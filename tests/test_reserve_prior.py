"""Public usage prior: enumeration check, legality, and no battery reuse."""
from itertools import combinations
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.reserve_prior import SNAPSHOT, ReservePrior, snapshot_usage
from countercurrent.rulesets import ruleset_preflight
from countercurrent.team_coaching_contracts import source_species_key
from countercurrent import two_stage_team_search as S


class ReservePriorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        c = Catalog.pinned()
        cls.catalog = c
        cls.prior = ReservePrior(c, load_reference_cpm(),
                                 ruleset_preflight(dict(format_id="master-mega", ruleset_id="mega_master_uncapped_v1"), catalog=c), k=3)

    def test_source_is_the_separate_snapshot_not_the_battery(self):
        self.assertEqual(SNAPSHOT.name, "2026-11-06-public-usage-snapshot.csv")
        self.assertEqual(self.prior.identity["source"], SNAPSHOT.name)
        meta, cores = snapshot_usage("master")
        self.assertEqual(meta["zacian_crowned_sword"], 237)
        self.assertEqual(cores[frozenset(("zacian_crowned_sword", "mewtwo_mega_y"))], 102)
        import countercurrent.reserve_prior as R
        source = Path(R.__file__).read_text(encoding="utf-8")
        self.assertNotIn("ml-teams", source)
        self.assertNotIn("ml-provenance", source)

    def test_top_k_matches_brute_force_enumeration(self):
        p = self.prior
        for seen in (("zacian_crowned_sword",), ("mewtwo_mega_y", "dialga_origin"), ("kyurem_black",)):
            unseen = 3 - len(seen)
            def mega(s):
                return "mega" in self.catalog.species[s].get("tags", ())
            want = []
            for combo in combinations(sorted(x for x in p.meta if x not in seen), unseen):
                if sum(map(mega, (*seen, *combo))) > 1:
                    continue
                w = 1.0
                for x in combo:
                    w *= p.meta[x]
                team = (*seen, *combo)
                for u, v in combinations(team, 2):
                    if u in combo or v in combo:
                        w *= p._boost(u, v)
                want.append((w, combo))
            want.sort(key=lambda t: (-t[0], t[1]))
            got = p.completions(seen, unseen)
            self.assertEqual([round(w, 9) for w, _ in got], [round(w, 9) for w, _ in want[:3]])
            self.assertEqual([tuple(m.combatant.species_id for m in ms) for _, ms in got], [c for _, c in want[:3]])
            for _, ms in got:
                self.assertFalse(set(seen) & {m.combatant.species_id for m in ms})

    def test_league_without_public_prior_is_refused(self):
        c = self.catalog
        with self.assertRaises(ValueError):
            ReservePrior(c, load_reference_cpm(), ruleset_preflight(dict(format_id="great-hypothesis"), catalog=c))

    def test_wide_prior_cannot_fill_a_team_with_two_kyurem_forms(self):
        c = self.catalog
        rules = ruleset_preflight(dict(format_id="master-mega", ruleset_id="mega_master_uncapped_v1"), catalog=c)
        wide = ReservePrior(c, load_reference_cpm(), rules, k=25)
        self.assertIn("rankings_sha256", wide.identity)
        for seen in (("kyurem_black",), ("dialga_origin",), ("kyurem_white", "dialga_origin")):
            completion = wide(seen, 3 - len(seen))
            self.assertTrue(completion)
            for _, members in completion:
                ids = (*seen, *(m.combatant.species_id for m in members))
                self.assertEqual(len({source_species_key(c, sid) for sid in ids}), 3, ids)

    def test_cache_key_includes_prior(self):
        base = dict(own=[1], opponent=[2], own_policy="protect_cheap", opponent_policy="protect_cheap", cap=900, ruleset={})
        keys = {S.cell_key(**base, replacement="public_rollout", prior=pr) for pr in
                (None, self.prior.identity, dict(self.prior.identity, top_k=5))}
        self.assertEqual(len(keys), 3)


if __name__ == "__main__":
    unittest.main()
