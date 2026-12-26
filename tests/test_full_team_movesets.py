import unittest

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import BATTLE_CMP_TIE, battle_cell, experiment_request, parse_team
from countercurrent.meta_resilience import flex_swap
from countercurrent.rulesets import ruleset_preflight


def quagsire(charged):
    return {"species_id": "quagsire", "fast_move": "MUD_SHOT", "charged_moves": charged}


TEAM_AQUA = [
    quagsire(["AQUA_TAIL", "STONE_EDGE"]),
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK", "charged_moves": ["ROCK_SLIDE", "SUPER_POWER"]},
    {"species_id": "altaria", "fast_move": "DRAGON_BREATH", "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
]
TEAM_EARTH = [
    quagsire(["MUD_BOMB", "STONE_EDGE"]),
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK", "charged_moves": ["ROCK_SLIDE", "SUPER_POWER"]},
    {"species_id": "altaria", "fast_move": "DRAGON_BREATH", "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
]
OPPONENT = [
    {"species_id": "skarmory", "fast_move": "AIR_SLASH", "charged_moves": ["SKY_ATTACK", "BRAVE_BIRD"]},
    {"species_id": "lanturn", "fast_move": "WATER_GUN", "charged_moves": ["SURF", "THUNDERBOLT"]},
    {"species_id": "azumarill", "fast_move": "BUBBLE", "charged_moves": ["ICE_BEAM", "PLAY_ROUGH"]},
]


class FullTeamMovesetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()
        cls.rules = ruleset_preflight({"format_id": "great-hypothesis"}, catalog=cls.catalog)

    def test_parse_team_requires_explicit_moves_and_keeps_submitted_ivs(self):
        with self.assertRaises(ValueError):
            parse_team(self.catalog, [
                {"species_id": "quagsire"},
                TEAM_AQUA[1],
                TEAM_AQUA[2],
            ])
        parsed = parse_team(self.catalog, [
            {**TEAM_AQUA[0], "ivs": [0, 15, 15]},
            TEAM_AQUA[1],
            TEAM_AQUA[2],
        ])
        self.assertEqual(parsed[0].charged_moves, ("AQUA_TAIL", "STONE_EDGE"))
        self.assertEqual(parsed[0].ivs, (0, 15, 15))

    def test_full_3v3_utility_changes_when_a_charged_move_changes(self):
        left = battle_cell(self.catalog, parse_team(self.catalog, TEAM_AQUA),
                           parse_team(self.catalog, OPPONENT),
                           "protect_cheap", "protect_cheap", 0, BATTLE_CMP_TIE, 900,
                           self.cpms, ruleset=self.rules)
        right = battle_cell(self.catalog, parse_team(self.catalog, TEAM_EARTH),
                            parse_team(self.catalog, OPPONENT),
                            "protect_cheap", "protect_cheap", 0, BATTLE_CMP_TIE, 900,
                            self.cpms, ruleset=self.rules)
        self.assertEqual(left["status"], "resolved")
        self.assertEqual(right["status"], "resolved")
        self.assertNotEqual(
            (left["turns"], left.get("remaining_hp")),
            (right["turns"], right.get("remaining_hp")),
        )
        thrown = {event.get("move") or event.get("move_id")
                  for event in left.get("events") or [] if isinstance(event, dict)}
        self.assertTrue(left.get("events"))

    def test_review_keeps_submitted_moves_and_ivs_in_the_scored_team(self):
        team = [{**member, "ivs": [1, 15, 14]} for member in TEAM_AQUA]
        report = experiment_request(self.catalog, {
            "mode": "review", "format_id": "great-hypothesis", "team": team,
            "max_candidates": 1,
            "scenarios": [{"id": "explicit", "team": OPPONENT, "basis": "hypothesis"}],
            "own_policies": ["protect_cheap"], "opponent_policies": ["protect_cheap"],
            "seeds": [0],
        })
        scored = report["results"][0]["team"]
        self.assertEqual([sorted(row["charged_moves"]) for row in scored],
                         [sorted(row["charged_moves"]) for row in team])
        self.assertEqual([row["fast_move"] for row in scored],
                         [row["fast_move"] for row in team])
        self.assertEqual([row["ivs"] for row in scored], [[1, 15, 14]] * 3)
        self.assertNotEqual(sorted(scored[0]["charged_moves"]), ["MUD_BOMB", "STONE_EDGE"])

    def test_flex_swap_discloses_assumed_kits_instead_of_hiding_them(self):
        result = flex_swap(core=["azumarill", "altaria"], flex="skarmory",
                           candidates=["skarmory"], catalog=self.catalog,
                           max_panel=1, max_candidates=1)
        row = result["candidates"][0]
        self.assertFalse(row["moves_observed"])
        self.assertEqual(set(row["equipment_basis"]), {"azumarill", "altaria", "skarmory"})
        self.assertTrue(all(basis in {"reference_kit", "first_source_moveset"}
                            for basis in row["equipment_basis"].values()))
        self.assertTrue(row["builds"][0]["fast_move"])
        self.assertTrue(row["builds"][0]["charged_moves"])
        self.assertTrue(any("assumed moves are not observed" in line for line in result["limits"]))

    def test_flex_uses_roster_specimen_moves_and_ivs_for_own_team(self):
        roster = {"flags": [], "specimens": [
            {"specimen_id": "a", "species_id": "azumarill", "fast_move": "BUBBLE",
             "charged_moves": ["ICE_BEAM", "PLAY_ROUGH"], "ivs": [0, 15, 15]},
            {"specimen_id": "b", "species_id": "altaria", "fast_move": "DRAGON_BREATH",
             "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"], "ivs": [1, 15, 14]},
            {"specimen_id": "c", "species_id": "skarmory", "fast_move": "AIR_SLASH",
             "charged_moves": ["SKY_ATTACK", "BRAVE_BIRD"], "ivs": [2, 14, 15]},
        ]}
        result = flex_swap(core=["azumarill", "altaria"], flex="skarmory",
                           roster=roster, candidates=["skarmory"], catalog=self.catalog,
                           max_panel=1, max_candidates=1)
        builds = {row["species_id"]: row for row in result["candidates"][0]["builds"]}
        self.assertEqual(builds["azumarill"]["charged_moves"], ["ICE_BEAM", "PLAY_ROUGH"])
        self.assertEqual(builds["azumarill"]["ivs"], [0, 15, 15])
        self.assertEqual(builds["altaria"]["ivs"], [1, 15, 14])
        self.assertTrue(result["candidates"][0]["moves_observed"])
