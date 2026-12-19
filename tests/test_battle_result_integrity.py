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
from countercurrent.experiment_cache import (ExperimentCache, dependencies,
                                           digest, validate_battle_result)
from countercurrent.experiments import BATTLE_CMP_TIE, battle_cell, experiment_request, parse_team, team_json
from countercurrent.validation import evaluate_frozen

ROOT = Path(__file__).resolve().parents[1]


def request():
    r = json.loads((ROOT / 'examples/review.json').read_text())
    r.update(alternatives=[], max_candidates=1, own_policies=['protect_cheap'], opponent_policies=['protect_cheap'], seeds=[0])
    return r


def key(catalog, own, opponent, *, pa='protect_cheap', pb='protect_cheap', allowlists=None):
    raw = {'dependencies': dependencies(catalog), 'own': team_json(own), 'opponent': team_json(opponent),
           'pa': pa, 'pb': pb, 'seed': 0, 'tie': BATTLE_CMP_TIE, 'cap': 900,
           'ruleset_id': 'ordinary_great_1500_v1', 'eligibility_mode': 'source_released'}
    if allowlists is not None:
        raw['charge_allowlists'] = allowlists
    return digest(raw)


class BattleCacheEligibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'cache.sqlite3'
        self.raw = request()
        # One strategy per team, so discovery and the other consumers can
        # share exactly one nominal battle within each eligibility mode.
        for member, move in zip(self.raw['team'], ('AQUA_TAIL', 'SUPER_POWER', 'SKY_ATTACK'), strict=True):
            member['charged_moves'] = [move]
        scenario = self.raw['scenarios'][0]
        scenario['id'] = 'mew'
        scenario['team'][0] = {'species_id': 'mew', 'fast_move': 'SHADOW_CLAW', 'charged_moves': ['GRASS_KNOT']}

    def test_inferred_opponent_cache_matches_fresh_battles_in_either_order(self):
        # Mew's released IV floor changes the inferred opponent and the winner.
        fresh = {mode: experiment_request(self.catalog, dict(self.raw, eligibility_mode=mode))['results'][0]
                 for mode in ('source_all', 'source_released')}
        self.assertEqual(fresh['source_all']['battery_utility_bounds'], [0, 0])
        self.assertEqual(fresh['source_released']['battery_utility_bounds'], [1, 1])
        for first, second in (('source_all', 'source_released'), ('source_released', 'source_all')):
            path = self.path.with_name(first + '.sqlite3')
            with ExperimentCache(path) as cache:
                experiment_request(self.catalog, dict(self.raw, eligibility_mode=first), cache=cache)
            with self.subTest(first=first), ExperimentCache(path) as cache:
                for mode in (second, first):
                    actual = experiment_request(self.catalog, dict(self.raw, eligibility_mode=mode), cache=cache)
                    self.assertEqual(actual['results'][0]['cells'], fresh[mode]['cells'])
                # Omitting the mode is equivalent to explicit source_released.
                default = experiment_request(self.catalog, self.raw, cache=cache)
                self.assertEqual(default['results'][0]['cells'], fresh['source_released']['cells'])
                self.assertEqual((cache.hits, cache.misses), (2, 1))

    def test_cached_hypothetical_stats_cannot_bypass_released_iv_floor(self):
        self.raw['scenarios'][0]['team'][0].update(ivs=[0, 10, 13], level=17.5)
        with ExperimentCache(self.path) as cache:
            research = experiment_request(self.catalog, dict(self.raw, eligibility_mode='source_all'), cache=cache)
            released = experiment_request(self.catalog, self.raw, cache=cache)
        self.assertEqual(research['results'][0]['cells'][0]['result']['status'], 'resolved')
        row = released['results'][0]
        self.assertEqual(row['cells'][0]['result']['status'], 'unsupported')
        self.assertEqual(row['battery_utility_bounds'], [0, 1])

    def test_charge_holdout_and_execution_share_only_same_mode_results(self):
        holdout = {k: self.raw[k] for k in ('format_id', 'scenarios', 'opponent_policies', 'seeds')}
        execution = {'profiles': [{'id': 'zero'}], 'execution_seeds': [1]}
        with ExperimentCache(self.path) as cache:
            for mode in ('source_all', 'source_released'):
                raw = dict(self.raw, eligibility_mode=mode)
                discovery = experiment_request(self.catalog, raw, cache=cache)
                expected = experiment_request(self.catalog, raw)['results'][0]['cells'][0]['result']
                charge = dict(holdout, schema_version=1, team=raw['team'], eligibility_mode=mode,
                              own_policies=raw['own_policies'],
                              restricted_charged_moves=[m['charged_moves'] for m in raw['team']])
                compared = compare_charge_strategies(self.catalog, charge, cache=cache)
                self.assertEqual(compared['strategy_results'][0]['cells'][0]['result'], expected)
                training = experiment_request(self.catalog, dict(raw, scenarios=request()['scenarios']))
                frozen = evaluate_frozen(self.catalog, training, holdout, cache=cache)
                held = frozen['results_in_frozen_discovery_order_not_test_ranked'][0]
                self.assertEqual(held['cells'][0]['result'], expected)
                paired = evaluate_execution(self.catalog, discovery, execution, cache=cache)
                row = paired['teams_in_frozen_discovery_order'][0]
                self.assertEqual(row['ideal_cells'][0]['result'], expected)
                self.assertEqual(row['profiles'][0]['cells'][0]['result'], expected)
            # Per mode, one discovery miss, three nominal hits and one profile miss.
            self.assertEqual((cache.hits, cache.misses), (6, 4))


class BattleResultIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.own = parse_team(cls.catalog, request()['team'])
        cls.opponent = parse_team(cls.catalog, request()['scenarios'][0]['team'])
        cls.valid = battle_cell(cls.catalog, cls.own, cls.opponent, 'protect_cheap', 'protect_cheap', 0, 'a', 900, load_reference_cpm())

    def test_matching_checksum_cannot_turn_invalid_utility_into_a_ranked_win(self):
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            bad = deepcopy(self.valid); bad['utility'] = 9
            identity = key(self.catalog, self.own, self.opponent); cache.put(identity, bad)
            before = cache.connection.execute('SELECT payload,sha256 FROM experiments WHERE key=?', (identity,)).fetchone()
            self.assertEqual(hashlib.sha256(before[0].encode()).hexdigest(), before[1])
            with self.assertRaisesRegex(ValueError, 'cached battle result'):
                experiment_request(self.catalog, request(), cache=cache)
            self.assertEqual(cache.connection.execute('SELECT payload,sha256 FROM experiments WHERE key=?', (identity,)).fetchone(), before)

    def test_shape_terminal_consistency_flags_and_numeric_types_are_checked(self):
        # A utility that contradicts the recorded winner (a tie is .5).
        wrong_utility = .5 if self.valid['winner'] is not None else 1
        mutations = [('utility', True), ('utility', wrong_utility), ('status', []), ('reason', 'turn_cap'),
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
            cache.put(key(self.catalog, own, opponent, pa=raw['own_policies'][0], pb=raw['opponent_policies'][0], allowlists=allowed), bad)
            with self.assertRaisesRegex(ValueError, 'cached battle result'):
                compare_charge_strategies(self.catalog, raw, cache=cache)

    def test_execution_pair_consumer_cannot_reuse_a_false_ideal_score(self):
        discovery = experiment_request(self.catalog, request())
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            bad = deepcopy(self.valid); bad['utility'] = 9
            cache.put(key(self.catalog, self.own, self.opponent), bad)
            with self.assertRaisesRegex(ValueError, 'cached battle result'):
                evaluate_execution(self.catalog, discovery, {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]}, cache=cache)

    def test_new_engine_result_is_validated_before_cache_write_or_scoring(self):
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            bad = deepcopy(self.valid); bad['utility'] = 9
            with patch('countercurrent.experiments.battle_cell', return_value=bad):
                with self.assertRaisesRegex(ValueError, 'Resolved battle utility'):
                    experiment_request(self.catalog, request(), cache=cache)
            self.assertEqual(cache.connection.execute('SELECT COUNT(*) FROM experiments').fetchone()[0], 0)
