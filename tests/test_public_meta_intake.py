import copy
import unittest
from countercurrent.catalog import Catalog
from countercurrent.public_meta_intake import prepare_public_training


class PublicIntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.catalog=Catalog.pinned()

    def raw(self):
        return {'properties':{'lastUpdated':'September 18, 2026'},'teams':[
            {'team':'araquanid Inf/MrC/WP|electrode_hisuian TS/EB/WC|mimikyu SC/PR/SS','games':55}]}

    def run_intake(self,raw=None,**kwargs):
        return prepare_public_training(self.catalog,raw or self.raw(),as_of='2026-10-13',
            source_url='https://pvpoke.com/train/analysis/',source_format='great-mega',**kwargs)

    def test_stale_training_cannot_become_today_or_ace_data(self):
        r=self.run_intake()
        self.assertTrue(r['stale']);self.assertEqual(r['age_days'],25)
        self.assertEqual(r['scenarios'],[]);self.assertIsNone(r['rating_band'])
        self.assertFalse(r['represents_current_ace_ladder'])
        self.assertIn('Stale',r['ledger'][0]['reason'])

    def test_explicit_old_hypothesis_retains_special_form_and_source_disclosure(self):
        r=self.run_intake(allow_stale_hypotheses=True)
        self.assertEqual(len(r['scenarios']),1)
        self.assertEqual(r['scenarios'][0]['basis'],'hypothesis')
        self.assertEqual(r['scenarios'][0]['team'][2]['species_id'],'mimikyu')
        self.assertEqual(r['scenarios'][0]['team'][2]['charged_moves'],['PLAY_ROUGH','SHADOW_SNEAK'])

    def test_ambiguous_unknown_moves_and_duplicate_rows_are_not_silently_fixed(self):
        raw=self.raw();raw['teams'].extend([copy.deepcopy(raw['teams'][0]),
            {'team':'araquanid UNKNOWN/MrC/WP|electrode_hisuian TS/EB/WC|mimikyu SC/PR/SS','games':12}])
        r=self.run_intake(raw,allow_stale_hypotheses=True)
        self.assertEqual(len(r['scenarios']),1)
        self.assertEqual([x['status'] for x in r['ledger']],['modelable_hypothesis','excluded','excluded'])

    def test_future_update_and_malformed_count_are_rejected(self):
        raw=self.raw();raw['properties']['lastUpdated']='October 14, 2026'
        with self.assertRaisesRegex(ValueError,'future'):self.run_intake(raw)
        raw=self.raw();raw['teams'][0]['games']=True
        self.assertEqual(self.run_intake(raw)['ledger'][0]['status'],'excluded')
