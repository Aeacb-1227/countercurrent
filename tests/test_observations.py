import json
import unittest
from datetime import date
from countercurrent.observations import Observation, read_jsonl, lead_distribution

def row(battle, lead, *, source="personal-video", when="2026-10-08", kind="firsthand",
        fmt="great-league-mega", rating=2050, backline=("quagsire","altaria")):
    return {"source":source,"battle_id":battle,"observed_date":when,
            "source_kind":kind,"format_id":fmt,"league":"great",
            "opponent_lead":lead,"opponent_backline":list(backline),
            "rating":rating}

class ObservationTests(unittest.TestCase):
    def scope(self, items, **kwargs):
        params = {"format_id": "great-league-mega", "league": "great",
                  "source_kind": "firsthand", "as_of": date(2026,10,9)}
        params.update(kwargs)
        return lead_distribution(items, **params)

    def test_unseen_backline_preserved_and_never_guessed(self):
        x=read_jsonl([json.dumps(row("1","ninetales",backline=("quagsire",None)))])[0]
        self.assertEqual(x.opponent_backline, ("quagsire",None))

    def test_incomplete_backlines_never_contribute_to_meta_rates(self):
        entries = read_jsonl(json.dumps(x) for x in [
            row("1", "ninetales", backline=("charjabug", None)),
            row("2", "ninetales", backline=(None, None)),
            row("3", "cramorant", backline=("clodsire", "feraligatr")),
        ])
        data = self.scope(entries)
        self.assertEqual(data["eligible_battles"], 3)
        self.assertEqual(data["excluded_incomplete_teams"], 2)
        self.assertEqual(data["complete_opponent_teams"], 1)
        self.assertEqual(data["known_leads"], 1)
        self.assertEqual(data["lead_rates"][0]["species_id"], "cramorant")
        self.assertEqual(data["lead_rates"][0]["weighted_share"], 1)

    def test_duplicate_identity_is_idempotent(self):
        raw=json.dumps(row("1","cramorant"))
        self.assertEqual(len(read_jsonl((raw,raw))),1)

    def test_conflicting_duplicate_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"Conflicting duplicate"):
            read_jsonl([json.dumps(row("1","ninetales")),json.dumps(row("1","cramorant"))])

    def test_rate_scope_separates_cups_sources_and_dates(self):
        entries=read_jsonl(json.dumps(x) for x in [
            row("1","ninetales"),
            row("2","cramorant"),
            row("3","ninetales",fmt="ultra"),
            row("4","ninetales",kind="crowdsourced"),
            row("5","ninetales",when="2026-08-01")])
        res=self.scope(entries)
        self.assertEqual(res["known_leads"],2)
        self.assertEqual({z["species_id"] for z in res["lead_rates"]},{"ninetales","cramorant"})

    def test_rating_filter_excludes_unknown_rating(self):
        entries=read_jsonl(json.dumps(x) for x in [row("1","ninetales",rating=None),row("2","cramorant")])
        res=self.scope(entries,rating_min=2000,rating_max=2200)
        self.assertEqual(res["known_leads"],1)
        self.assertEqual(res["lead_rates"][0]["species_id"],"cramorant")

    def test_unseen_lead_is_not_counted_as_any_species(self):
        entries=read_jsonl(json.dumps(x) for x in [row("1",None),row("2","cramorant")])
        res=self.scope(entries)
        self.assertEqual((res["eligible_battles"],res["known_leads"],res["unseen_leads"]),(2,1,1))
        self.assertAlmostEqual(res["lead_rates"][0]["weighted_share"],1.)

    def test_recent_observation_weighted_more(self):
        entries=read_jsonl(json.dumps(x) for x in [
            row("1","ninetales",when="2026-10-08"),
            row("2","cramorant",when="2026-09-30")])
        res=self.scope(entries)
        self.assertGreater(res["lead_rates"][0]["weighted_share"],.6)
        self.assertLess(res["effective_n"],2)
        self.assertEqual(res["lead_rates"][0]["species_id"],"ninetales")

    def test_refuses_cross_source_pooling(self):
        with self.assertRaises(ValueError):
            self.scope((),source_kind="all")

    def test_meta_scope_requires_finite_numeric_parameters(self):
        entries=read_jsonl([json.dumps(row("1","cramorant"))])
        for kwargs in ({"half_life_days":float("nan")},
                       {"half_life_days":float("inf")},
                       {"half_life_days":True},
                       {"max_age_days":True},
                       {"rating_min":True},
                       {"rating_max":float("nan")},
                       {"as_of":"2026-10-09"}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    self.scope(entries,**kwargs)

    def test_old_sample_with_tiny_halflife_does_not_underflow(self):
        entries=read_jsonl(json.dumps(x) for x in (
            row("1","ninetales",when="2026-01-01"),
            row("2","cramorant",when="2026-01-02")))
        data=self.scope(entries,max_age_days=365,half_life_days=1e-300)
        self.assertEqual(data["lead_rates"][0]["weighted_share"],1.)
        self.assertEqual(data["effective_n"],1.)

    def test_intervals_bounded_not_presented_as_global_population(self):
        res=self.scope(read_jsonl([json.dumps(row("1","ninetales"))]))
        self.assertGreater(res["lead_rates"][0]["sample_interval_95"][0],0)
        self.assertLessEqual(res["lead_rates"][0]["sample_interval_95"][1],1)
        self.assertIn("selection",res["warning"])

if __name__=="__main__":
    unittest.main()
