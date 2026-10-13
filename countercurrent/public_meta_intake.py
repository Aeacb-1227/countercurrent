"""Dated public PvPoke training-team intake, never relabeled as Ace ladder data."""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json
from pathlib import Path

from .catalog import Catalog, load_reference_cpm
from .experiments import modeled_member, parse_team
from .rulesets import RULESETS, ruleset_preflight
from research_engine.battle_state_core import SpecialMechanicRequired


def _member(catalog, token):
    parts = token.split()
    if len(parts) != 2 or parts[0] not in catalog.species:
        raise ValueError('Unresolved exact public species/form')
    sid, equipment = parts
    moves = equipment.split('/')
    if not 2 <= len(moves) <= 3:
        raise ValueError('Public team needs one fast and one/two charged attacks; Mega extra slots unsupported')
    species = catalog.species[sid]
    def resolve(abbreviation, slot):
        found = [mid for mid in species[slot]
                 if (catalog.moves[mid].get('abbreviation') or ''.join(word[0] for word in mid.split('_'))) == abbreviation]
        if len(found) != 1:
            raise ValueError('Unknown/ambiguous move abbreviation: ' + abbreviation)
        return found[0]
    return dict(species_id=sid, fast_move=resolve(moves[0], 'fastMoves'),
                charged_moves=[resolve(m, 'chargedMoves') for m in moves[1:]])


def prepare_public_training(catalog, raw, *, as_of, source_url, source_format,
                            max_age_days=7, allow_stale_hypotheses=False, max_teams=30):
    if source_format not in {'little', 'great', 'great-mega', 'ultra', 'master'}:
        raise ValueError('Declare a supported public source format')
    league = 'great' if source_format == 'great-mega' else source_format
    ruleset_id = next(identity for identity, (name, _) in RULESETS.items() if name == league)
    ruleset = ruleset_preflight({'format_id':league+'-hypothesis', 'ruleset_id':ruleset_id},catalog=catalog)
    if type(source_url) is not str or not source_url.startswith('https://'):
        raise ValueError('Public source URL is required')
    if type(max_age_days) is not int or max_age_days < 0 or type(max_teams) is not int or not 1 <= max_teams <= 30:
        raise ValueError('Invalid public intake age/team budget')
    if type(allow_stale_hypotheses) is not bool:
        raise ValueError('Stale-hypothesis permission must be boolean')
    today = date.fromisoformat(as_of)
    if type(raw) is not dict or type(raw.get('properties')) is not dict or type(raw.get('teams')) is not list:
        raise ValueError('Expected public training properties and complete team rows')
    # Publication/sample update date, not crawl date or actual battle dates.
    stamp = raw['properties'].get('lastUpdated')
    if type(stamp) is not str:
        raise ValueError('Public training source needs an explicit update date')
    try:
        updated = datetime.strptime(stamp, '%B %d, %Y').date()
    except ValueError:
        updated = date.fromisoformat(stamp)
    age = (today-updated).days
    if age < 0:
        raise ValueError('Public source update cannot be in the future')
    stale = age > max_age_days
    ledger, accepted, seen = [], [], set()
    for index, row in enumerate(raw['teams']):
        entry = dict(source_row=index, raw_team=row.get('team') if isinstance(row, dict) else None)
        try:
            if type(row) is not dict or type(row.get('team')) is not str or type(row.get('games')) is not int or row['games'] <= 0:
                raise ValueError('Invalid complete public team/count row')
            if row['team'] in seen:
                raise ValueError('Repeated aggregate team row; do not count twice')
            seen.add(row['team'])
            team = [_member(catalog, token) for token in row['team'].split('|')]
            builds = parse_team(catalog, team)
            for build in builds:
                modeled_member(catalog, build, load_reference_cpm(),ruleset=ruleset)
            if stale and not allow_stale_hypotheses:
                raise ValueError('Stale public sample; excluded from current-meta battery')
            entry.update(status='modelable_hypothesis', games=row['games'], team=team)
            accepted.append(entry)
        except (ValueError, SpecialMechanicRequired) as exc:
            entry.update(status='excluded', reason=str(exc))
        ledger.append(entry)
    # Public sample count prioritizes battery coverage; no own roster/candidate
    # pool is accepted. All exclusions and budget omissions remain visible.
    selected = sorted(accepted, key=lambda row: (-row['games'], row['source_row']))[:max_teams]
    scenarios = [dict(id=f'public_training_{updated.isoformat()}_{row["source_row"]}',
                      basis='hypothesis', team=row['team'], weight=row['games'],
                      source_ref=source_url + '; player/bot training mixture; reference IVs; '
                      + league+' ruleset projection; not current ladder observations') for row in selected]
    return dict(schema_version=1, as_of=as_of, source_url=source_url,
                source_format=source_format, source_updated_at=updated.isoformat(), age_days=age,
                stale=stale, source_kind='public_player_bot_training_aggregate',
                rating_band=None, actual_battle_dates=None,
                represents_current_ace_ladder=False,
                source_rows=len(ledger), modelable_hypothesis_rows=len(accepted),
                omitted_by_explicit_budget=len(accepted)-len(selected),
                ledger=ledger, scenarios=scenarios,
                limitations=['Training player/bot games are not GO Battle League observations.',
                            'Sample update date is not a verified actual battle date.',
                            'No rating band is supplied; do not assign 2000–2200.',
                            'Training counts are declared hypothesis weights, not ladder priors.',
                            'Public source format does not enable Mega/third-slot simulation.'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--as-of', required=True)
    parser.add_argument('--source-url', required=True)
    parser.add_argument('--source-format', choices=['little','great','great-mega','ultra','master'], required=True)
    parser.add_argument('--max-age-days', type=int, default=7)
    parser.add_argument('--max-teams', type=int, default=30)
    parser.add_argument('--allow-stale-hypotheses', action='store_true')
    args=parser.parse_args()
    report=prepare_public_training(Catalog.pinned(),json.loads(args.input.read_text()),
        as_of=args.as_of,source_url=args.source_url,source_format=args.source_format,
        max_age_days=args.max_age_days,max_teams=args.max_teams,
        allow_stale_hypotheses=args.allow_stale_hypotheses)
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
