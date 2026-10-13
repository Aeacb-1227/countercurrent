from copy import deepcopy
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiments import modeled_member, parse_build, review_candidates, search_candidates
from countercurrent.roster import Roster, RosterFlag, Specimen

ROOT = Path(__file__).resolve().parents[1]


class ExplicitLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_explicit_level_preserves_current_stats_instead_of_powering_up(self):
        raw = {'species_id': 'quagsire', 'fast_move': 'MUD_SHOT', 'charged_moves': ['AQUA_TAIL'],
               'ivs': [5, 10, 10], 'level': 10}
        build = parse_build(self.catalog, raw)
        member = modeled_member(self.catalog, build, load_reference_cpm())
        expected = battle_stats(self.catalog.species['quagsire'], (5, 10, 10), 10, load_reference_cpm())
        self.assertEqual((member.combatant.attack, member.combatant.defense, member.combatant.hp),
                         (expected.attack, expected.defense, expected.hp))
        self.assertEqual(build.json()['level'], 10.0)
        reference = parse_build(self.catalog, {k: v for k, v in raw.items() if k != 'level'})
        self.assertGreater(modeled_member(self.catalog, reference, load_reference_cpm()).combatant.hp, expected.hp)

    def test_malformed_or_unanchored_levels_are_rejected(self):
        raw = {'species_id': 'quagsire', 'fast_move': 'MUD_SHOT', 'charged_moves': ['AQUA_TAIL'], 'ivs': [5, 10, 10]}
        for level in (None, True, '10', 10.25, float('nan'), float('inf'), 51.5, 0):
            with self.subTest(level=level), self.assertRaises(ValueError):
                parse_build(self.catalog, {**raw, 'level': level})
        with self.assertRaises(ValueError):
            parse_build(self.catalog, {k: v for k, v in {**raw, 'level': 10}.items() if k != 'ivs'})

    def test_automatic_review_move_edits_preserve_effective_level(self):
        r = json.loads((ROOT / 'examples/review.json').read_text())
        for row in r['team']:
            row.update(ivs=[5, 10, 10], level=10)
        r['max_candidates'] = 200
        candidates, _ = review_candidates(self.catalog, r)
        self.assertGreater(len(candidates), 6)
        self.assertTrue(all(b.level == 10 for team in candidates for b in team))
        self.assertTrue(all(b.ivs == (5, 10, 10) for team in candidates for b in team))

    def test_exact_pool_anchor_cannot_construct_an_unlisted_reference_profile(self):
        profiles = json.loads((ROOT / 'examples/fictional-ready-roster.json').read_text())['specimens'][:3]
        builds = [{k: s[k] for k in ('species_id', 'fast_move', 'charged_moves', 'ivs', 'level')} for s in profiles]
        r = {'candidate_builds': builds, 'anchors': [{**builds[0], 'slot': 0}], 'max_candidates': 200}
        teams, _ = search_candidates(self.catalog, r)
        self.assertEqual(len(teams), 2)
        self.assertTrue(all(team[0] == parse_build(self.catalog, builds[0]) for team in teams))
        r['anchors'][0]['level'] -= .5
        with self.assertRaisesRegex(ValueError, 'no modeled source loadout'):
            search_candidates(self.catalog, r)

    def test_exact_pool_rejects_duplicate_or_contradictory_profiles_before_sampling(self):
        row = {'species_id': 'quagsire', 'fast_move': 'MUD_SHOT', 'charged_moves': ['AQUA_TAIL'],
               'ivs': [5, 10, 10], 'level': 10}
        for raw in ([], {}, [row, row]):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                search_candidates(self.catalog, {'candidate_builds': raw})
        with self.assertRaisesRegex(ValueError, 'within candidate_species'):
            search_candidates(self.catalog, {'candidate_builds': [row], 'candidate_species': ['melmetal']})


class RosterImmutabilityTests(unittest.TestCase):
    def test_list_ivs_cannot_mutate_frozen_specimen_facts(self):
        ivs = [1, 2, 3]
        specimen = Specimen('fictional', 'quagsire', ivs=ivs)
        ivs[0] = 15
        self.assertEqual(specimen.ivs, (1, 2, 3))

    def test_roster_record_lists_are_snapshotted_and_bad_shapes_rejected(self):
        flags = [RosterFlag('quagsire', 'owned_confirmed')]
        specimens = [Specimen('fictional', 'quagsire')]
        roster = Roster(flags, specimens)
        flags.clear(); specimens.clear()
        self.assertEqual(len(roster.flags), 1)
        self.assertEqual(len(roster.specimens), 1)
        for value in (None, {}, 'bad', [True]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Roster(specimens=value)
