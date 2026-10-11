from countercurrent.candidate_pipeline import BuildSpace, generate_candidate_teams


def test_candidate_generation_produces_ordered_teams():
    teams = list(generate_candidate_teams(BuildSpace(species=("A", "B", "C"))))

    assert teams
    assert all(len(team.order) == 3 for team in teams)
    assert len({team.identity() for team in teams}) == len(teams)
