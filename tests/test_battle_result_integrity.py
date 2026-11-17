"""Cached cell shape/consistency is separate from its valid byte checksum."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.charge_strategy import compare_charge_strategies
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.experiment_cache import (ExperimentCache, cached_battle_result, dependencies,
                                           digest, validate_battle_result)
from countercurrent.experiments import (battle_cell, experiment_request, opponent_weights, parse_shield_tree,
                                        parse_team, shield_errors, team_json)

ROOT = Path(__file__).resolve().parents[1]


def request():
    r = json.loads((ROOT / 'examples/review.json').read_text())
    r.update(alternatives=[], max_candidates=1, own_policies=['shield_tree_cheap'], opponent_policies=['shield_tree_cheap'], seeds=[0])
    return r


def key(catalog, own, opponent, *, pa='shield_tree_cheap', pb='shield_tree_cheap', allowlists=None, experiment=False):
    raw = {'dependencies': dependencies(catalog), 'own': team_json(own), 'opponent': team_json(opponent),
           'pa': pa, 'pb': pb, 'seed': 0, 'tie': 'a', 'cap': 900, 'ruleset_id': 'ordinary_great_1500_v1'}
    if experiment:
        from countercurrent.experiments import parse_shield_tree, shield_errors, opponent_weights, parse_scenarios
        from countercurrent.opponent_moveset_pool import expand_scenarios
        _, pool = expand_scenarios(catalog, parse_scenarios(catalog, request()['scenarios']))
        from countercurrent.experiments import EXPERIMENT_CELL_VERSION
        raw.update(cell_version=EXPERIMENT_CELL_VERSION, shield_tree=parse_shield_tree(), shield_error_rates=shield_errors(),
                   opponent_policy_weights=opponent_weights([pb]), opponent_moveset_pool=pool)
    if allowlists is not None:
        raw['charge_allowlists'] = allowlists
    return digest(raw)


class BattleResultIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.own = parse_team(cls.catalog, request()['team'])
        cls.opponent = parse_team(cls.catalog, request()['scenarios'][0]['team'])
        cls.valid = battle_cell(cls.catalog, cls.own, cls.opponent, 'shield_tree_cheap', 'shield_tree_cheap', 0, 'a', 900, load_reference_cpm())

    def test_matching_checksum_cannot_turn_invalid_utility_into_a_ranked_win(self):
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            bad = deepcopy(self.valid); bad['utility'] = 9
            identity = key(self.catalog, self.own, self.opponent, experiment=True); cache.put(identity, bad)
            before = cache.connection.execute('SELECT payload,sha256 FROM experiments WHERE key=?', (identity,)).fetchone()
            self.assertEqual(hashlib.sha256(before[0].encode()).hexdigest(), before[1])
            with self.assertRaisesRegex(ValueError, 'cached battle result'):
                experiment_request(self.catalog, request(), cache=cache)
            self.assertEqual(cache.connection.execute('SELECT payload,sha256 FROM experiments WHERE key=?', (identity,)).fetchone(), before)

    def test_shape_terminal_consistency_flags_and_numeric_types_are_checked(self):
        mutations = [('utility', True), ('utility', .5), ('status', []), ('reason', 'turn_cap'),
                     ('winner', 'b'), ('turns', True), ('turns', 901), ('events', [True]),
                     ('eligible_for_strategic_ranking', True), ('remaining_hp', {'a': [1, 2], 'b': [0, 0, 0]}),
                     ('remaining_hp', {'a': [1.0, 0, 0], 'b': [0, 0, 0]})]
        for field, value in mutations:
            with self.subTest(field=field, value=value):
                bad = deepcopy(self.valid); bad[field] = value
                with self.assertRaises(ValueError):
                    validate_battle_result(bad, max_turns=900)
        both_alive = deepcopy(self.valid); both_alive['remaining_hp'] = {'a': [1, 0, 0], 'b': [1, 0, 0]}
        with self.assertRaises(ValueError):
            validate_battle_result(both_alive, max_turns=900)

    def test_valid_tie_unknown_and_unsupported_cells_keep_their_actual_semantics(self):
        tie = deepcopy(self.valid); tie.update(winner=None, utility=.5, remaining_hp={'a': [0, 0, 0], 'b': [0, 0, 0]})
        unknown = deepcopy(self.valid); unknown.update(status='incomplete', winner=None, utility=None, reason='turn_cap')
        unsupported = {'status': 'unsupported', 'reason': 'Unverified route', 'utility': None,
                       'events': [], 'eligible_for_strategic_ranking': False}
        for valid in (self.valid, tie, unknown, unsupported):
            self.assertIs(validate_battle_result(valid, max_turns=900), valid)
        for status in ('incomplete', 'unsupported'):
            bad = deepcopy(unknown if status == 'incomplete' else unsupported); bad['utility'] = 1
            with self.assertRaises(ValueError):
                validate_battle_result(bad, max_turns=900)

    def test_nonfinite_invalid_json_scalar_and_bad_sqlite_rows_fail_without_deletion(self):
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            nonfinite = json.dumps({**self.valid, 'utility': float('nan')})
            for payload in (nonfinite, '{}oops', 'null', '1', '[]'):
                with self.subTest(payload=payload[:30]):
                    checksum = hashlib.sha256(payload.encode()).hexdigest()
                    cache.connection.execute('INSERT OR REPLACE INTO experiments VALUES (?,?,?)', ('bad', payload, checksum)); cache.connection.commit()
                    with self.assertRaisesRegex(ValueError, 'Corrupted'):
                        cache.get('bad')
                    self.assertEqual(cache.connection.execute('SELECT payload FROM experiments WHERE key=?', ('bad',)).fetchone()[0], payload)
            for payload in (b'{}',):
                cache.connection.execute('INSERT OR REPLACE INTO experiments VALUES (?,?,?)', ('bad', payload, 'hash')); cache.connection.commit()
                with self.assertRaisesRegex(ValueError, 'row types'):
                    cache.get('bad')
            with self.assertRaisesRegex(ValueError, 'objects'):
                cache.put('bad', None)

    def test_charge_strategy_consumer_rejects_semantically_bad_masked_cell(self):
        raw = json.loads((ROOT / 'examples/charge-strategy-hypothesis.json').read_text())
        own = parse_team(self.catalog, raw['team']); opponent = parse_team(self.catalog, raw['scenarios'][0]['team'])
        allowed = tuple((b.charged_moves[0],) for b in own)
        bad = deepcopy(self.valid); bad['utility'] = 9
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            cache.put(key(self.catalog, own, opponent, pa=raw['own_policies'][0], pb=raw['opponent_policies'][0], allowlists=allowed, experiment=False), bad)
            with self.assertRaisesRegex(ValueError, 'cached battle result'):
                compare_charge_strategies(self.catalog, raw, cache=cache)

    def test_execution_pair_consumer_cannot_reuse_a_false_ideal_score(self):
        discovery = experiment_request(self.catalog, request())
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            bad = deepcopy(self.valid); bad['utility'] = 9
            cache.put(key(self.catalog, self.own, self.opponent, experiment=True), bad)
            with self.assertRaisesRegex(ValueError, 'cached battle result'):
                evaluate_execution(self.catalog, discovery, {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]}, cache=cache)

    def test_new_engine_result_is_validated_before_cache_write_or_scoring(self):
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            bad = deepcopy(self.valid); bad['utility'] = 9
            with patch('countercurrent.experiments.battle_cell', return_value=bad):
                with self.assertRaisesRegex(ValueError, 'Resolved battle utility'):
                    experiment_request(self.catalog, request(), cache=cache)
            self.assertEqual(cache.connection.execute('SELECT COUNT(*) FROM experiments').fetchone()[0], 0)
