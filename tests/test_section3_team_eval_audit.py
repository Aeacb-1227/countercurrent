"""Section 3 regressions: 3v3 evaluation, cache identity, meta panels, logs."""
import json
import tempfile
import unittest
from pathlib import Path

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.durable_cache import PostgresCache
from countercurrent.experiment_cache import ExperimentCache, decode_cached_payload
from countercurrent.experiments import BATTLE_CMP_TIE, battle_cell, parse_team
from countercurrent.meta_resilience import (
    BattleBook, _league_panel, flex_swap, roster_specimen_builds,
)
from countercurrent.opponent_archetypes import noted_moves_for_species, tag_species
from countercurrent.pasted_battle_log import ForgivingNames, parse_pasted_log, resolve_battle_names
from countercurrent.pattern_profile import (
    apply_pattern_overlay, build_pattern_profile, load_personal_profile,
    merge_aggregate_profiles, save_personal_profile,
)
from countercurrent.box import CAP, POLICY, REPLY, reference_kits
from countercurrent.rulesets import ruleset_preflight
from countercurrent.season_overlay import DAYDREAM_DESTINATIONS
from countercurrent.switch_exceptions import switch_exceptions


class _FakeCursor:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class _FakeConnection:
    def __init__(self, row):
        self.row = row

    def execute(self, sql, params=None):
        return _FakeCursor(self.row)


