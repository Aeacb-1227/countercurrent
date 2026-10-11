import unittest
from countercurrent.catalog import Catalog
from countercurrent.team_coaching_contracts import (
    TeamMember,TeamAnchor,TeamIntent,validate_source_team_member,
    review_source_edits,anchored_source_move_sets,
)
from countercurrent.precomputation_contracts import (
    exhaustive_source_plan,check_source_plan_coverage,SourceWork,
)


class TeamCoachingContractsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_review_keeps_submitted_moves_and_generates_alternatives(self):
        original=(
            TeamMember("melmetal","THUNDER_SHOCK",("ROCK_SLIDE","SUPER_POWER")),
            TeamMember("cramorant","PECK",("FLY","SURF")),
            TeamMember("altaria","DRAGON_BREATH",("SKY_ATTACK","MOONBLAST")),
        )
        intent=TeamIntent("team_review","great-mega",current_team=original)
        edits=list(review_source_edits(self.catalog,intent,include_species=False))
        self.assertTrue(edits)
        self.assertTrue(any(x.kind=="charged_move" and
                            x.after[0].charged_moves==("DOUBLE_IRON_BASH","SUPER_POWER")
                            for x in edits))
        self.assertTrue(any(x.kind=="team_order" and
                            x.after[0].species_id=="cramorant" for x in edits))
        self.assertTrue(all(x.status=="source_hypothesis_unranked" for x in edits))
        self.assertEqual(len(edits),len({(e.kind,e.after) for e in edits}))

    def test_second_charged_slot_is_exhaustively_discovered(self):
        mono=TeamMember("melmetal","THUNDER_SHOCK",("ROCK_SLIDE",))
        team=(mono,TeamMember("cramorant"),TeamMember("altaria"))
        intent=TeamIntent("team_review","great-mega",current_team=team)
        additions=[x for x in review_source_edits(self.catalog,intent,
                      include_species=False) if x.kind=="charged_slot_add"]
        possible=set(self.catalog.species["melmetal"]["chargedMoves"])
        self.assertEqual(
            {e.after[0].charged_moves[1] for e in additions},
            possible-{"ROCK_SLIDE"})
        self.assertTrue(all(e.after[0].charged_moves[0]=="ROCK_SLIDE"
                            for e in additions))
        self.assertTrue(all(e.after[0].fast_move=="THUNDER_SHOCK"
                            and e.status=="source_hypothesis_unranked"
                            for e in additions))

        partial=TeamIntent("team_review","great-mega",
             anchors=(TeamAnchor(TeamMember("melmetal",
                                            charged_moves=("ROCK_SLIDE",))),),
             current_team=team)
        self.assertEqual(
            {e.after[0].charged_moves[1]
             for e in review_source_edits(self.catalog,partial,
                                          include_species=False)
             if e.kind=="charged_slot_add"},
            possible-{"ROCK_SLIDE"})
        locked=TeamIntent("team_review","great-mega",
             anchors=(TeamAnchor(mono,lock_moves=True),),
             current_team=team)
        self.assertFalse(any(e.kind=="charged_slot_add"
            for e in review_source_edits(self.catalog,locked,
                                         include_species=False)))
        unknown=(TeamMember("melmetal"),*team[1:])
        unknown_intent=TeamIntent("team_review","great-mega",
                                  current_team=unknown)
        self.assertFalse(any(e.kind=="charged_slot_add" and
             e.changed_slot==0 for e in review_source_edits(
                 self.catalog,unknown_intent,include_species=False)))

    def test_anchors_keep_species_and_exact_moves_when_requested(self):
        anchor=TeamAnchor(TeamMember("melmetal","THUNDER_SHOCK",
                           ("ROCK_SLIDE","SUPER_POWER")),slot=0,lock_moves=True)
        original=(anchor.member,TeamMember("cramorant","PECK",("FLY","SURF")),
                  TeamMember("altaria","DRAGON_BREATH",("SKY_ATTACK","MOONBLAST")))
        intent=TeamIntent("team_review","great-mega",(anchor,),original)
        edits=list(review_source_edits(self.catalog,intent))
        self.assertTrue(edits)
        self.assertTrue(all(e.after[0]==anchor.member for e in edits))

    def test_core_lock_and_partial_core_enumeration(self):
        fixed=TeamAnchor(TeamMember("melmetal","THUNDER_SHOCK",
                         ("ROCK_SLIDE","SUPER_POWER")),slot=0,lock_moves=True)
        partial=TeamAnchor(TeamMember("cramorant","PECK",("FLY",)),lock_moves=False)
        intent=TeamIntent("locked_core","great-mega",anchors=(fixed,partial))
        sets=dict(anchored_source_move_sets(self.catalog,intent))
        self.assertEqual(sets["melmetal"],(fixed.member,))
        self.assertTrue(sets["cramorant"])
        self.assertTrue(all(x.fast_move=="PECK" and "FLY" in x.charged_moves
                            for x in sets["cramorant"]))
        existing=TeamIntent("team_review","great-mega",
            anchors=(TeamAnchor(TeamMember("melmetal","THUNDER_SHOCK",
                                           ("ROCK_SLIDE",))),),
            current_team=(fixed.member,TeamMember("cramorant"),
                          TeamMember("altaria")))
        self.assertEqual(existing.current_team[0].species_id,"melmetal")
        edits=list(review_source_edits(self.catalog,existing,
                                       include_species=False))
        self.assertTrue(edits)
        self.assertTrue(all(m.fast_move=="THUNDER_SHOCK" and
                            "ROCK_SLIDE" in m.charged_moves
                            for e in edits for m in e.after
                            if m.species_id=="melmetal"))
        self.assertTrue(any(e.kind=="charged_move" and
                            e.after[0].charged_moves != fixed.member.charged_moves
                            for e in edits))
        with self.assertRaisesRegex(ValueError,"anchored fast"):
            TeamIntent("team_review","great-mega",
                anchors=(TeamAnchor(TeamMember("melmetal","INCINERATE")),),
                current_team=existing.current_team)
        with self.assertRaisesRegex(ValueError,"anchored charged"):
            TeamIntent("team_review","great-mega",
                anchors=(TeamAnchor(TeamMember("melmetal",charged_moves=("ICE_BEAM",))),),
                current_team=existing.current_team)

    def test_full_roster_blind_one_slot_replacement_coverage(self):
        team=(TeamMember("melmetal"),TeamMember("cramorant"),TeamMember("altaria"))
        intent=TeamIntent("team_review","great-mega",current_team=team)
        edits=list(review_source_edits(self.catalog,intent))
        species_changes=[x for x in edits if x.kind=="species"]
        expected = sum(sum(p.get("dex", sid) not in {
            self.catalog.species[m.species_id].get("dex", m.species_id)
            for j, m in enumerate(team) if i != j} and sid != team[i].species_id
            for sid, p in self.catalog.species.items()) for i in range(3))
        self.assertEqual(len(species_changes), expected)
        self.assertTrue(all(len({self.catalog.species[m.species_id]["dex"] for m in e.after}) == 3
                            for e in species_changes))
        self.assertTrue(all(e.after[e.changed_slot].fast_move is None and
                            not e.after[e.changed_slot].charged_moves
                            for e in species_changes))
        self.assertTrue(any("pecharunt" in
                            [x.species_id for x in e.after]
                            for e in species_changes))
        # Deliberately source-only, not verified active format legality.
        self.assertEqual(len([e for e in edits if e.kind=="team_order"]),5)

    def test_reject_duplicate_species_bad_source_move_and_unknown_team(self):
        with self.assertRaises(ValueError):
            TeamIntent("team_review","great",current_team=(
                TeamMember("melmetal"),TeamMember("melmetal"),TeamMember("altaria")))
        with self.assertRaises(ValueError):
            TeamAnchor(TeamMember("melmetal"),lock_moves=True)
        with self.assertRaisesRegex(ValueError,"fast"):
            validate_source_team_member(
                self.catalog,TeamMember("melmetal","INCINERATE"))
        with self.assertRaises(ValueError):
            TeamIntent("open_discovery","great",anchors=(
                TeamAnchor(TeamMember("melmetal")),))

    def test_alternate_forms_cannot_occupy_multiple_team_or_core_slots(self):
        intent = TeamIntent("team_review", "great", current_team=(
            TeamMember("quagsire"), TeamMember("quagsire_shadow"), TeamMember("altaria")))
        with self.assertRaisesRegex(ValueError, "Pokedex"):
            list(review_source_edits(self.catalog, intent))
        core = TeamIntent("locked_core", "great", anchors=(
            TeamAnchor(TeamMember("quagsire")), TeamAnchor(TeamMember("quagsire_shadow"))))
        with self.assertRaisesRegex(ValueError, "Pokedex"):
            list(anchored_source_move_sets(self.catalog, core))

    def test_exhaustive_source_plan_is_unfiltered_and_auditable(self):
        plan=exhaustive_source_plan(self.catalog)
        self.assertEqual(len(plan.work),len(self.catalog.species))
        self.assertTrue(all(x.iv_spreads==4096 for x in plan.work))
        self.assertIn("pecharunt",{x.species_id for x in plan.work})
        self.assertTrue(plan.source_sha256)
        from dataclasses import replace
        altered = replace(plan, total_iv_spreads=0)
        self.assertFalse(check_source_plan_coverage(
            altered, altered.work)["complete_work_unit_inventory"])
        self.assertEqual(plan.status,"planned_not_executed_or_live_verified")
        self.assertGreater(plan.total_stat_level_cells,plan.total_iv_spreads)
        self.assertTrue(check_source_plan_coverage(
            plan,plan.work)["complete_work_unit_inventory"])
        self.assertFalse(check_source_plan_coverage(
            plan,plan.work[:-1])["complete_work_unit_inventory"])
        first=plan.work[0]
        wrong=SourceWork(first.species_id,first.ordinary_slot_variants+1,
                         first.iv_spreads,first.stat_level_cells,
                         first.special_review_required)
        report=check_source_plan_coverage(plan,(wrong,*plan.work[1:]))
        self.assertIn(first.species_id,report["mismatched_forms"])
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            check_source_plan_coverage(plan,(first,first))


if __name__=="__main__":
    unittest.main()

