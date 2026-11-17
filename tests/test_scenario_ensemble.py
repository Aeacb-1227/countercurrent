"""Evidence preparation is tested independently from team discovery/scoring."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import digest
from countercurrent.meta_opponent_log import MetaOpponentTeam
from countercurrent.scenario_ensemble import (attach_ensemble, canonical_observations,
                                             prepare_ensemble, project_meta_teams)

ROOT = Path(__file__).resolve().parents[1]


def evidence():
    return json.loads((ROOT / 'examples/opponent-evidence-hypothesis.json').read_text())


def exact_members(catalog, row):
    row['backline_order_known'] = True
    for m in row['team']:
        p = catalog.species[m['species_id']]
        m.update(fast_move=p['fastMoves'][0], charged_moves_seen=p['chargedMoves'][:2],
                 charged_moves_complete=True)


class ScenarioEnsembleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_unknown_moves_are_reproducible_hypotheses_and_input_is_unchanged(self):
        raw = evidence()
        before = deepcopy(raw)
        a = prepare_ensemble(self.catalog, raw)
        self.assertEqual(raw, before)
        self.assertEqual(a, prepare_ensemble(self.catalog, raw))
        self.assertEqual(len(a['discovery_scenarios']), 2)
        self.assertFalse(a['sampling']['conditioned_on_own_team'])
        self.assertFalse(a['population_representative'])
        self.assertFalse(a['source_authentication_verified'])
        ledger = a['discovery_ledger'][0]
        self.assertTrue(all(m['fast_move'] is None for m in ledger['moves_and_ivs_observed_or_assumed']))
        self.assertFalse(ledger['hypothesis_space_exhausted'])
        self.assertTrue(all(ledger['unknown_ivs_use_source_reference']))
        self.assertTrue(all(s['basis'] == 'hypothesis' for s in a['discovery_scenarios']))
        self.assertEqual(sum(s['weight'] for s in a['discovery_scenarios']), 1)

    def test_hypothesis_sampling_is_independent_of_candidate_team_and_anchors(self):
        a = {'mode': 'search', 'format_id': 'great-hypothesis', 'scenarios': [],
             'candidate_species': ['quagsire', 'melmetal', 'altaria']}
        b = {**deepcopy(a), 'anchors': [{'species_id': 'ledian'}]}
        ar, ae, _ = attach_ensemble(self.catalog, a, evidence())
        br, be, _ = attach_ensemble(self.catalog, b, evidence())
        self.assertEqual(ae, be)
        self.assertEqual(ar['scenarios'], br['scenarios'])
        self.assertEqual(ar['candidate_species'], a['candidate_species'])
        self.assertEqual(br['anchors'], b['anchors'])
        self.assertEqual(a['scenarios'], [])

    def test_known_moves_and_explicit_iv_hypotheses_are_preserved(self):
        raw = evidence()
        row = raw['observations'][0]
        exact_members(self.catalog, row)
        row['team'][0]['iv_hypotheses'] = [[0, 15, 15], [15, 15, 15]]
        raw['hypotheses_per_team'] = 30
        # Remove holdout so the exact known first team can be exhausted alone.
        raw.pop('holdout_from'); raw['observations'] = [row]
        report = prepare_ensemble(self.catalog, raw)
        self.assertEqual(len(report['discovery_scenarios']), 2)
        self.assertTrue(report['discovery_ledger'][0]['hypothesis_space_exhausted'])
        self.assertEqual({tuple(s['team'][0]['ivs']) for s in report['discovery_scenarios']},
                         {(0, 15, 15), (15, 15, 15)})
        for s in report['discovery_scenarios']:
            for m, observed in zip(s['team'], row['team']):
                self.assertEqual(m['fast_move'], observed['fast_move'])
                self.assertEqual(set(m['charged_moves']), set(observed['charged_moves_seen']))

    def test_partial_observed_charge_keeps_possible_one_and_two_slot_sets(self):
        raw = evidence(); raw.pop('holdout_from'); raw['observations'] = raw['observations'][:1]
        member = raw['observations'][0]['team'][0]
        member['charged_moves_seen'] = ['DOUBLE_IRON_BASH']
        r = prepare_ensemble(self.catalog, raw)
        for s in r['discovery_scenarios']:
            self.assertIn('DOUBLE_IRON_BASH', s['team'][0]['charged_moves'])
        self.assertGreater(r['discovery_ledger'][0]['per_member_supported_options'][0], 1)

    def test_unknown_backline_order_is_explicitly_enumerated_when_small(self):
        raw = evidence(); raw.pop('holdout_from'); raw['observations'] = raw['observations'][:1]
        row = raw['observations'][0]; exact_members(self.catalog, row)
        row['backline_order_known'] = False
        r = prepare_ensemble(self.catalog, raw)
        teams = [tuple(m['species_id'] for m in s['team']) for s in r['discovery_scenarios']]
        self.assertEqual(set(teams), {('melmetal', 'altaria', 'jumpluff'), ('melmetal', 'jumpluff', 'altaria')})
        self.assertTrue(r['discovery_ledger'][0]['hypothesis_space_exhausted'])

    def test_family_recording_creator_and_duplicate_links_prevent_split_overlap(self):
        for field in ('source_family', 'recording_id', 'creator_id'):
            raw = evidence(); raw['observations'][1][field] = raw['observations'][0][field]
            with self.subTest(field=field):
                r = prepare_ensemble(self.catalog, raw)
                self.assertFalse(r['split']['independent_holdout_available'])
                self.assertEqual(r['excluded_observations'][0]['reason'],
                                 'family_spans_discovery_and_holdout_dates')
        raw = evidence(); raw['observations'][0]['duplicate_group_ids'] = ['same-source-clip']
        raw['observations'][1]['duplicate_group_ids'] = ['same-source-clip']
        r = prepare_ensemble(self.catalog, raw)
        self.assertEqual(r['holdout_observations'], 0)

    def test_transitive_family_links_quarantine_later_rows(self):
        raw = evidence()
        bridge = deepcopy(raw['observations'][0]); bridge.update(source='bridge', battle_id='bridge')
        bridge['source_family'] = 'bridge-family'
        bridge['recording_id'] = raw['observations'][1]['recording_id']
        raw['observations'].append(bridge)
        r = prepare_ensemble(self.catalog, raw)
        self.assertEqual(r['holdout_observations'], 0)
        self.assertEqual(r['discovery_observations'], 2)

    def test_exact_identity_and_explicit_battle_aliases_are_deduplicated(self):
        raw = evidence(); raw.pop('holdout_from'); raw['observations'] = raw['observations'][:1]
        raw['observations'].append(deepcopy(raw['observations'][0]))
        r = prepare_ensemble(self.catalog, raw)
        self.assertEqual(r['discovery_observations'], 1)
        raw['observations'][0]['duplicate_group_ids'] = ['same-battle']
        alias = deepcopy(raw['observations'][0]); alias.update(source='mirror', battle_id='mirror')
        raw['observations'] = [raw['observations'][0], alias]
        r = prepare_ensemble(self.catalog, raw)
        self.assertEqual(r['discovery_observations'], 1)
        self.assertEqual(len(r['duplicate_aliases']['discovery'][0]['aliases']), 2)
        raw['observations'][1]['team'][0]['fast_move'] = 'THUNDER_SHOCK'
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            prepare_ensemble(self.catalog, raw)

    def test_missing_stale_future_and_out_of_scope_dates_are_disclosed(self):
        raw = evidence()
        for label, fields in [('unknown', {'observed_date': None}),
                              ('stale', {'observed_date': '2026-08-01'}),
                              ('future', {'observed_date': '2026-10-13', 'reported_date': '2026-10-13'}),
                              ('other', {'format_id': 'other'})]:
            row = deepcopy(raw['observations'][0]); row.update(source=label, battle_id=label, **fields)
            raw['observations'].append(row)
        r = prepare_ensemble(self.catalog, raw)
        self.assertEqual(r['discovery_observations'], 1)
        self.assertEqual({x['reason'] for x in r['excluded_observations']},
                         {'unknown_actual_battle_date', 'outside_recency_window',
                          'future_or_not_yet_reported', 'different_format_or_league'})

    def test_incomplete_duplicate_species_private_fields_and_bad_shapes_fail(self):
        for mutation in ('short', 'alternate_duplicate', 'personal_result', 'bad_moves', 'unresolved_name'):
            raw = evidence(); row = raw['observations'][0]
            if mutation == 'short': row['team'].pop()
            if mutation == 'alternate_duplicate': row['team'][1] = {'species_id': 'melmetal_shadow'}
            if mutation == 'personal_result': row['result'] = 'W'
            if mutation == 'bad_moves': row['team'][0]['charged_moves_seen'] = {'DOUBLE_IRON_BASH': True}
            if mutation == 'unresolved_name': row['team'][0]['species_id'] = 'Melmetal'
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                prepare_ensemble(self.catalog, raw)
        for kwargs in (dict(schema_version=True), dict(hypotheses_per_team=True), dict(league='ultra'),
                       dict(evidence_kind=[]), dict(holdout_from='2026-10-13')):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                prepare_ensemble(self.catalog, {**evidence(), **kwargs})

    def test_unsupported_observed_form_is_explicit_failure_not_silent_omission(self):
        raw = evidence(); raw['observations'][0]['team'][0] = {'species_id': 'aegislash_blade'}
        with self.assertRaisesRegex(ValueError, 'supported battle adapter'):
            prepare_ensemble(self.catalog, raw)

    def test_scenario_cap_never_silently_discards_observations_or_hypotheses(self):
        raw = evidence(); raw.pop('holdout_from'); raw['observations'] = raw['observations'][:1]
        for i in range(15):
            row = deepcopy(raw['observations'][0]); row.update(source=str(i), battle_id=str(i))
            raw['observations'].append(row)
        with self.assertRaisesRegex(ValueError, 'exceeds 30 scenarios'):
            prepare_ensemble(self.catalog, raw)

    def test_repeated_exact_holdout_loadouts_fail_before_any_search(self):
        raw = evidence()
        raw['observations'][1]['team'] = deepcopy(raw['observations'][0]['team'])
        for row in raw['observations']: exact_members(self.catalog, row)
        with self.assertRaisesRegex(ValueError, 'repeat exact discovery'):
            prepare_ensemble(self.catalog, raw)

    def test_guided_transformation_preserves_constraints_and_sets_explicit_battery(self):
        raw = {'schema_version': 1, 'kind': 'guided', 'request': {
            'experiment': {'mode': 'search', 'format_id': 'great-hypothesis',
                           'anchors': [{'species_id': 'ledian'}]},
            'scenario_count': 4, 'scenario_seed': 17, 'rounds': 2}}
        effective, report, held = attach_ensemble(self.catalog, raw, evidence())
        self.assertEqual(effective['kind'], 'optimize')
        self.assertNotIn('scenario_count', effective['request'])
        self.assertEqual(effective['request']['experiment']['anchors'], raw['request']['experiment']['anchors'])
        self.assertTrue(held['scenarios'])
        self.assertEqual(report['split']['holdout_from'], '2026-10-12')
        with self.assertRaisesRegex(ValueError, 'format must match'):
            attach_ensemble(self.catalog, {**raw, 'request': {'experiment': {'format_id': 'wrong'}}}, evidence())

    def test_three_battery_sections_keep_distinct_roles_and_reject_wrong_labels(self):
        raw = evidence()
        native = json.loads((ROOT / 'examples/agent-open-legacy.json').read_text())['request']['experiment']
        probe = deepcopy(native['scenarios'][0]); probe.update(id='broad-probe', basis='hypothesis')
        stress = deepcopy(native['scenarios'][1]); stress.update(id='adversarial-stress', basis='adversarial')
        raw.update(discovery_probes=[probe], adversarial_scenarios=[stress])
        r = prepare_ensemble(self.catalog, raw)
        self.assertEqual(len(r['discovery_scenarios']), 4)
        self.assertEqual(r['battery_sections']['broad_discovery_probes'], ['broad-probe'])
        self.assertEqual(r['battery_sections']['adversarial_stress'], ['adversarial-stress'])
        self.assertEqual(len(r['battery_sections']['observed_structure_hypotheses']), 2)
        raw['discovery_probes'][0]['basis'] = 'observed_complete_team'
        raw['discovery_probes'][0]['source_ref'] = 'declared-source'
        with self.assertRaisesRegex(ValueError, 'requires basis'):
            prepare_ensemble(self.catalog, raw)

    def test_declared_observation_label_does_not_authenticate_sampled_moves(self):
        raw = evidence(); raw['evidence_kind'] = 'caller_declared_observations'
        r = prepare_ensemble(self.catalog, raw)
        self.assertTrue(all(s['basis'] == 'observed_complete_team' for s in r['discovery_scenarios']))
        self.assertFalse(r['source_authentication_verified'])
        self.assertFalse(r['discovery_ledger'][0]['hypothesis_space_exhausted'])
        self.assertTrue(all(r['discovery_ledger'][0]['unknown_ivs_use_source_reference']))

    def test_meta_projection_requires_explicit_forms_provenance_and_keeps_unknown_date(self):
        row = MetaOpponentTeam('sample', '1', date(2026, 10, 12), None, 'great-hypothesis', 'great',
                               'self_report', ('Melmetal', 'Altaria', 'Jumpluff'))
        provenance = {row.identity: {'creator_id': 'author', 'recording_id': 'record', 'source_family': 'family'}}
        aliases = {'Melmetal': 'melmetal', 'Altaria': 'altaria', 'Jumpluff': 'jumpluff'}
        result = project_meta_teams(self.catalog, [row], form_mapping=aliases, provenance_by_battle=provenance)
        self.assertIsNone(result[0]['observed_date'])
        self.assertEqual(result[0]['reported_date'], '2026-10-12')
        self.assertEqual(result[0]['team'][0]['fast_move'], None)
        self.assertNotIn('result', result[0])
        with self.assertRaisesRegex(ValueError, 'Unresolved'):
            project_meta_teams(self.catalog, [row], form_mapping={}, provenance_by_battle=provenance)
        with self.assertRaises(ValueError):
            project_meta_teams(self.catalog, [row], form_mapping=aliases, provenance_by_battle={})


if __name__ == '__main__':
    unittest.main()
