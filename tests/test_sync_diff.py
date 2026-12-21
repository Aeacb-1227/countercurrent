"""Offline round trips through the same sync command used for refreshes."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from countercurrent import cli, sync
from test_offline_quickstart import GUARD, ROOT


FIXTURES = ROOT / "tests/fixtures/sync"
DEWGONG = "V0087_POKEMON_DEWGONG"
ICY_WIND = "COMBAT_V0111_MOVE_ICY_WIND"


def master():
    return json.loads((FIXTURES / "pokeminers.json").read_bytes())


def league(name, *conditions, bans=()):
    return {"templateId": name, "data": {"templateId": name, "combatLeague": {
        "iconUrl": "private-canary", "bannedPokemon": list(bans), "pokemonCondition": list(conditions),
    }}}


class OfflineDiffTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def command(self, *args, error=False, seed=42):
        result = subprocess.run(
            [sys.executable, "-B", "-c", GUARD, "countercurrent", "sync", *map(str, args)],
            cwd=self.root, env=dict(os.environ, PYTHONPATH=str(ROOT), PYTHONHASHSEED=str(seed)),
            capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, int(error), result.stderr)
        self.assertNotIn("canary", result.stderr + result.stdout)
        self.assertNotIn("Network attempt", result.stderr)
        self.assertNotIn("Unexpected subprocess", result.stderr)
        if error:
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        self.assertEqual(result.stderr, "")
        return result.stdout

    def write(self, name, doc):
        path = self.root / name
        path.write_text(json.dumps(doc), encoding="utf-8")
        return path

    def test_refresh_then_diff_needs_no_network_or_writable_cache(self):
        old = master() + [league("ICE_CUP", bans=["DEWGONG"])]
        new = deepcopy(old)
        new[-1] = league("ICE_CUP")
        new[0]["data"]["pokemonSettings"]["stats"]["baseAttack"] += 1
        move = new[2]["data"]["combatMove"]
        move.update(power=65, energyDelta=-50)
        move["buffs"]["buffActivationChance"] = 0.5
        files = []
        for folder, feed in (("first", old), ("second", new)):
            self.write("pokeminers.json", feed)
            result = json.loads(self.command("--offline", "--source", "pokeminers",
                                             "--input-dir", self.root, "--cache-dir", folder))
            files.append(self.root / result["sources"]["pokeminers"]["path"])
        before = {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in files}
        self.assertNotIn(b"private-canary", before[files[0]][1])
        output = self.command("--diff", *files)
        self.assertEqual(output, self.command("--snapshot-diff", *files, "--offline", seed=1))
        self.assertEqual(before, {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in files})
        self.assertFalse((self.root / "build").exists())
        report = json.loads(output)
        self.assertTrue(report["ok"] and report["changed"])
        self.assertEqual(report["moves"]["changed"][ICY_WIND], {
            "power": {"before": 60, "after": 65}, "energyDelta": {"before": -45, "after": -50},
            "buffs": {"buffActivationChance": {"before": 1, "after": 0.5}}})
        self.assertEqual(report["species"]["changed"][DEWGONG],
                         {"stats": {"baseAttack": {"before": 139, "after": 140}}})
        ice = report["cup_eligibility"]["changed"]["ICE_CUP"]
        self.assertEqual(ice["gained"], [DEWGONG])
        self.assertEqual(ice["rules"]["bannedPokemon"], {"before": ["DEWGONG"], "after": []})
        # A raw dump and its normalized snapshot have the same battle fields.
        same = self.command("--diff", "pokeminers.json", files[1])
        self.assertFalse(json.loads(same)["changed"])

    def test_discovery_checks_filename_but_explicit_diff_accepts_archived_copies(self):
        result = cli.run(["sync", "--offline", "--source", "pokeminers", "--input-dir",
                          str(FIXTURES), "--cache-dir", str(self.root)])
        path = Path(result["sources"]["pokeminers"]["path"])
        saved = sync.read_snapshot(path, "pokeminers")
        self.assertEqual(saved["sha256"], result["sources"]["pokeminers"]["sha256"])
        copy = self.root / "yesterday.json"
        copy.write_bytes(path.read_bytes())
        with self.assertRaisesRegex(ValueError, "scope mismatch"):
            sync.read_snapshot(copy, "pokeminers")
        self.assertFalse(json.loads(self.command("--diff", copy, path))["changed"])

    def test_pvpoke_cli_includes_filter_outcomes(self):
        doc = {"moves": [{"moveId": "SURF", "power": 65}],
               "pokemon": [{"speciesId": "lapras", "baseStats": {"atk": 165, "def": 174, "hp": 277},
                            "types": ["water", "ice"]}],
               "cups": [{"name": "ice", "include": [{"filterType": "type", "values": ["ice"]}]}]}
        old = self.write("old.json", doc)
        doc["pokemon"][0]["types"] = ["water"]
        new = self.write("new.json", doc)
        data = json.loads(self.command("--diff", old, new, "--cap", 2500))
        self.assertEqual(data["cup_eligibility"]["changed"]["ice"]["lost"], ["lapras"])

    def test_ordered_pvp_teams_and_counts_exclude_private_fields(self):
        history = json.loads((FIXTURES / "gobattlelog.json").read_bytes())
        paths = []
        for index in range(2):
            folder = self.root / str(index)
            folder.mkdir()
            self.write(folder / "gobattlelog.json", history)
            result = json.loads(self.command("--source", "gobattlelog", "--input-dir", folder,
                                             "--cache-dir", "history", "--offline"))
            paths.append(result["sources"]["gobattlelog"]["path"])
            history["records"][0]["oppo_team"] = "altaria/skarmory/azumarill"
        data = json.loads(self.command("--diff", *paths))
        self.assertEqual(data["teams"]["added"], {"altaria/skarmory/azumarill": {"count": 1}})
        self.assertEqual(data["teams"]["changed"]["azumarill/skarmory/altaria"]["count"],
                         {"before": 2, "after": 1})
        self.assertEqual(data["cup_eligibility"]["status"], "unavailable")
        self.assertEqual(data["scope"], {"league": "great"})

    def test_published_parties_tournament_moves_and_event_usage_are_distinct(self):
        cases = [
            ("pokeshiori", "pokeshiori.html", ["--season", "28"], "12 uses", "10 uses",
             "teams", "azumarill/skarmory/quagsire", "count", 10),
            ("tournament", "tournament.json", [], "STEEL_WING", "AIR_SLASH",
             "movesets", "skarmory_shadow", "fastMove", "AIR_SLASH"),
            ("tournament", "usage-stats.json", ["--event", "example"], "0.75", "0.70",
             "usage", "Skarmory", "usageRate", 0.7),
        ]
        for source, fixture, options, old, new, section, key, field, expected in cases:
            with self.subTest(fixture=fixture):
                raw = (FIXTURES / fixture).read_text(encoding="utf-8")
                paths = []
                for index, contents in enumerate([raw, raw.replace(old, new)]):
                    path = self.root / (source + Path(fixture).suffix)
                    path.write_text(contents, encoding="utf-8")
                    result = cli.run(["sync", "--offline", "--source", source, *options,
                                      "--input-dir", str(self.root), "--cache-dir", str(self.root / str(index))])
                    paths.append(result["sources"][source]["path"])
                report = json.loads(self.command("--diff", *paths))
                self.assertEqual(report[section]["changed"][key][field]["after"], expected)
                self.assertEqual(report["cup_eligibility"]["status"], "unavailable")

    def test_invalid_inputs_cannot_fall_back_or_trigger_refresh(self):
        raw = FIXTURES / "pokeminers.json"
        result = json.loads(self.command("--source", "pokeminers", "--offline",
                                         "--input-dir", FIXTURES))
        path = self.root / result["sources"]["pokeminers"]["path"]
        original = path.read_bytes()
        damaged = self.root / "invalid.json"
        for payload in (b"{", b'{"a":1,"a":2}', original.replace(b"139", b"140"),
                        original.replace(b'version":1', b'version":2')):
            damaged.write_bytes(payload)
            with self.subTest(payload=payload[:16]):
                self.command("--diff", raw, damaged, error=True)
        self.command("--diff", "https://example.invalid/remote", path, error=True)
        self.command("--input-dir", FIXTURES, "--diff", path, path, error=True)
        self.command("--diff", path, path, "--cap", 500, error=True)
        self.assertEqual(original, path.read_bytes())

    def test_scope_schema_and_source_must_match_even_with_valid_digests(self):
        report = cli.run(["sync", "--offline", "--input-dir", str(FIXTURES),
                          "--cache-dir", str(self.root), "--season", "28"])
        files = {k: v["path"] for k, v in report["sources"].items()}
        old = files["gobattlelog"]
        doc = json.loads(Path(old).read_bytes())
        other = self.root / "other.json"
        for scope in ({"league": "master"}, {"league": "great", "unknown": "canary"}):
            other.write_bytes(sync._encode(sync._snapshot("gobattlelog", doc["scope"] | scope, doc["data"])))
            with self.assertRaises(ValueError):
                cli.run(["sync", "--diff", old, str(other)])
        self.command("--diff", old, files["pokeshiori"], error=True)
        doc["data"]["teams"][0]["count"] = 0
        other.write_bytes(sync._encode(sync._snapshot("gobattlelog", doc["scope"], doc["data"])))
        self.command("--diff", old, other, error=True)

    def test_form_filters_and_secondary_types_are_independent_of_specimen_rules(self):
        original = master()
        form = "DEWGONG_COSTUME"
        costume = DEWGONG + "_COSTUME"
        mon = dict(original[0]["data"]["pokemonSettings"], form=form)
        original.append({"templateId": costume, "data": {"templateId": costume, "pokemonSettings": mon}})
        ice = {"type": "WITH_POKEMON_TYPE", "withPokemonType": {"pokemonType": ["POKEMON_TYPE_ICE"]}}
        ban = {"type": "POKEMON_BANLIST", "pokemonBanList": {"pokemon": [{"id": "DEWGONG", "form": form}]}}
        cap = {"type": "WITH_POKEMON_CP_LIMIT", "withPokemonCpLimit": {"maxCp": 1500}}
        old = self.write("old", original + [league("ICE", ice, ban), league("OPEN", cap)])
        cap["withPokemonCpLimit"]["maxCp"] = 2500
        ban["pokemonBanList"]["pokemon"] = [{"id": "DEWGONG", "forms": ["FORM_UNSET"]}]
        new = self.write("new", original + [league("ICE", ban, ice), league("OPEN", cap)])
        changes = cli.run(["sync", "--diff", str(old), str(new)])["cup_eligibility"]["changed"]
        self.assertEqual(changes["ICE"]["lost"], [DEWGONG])
        self.assertEqual(changes["ICE"]["gained"], [costume])
        self.assertTrue(changes["OPEN"]["rules"])
        self.assertEqual(changes["OPEN"]["gained"], [])
        self.assertEqual(changes["OPEN"]["lost"], [])

    def test_whitelist_order_and_repeated_bans_do_not_change_eligibility(self):
        selectors = [{"id": "DEWGONG"}, {"id": "LAPRAS"}]
        allow = {"type": "POKEMON_WHITELIST", "pokemonWhiteList": {"pokemon": selectors}}
        old = self.write("old", master() + [league("CUP", allow, bans=["DEWGONG", "DEWGONG"])])
        selectors.reverse()
        same = self.write("same", master() + [league("CUP", allow, bans=["DEWGONG"])])
        self.assertFalse(cli.run(["sync", "--diff", str(old), str(same)])["changed"])
        new = self.write("new", master() + [league("CUP", allow)])
        diff = cli.run(["sync", "--diff", str(old), str(new)])
        self.assertEqual(diff["cup_eligibility"]["changed"]["CUP"]["gained"], [DEWGONG])

    def test_legacy_master_without_cups_does_not_report_every_cup_as_new(self):
        old = FIXTURES / "pokeminers.json"
        feed = master() + [league("SUMMER")]
        feed[0]["data"]["pokemonSettings"]["nonTmCinematicMoves"] = ["ICY_WIND"]
        new = self.write("new", feed)
        result = cli.run(["sync", "--diff", str(old), str(new)])
        self.assertEqual(result["cup_eligibility"], {"status": "unavailable",
                                                   "before_available": False, "after_available": True})
        self.assertIn("nonTmCinematicMoves", result["species"]["changed"][DEWGONG])
        bad = self.write("bad", master() + [league("BAD", {"type": "UNKNOWN"})])
        with self.assertRaises(ValueError):
            cli.run(["sync", "--diff", str(old), str(bad)])
