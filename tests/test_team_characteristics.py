from copy import deepcopy
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import parse_team
from countercurrent.rulesets import ruleset_preflight
from countercurrent.team_characteristics import describe_team


class TeamCharacteristicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_move_effects_change_while_stats_and_partner_defenses_stay_explicit(self):
        raw=[dict(species_id='quagsire',fast_move='MUD_SHOT',charged_moves=['AQUA_TAIL','ACID_SPRAY']),
             dict(species_id='melmetal',fast_move='THUNDER_SHOCK',charged_moves=['DOUBLE_IRON_BASH','DYNAMIC_PUNCH']),
             dict(species_id='altaria',fast_move='DRAGON_BREATH',charged_moves=['MOONBLAST','FLAMETHROWER'])]
        rules=ruleset_preflight(dict(format_id='great-hypothesis'),catalog=self.catalog)
        left=describe_team(self.catalog,parse_team(self.catalog,raw),rules)
        changed=deepcopy(raw);changed[0]['charged_moves']=['AQUA_TAIL','STONE_EDGE']
        right=describe_team(self.catalog,parse_team(self.catalog,changed),rules)
        self.assertEqual(left['members'][0]['initial_modeled_stats'],right['members'][0]['initial_modeled_stats'])
        self.assertNotEqual(left['equipped_attack_types'],right['equipped_attack_types'])
        effect=next(x for x in left['equipped_stage_effect_options'] if x['move_id']=='ACID_SPRAY')
        self.assertEqual(effect['opponent_stages'],[0,-2])
        self.assertFalse(any(x['move_id']=='ACID_SPRAY' for x in right['equipped_stage_effect_options']))
        self.assertEqual(left['resistance_backup_routes']['grass']['resistant_backup_slots'],[1,2])
        self.assertFalse(left['trait_totals_used_as_team_score'])


if __name__=='__main__':
    unittest.main()