class Section3TeamEvalAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season=DAYDREAM_DESTINATIONS)
        cls.cpms = load_reference_cpm()
        cls.rules = ruleset_preflight(
            {"format_id": "great-hypothesis", "ruleset_id": "ordinary_great_1500_v1"},
            catalog=cls.catalog)
        cls.kits = reference_kits("great")
        cls.names = ForgivingNames(cls.catalog)

    def _kit(self, sid, **extra):
        row = dict(self.kits[sid])
        row.update(extra)
        return row

    def test_battlebook_cache_separates_iv_spreads(self):
        own_a = parse_team(self.catalog, [
            self._kit("azumarill", ivs=[0, 14, 15], level=40),
            self._kit("altaria"), self._kit("dunsparce")])
        own_b = parse_team(self.catalog, [
            self._kit("azumarill", ivs=[15, 0, 1], level=40),
            self._kit("altaria"), self._kit("dunsparce")])
        opponent = parse_team(self.catalog, [
            self._kit("clefable"), self._kit("clodsire"), self._kit("medicham")])
        direct_a = battle_cell(self.catalog, own_a, opponent, POLICY, REPLY, 0, BATTLE_CMP_TIE,
                               CAP, self.cpms, ruleset=self.rules, own_replacement="first")
        direct_b = battle_cell(self.catalog, own_b, opponent, POLICY, REPLY, 0, BATTLE_CMP_TIE,
                               CAP, self.cpms, ruleset=self.rules, own_replacement="first")
        self.assertNotEqual(direct_a["remaining_hp"], direct_b["remaining_hp"])
        book = BattleBook(self.catalog, self.cpms, self.rules)
        self.assertEqual(book.utility(own_a, opponent), float(direct_a["utility"]))
        self.assertEqual(book.utility(own_b, opponent), float(direct_b["utility"]))
        self.assertEqual(len(book.cache), 2)

    def test_conflicting_roster_specimens_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "conflicting specimens"):
            roster_specimen_builds({"specimens": [
                {"species_id": "azumarill", "fast_move": "BUBBLE",
                 "charged_moves": ["ICE_BEAM", "PLAY_ROUGH"], "ivs": [0, 15, 15], "level": 20},
                {"species_id": "azumarill", "fast_move": "BUBBLE",
                 "charged_moves": ["ICE_BEAM", "PLAY_ROUGH"], "ivs": [8, 15, 15], "level": 25},
            ]}, self.catalog, self.names)

    def test_missing_league_panel_does_not_fall_back_to_great(self):
        with self.assertRaisesRegex(ValueError, "No league example panel"):
            _league_panel("not-a-format")
        self.assertTrue(_league_panel("ultra"))
        self.assertNotEqual(_league_panel("ultra")[0]["team"], _league_panel("great")[0]["team"])

    def test_switch_exceptions_match_native_3v3_counterfactuals(self):
        team = [
            {"species_id": "quagsire", "fast_move": "MUD_SHOT", "charged_moves": ["AQUA_TAIL", "STONE_EDGE"]},
            {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK", "charged_moves": ["ROCK_SLIDE", "SUPER_POWER"]},
            {"species_id": "altaria", "fast_move": "DRAGON_BREATH", "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
        ]
        scenarios = [
            {"id": "shadow-claw", "team": [
                {"species_id": "feraligatr", "fast_move": "SHADOW_CLAW",
                 "charged_moves": ["HYDRO_CANNON", "ICE_BEAM"]},
                {"species_id": "dunsparce", "fast_move": "ROLLOUT",
                 "charged_moves": ["DRILL_RUN", "ROCK_SLIDE"]},
                {"species_id": "whimsicott", "fast_move": "FAIRY_WIND",
                 "charged_moves": ["SEED_BOMB", "MOONBLAST"]},
            ]},
            {"id": "waterfall", "team": [
                {"species_id": "feraligatr", "fast_move": "WATERFALL",
                 "charged_moves": ["HYDRO_CANNON", "CRUNCH"]},
                {"species_id": "dunsparce", "fast_move": "ROLLOUT",
                 "charged_moves": ["DRILL_RUN", "ROCK_SLIDE"]},
                {"species_id": "whimsicott", "fast_move": "FAIRY_WIND",
                 "charged_moves": ["SEED_BOMB", "MOONBLAST"]},
            ]},
        ]
        report = switch_exceptions(self.catalog, team, scenarios)
        self.assertTrue(report["full_3v3_result"])
        self.assertEqual(report["screened_count"], 2)
        own = parse_team(self.catalog, team)
        closer = (own[0], own[2], own[1])
        for row, scenario in zip(report["screened_leads"], scenarios):
            enemy = parse_team(self.catalog, scenario["team"])
            stay = battle_cell(self.catalog, own, enemy, "whole_battle", "protect_cheap",
                               0, BATTLE_CMP_TIE, 900, self.cpms, ruleset=self.rules, own_switch="stay")
            second = battle_cell(self.catalog, own, enemy, "whole_battle", "protect_cheap",
                                 0, BATTLE_CMP_TIE, 900, self.cpms, ruleset=self.rules, own_switch="swap_first")
            closer_cell = battle_cell(self.catalog, closer, enemy, "whole_battle", "protect_cheap",
                                      0, BATTLE_CMP_TIE, 900, self.cpms, ruleset=self.rules, own_switch="swap_first")
            self.assertEqual(row["stay_utility"], None if stay["utility"] is None else float(stay["utility"]))
            self.assertEqual(row["swap_to_second_utility"],
                             None if second["utility"] is None else float(second["utility"]))
            self.assertEqual(row["swap_to_closer_utility"],
                             None if closer_cell["utility"] is None else float(closer_cell["utility"]))
            matching = [item for item in report["exceptions"] if item["scenario_id"] == scenario["id"]]
            if stay["utility"] is not None and second["utility"] is not None and stay["utility"] > second["utility"]:
                self.assertEqual(matching[0]["kind"], "stay_in")
            elif (closer_cell["utility"] is not None and second["utility"] is not None
                  and closer_cell["utility"] > second["utility"]):
                self.assertEqual(matching[0]["kind"], "swap_to_closer")

    def test_noted_moves_use_the_requested_league_and_ignore_substrings(self):
        noted = noted_moves_for_species(self.catalog, "clodsire", "acid spray", league="great")
        self.assertEqual(noted["charged_moves"], ["ACID_SPRAY"])
        self.assertEqual(noted["fast_move"], self.kits["clodsire"]["fast_move"])
        self.assertIsNone(noted_moves_for_species(
            self.catalog, "lickitung", "misclick", league="great"))
        ultra = noted_moves_for_species(self.catalog, "clodsire", "acid spray", league="ultra")
        self.assertEqual(ultra["charged_moves"], ["ACID_SPRAY"])
        self.assertEqual(ultra["fast_move"], reference_kits("ultra")["clodsire"]["fast_move"])

    def test_pattern_profile_records_observed_moves_and_skips_lag_hints(self):
        log = parse_pasted_log(
            "Clodsire, Azumarill, Altaria L Acid Spray\n"
            "Jellicent, Drapion, Azumarill L lag\n",
            catalog=self.catalog)
        self.assertEqual(log.battles[0].note, "Acid Spray")
        battles, unresolved = resolve_battle_names(log, self.names)
        self.assertFalse(unresolved)
        profile = build_pattern_profile(battles, catalog=self.catalog, fmt="great", min_sample=1)
        tagged = {row["species_id"]: row for row in profile["tagged_opponents"]}
        self.assertTrue(tagged["clodsire"]["moves_observed"])
        self.assertEqual(tagged["clodsire"]["equipment_basis"], "observed_off_meta_or_noted_moves")
        self.assertEqual(profile["attribution"]["losses"]["by_cause"]["lag"], 1)
        self.assertFalse(any(hint["losses"] >= 1 and hint["wins"] == 0 and hint["decisive_battles"] == 1
                             and "lag" in hint["feed"].casefold()
                             for hint in profile["recommendation_feed"]["hints"]))
        lag_only = parse_pasted_log("\n".join(["Jellicent, Drapion, Azumarill L lag"] * 10),
                                    catalog=self.catalog)
        lag_battles, _ = resolve_battle_names(lag_only, self.names)
        lag_profile = build_pattern_profile(lag_battles, catalog=self.catalog, fmt="great", min_sample=4)
        self.assertEqual(lag_profile["recommendation_feed"]["hints"], [])
        self.assertEqual(lag_profile["attribution"]["losses"]["by_cause"]["lag"], 10)

    def test_overlay_mega_formats_use_league_thresholds(self):
        log = parse_pasted_log("\n".join(["Jellicent, Drapion, Azumarill L"] * 8), catalog=self.catalog)
        battles, _ = resolve_battle_names(log, self.names)
        profile = build_pattern_profile(battles, catalog=self.catalog, fmt="ultra-mega", min_sample=4)
        overlay = apply_pattern_overlay(
            [{"team_id": "t1", "team": [
                {"species_id": "azumarill"}, {"species_id": "altaria"}, {"species_id": "dunsparce"}]}],
            profile, self.catalog, fmt="ultra-mega")
        ultra = tag_species(self.catalog, "azumarill", fmt="ultra-mega")
        great = tag_species(self.catalog, "azumarill", fmt="great")
        tagged = overlay["results"][0]["member_tags"][0]
        self.assertEqual(tagged["tags"], ultra["tags"])
        if ultra["tags"] != great["tags"]:
            self.assertNotEqual(tagged["tags"], great["tags"])

    def test_personal_profile_accumulates_distinct_pastes_and_is_idempotent(self):
        first = parse_pasted_log("Jellicent, Drapion, Azumarill L\n", catalog=self.catalog)
        second = parse_pasted_log("Altaria, Skarmory, Azumarill W\n", catalog=self.catalog)
        battles_a, _ = resolve_battle_names(first, self.names)
        battles_b, _ = resolve_battle_names(second, self.names)
        profile_a = build_pattern_profile(battles_a, catalog=self.catalog, fmt="great")
        profile_b = build_pattern_profile(battles_b, catalog=self.catalog, fmt="great")
        with tempfile.TemporaryDirectory() as directory:
            save_personal_profile(directory, profile_a)
            save_personal_profile(directory, profile_a)
            once = load_personal_profile(directory)
            self.assertEqual(once["battles"], 1)
            save_personal_profile(directory, profile_b)
            merged = load_personal_profile(directory)
            self.assertEqual(merged["battles"], 2)
            self.assertEqual(merged["wins"], 1)
            self.assertEqual(merged["losses"], 1)
            self.assertEqual(merged["scope"], "personal")

    def test_aggregate_merge_keeps_cause_counts(self):
        log = parse_pasted_log("Medicham, Altaria, Skarmory L lag\n", catalog=self.catalog)
        battles, _ = resolve_battle_names(log, self.names)
        profile = build_pattern_profile(battles, catalog=self.catalog, fmt="great")
        merged = merge_aggregate_profiles([profile, profile])
        self.assertEqual(merged["attribution"]["cause_counts"]["lag"], 2)
        self.assertEqual(merged["attribution"]["losses"]["by_cause"]["lag"], 2)

    def test_cache_decode_rejects_nonfinite_prepared_rows(self):
        payload = '{"groups": NaN}'
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            decode_cached_payload(payload, __import__("hashlib").sha256(payload.encode()).hexdigest(),
                                  kind="prepared")
        with tempfile.TemporaryDirectory() as directory:
            with ExperimentCache(Path(directory) / "cache.sqlite") as cache:
                cache.put_prepared("k", {"ok": True})
                cache.connection.execute(
                    "UPDATE prepared SET payload=?, sha256=? WHERE key=?",
                    (payload, __import__("hashlib").sha256(payload.encode()).hexdigest(), "k"))
                cache.connection.commit()
                with self.assertRaisesRegex(ValueError, "nonfinite"):
                    cache.get_prepared("k")
        fake = PostgresCache.__new__(PostgresCache)
        fake.connection = _FakeConnection((payload, __import__("hashlib").sha256(payload.encode()).hexdigest()))
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            fake._read("prepared", "k")

    def test_flex_swap_ultra_panel_is_not_great_league(self):
        result = flex_swap(core=["azumarill", "altaria"], flex="dunsparce", fmt="ultra",
                           candidates=["dunsparce", "clodsire"], catalog=self.catalog,
                           max_panel=2, max_candidates=2)
        self.assertEqual(result["format"], "ultra")
        self.assertEqual(result["panel"]["source"], "league_example")
