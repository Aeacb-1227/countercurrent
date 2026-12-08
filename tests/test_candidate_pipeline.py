import unittest

from countercurrent.candidate_pipeline import BuildSpace, generate_candidate_teams


class CandidatePipelineTests(unittest.TestCase):
    def test_candidate_generation_produces_ordered_teams(self):
        teams = list(generate_candidate_teams(BuildSpace(species=("A", "B", "C"))))

        self.assertTrue(teams)
        self.assertTrue(all(len(team.order) == 3 for team in teams))
        self.assertEqual(len({team.identity() for team in teams}), len(teams))
