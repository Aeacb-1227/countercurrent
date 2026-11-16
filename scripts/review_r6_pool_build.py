"""Verify every configured cup's complete eligible pool without scoring battles."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.cup_config import eligible_species, load_cup
from countercurrent.exhaustive_search import build_pool


ROOT = Path(__file__).resolve().parents[1]


def verify_pools():
    catalog = Catalog.pinned()
    cpms = load_reference_cpm()
    rows = []
    for path in sorted((ROOT / 'data/cups').glob('*.json')):
        cup = load_cup(path)
        species, _ = eligible_species(catalog, cup)
        pool, special, counts = build_pool(catalog, cup, cpms)
        rows.append({
            'cup': path.stem,
            'eligible_species': len(species),
            'pooled_species': len({entry.species_id for entry in pool}),
            'pooled_loadouts': len(pool),
            'cannot_fit_under_cp': counts['cannot_fit_under_cp'],
            'special_unscored_species': len({entry['species_id'] for entry in special}),
            'special_unscored_by_reason': dict(sorted(Counter(
                entry['reason'] for entry in special).items())),
            'unsupported_damage_method_species': sorted({
                entry['species_id'] for entry in special
                if 'damage_method' in entry['reason']}),
        })
    return {'cups_completed': len(rows),
            'species_cup_entries': sum(row['eligible_species'] for row in rows),
            'cups': rows}


if __name__ == '__main__':
    print(json.dumps(verify_pools(), indent=2, sort_keys=True))
