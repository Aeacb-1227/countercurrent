"""Exercise the replay CLI's report for independently supplied batteries."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class DaydreamReplayTests(unittest.TestCase):
    def test_same_filename_batteries_keep_their_own_scores(self):
        team = [
            dict(species_id="altaria", fast_move="DRAGON_BREATH", charged_moves=["SKY_ATTACK"]),
            dict(species_id="registeel", fast_move="LOCK_ON", charged_moves=["FOCUS_BLAST"]),
            dict(species_id="quagsire", fast_move="MUD_SHOT", charged_moves=["AQUA_TAIL"]),
        ]
        rules = dict(format_id="great", ruleset_id="ordinary_great_1500_v1")
        with TemporaryDirectory() as directory:
            root = Path(directory)
            teams = root / "teams.json"
            teams.write_text(json.dumps({"candidate": team}))
            output = root / "output"
            command = [
                sys.executable, "-m", "scripts.daydream_great_league_replay",
                "--teams", str(teams), "--out", str(output), "--workers", "1",
            ]
            # Include a distinct stem that a duplicate's suffix could otherwise take.
            fixtures = (("first", "draws.json"), ("second", "draws.json"),
                        ("third", "draws-2.json"))
            for offset, (label, filename) in enumerate(fixtures):
                path = root / label / filename
                path.parent.mkdir()
                opponent = team[offset:] + team[:offset]
                path.write_text(json.dumps({
                    "ruleset": rules, "source": label,
                    "draws": [{"id": label, "team": opponent}] * (offset + 1),
                }))
                command.extend(("--draws", str(path)))
            subprocess.run(command, check=True, capture_output=True, text=True,
                           cwd=Path(__file__).resolve().parents[1])
            batteries = json.loads((output / "report.json").read_text())["batteries"]
            self.assertEqual(len((output / "cells.jsonl").read_text().splitlines()), 3)

        self.assertEqual(list(batteries), ["draws", "draws-3", "draws-2"])
        for offset, (battery, (label, _)) in enumerate(zip(batteries.values(), fixtures)):
            self.assertEqual(battery["provenance"]["source"], label)
            self.assertEqual(battery["draw_ids"], [label] * (offset + 1))
            result = battery["results"]["revealed_matchup_protect"]["0"]["candidate"]
            self.assertEqual(set(result["per_opponent"]), {label})
            self.assertEqual(sum(result[key] for key in ("W", "L", "T", "unresolved")),
                             offset + 1)
