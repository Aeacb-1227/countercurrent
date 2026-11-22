"""Every moveset written in examples/*.json must exist in the pinned catalog.

A Game Master update can remove or rename a move. Many examples are not run by
any other test, so this check is what catches a stale example after a data
update.
"""
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def _members(node):
    if isinstance(node, dict):
        if "species_id" in node and "fast_move" in node:
            yield node
        for value in node.values():
            yield from _members(value)
    elif isinstance(node, list):
        for value in node:
            yield from _members(value)


class ExampleMovesetTests(unittest.TestCase):
    def test_every_example_moveset_is_in_the_pinned_catalog(self):
        catalog = Catalog.pinned()
        files = sorted(EXAMPLES.glob("*.json"))
        self.assertGreater(len(files), 0)
        checked = 0
        problems = []
        for path in files:
            for member in _members(json.loads(path.read_text(encoding="utf-8"))):
                checked += 1
                species = catalog.species.get(member["species_id"])
                if species is None:
                    problems.append(f"{path.name}: unknown species {member['species_id']}")
                    continue
                if member["fast_move"] not in species["fastMoves"]:
                    problems.append(f"{path.name}: {member['species_id']} cannot learn {member['fast_move']}")
                legal = set(species["chargedMoves"]) | set(species.get("extraChargedMoves", ()))
                for move in member.get("charged_moves") or ():
                    if move not in legal:
                        problems.append(f"{path.name}: {member['species_id']} cannot learn {move}")
        self.assertGreater(checked, 1000)
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
