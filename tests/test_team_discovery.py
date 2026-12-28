"""Hole-filler discovery keeps low-ranked species and non-default fast moves."""

from types import SimpleNamespace
import unittest
from unittest import mock

from countercurrent import exhaustive_search
from countercurrent.cup_config import DEFAULT_TEAM_MODEL
from countercurrent.team_discovery import (
    diversify_species, locked_kits, plan_completions, promote_past_cutoff,
    rank_hole_fillers, reserve_results, select_role_kits, structure_name,
    variant_swaps,
)


def _kit(species, fast, *, dex, mean_tag, fast_type, charge_type="water", types=("normal",),
         elite=(), shadow=False, mega=False, charged=("SURF",)):
    return exhaustive_search.Loadout(
        f"{species}|{fast}", species, dex, species, fast, charged, elite, (),
        shadow, False, 20, (0, 15, 15), 1500, 8,
        SimpleNamespace(
            types=types, fast_type=fast_type,
            charges=(SimpleNamespace(move_id=charged[0], move_type=charge_type),),
        ),
        mega=mega,
    )


def _matchup(rating):
    return exhaustive_search._Matchup(
        rating, 10, rating, rating, int(rating >= 500), int(rating < 500), 0, 1, 10,
    )


class RoleMovesetTests(unittest.TestCase):
    def test_different_fast_type_survives_a_worse_standalone_score(self):
        kits = [
            SimpleNamespace(species_id="lanturn", fast_move="SPARK", charged_moves=("SURF", "THUNDERBOLT"),
                            elite_moves=(), legacy_moves=()),
            SimpleNamespace(species_id="lanturn", fast_move="CHARGE_BEAM", charged_moves=("SURF", "THUNDERBOLT"),
                            elite_moves=(), legacy_moves=()),
            SimpleNamespace(species_id="lanturn", fast_move="WATER_GUN", charged_moves=("SURF", "THUNDERBOLT"),
                            elite_moves=("SURF",), legacy_moves=()),
        ]
        scores = {"SPARK": 900, "CHARGE_BEAM": 800, "WATER_GUN": 100}
        types = {"SPARK": "electric", "CHARGE_BEAM": "electric", "WATER_GUN": "water",
                 "SURF": "water", "THUNDERBOLT": "electric"}
        chosen = select_role_kits(
            kits, score_of=lambda kit: scores[kit.fast_move], move_type=types.get, cap=2,
        )
        fasts = [kit.fast_move for kit in chosen]
        self.assertEqual(fasts[0], "SPARK")
        self.assertIn("WATER_GUN", fasts)
        self.assertNotIn("CHARGE_BEAM", fasts)
        water = next(kit for kit in chosen if kit.fast_move == "WATER_GUN")
        self.assertEqual(water.elite_moves, ("SURF",))

    def test_roster_lock_keeps_only_the_supplied_moveset(self):
        locked = SimpleNamespace(fast_move="SPARK", charged_moves=("SURF",))
        other = SimpleNamespace(fast_move="WATER_GUN", charged_moves=("SURF",))
        self.assertEqual(locked_kits((locked, other), locked), (locked,))
        self.assertEqual(locked_kits((locked, other), None), (locked, other))

    def test_hole_filler_prefers_the_fast_move_that_wins_the_core_losses(self):
        spark = SimpleNamespace(species_id="lanturn", fast_move="SPARK", charged_moves=("SURF",))
        water = SimpleNamespace(species_id="lanturn", fast_move="WATER_GUN", charged_moves=("SURF",))
        threat = SimpleNamespace(species_id="skeledirge", loadout_id="skeledirge")
        ratings = {
            ("SPARK", "skeledirge"): 200,
            ("WATER_GUN", "skeledirge"): 800,
        }

        def rating(kit, foe, scenario):
            return ratings[(kit.fast_move, foe.species_id)]

        ranked = rank_hole_fillers(
            (spark, water),
            [{"opponent": threat, "species_id": "skeledirge", "scenarios": ((1, 1),), "priority": True}],
            rating,
        )
        self.assertEqual(len(ranked), 1)
        self.assertEqual(ranked[0]["fast_move"], "WATER_GUN")
        self.assertEqual(ranked[0]["cells_won"], 1)
        self.assertIn("safe_swap", ranked[0]["roles"])

    def test_rank_cutoff_still_promotes_a_covering_tail_species(self):
        ordered = ["azumarill", "altaria", "skarmory", "medicham", "lanturn"]
        kept, added = promote_past_cutoff(ordered, {"lanturn": 3, "medicham": 0}, limit=3, extra=2)
        self.assertEqual(kept[:3], ordered[:3])
        self.assertEqual(added, ["lanturn"])
        self.assertNotIn("medicham", kept)

    def test_shadow_variant_is_kept_when_it_flips_a_lost_threat(self):
        base = SimpleNamespace(species_id="venusaur", shadow=False, mega=False, fast="VINE_WHIP", charged=("FRENZY_PLANT",))
        shadow = SimpleNamespace(species_id="venusaur_shadow", shadow=True, mega=False,
                                 fast="VINE_WHIP", charged=("FRENZY_PLANT",))
        threat = SimpleNamespace(species_id="charizard", loadout_id="charizard")
        ratings = {("venusaur", "charizard"): 200, ("venusaur_shadow", "charizard"): 700}

        def rating(kit, foe, scenario):
            return ratings[(kit.species_id, foe.species_id)]

        swaps = variant_swaps(
            base, (shadow,),
            [{"opponent": threat, "species_id": "charizard", "scenarios": ((0, 0),), "priority": False}],
            rating,
        )
        self.assertEqual(swaps[0]["species_id"], "venusaur_shadow")
        self.assertEqual(swaps[0]["flips"], ["charizard"])

    def test_abb_and_aba_follow_where_the_answer_stands(self):
        answer = SimpleNamespace(species_id="lanturn")
        weak_a = SimpleNamespace(species_id="spiritomb")
        weak_b = SimpleNamespace(species_id="skeledirge")
        self.assertEqual(structure_name((answer, weak_a, weak_b), "lanturn"), "abb")
        self.assertEqual(structure_name((weak_a, answer, weak_b), "lanturn"), "aba")
        self.assertIsNone(structure_name((weak_a, weak_b, answer), "lanturn"))

    def test_results_keep_the_top_team_and_a_distinct_hole_filler(self):
        def row(species, score, loadout):
            return {"score": score, "order": [SimpleNamespace(species_id=sid, loadout_id=f"{loadout}-{sid}") for sid in species]}

        primary = [
            row(("a", "b", "c"), 900, "p1"),
            row(("a", "b", "d"), 880, "p2"),
            row(("a", "b", "e"), 860, "p3"),
        ]
        discovered = [row(("a", "b", "lanturn"), 400, "hole")]
        kept = reserve_results(
            primary, discovered, 3,
            species_of=lambda item: frozenset(member.species_id for member in item["order"]),
        )
        self.assertEqual(kept[0]["score"], 900)
        species = [frozenset(member.species_id for member in item["order"]) for item in kept]
        self.assertIn(frozenset(("a", "b", "lanturn")), species)
        self.assertEqual(len(kept), 3)

    def test_diversify_prefers_a_new_species_before_a_second_moveset(self):
        rows = [
            {"species_id": "lanturn", "fast_move": "SPARK", "charged_moves": ["SURF"]},
            {"species_id": "lanturn", "fast_move": "WATER_GUN", "charged_moves": ["SURF"]},
            {"species_id": "skarmory", "fast_move": "AIR_SLASH", "charged_moves": ["SKY_ATTACK"]},
        ]
        chosen = diversify_species(rows, 2, species_of=lambda row: row["species_id"])
        self.assertEqual([row["species_id"] for row in chosen], ["lanturn", "skarmory"])


