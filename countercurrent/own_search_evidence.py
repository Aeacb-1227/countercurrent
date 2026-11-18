"""Auditable tested own equipment and a separate evidence-defined off-meta list.

All scores belong to complete teams in their tested contexts. This module runs
no battles, proposes no equipment, and never changes the main result ordering.
"""
from collections import Counter, defaultdict
from hashlib import sha256

from .experiment_cache import digest
from .meta_opponent_log import parse_csv
from .opponent_moveset_pool import RANKINGS_PATH, load_rankings
from .verified_meta import ROOT, _resolve, public_rows
from research_engine.battle_state_core import type_effectiveness

TOP_N = 100
VIABLE_LOWER_BOUND = .5


def off_meta_definition(rank, verified_usage_count, *, top_n=TOP_N):
    return (rank is None or rank > top_n) and verified_usage_count == 0


def _usage(catalog, format_id):
    counts, sources, excluded = Counter(), [], []
    seen = set()
    for path in sorted((ROOT / 'data/meta').glob('*-opponents.csv')):
        sources.append(dict(path=str(path.relative_to(ROOT)), sha256=sha256(path.read_bytes()).hexdigest()))
        for row in parse_csv(path.read_text()):
            if row.format_id != format_id or row.identity in seen:
                continue
            seen.add(row.identity)
            for token in row.opponent_team:
                try:
                    counts[_resolve(catalog, token)] += 1
                except ValueError:
                    excluded.append(token)
    for _, row, scope in public_rows():
        if scope != format_id or row['source'] != 'GO Battle Log':
            continue
        for token in row['pokemon'].replace('+', '/').split('/'):
            try:
                # Only presence is used. Overlapping aggregates are not summed
                # into a fabricated number of battles or a usage percentage.
                counts[_resolve(catalog, token)] += 1
            except ValueError:
                excluded.append(token)
    from .verified_meta import PUBLIC
    sources.append(dict(path=str(PUBLIC.relative_to(ROOT)), sha256=sha256(PUBLIC.read_bytes()).hexdigest()))
    return counts, sources, sorted(set(excluded))


def annotate_search_evidence(catalog, rows, *, ruleset, scenarios, weighted_audit=None, comparison_rows=()):
    """Attach every tested alternative for each finalist's exact member species."""
    alternatives = defaultdict(dict)
    for row in (*rows, *comparison_rows):
        for slot, build in enumerate(row['team']):
            identity = digest(build)
            item = alternatives[build['species_id']].setdefault(identity, dict(build=build, contexts=[]))
            item['contexts'].append(dict(team_id=row['team_id'], slot=slot,
                                         policy=row['best_tested_policy'],
                                         battery_utility_bounds=row['battery_utility_bounds']))
    for builds in alternatives.values():
        for item in builds.values():
            bounds = [c['battery_utility_bounds'] for c in item['contexts']]
            item['best_tested_team_utility_bounds'] = max(bounds)
            item['worst_tested_team_utility_bounds'] = min(bounds)
    for row in rows:
        row['member_moveset_evidence'] = [dict(
            slot=slot, species_id=build['species_id'], selected_build=build,
            evaluated_alternatives=[alternatives[build['species_id']][key]
                                    for key in sorted(alternatives[build['species_id']])],
            interpretation='Complete-team contextual scores, not individual move scores or causal contributions; untested equipment remains unknown.')
            for slot, build in enumerate(row['team'])]
    # The rankings pin supports ordinary GL only. Never reuse it to label
    # another format's species off-meta.
    definition = dict(rankings_top_n=TOP_N, maximum_verified_usage_signals=0,
                      minimum_battery_utility_lower_bound=VIABLE_LOWER_BOUND,
                      rank_scope='exact speciesId in pinned ordinary GL overall rankings',
                      usage_scope='exact great rows; owner sightings plus GO Battle Log presence signals; overlapping public aggregates not battle counts',
                      absence_meaning='absent from pinned samples, not measured population rarity',
                      ranking_source=dict(path=str(RANKINGS_PATH.relative_to(ROOT)),
                                          sha256=sha256(RANKINGS_PATH.read_bytes()).hexdigest(),
                                          download_date='2026-11-16'))
    section = dict(definition=definition, available=ruleset['ruleset_id']=='ordinary_great_1500_v1',
                   teams=[], main_leaderboard_unchanged=True)
    if not section['available']:
        section['reason'] = 'No format-matched pinned rankings; off-meta classification unverified'
        return section
    ranks = {sid: i for i, sid in enumerate(load_rankings(), 1)}
    counts, sources, excluded = _usage(catalog, 'great')
    if weighted_audit:
        for citation in weighted_audit['species_evidence']:
            counts.update(citation['species_ids'])
        sources.extend(weighted_audit['sources'])
        definition['usage_scope'] = ('Exact open-GL owner observations and pinned public presence signals. '
                                     'Duplicate source signals do not estimate a usage rate.')
    section.update(usage_sources=sources, unresolved_usage_tokens=excluded)
    opponents = {sid: team for sid, team, *_ in scenarios}
    for row in rows:
        if row['battery_utility_bounds'][0] < VIABLE_LOWER_BOUND:
            continue
        members = []
        for slot, build in enumerate(row['team']):
            sid = build['species_id']
            if not off_meta_definition(ranks.get(sid), counts[sid]):
                continue
            wins = sorted({c['scenario_id'] for c in row['cells']
                           if c['own_policy']==row['best_tested_policy'] and c['result']['utility']==1})
            coverage = []
            for move in [build['fast_move'], *build['charged_moves']]:
                if catalog.moves[move].get('power', 0) <= 0:
                    continue
                targets = sorted({opponent.species_id for team in opponents.values() for opponent in team
                                  if type_effectiveness(catalog.moves[move]['type'], tuple(
                                      t for t in catalog.species[opponent.species_id]['types'] if t!='none')) > 1})
                if targets:
                    coverage.append(dict(move_id=move, super_effective_tested_species=targets))
            members.append(dict(slot=slot, species_id=sid, rank=ranks.get(sid),
                                verified_usage_count=counts[sid], build=build,
                                typing=catalog.species[sid]['types'],
                                team_winning_scenarios=wins, type_coverage=coverage,
                                interpretation='The complete team wins these tested scenarios with this equipment; this member contribution is not isolated. Typing coverage is diagnostic.'))
        if members:
            section['teams'].append(dict(team_id=row['team_id'], team=row['team'],
                                         policy=row['best_tested_policy'],
                                         battery_utility_bounds=row['battery_utility_bounds'],
                                         off_meta_members=members))
    return section
