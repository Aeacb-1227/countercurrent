from hashlib import sha256
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiment_cache import dependencies
from countercurrent.experiments import modeled_member, parse_build, source_pool
from countercurrent.rulesets import ruleset_preflight
from countercurrent.source_monitor import changes, validate

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "data/pvpoke/review-2026-11-25.json"
PIN = ROOT / "data/pvpoke/gamemaster.json"
CPM = ROOT / "data/reference/cpms_pvpoke.json"


def october_pin_bytes(raw=None, review=None):
    """Reconstruct the historical upstream file using the inverse promotion record."""
    raw = json.loads(PIN.read_bytes() if raw is None else raw)
    review = json.loads(REVIEW.read_bytes()) if review is None else review
    old = review["restore_previous"]
    raw.update(old["sections"])
    for section, identity in (("pokemon", "speciesId"), ("moves", "moveId")):
        raw[section] = [old[section].get(row[identity], row) for row in raw[section]
                        if row[identity] not in review["diff"][section]["added"]]
    return json.dumps(raw, separators=(",", ":")).encode()


class ReviewedNovemberSourceTests(unittest.TestCase):
    def test_exact_source_and_predecessor_provenance(self):
        raw = PIN.read_bytes()
        review = json.loads(REVIEW.read_bytes())
        old = october_pin_bytes(raw, review)
        self.assertEqual(sha256(raw).hexdigest(), review["promoted_sha256"])
        self.assertEqual(sha256(old).hexdigest(), review["previous_sha256"])
        self.assertEqual(changes(json.loads(old), json.loads(raw)), review["diff"])
        validate(json.loads(raw))
        deps = dependencies(Catalog.pinned(source_only=True))
        self.assertEqual(deps["catalog_sha256"], review["promoted_catalog_dependency_sha256"])
        self.assertEqual(deps["cpm_sha256"], review["cpm_pin"]["sha256"])
        self.assertEqual(json.loads(CPM.read_bytes())["upstream_blob_sha"], review["cpm_pin"]["upstream_blob_sha"])

    def test_published_event_attacks_enter_the_native_scored_pool(self):
        catalog, cpms = Catalog.pinned(), load_reference_cpm()
        great = ruleset_preflight({"format_id": "great-hypothesis"}, catalog=catalog)
        for species, fast, charged, power in (
                ("kingambit", "SNARL", "KOWTOW_CLEAVE", 75),
                ("magnezone", "VOLT_SWITCH", "MAGNET_BOMB", 70),
                ("magnezone_shadow", "VOLT_SWITCH", "MAGNET_BOMB", 70)):
            with self.subTest(species=species):
                build = parse_build(catalog, {"species_id": species, "fast_move": fast,
                                              "charged_moves": [charged]})
                self.assertIn(charged, catalog.species[species]["eliteMoves"])
                member = modeled_member(catalog, build, cpms, ruleset=great)
                self.assertEqual((member.charged[0].power, member.charged[0].energy_cost), (power, 40))
                groups, _ = source_pool(catalog, [species], ruleset=great)
                self.assertIn(build, [item for members in groups.values() for item in members])

    def test_released_hisuian_forms_and_unreleased_mega_preview(self):
        catalog = Catalog.pinned()
        great = ruleset_preflight({"format_id": "great-hypothesis"}, catalog=catalog)
        groups, census = source_pool(catalog, ["sliggoo_hisuian", "goodra_hisuian"], ruleset=great)
        self.assertEqual(len(groups), 2)
        self.assertTrue(all(row["source_released_flag"] and row["modelable_loadouts"] for row in census))
        mega = ruleset_preflight({"format_id": "great-mega-hypothesis",
                                  "ruleset_id": "mega_great_1500_v1"}, catalog=catalog)
        groups, census = source_pool(catalog, ["clefable_mega"], ruleset=mega)
        self.assertFalse(groups)
        self.assertFalse(census[0]["source_released_flag"])
        self.assertTrue(catalog.moves["MOONBLAST_PLUS"]["isMegaMove"])
