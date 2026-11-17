"""Repo-pinned complete opponent observations; never synthesize a composition.

Owner CSVs are the opponent-only projections of data/battle_logs. Public cores
with two members are usage evidence, never teams. Source windows and missing
moves/IVs stay distinct from the simulated rankings equipment assumptions.
"""
from collections import defaultdict
import csv
from hashlib import sha256
from pathlib import Path

from .meta_opponent_log import canonical_token, parse_csv

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / 'data/meta/2026-11-06-public-usage-snapshot.csv'


def _resolve(catalog, token):
    if token in catalog.species:
        return token
    names = defaultdict(set)
    for sid, species in catalog.species.items():
        name = species['speciesName']
        names[canonical_token(name)].add(sid)
        if name.endswith(' (Shadow)'):
            names[canonical_token('Shadow ' + name[:-9])].add(sid)
    found = names[canonical_token(token)]
    if len(found) != 1:
        raise ValueError('Unresolved verified opponent form: ' + token)
    return next(iter(found))


def _citation(path, number, **fields):
    return dict(path=str(path.relative_to(ROOT)), row=number,
                sha256=sha256(path.read_bytes()).hexdigest(), **fields)


def public_rows():
    with PUBLIC.open() as stream:
        for number, row in enumerate(csv.DictReader(stream), 2):
            # This pin labels all its samples Mega; never relabel as open GL.
            format_id = row['league'] + ('-mega' if row['cup'] == 'Mega' else '')
            yield number, row, format_id


def verified_scenarios(catalog, format_id):
    from .opponent_moveset_pool import load_rankings, recommended_build
    grouped = {}
    observations, exclusions = 0, []
    seen = set()
    for path in sorted((ROOT / 'data/meta').glob('*-opponents.csv')):
        rows = parse_csv(path.read_text())
        for number, row in enumerate(rows, 2):
            if row.format_id != format_id or row.identity in seen:
                continue
            seen.add(row.identity)
            try:
                ids = tuple(_resolve(catalog, name) for name in row.opponent_team)
            except ValueError as exc:
                exclusions.append(dict(path=str(path.relative_to(ROOT)), row=number, reason=str(exc)))
                continue
            citation = _citation(path, number, battle_id=row.battle_id, source=row.source,
                                 observed_date=row.observed_date.isoformat() if row.observed_date else None,
                                 reported_date=row.reported_date.isoformat(), format_id=row.format_id,
                                 observed_tokens=list(row.opponent_team), species_ids=list(ids))
            entry = grouped.setdefault(ids, dict(count=0, source=[]))
            entry['count'] += 1
            entry['source'].append(citation)
            observations += 1
    for number, row, scope in public_rows():
        if scope != format_id or row['source'] != 'GO Battle Log' or row['section'] not in {'top_teams', 'top_cores'}:
            continue
        tokens = row['pokemon'].replace('+', '/').split('/')
        if len(tokens) != 3:
            continue
        if row['value_kind'] == 'wl':
            games = sum(int(n) for n in row['value'].split('-'))
        elif row['value_kind'] == 'count':
            games = int(row['value'])
        else:
            continue
        ids = tuple(_resolve(catalog, token) for token in tokens)
        citation = _citation(PUBLIC, number, source='https://gobattlelog.com/', format_id=scope,
                             window_start=row['window_start'], window_end=row['window_end'],
                             observed_tokens=tokens, species_ids=list(ids), observed_count=games)
        entry = grouped.setdefault(ids, dict(count=0, source=[]))
        entry['count'] += games
        entry['source'].append(citation)
        observations += games
    if not grouped:
        raise ValueError('No verified complete teams for requested format ' + format_id + '; provide explicit hypothesis scenarios or verified evidence')
    if format_id != 'great':
        raise ValueError('No format-matched pinned recommended moveset rankings for ' + format_id + '; Great League rankings cannot certify another format')
    rankings = load_rankings()
    from .experiments import Build
    scenarios = []
    for index, (ids, entry) in enumerate(sorted(grouped.items())):
        team = [recommended_build(catalog, Build(sid, '', ()), rankings.get(sid)).json() for sid in ids]
        scenarios.append(dict(id=f'verified-{format_id}-{index+1}', basis='observed_complete_team',
                              weight=entry['count'], team=team, source=entry['source'],
                              source_ref='; '.join(c['path'] + ':' + str(c['row']) for c in entry['source'])))
    return scenarios, dict(format_id=format_id, observation_count=observations,
                          complete_team_count=len(scenarios), excluded=exclusions,
                          equipment_basis='pinned_exact_form_rankings_recommendation_not_observed_moves',
                          order_basis='reported_named_order_not_independently_verified_lead',
                          counts_basis='observed_sample_counts_not_population_priors',
                          battle_log_projection='data/meta/*-opponents.csv; no personal outcomes read')


def resolve_opponents(catalog, request):
    """Materialize only when explicitly requested; saved requests keep citations."""
    source = request.get('opponent_source')
    if source is None:
        return request, None
    if source != 'verified':
        raise ValueError('opponent_source must be verified; hypotheses require explicit scenarios')
    scenarios, audit = verified_scenarios(catalog, request['format_id'])
    if 'scenarios' in request and request['scenarios'] != scenarios:
        raise ValueError('Verified opponent scenarios differ from pinned source rows')
    return {**request, 'scenarios': scenarios}, audit
