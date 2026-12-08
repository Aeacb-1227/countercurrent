"""Season 29 (December 2026) announced move update: spec and checker."""
import copy
import json
import unittest
from pathlib import Path

from countercurrent import season_update as su

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads(su.DEFAULT_SPEC.read_text())
BASE, _ = su.load_spec_baseline(SPEC)


def shipped(energy=None):
    """A synthetic candidate: the baseline with every announced change applied.

    ``energy`` maps move id -> exact new energy/energyGain for direction-only items.
    The numbers in the default map are placeholders for tests only, not game data.
    """
    energy = energy or {"ROCK_THROW": 4, "PSYSTRIKE": 50, "ROCK_SLIDE": 40,
                        "MUD_BOMB": 50, "DIG": 45, "TRIPLE_AXEL": 40, "SYNCHRONOISE": 45}
    gm = copy.deepcopy(BASE)
    moves = {m["moveId"]: m for m in gm["moves"]}
    for c in SPEC["attack_changes"]:
        for field, rule in c["changes"].items():
            moves[c["move"]][field] = rule["new"] if "new" in rule else energy[c["move"]]
    species = {p["speciesId"]: p for p in gm["pokemon"]}
    for add in SPEC["learnset_additions"]:
        for sid in (add["species"], add["species"] + "_shadow"):
            if sid in species:
                species[sid]["fastMoves"] += add["fast"]
                species[sid]["chargedMoves"] += add["charged"]
    return gm


class SpecMatchesPinnedBaseline(unittest.TestCase):
    def test_baseline_is_the_preseason_pin(self):
        self.assertEqual(BASE["timestamp"], "2026-10-29 05:02:09")

    def test_announced_old_powers_match_baseline(self):
        moves = {m["moveId"]: m for m in BASE["moves"]}
        for c in SPEC["attack_changes"]:
            self.assertIn(c["move"], moves)
            for field, rule in c["changes"].items():
                if "old" in rule:
                    self.assertEqual(moves[c["move"]][field], rule["old"], c["move"])

    def test_preseason_values_recorded(self):
        m = {x["moveId"]: x for x in BASE["moves"]}
        self.assertEqual((m["ROCK_THROW"]["power"], m["ROCK_THROW"]["energyGain"], m["ROCK_THROW"]["turns"]), (8, 5, 2))
        for mid, energy in {"PSYSTRIKE": 45, "ROCK_SLIDE": 45, "MUD_BOMB": 45, "DIG": 50,
                            "TRIPLE_AXEL": 45, "SYNCHRONOISE": 50, "CROSS_CHOP": 35,
                            "BRUTAL_SWING": 35, "HEAT_WAVE": 45, "SANDSEAR_STORM": 45,
                            "WILDBOLT_STORM": 45, "BLEAKWIND_STORM": 45}.items():
            self.assertEqual(m[mid]["energy"], energy, mid)

    def test_learnset_additions_are_new_and_ids_exist(self):
        moves = {m["moveId"]: m for m in BASE["moves"]}
        species = {p["speciesId"]: p for p in BASE["pokemon"]}
        total = 0
        for add in SPEC["learnset_additions"]:
            p = species[add["species"]]
            for mid in add["fast"]:
                self.assertGreater(moves[mid]["energyGain"], 0, mid)
                self.assertNotIn(mid, p["fastMoves"])
            for mid in add["charged"]:
                self.assertGreater(moves[mid]["energy"], 0, mid)
                self.assertNotIn(mid, p["chargedMoves"])
            total += len(add["fast"]) + len(add["charged"])
        # 39 announced pairs; male and female Pyroar share one PvPoke record.
        self.assertEqual(total, 38)
        self.assertEqual(len(SPEC["attack_changes"]), 13)


