"""Scope and blend observed opponent frequencies over an explicit team battery."""
from collections import Counter, defaultdict
from copy import deepcopy
import csv
from datetime import date
from hashlib import sha256
from io import StringIO
from math import isfinite
from pathlib import Path

from .engine_contract import normalize_request
from .experiments import obj, parse_scenarios, text_id
from .meta_opponent_log import canonical_token, parse_csv, unique
from .rulesets import ruleset_preflight


PUBLIC_SCOPES = {
    'mega_great_1500_v1': ('great', 'Mega'),
    'mega_ultra_2500_v1': ('ultra', 'Mega'),
    'mega_master_uncapped_v1': ('master', 'Mega'),
}
PUBLIC_SECTIONS = {
    'GO Battle Log': ('meta', 'count'),
    'BattleFlow': ('most_used', 'pct'),
}
PUBLIC_COLUMNS = frozenset({
    'source', 'league', 'cup', 'rating_floor', 'battles', 'window_start',
    'window_end', 'section', 'pokemon', 'value', 'value_kind',
})


def _day(value, field):
    if type(value) is not str:
        raise ValueError(field + ' must be an ISO date')
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError(field + ' must be an ISO date')
    return parsed


def _share(config, key, default):
    value = config.get(key, default)
    if type(value) not in (int, float) or not isfinite(value) or not 0 <= value < 1:
        raise ValueError(key + ' must be in [0, 1)')
    return value


def _text(base_dir, value):
    path = base_dir / text_id(value)
    raw = path.read_bytes()
    return raw.decode('utf-8-sig'), sha256(raw).hexdigest()


def _form_resolver(catalog, aliases):
    if type(aliases) is not dict:
        raise ValueError('form_aliases must map observed labels to exact source IDs')
    by_name = defaultdict(set)
    for sid, p in catalog.species.items():
        by_name[canonical_token(p['speciesName'])].add(sid)
    explicit = {}
    for name, sid in aliases.items():
        token = canonical_token(text_id(name))
        if type(sid) is not str or sid not in catalog.species or token in explicit:
            raise ValueError('Invalid or repeated form alias ' + name)
        if token in catalog.species and sid != token:
            raise ValueError('Form alias conflicts with exact source ID ' + token)
        explicit[token] = sid

    def resolve(name):
        token = canonical_token(name)
        if token in catalog.species:
            return token
        if token in explicit:
            return explicit[token]
        matches = by_name.get(token, ())
        return next(iter(matches)) if len(matches) == 1 else None
    return resolve


def _owner_component(base_dir, paths, resolve, catalog, scope, start, end, use_reported):
    records, inputs = [], []
    for path in paths:
        content, digest = _text(base_dir, path)
        records.extend(parse_csv(content))
        inputs.append({'path': path, 'sha256': digest})
    counts, exclusions, unknown = Counter(), Counter(), Counter()
    receipt_dated = 0
    format_id, league = scope
    for record in unique(records):
        if (record.format_id, record.league) != (format_id, league):
            exclusions['different_format_or_league'] += 1
            continue
        day = record.observed_date or (record.reported_date if use_reported else None)
        if day is None or not start <= day <= end or record.reported_date > end:
            exclusions['outside_window_or_unknown_date'] += 1
            continue
        ids = tuple(resolve(label) for label in record.opponent_team)
        if None in ids:
            exclusions['unresolved_form'] += 1
            unknown.update(label for label, sid in zip(record.opponent_team, ids) if sid is None)
            continue
        if len({catalog.species[sid].get('dex', sid) for sid in ids}) != 3:
            raise ValueError('Owner meta battle resolves to duplicate Pokédex species')
        counts[_line(ids)] += 1
        receipt_dated += record.observed_date is None
    return counts, {'inputs': inputs, 'complete_battles': sum(counts.values()),
                    'receipt_dated_battles': receipt_dated, 'exclusions': dict(exclusions),
                    'unresolved_labels': dict(unknown)}


def _public_component(base_dir, item, resolve, scope, as_of):
    fields = {'csv', 'source', 'rating_floor', 'window_start', 'window_end'}
    obj(item, fields | {'captured_on'}, fields)
    source = text_id(item['source'])
    if source not in PUBLIC_SECTIONS:
        raise ValueError('Unsupported public usage source ' + source)
    text_id(item['rating_floor'])
    begin = _day(item['window_start'], 'window_start')
    end = _day(item['window_end'], 'window_end')
    if begin > end:
        raise ValueError('Invalid public usage window')
    captured_on = _day(item.get('captured_on', item['window_end']), 'captured_on')
    if not begin <= captured_on <= as_of:
        raise ValueError('Public usage snapshot must be captured within the observation period and by as_of')
    content, digest = _text(base_dir, item['csv'])
    reader = csv.DictReader(StringIO(content))
    if not PUBLIC_COLUMNS.issubset(reader.fieldnames or ()):
        raise ValueError('Expected the public meta usage CSV schema')
    section, kind = PUBLIC_SECTIONS[source]
    counts, unresolved, samples = Counter(), [], set()
    seen = set()
    for row in reader:
        if (row['source'], row['league'], row['cup'], row['rating_floor'],
                row['window_start'], row['window_end'], row['section'], row['value_kind']) != (
                source, *scope, item['rating_floor'], begin.isoformat(), end.isoformat(), section, kind):
            continue
        samples.add(int(row['battles']))
        label = text_id(row['pokemon'])
        value = float(row['value'])
        if (not isfinite(value) or value < 0 or
                (kind == 'pct' and value > 100) or (kind == 'count' and not value.is_integer())):
            raise ValueError('Invalid public usage value for ' + label)
        sid = resolve(label)
        key = (sid, None) if sid is not None else (None, canonical_token(label))
        if key in seen:
            raise ValueError('Duplicate Pokémon in public usage slice ' + label)
        seen.add(key)
        if sid is not None:
            counts[sid] = value
        else:
            unresolved.append(label)
    if len(samples) != 1 or min(samples) < 1 or sum(counts.values()) <= 0:
        raise ValueError('No usable single public usage slice for ' + source)
    return counts, {**item, 'sha256': digest, 'battles_as_reported': next(iter(samples)),
                    'captured_on': captured_on.isoformat(), 'in_progress_at_capture': captured_on < end,
                    'resolved_forms': len(counts), 'unresolved_labels': sorted(unresolved)}


