"""Reviewed PvPoke snapshot promoted on 2026-10-31.

The pin is the exact cumulative file behind issues #88, #91, #92, #94 and #99.
Issue #93 changed Pokemon.js only. Reversing the recorded fields reproduces
the October 12 pin byte for byte. This is source conformance, not live-game
certification.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog, load_reference_cpm, representative_stats
from countercurrent.experiment_cache import dependencies
from countercurrent.experiments import Build, modeled_member, source_pool
from research_engine.pinned_pvpoke_scalars import MEGA_BONUS
from countercurrent.rulesets import ruleset_preflight
from countercurrent.source_cup_filters import source_cup_filter_audit
from countercurrent.source_monitor import changes, validate
from research_engine.battle_state_core import Move

ROOT = Path(__file__).resolve().parents[1]


def restore_previous(current, review):
    """Invert the recorded promotion. Key order must stay intact for the byte hash."""
    prior = deepcopy(current)
    spec = review['restore_previous']
    prior['timestamp'] = spec['timestamp']
    prior['pokemon'] = [row for row in prior['pokemon']
                        if row['speciesId'] not in spec['remove_species']]
    for row in prior['pokemon']:
        edit = spec['pokemon'].get(row['speciesId'])
        if not edit:
            continue
        for key in edit.get('pop', ()):
            row.pop(key)
        for key, value in edit.get('set', {}).items():
            row[key] = deepcopy(value)
    prior['moves'] = [row for row in prior['moves']
                      if row['moveId'] not in spec['remove_moves']]
    for row in prior['moves']:
        edit = spec['moves'].get(row['moveId'])
        if not edit:
            continue
        for key, value in edit.get('set', {}).items():
            row[key] = deepcopy(value)
    prior['cups'] = [row for row in prior['cups']
                     if row['name'] not in spec['remove_cups']]
    for row in prior['cups']:
        edit = spec['cups'].get(row['name'])
        if not edit:
            continue
        for key, value in edit.get('set', {}).items():
            row[key] = deepcopy(value)
    prior['formats'] = deepcopy(spec['formats'])
    return prior


class ReviewedOctober31SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The October 31 review describes that pin, which is archived after the
        # 2026-11-12 refresh. The live file is checked in test_source_refresh_2026_11_12.
        cls.raw = (ROOT / 'data/pvpoke/gamemaster-2026-10-29.json').read_bytes()
        cls.current = json.loads(cls.raw)
        cls.review = json.loads((ROOT / 'data/pvpoke/review-2026-10-31.json').read_text())
        cls.prior = restore_previous(cls.current, cls.review)
        cls.catalog = Catalog.pinned(source_only=True)
        cls.cpms = load_reference_cpm()

    def test_exact_promoted_bytes_restore_the_october_12_pin(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), self.review['promoted_sha256'])
        self.assertEqual(self.current['timestamp'], '2026-10-29 05:02:09')
        self.assertEqual((len(self.current['pokemon']), len(self.current['moves'])), (1752, 354))
        restored = json.dumps(self.prior, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(restored).hexdigest(), self.review['previous_sha256'])
        self.assertEqual(changes(self.prior, self.current), self.review['diff'])
        validate(self.current)
        validate(self.prior)
        archived = Catalog(self.current)
        self.assertEqual(dependencies(archived)['catalog_sha256'],
                         self.review['promoted_catalog_dependency_sha256'])
        self.assertNotEqual(dependencies(self.catalog)['catalog_sha256'],
                            self.review['promoted_catalog_dependency_sha256'])
        self.assertEqual(digest_prior(), self.review['previous_catalog_dependency_sha256'])
        self.assertFalse(self.review['independent_game_parity_verified'])
        self.assertFalse(self.review['live_format_legality_verified'])
        self.assertFalse(self.review['cpm_values_updated'])
        self.assertFalse(self.review['minior_form_change_battle_adapter_added'])

    def test_cpm_pin_is_unchanged(self):
        raw = (ROOT / 'data/reference/cpms_pvpoke.json').read_bytes()
        payload = json.loads(raw)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), self.review['cpm_pin']['sha256'])
        self.assertEqual(payload['upstream_blob_sha'], self.review['cpm_pin']['upstream_blob_sha'])
        self.assertEqual(len(payload['values']), 109)
        self.assertEqual(dependencies(self.catalog)['cpm_sha256'], self.review['cpm_pin']['sha256'])

    def test_bramble_release_flags_change_eligibility_without_changing_moves(self):
        great = ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=self.catalog)
        _, census = source_pool(self.catalog, ['brambleghast', 'bramblin'],
                                eligibility='source_released', ruleset=great)
        self.assertEqual({row['species_id']: row['modelable_loadouts'] for row in census},
                         {'brambleghast': 12, 'bramblin': 12})
        self.assertTrue(all(row['source_released_flag'] is True and not row['exceptions'] for row in census))
        old = Catalog(self.prior)
        _, before = source_pool(old, ['brambleghast', 'bramblin'],
                                eligibility='source_released', ruleset=great)
        self.assertEqual({row['species_id']: (row['modelable_loadouts'], row['exceptions']) for row in before},
                         {'brambleghast': (0, {'source_unreleased_under_selected_eligibility': 12}),
                          'bramblin': (0, {'source_unreleased_under_selected_eligibility': 12})})
        for species_id in ('brambleghast', 'bramblin'):
            current = self.catalog.species[species_id]
            previous = old.species[species_id]
            self.assertEqual(current['baseStats'], previous['baseStats'])
            self.assertEqual(current['fastMoves'], previous['fastMoves'])
            self.assertEqual(current['chargedMoves'], previous['chargedMoves'])
            self.assertEqual(current['defaultIVs'], previous['defaultIVs'])
            self.assertIs(current['released'], True)
            self.assertIs(previous['released'], False)

    def test_minior_core_is_an_entry_and_meteor_remains_battle_only(self):
        core = self.catalog.species['minior_core']
        meteor = self.catalog.species['minior_meteor']
        self.assertEqual(core['formChange'], {
            'type': 'set', 'trigger': 'battle_start',
            'alternativeFormId': 'minior_meteor', 'resetOnSwitch': False})
        self.assertEqual(meteor['formChange']['trigger'], 'hp')
        self.assertEqual(meteor['formChange']['amount'], 0.5)
        self.assertEqual(meteor['formChange']['alternativeFormId'], 'minior_core')
        self.assertIs(core['released'], True)
        self.assertIs(meteor['released'], False)
        self.assertEqual(core['searchPriority'], 4)
        great = ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=self.catalog)
        _, census = source_pool(self.catalog, ['minior_core', 'minior_meteor'],
                                eligibility='source_all', ruleset=great)
        self.assertEqual({row['species_id']: row['exceptions'] for row in census}, {
            'minior_core': {},
            'minior_meteor': {'special_state_adapter_unverified': 12}})
        self.assertEqual([row['modelable_loadouts'] for row in census], [12, 0])
        self.assertTrue(all(row['source_loadouts'] == 12 for row in census))
        self.assertEqual(meteor['defaultIVs']['cp1500'], [44, 5, 14, 13])
        previous_meteor = next(row for row in self.prior['pokemon']
                               if row['speciesId'] == 'minior_meteor')
        self.assertEqual(previous_meteor['defaultIVs']['cp1500'], [45.5, 4, 14, 13])
        updated = representative_stats(meteor, self.cpms)
        previous = representative_stats(previous_meteor, self.cpms)
        self.assertEqual((updated.level, updated.ivs, updated.cp, updated.hp),
                         (44.0, (5, 14, 13), 1485, 136))
        self.assertEqual((previous.level, previous.ivs, previous.cp, previous.hp),
                         (45.5, (4, 14, 13), 1500, 137))
        self.assertNotEqual((updated.cp, updated.attack, updated.defense),
                            (previous.cp, previous.attack, previous.defense))

    def test_ominous_wind_numbers_are_unchanged_and_kowtow_cleave_has_no_learner(self):
        current = next(row for row in self.current['moves'] if row['moveId'] == 'OMINOUS_WIND')
        previous = next(row for row in self.prior['moves'] if row['moveId'] == 'OMINOUS_WIND')
        self.assertEqual(current['archetype'], 'Boost Spam')
        self.assertEqual(previous['archetype'], 'Boost')
        self.assertEqual(Move.from_gm(current), Move.from_gm(previous))
        self.assertEqual((current['power'], current['energy'], current['buffs'],
                          current['buffTarget'], current['buffApplyChance']),
                         (45, 45, [1, 1], 'self', '.1'))
        kowtow = self.catalog.moves['KOWTOW_CLEAVE']
        self.assertEqual((kowtow['type'], kowtow['power'], kowtow['energy'], kowtow['energyGain']),
                         ('dark', 75, 40, 0))
        learners = [row['speciesId'] for row in self.current['pokemon']
                    if any('KOWTOW_CLEAVE' in (row.get(field) or [])
                           for field in ('fastMoves', 'chargedMoves', 'eliteMoves',
                                         'legacyMoves', 'extraChargedMoves'))]
        self.assertEqual(learners, [])

    def test_chandelure_mega_release_and_defense_follow_the_november_pin(self):
        species = self.catalog.species['chandelure_mega']
        self.assertIs(species['released'], True)
        self.assertEqual(species['types'], ['ghost', 'fire'])
        self.assertEqual(species['baseStats'], {'atk': 335, 'def': 227, 'hp': 155})
        self.assertEqual(species['extraChargedMoves'], ['OMINOUS_WIND_PLUS'])
        self.assertEqual(species['tags'], ['shadoweligible', 'mega', 'supermega', 'include1500', 'include2500'])
        move = self.catalog.moves['OMINOUS_WIND_PLUS']
        self.assertEqual((move['power'], move['energy'], move['buffs'], move['buffTarget'],
                          move['buffApplyChance'], move['isMegaMove']),
                         (50, 40, [1, 1], 'self', '.1', True))
        halloween = ruleset_preflight({
            'format_id': 'mega_halloween_1500_v1',
            'ruleset_id': 'mega_halloween_1500_v1'}, catalog=self.catalog)
        _, released = source_pool(self.catalog, ['chandelure_mega'],
                                  eligibility='source_released', ruleset=halloween)
        self.assertEqual(released[0]['modelable_loadouts'], 240)
        self.assertEqual(released[0]['exceptions'], {})
        _, research = source_pool(self.catalog, ['chandelure_mega'],
                                  eligibility='source_all', ruleset=halloween)
        self.assertEqual(research[0]['modelable_loadouts'], 240)
        self.assertEqual(research[0]['exceptions'], {})
        great = ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=self.catalog)
        _, ordinary = source_pool(self.catalog, ['chandelure_mega'],
                                  eligibility='source_all', ruleset=great)
        self.assertEqual(ordinary[0]['exceptions'], {'mega_not_allowed_by_ruleset': 60})
        build = Build('chandelure_mega', 'INCINERATE', ('SHADOW_BALL', 'ENERGY_BALL'))
        member = modeled_member(self.catalog, build, self.cpms, ruleset=halloween)
        self.assertEqual([move.move_id for move in member.charged],
                         ['SHADOW_BALL', 'ENERGY_BALL', 'OMINOUS_WIND_PLUS'])
        self.assertEqual(member.mega_move_multiplier, MEGA_BONUS[2])
        self.assertEqual(member.charged[-1].power, 50)
        self.assertEqual(member.charged[-1].buff_apply_chance, 0.1)
        level4 = modeled_member(self.catalog, Build(
            'chandelure_mega', 'INCINERATE', ('SHADOW_BALL', 'ENERGY_BALL'), mega_level=4),
            self.cpms, ruleset=halloween)
        self.assertEqual(level4.mega_move_multiplier, MEGA_BONUS[3])

    def test_new_cup_names_are_auditable_and_do_not_replace_the_halloween_ruleset(self):
        ruleset_preflight({
            'format_id': 'mega_halloween_1500_v1',
            'ruleset_id': 'mega_halloween_1500_v1'}, catalog=self.catalog)
        with self.assertRaisesRegex(ValueError, 'Unsupported format rules'):
            ruleset_preflight({'format_id': 'fable'}, catalog=self.catalog)
        halloween = source_cup_filter_audit(
            self.catalog, cup_name='halloweenmega', cp_cap=1500, summary_only=True)
        self.assertEqual(halloween['total_source_species'], 1753)
        self.assertEqual(halloween['status'], 'source_cup_filter_hypothesis_only')
        self.assertFalse(halloween['current_format_verified'])
        gastly = source_cup_filter_audit(
            self.catalog, cup_name='halloweenmega', cp_cap=1500, species_id='gastly')
        altaria = source_cup_filter_audit(
            self.catalog, cup_name='halloweenmega', cp_cap=1500, species_id='altaria')
        self.assertTrue(gastly['listed_species'][0]['source_filter_matches'])
        self.assertFalse(altaria['listed_species'][0]['source_filter_matches'])
        fable = source_cup_filter_audit(
            self.catalog, cup_name='fable', cp_cap=1500, summary_only=True)
        self.assertEqual(fable['total_source_species'], 1753)
        self.assertGreater(fable['source_filter_matches'], 0)


def digest_prior():
    from countercurrent.experiment_cache import digest
    review = json.loads((ROOT / 'data/pvpoke/review-2026-10-31.json').read_text())
    current = json.loads((ROOT / 'data/pvpoke/gamemaster-2026-10-29.json').read_text())
    return digest(restore_previous(current, review))


if __name__ == '__main__':
    unittest.main()
