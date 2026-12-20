import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from countercurrent import battle_log, box
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import parse_build


class BattleLogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = box.Catalog.pinned(season=box.SEASON)
        cls.names = battle_log.SpeciesNames(cls.catalog)

    def test_set_boundaries_and_notes(self):
        sets = battle_log.parse_log(
            'Opening note\nSet 1:\nAltaria, Castform (Normal), - W (resign)\n'
            '(switched the lead later)\n-2183\nSet 2\nL: Jellicent / ? # lag\n'
            'Set 3\nT\nRating: 2200\n')
        self.assertEqual([s.rating_after for s in sets], [2183, None, 2200])
        self.assertEqual(sets[0].notes, ('Opening note', '(switched the lead later)'))
        first, second, third = [s.battles[0] for s in sets]
        self.assertEqual(first.opponents, ('Altaria', 'Castform (Normal)', None))
        self.assertEqual((first.result, first.note), ('W', '(resign)'))
        self.assertEqual((second.result, second.note), ('L', ' lag'))
        self.assertEqual(second.opponents, ('Jellicent', None, None))
        self.assertEqual(third.opponents, (None, None, None))

    def test_owner_context_never_infers_a_lead(self):
        sets = battle_log.parse_log(
            'Team: Azumarill, Altaria, Skarmory\n- L\nLead: Skarmory\n- W\n'
            'Team: Skarmory, Azumarill, Altaria\n- T\nLead: ?\n- W\nTeam: ?\n- L')
        report = battle_log.summarize(sets, self.names)
        self.assertEqual(len(report['own_teams']), 1)
        self.assertEqual(report['own_teams'][0]['battles'], 4)
        self.assertEqual(report['own_leads'], [
            dict(species='skarmory', battles=1, wins=1, losses=0, ties=0, win_rate=1.0)])
        self.assertEqual(report['incomplete_opponent_battles'], 5)

    def test_species_frequency_and_rates_use_battles(self):
        report = battle_log.summarize(battle_log.parse_log(
            'Altaria, Azumarill, Skarmory W\nAltaria, ?, Altaria L\n'
            '?, Azumarill T\n- L\nUnknown Nickname, ?, ? W\n'), self.names)
        self.assertEqual((report['wins'], report['losses'], report['ties'], report['win_rate']),
                         (2, 2, 1, 0.4))
        by_species = {row['species']: row for row in report['opponent_species']}
        self.assertEqual(by_species['altaria']['frequency'], 0.4)
        self.assertEqual(by_species['altaria']['win_rate'], 0.5)
        self.assertEqual(by_species['azumarill']['win_rate'], 0.5)
        self.assertEqual(report['opponent_teams'][0]['team'],
                         ('altaria', 'azumarill', 'skarmory'))
        self.assertEqual(report['unresolved_opponent_names'], ['Unknown Nickname'])
        self.assertEqual(report['opponent_leads'][0]['species'], 'altaria')

    def test_forms_resolve_without_guessing(self):
        for label, expected in (
            ('galarian corsola', 'corsola_galarian'),
            ('Mega Sableye', 'sableye_mega'), ('Primal Kyogre', 'kyogre_primal'),
            ('Shadow Dragonair', 'dragonair_shadow'), ('Purified Sableye', 'sableye_purified'),
            ('Charizard (Mega X)', 'charizard_mega_x'),
            ('Gourgeist', None), ('Mega Charizard', None), ('gourgeist_small', 'gourgeist_small'),
        ):
            with self.subTest(label=label):
                self.assertEqual(self.names.resolve(label), expected)

    def test_box_uses_observed_weights_and_preserves_order(self):
        sets = battle_log.parse_log(
            'Altaria, Azumarill, Skarmory W\naltaria, Azumarill, Skarmory L\n'
            'Azumarill, Altaria, Skarmory T\n- W\n'
            'Gourgeist, Altaria, Skarmory W\nMega Sableye, Altaria, Skarmory W\n'
            'Altaria, Altaria, Azumarill L\n')
        rows, report = battle_log.export_meta(sets, self.names, self.catalog, 'great')
        self.assertEqual((report['battles'], report['distinct_teams']), (3, 2))
        self.assertEqual(sum(report['excluded'].values()), 4)
        with tempfile.TemporaryDirectory() as tmp, ExperimentCache(Path(tmp) / 'cache') as cache:
            def resolve(item):
                return parse_build(self.catalog, item)

            for _ in range(2):
                panel = box.panel(cache, 'test-panel', rows, resolve, self.catalog)
                self.assertEqual({tuple(b.species_id for b in team): weight
                                  for team, weight in panel.items()}, {
                    ('altaria', 'azumarill', 'skarmory'): 2,
                    ('azumarill', 'altaria', 'skarmory'): 1,
                })

    def test_legal_moveset_fallback_is_reported(self):
        sets = battle_log.parse_log('Shadow Mightyena, Charjabug, Shadow Dragonair W')
        rows, report = battle_log.export_meta(sets, self.names, self.catalog, 'great')
        self.assertEqual(report['fallback_kits'], ['dragonair_shadow', 'mightyena_shadow'])
        for build in rows[0]['team']:
            parse_build(self.catalog, build)

    def test_cli_writes_format_bound_box_json_and_protects_existing_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'log.txt'
            target = Path(tmp) / 'meta.json'
            source.write_text('Altaria, Azumarill, Skarmory W\n')
            args = [str(source), '--format', 'great', '--meta-out', str(target)]
            with contextlib.redirect_stdout(io.StringIO()) as output:
                battle_log.main(args)
            summary = json.loads(output.getvalue())
            self.assertEqual(summary['meta_export']['battles'], 1)
            original = target.read_text()
            self.assertEqual(box.load_sample(target)['format'], 'great')
            for output_path in (target, source):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    battle_log.main(args[:-1] + [str(output_path)])
            self.assertEqual(target.read_text(), original)
            self.assertEqual(source.read_text(), 'Altaria, Azumarill, Skarmory W\n')

    def test_empty_input_and_invalid_lineups(self):
        report = battle_log.summarize(battle_log.parse_log(''), self.names)
        self.assertIsNone(report['win_rate'])
        with self.assertRaisesRegex(ValueError, 'Line 2'):
            battle_log.parse_log('Set 1\nA, B, C, D W')
        with self.assertRaisesRegex(ValueError, 'Team requires'):
            battle_log.parse_log('Team: Altaria, -')