class BuilderHoleFillerTests(unittest.TestCase):
    def test_low_ranked_water_gun_lanturn_is_surfaced_for_a_core_the_default_kit_misses(self):
        spiritomb = _kit("spiritomb", "FEINT_ATTACK", dex=442, mean_tag=900, fast_type="dark",
                         types=("ghost", "dark"), charge_type="ghost", charged=("OMINOUS_WIND",))
        skeledirge = _kit("skeledirge", "INCINERATE", dex=911, mean_tag=850, fast_type="fire",
                          types=("fire", "ghost"), charge_type="fire", charged=("BLAST_BURN",))
        charizard = _kit("charizard", "WING_ATTACK", dex=6, mean_tag=800, fast_type="flying",
                         types=("fire", "flying"), charge_type="fire", charged=("BLAST_BURN",))
        spark = _kit("lanturn", "SPARK", dex=171, mean_tag=300, fast_type="electric",
                     types=("water", "electric"), charge_type="water", charged=("SURF",))
        water = _kit("lanturn", "WATER_GUN", dex=171, mean_tag=100, fast_type="water",
                     types=("water", "electric"), charge_type="water", charged=("SURF",))
        threat = _kit("azumarill", "BUBBLE", dex=184, mean_tag=700, fast_type="water",
                      types=("water", "fairy"), charge_type="water", charged=("PLAY_ROUGH",))
        easy = _kit("skarmory", "AIR_SLASH", dex=227, mean_tag=650, fast_type="flying",
                    types=("steel", "flying"), charge_type="flying", charged=("SKY_ATTACK",))
        kits = (spiritomb, skeledirge, charizard, spark, water)
        panel = (threat, easy)
        means = {
            spiritomb.loadout_id: 900, skeledirge.loadout_id: 850, charizard.loadout_id: 800,
            spark.loadout_id: 300, water.loadout_id: 100,
        }
        # Spark shares Lanturn's Surf, so typing alone does not drop it. The duel does:
        # Water Gun wins the threat both core members lose, and Spark does not.
        ratings = {
            spiritomb.loadout_id: (200, 800),
            skeledirge.loadout_id: (220, 780),
            charizard.loadout_id: (180, 760),
            spark.loadout_id: (240, 500),
            water.loadout_id: (820, 480),
        }
        table = {
            (loadout_id, foe.loadout_id, (1, 1)): _matchup(value)
            for loadout_id, pair in ratings.items()
            for foe, value in zip(panel, pair, strict=True)
        }
        model = dict(DEFAULT_TEAM_MODEL, strong_pool_size=3, top_teams=5, top_surprise_teams=5)
        with mock.patch.object(exhaustive_search, "_resim", return_value=table):
            rows, surprise, counts = exhaustive_search.build_teams(
                kits, panel, means, ((1, 1),), model, ("azumarill",),
            )
        self.assertEqual(counts["strong_pool"], 3)
        surfaced = [
            member for row in (*rows, *surprise) for member in row["order"]
            if member["species_id"] == "lanturn"
        ]
        self.assertTrue(surfaced, "the rank cutoff dropped Lanturn and the hole-filler did not restore it")
        self.assertTrue(all(member["fast_move"] == "WATER_GUN" for member in surfaced))
        self.assertTrue(any(
            "lanturn" in {member["species_id"] for member in row["order"]}
            and row["detail"].get("discovery", {}).get("tags")
            for row in (*rows, *surprise)
        ))
        self.assertGreaterEqual(counts["hole_fillers_promoted"], 1)
        # The pair's own best in-pool third still appears. Discovery adds a team; it does not replace the search.
        self.assertTrue(any(
            {member["species_id"] for member in row["order"]} == {"spiritomb", "skeledirge", "charizard"}
            for row in rows
        ))

    def test_plan_completions_tags_an_alternate_fast_move(self):
        core = (
            _kit("spiritomb", "FEINT_ATTACK", dex=442, mean_tag=1, fast_type="dark", types=("ghost", "dark"),
                 charge_type="ghost", charged=("OMINOUS_WIND",)),
            _kit("skeledirge", "INCINERATE", dex=911, mean_tag=1, fast_type="fire", types=("fire", "ghost"),
                 charge_type="fire", charged=("BLAST_BURN",)),
        )
        water = _kit("lanturn", "WATER_GUN", dex=171, mean_tag=1, fast_type="water",
                     types=("water", "electric"), charge_type="water", charged=("SURF",))
        threat = _kit("azumarill", "BUBBLE", dex=184, mean_tag=1, fast_type="water",
                      types=("water", "fairy"), charge_type="water", charged=("PLAY_ROUGH",))
        ratings = {
            (core[0].loadout_id, threat.loadout_id): 200,
            (core[1].loadout_id, threat.loadout_id): 200,
            (water.loadout_id, threat.loadout_id): 800,
        }

        def rating(member, foe, scenario):
            return ratings.get((member.loadout_id, foe.loadout_id))

        planned = plan_completions(
            cores=(core,), outsiders=(water,), opponents=(threat,), scenarios=((1, 1),),
            rating=rating, move_type=lambda move: {"FEINT_ATTACK": "dark", "OMINOUS_WIND": "ghost",
                                                   "INCINERATE": "fire", "BLAST_BURN": "fire",
                                                   "WATER_GUN": "water", "SURF": "water",
                                                   "BUBBLE": "water", "PLAY_ROUGH": "fairy"}.get(move),
            defender_types=lambda kit: kit.fighter.types,
            default_fast={"lanturn": "SPARK"},
        )
        self.assertEqual(planned["cores_scanned"], 1)
        self.assertEqual(planned["completions"][0]["filler"].fast, "WATER_GUN")
        self.assertIn("alternate_moveset", planned["completions"][0]["tags"])
        self.assertIn("hole_filler", planned["completions"][0]["tags"])
