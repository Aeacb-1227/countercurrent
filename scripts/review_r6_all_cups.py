"""End-of-project full run for the owner, not R6 pool-build acceptance.

Use review_r6_pool_build.py for the fast, no-battle acceptance check.
This complete exhaustive search has no pool overrides and may take hours.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from countercurrent.catalog import Catalog
from countercurrent.cup_config import eligible_species, load_cup
from countercurrent.exhaustive_search import run_exhaustive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    catalog = Catalog.pinned()
    rows = []
    for path in sorted((Path(__file__).resolve().parents[1] / 'data/cups').glob('*.json')):
        species, _ = eligible_species(catalog, load_cup(path))
        print(f'START {path.stem}: eligible_species={len(species)}', flush=True)
        report = run_exhaustive(path, args.output_dir / path.stem,
                                workers=args.workers, catalog=catalog, progress=True)
        row = {'cup': path.stem, 'eligible_species': len(species),
               'scored_loadouts': report['counts']['loadouts_scored'],
               'unsupported': report['special_unscored']}
        rows.append(row)
        print(json.dumps(row, sort_keys=True), flush=True)
    summary = {'cups_completed': len(rows),
               'species_cup_entries': sum(r['eligible_species'] for r in rows), 'cups': rows}
    (args.output_dir / 'all-cups-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