class Checker(unittest.TestCase):
    def test_baseline_is_all_pending(self):
        r = su.check(SPEC, BASE, BASE)
        self.assertEqual(set(r["counts"]), {"PENDING"})
        self.assertEqual(su.exit_code(r), 2)

    def test_fully_shipped_candidate_passes(self):
        r = su.check(SPEC, BASE, shipped())
        self.assertEqual(r["counts"].get("FAIL", 0), 0, r)
        self.assertEqual(r["counts"].get("PENDING", 0), 0, r)
        self.assertEqual(su.exit_code(r), 0)

    def test_wrong_power_fails(self):
        gm = shipped()
        next(m for m in gm["moves"] if m["moveId"] == "CROSS_CHOP")["power"] = 65
        r = su.check(SPEC, BASE, gm)
        self.assertEqual(su.exit_code(r), 1)
        self.assertIn("CROSS_CHOP.power", [i["item"] for i in r["items"] if i["status"] == "FAIL"])

    def test_energy_in_wrong_direction_fails(self):
        gm = shipped({"ROCK_THROW": 6, "PSYSTRIKE": 50, "ROCK_SLIDE": 40, "MUD_BOMB": 50,
                      "DIG": 45, "TRIPLE_AXEL": 40, "SYNCHRONOISE": 45})
        r = su.check(SPEC, BASE, gm)
        self.assertIn("ROCK_THROW.energyGain", [i["item"] for i in r["items"] if i["status"] == "FAIL"])

    def test_missing_learnset_addition_is_pending(self):
        gm = shipped()
        sp = next(p for p in gm["pokemon"] if p["speciesId"] == "garganacl")
        sp["chargedMoves"].remove("DYNAMIC_PUNCH")
        r = su.check(SPEC, BASE, gm)
        self.assertIn("garganacl+DYNAMIC_PUNCH", [i["item"] for i in r["items"] if i["status"] == "PENDING"])

    def test_restricted_learnset_addition_fails_even_in_selectable_pool(self):
        for access_field in ("eliteMoves", "legacyMoves"):
            with self.subTest(access_field=access_field):
                gm = shipped()
                species = next(p for p in gm["pokemon"] if p["speciesId"] == "garganacl")
                species.setdefault(access_field, []).append("DYNAMIC_PUNCH")

                report = su.check(SPEC, BASE, gm)
                item = next(i for i in report["items"] if i["item"] == "garganacl+DYNAMIC_PUNCH")
                self.assertEqual(item["status"], "FAIL")
                self.assertIn(access_field, item["detail"])
                self.assertEqual(su.exit_code(report), 1)

    def test_unannounced_change_is_reported_not_failed(self):
        gm = shipped()
        next(m for m in gm["moves"] if m["moveId"] == "HEAT_WAVE")["energy"] = 50
        next(m for m in gm["moves"] if m["moveId"] == "COUNTER")["power"] += 1
        r = su.check(SPEC, BASE, gm)
        un = [i["item"] for i in r["items"] if i["status"] == "UNANNOUNCED"]
        self.assertIn("HEAT_WAVE.energy", un)
        self.assertIn("COUNTER", un)
        self.assertEqual(su.exit_code(r), 0)


if __name__ == "__main__":
    unittest.main()


class DamageProbe(unittest.TestCase):
    """Per-hit damage the engine computes before and after the announced powers."""
    OLD = [49, 50, 48, 59, 87, 47, 55, 20, 64]
    NEW = [54, 46, 55, 68, 101, 55, 62, 22, 52]

    def run_probe(self, gm):
        import io, contextlib, importlib.util, tempfile
        spec = importlib.util.spec_from_file_location("probe", ROOT / "scripts/season29_probe.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(gm, f)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            mod.main(f.name)
        Path(f.name).unlink()
        return [int(line.split("damage=")[1].split()[0]) for line in out.getvalue().splitlines()]

    def test_preseason_damage(self):
        self.assertEqual(self.run_probe(BASE), self.OLD)

    def test_announced_power_damage(self):
        self.assertEqual(self.run_probe(shipped()), self.NEW)