def _line(ids):
    return ids[0], *sorted(ids[1:])


def _normalized(values, description):
    total = sum(values.values())
    if total <= 0:
        raise ValueError('No scenario coverage for ' + description)
    return {key: value / total for key, value in values.items()}


def _appearance(lines, counts):
    return {line: sum(counts[sid] for sid in line) for line in lines}


def attach_meta_weights(catalog, request, config, *, base_dir=Path('.')):
    """Return a copy with frequency weights and an audit record. No team creation."""
    keys = {'schema_version', 'format_id', 'as_of', 'owner_from', 'owner_csvs',
            'include_receipt_dated_owner', 'public_slices', 'owner_share', 'prior_share',
            'form_aliases'}
    obj(config, keys, {'schema_version', 'format_id', 'as_of', 'public_slices'})
    if type(config['schema_version']) is not int or config['schema_version'] != 1:
        raise ValueError('Supported meta weight config schema_version is 1')
    effective = deepcopy(request)
    kind, native, _ = normalize_request(effective)
    experiment = native.get('experiment', native)
    if kind == 'guided' or 'scenarios' not in experiment:
        raise ValueError('Meta weights require an explicit opponent scenario battery')
    ruleset = ruleset_preflight(experiment, catalog=catalog)
    scope = PUBLIC_SCOPES.get(ruleset['ruleset_id'])
    if scope is None or config['format_id'] != experiment['format_id']:
        raise ValueError('Meta weights require a matching Mega league format and ruleset')
    as_of = _day(config['as_of'], 'as_of')
    start = _day(config.get('owner_from', config['as_of']), 'owner_from')
    if start > as_of:
        raise ValueError('owner_from cannot be after as_of')
    owner_paths = config.get('owner_csvs', [])
    slices = config['public_slices']
    use_reported = config.get('include_receipt_dated_owner', False)
    if type(owner_paths) is not list or type(slices) is not list or not slices or type(use_reported) is not bool:
        raise ValueError('Expected owner_csvs and nonempty public_slices arrays and a boolean date setting')
    owner_share = _share(config, 'owner_share', .25 if owner_paths else 0)
    prior_share = _share(config, 'prior_share', .15)
    public_share = 1 - owner_share - prior_share
    if prior_share <= 0 or public_share <= 0 or (owner_share and not owner_paths):
        raise ValueError('Retain positive prior and public shares and supply any weighted owner CSVs')

    resolve = _form_resolver(catalog, config.get('form_aliases', {}))
    parsed = parse_scenarios(catalog, experiment['scenarios'])
    prior = {sid: weight for sid, _, weight, _ in parsed}
    lines = defaultdict(list)
    for sid, team, _, _ in parsed:
        lines[_line(tuple(b.species_id for b in team))].append(sid)
    base = _normalized(prior, 'the declared prior')
    public, public_audit = Counter(), []
    for item in slices:
        counts, audit = _public_component(Path(base_dir), item, resolve, scope, as_of)
        if any(row['source'] == audit['source'] for row in public_audit):
            raise ValueError('Choose one public slice per source')
        appearance = _normalized(_appearance(lines, counts), audit['source'])
        public.update({line: mass / len(slices) for line, mass in appearance.items()})
        public_audit.append(audit)

    owner, owner_audit = Counter(), None
    if owner_paths:
        counts, owner_audit = _owner_component(Path(base_dir), owner_paths, resolve, catalog,
            (config['format_id'], scope[0]), start, as_of, use_reported)
        matched = sum(counts[line] for line in lines)
        total = owner_audit['complete_battles']
        owner_audit['matched_complete_battles'] = matched
        if owner_share and not total:
            raise ValueError('No scoped complete owner battles for meta weights')
        if owner_share:
            owner.update({line: counts[line] / total for line in lines})
            if matched < total:
                marginal = Counter()
                for line, n in counts.items():
                    marginal.update({sid: n for sid in line})
                appearance = _normalized(_appearance(lines, marginal), 'owner appearances')
                owner.update({line: mass * (total - matched) / total for line, mass in appearance.items()})

    weights = {}
    for line, ids in lines.items():
        line_prior = sum(prior[sid] for sid in ids)
        evidence = public_share * public[line] + owner_share * owner[line]
        weights.update({sid: prior_share * base[sid] + evidence * prior[sid] / line_prior for sid in ids})
    for row in experiment['scenarios']:
        row['weight'] = weights[row['id']]
    return effective, {
        'schema_version': 1, 'format_id': config['format_id'], 'as_of': as_of.isoformat(),
        'weight_basis': 'normalized_appearance_and_observed_team_counts_over_declared_scenario_support',
        'population_representative': False, 'owner_from': start.isoformat(),
        'include_receipt_dated_owner': use_reported, 'owner': owner_audit,
        'public': public_audit, 'distinct_lineups': len(lines),
        'shares': {'prior': prior_share, 'public': public_share, 'owner': owner_share},
        'scenario_weights': {sid: {'prior': base[sid], 'effective': weights[sid]} for sid in prior},
    }
