import json
import tempfile
import unittest
from pathlib import Path

from research_engine.battle_state_core import Move

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.cup_config import load_cup
from countercurrent.laic_field import (
    damage_share, load_search_teams, load_web_teams, ranking_score, render_prediction,
)
from countercurrent.shield_duel import make_fighter

ROOT = Path(__file__).resolve().parents[1]


class LaicWebTeamTests(unittest.TestCase):
    def test_published_moves_resolve_and_cramorant_is_not_scored(self):
        catalog = Catalog.pinned()
        cup = load_cup(ROOT / "data/cups/2026-go-laic.json")
        ready, skipped = load_web_teams(
            catalog, load_reference_cpm(), cup, ROOT / "docs/laic_2026_web_teams.json",
        )
        self.assertEqual(len(ready), 9)
        self.assertEqual([row["id"] for row in skipped], ["doctor-5"])
        payload = json.loads((ROOT / "docs/laic_2026_web_teams.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["sources_checked"][1]["credibility"], "absent")

    def test_a_walled_closing_matchup_ranks_below_the_same_field_score(self):
        open_match = ranking_score(600, 0.8, 0.55)
        dead_end = ranking_score(600, 1.0, 0.05)
        self.assertLess(dead_end, open_match - 50)

    def test_super_effective_damage_share_beats_a_double_resist(self):
        class Wrap:
            def __init__(self, fighter):
                self.fighter = fighter
        normal = Wrap(make_fighter(
            "normalmon", ("normal",), 120, 110, 140, False,
            Move("TACKLE", "normal", 3, energy_gain=8, turns=2),
            (Move("BODY", "normal", 50, energy_cost=35),),
        ))
        ghost = Wrap(make_fighter(
            "ghostmon", ("ghost",), 110, 120, 160, False,
            Move("HEX", "ghost", 6, energy_gain=8, turns=2),
            (Move("SHADOW", "ghost", 80, energy_cost=45),),
        ))
        grass = Wrap(make_fighter(
            "grassmon", ("grass",), 120, 110, 140, False,
            Move("VINE", "grass", 6, energy_gain=8, turns=2),
            (Move("LEAF", "grass", 90, energy_cost=40),),
        ))
        water = Wrap(make_fighter(
            "watermon", ("water",), 100, 100, 150, False,
            Move("BUBBLE", "water", 4, energy_gain=8, turns=2),
            (Move("SURF", "water", 65, energy_cost=40),),
        ))
        walled = min(damage_share(normal, ghost, shields) for shields in (0, 1, 2))
        threat = damage_share(grass, water, 0)
        self.assertGreater(threat, walled)

    def test_a_lower_scoring_surprise_moveset_stays_in_the_field(self):
        catalog = Catalog.pinned()
        cup = load_cup(ROOT / "data/cups/2026-go-laic.json")

        def kit(species_id, charged_start):
            pokemon = catalog.species[species_id]
            charged = pokemon["chargedMoves"][charged_start:charged_start + 2]
            self.assertGreaterEqual(len(charged), 1)
            return pokemon["fastMoves"][0], list(charged)

        def team(score, species):
            order = []
            for species_id, start in species:
                fast, charged = kit(species_id, start)
                order.append({
                    "species_id": species_id,
                    "fast_move": fast,
                    "charged_moves": charged,
                    "ivs": [0, 15, 15],
                    "level": 20,
                })
            return {"score": score, "order": order}

        best = team(700, [("jumpluff", 0), ("vigoroth", 0), ("mantine", 0)])
        surprise = team(640, [("jumpluff", 2), ("vigoroth", 0), ("mantine", 0)])
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "report.json"
            report.write_text(json.dumps({
                "best_teams": [best],
                "surprise_teams": [surprise],
            }), encoding="utf-8")
            loaded = load_search_teams(
                catalog, load_reference_cpm(), cup, report, limit=1,
            )
        origins = {row["origin"] for row in loaded}
        self.assertEqual(origins, {"search_best", "search_surprise"})

    def test_prediction_text_shows_closer_damage_and_drops_a_dead_end_surprise(self):
        def row(team_id, origin, ranking, share, holds):
            return {
                "id": team_id,
                "origin": origin,
                "ranking_score": ranking,
                "field_score": ranking - 10,
                "synergy": 0.8,
                "comeback_worst_share": share,
                "holds_up": holds,
                "beats_web": ["doctor-1"],
                "comeback_members": [{
                    "name": "Jumpluff",
                    "worst_damage_share": share,
                    "worst_against": "aurorus",
                    "worst_shields": 2,
                }],
                "described": [{
                    "name": "Jumpluff",
                    "types": ["grass", "flying"],
                    "fast_name": "Fairy Wind",
                    "fast_type": "fairy",
                    "charged": [{"id": "ENERGY_BALL", "name": "Energy Ball", "type": "grass"}],
                }],
            }
        text = render_prediction({
            "ranked": [
                row("search_best-1", "search_best", 700, 0.55, True),
                row("search_surprise-1", "search_surprise", 640, 0.05, False),
            ],
            "skipped_web_teams": [{"id": "doctor-5", "reason": "form change"}],
            "sources": [],
            "notes": ["No usage sample."],
        })
        self.assertIn("ranking 700.0, worst closer damage share 55%", text)
        self.assertIn("Worst closer damage share 0.55", text)
        self.assertIn("No surprise moveset cleared the hold-up bar", text)
        self.assertNotIn("search_surprise-1", text.split("## Top 3 surprise")[1])


if __name__ == "__main__":
    unittest.main()
