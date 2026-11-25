"""Separate zero-investment search over explicitly supplied ready specimens."""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path

from .catalog import Catalog, battle_stats, load_reference_cpm
from .experiment_cache import ExperimentCache, digest
from .experiments import (check_cancelled, experiment_request, modeled_member,
                          modeled_stats, obj, parse_build, parse_team, text_id)
from .team_roster_overlay import validate_roster
from .rulesets import is_mega_form, ruleset_preflight
from research_engine.battle_state_core import SpecialMechanicRequired


def ready_specimen_pool(catalog, roster_data, *, cancelled=None, ruleset=None):
    """Use only confirmed equipment and exactly reproducible current stat profiles.

    Missing effective level may be uniquely derived from supplied CP/IVs under
    the pinned source. Ambiguous/conflicting observations remain diagnostics;
    no power-up, move acquisition, buddy boost or default IV is applied.
    """
    roster = validate_roster(catalog, roster_data)
    ruleset = ruleset or ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=catalog)
    if len(roster.specimens) > 5000:
        raise ValueError('Ready-collection search supports at most 5000 supplied specimens')
    cpms = load_reference_cpm()
    groups, matching, checks = defaultdict(set), defaultdict(list), []
    for specimen in roster.specimens:
        check_cancelled(cancelled)
        descriptor = {'specimen_id': specimen.specimen_id, 'species_id': specimen.species_id}
        missing = [name for name, absent in (
            ('build_ready_confirmation', specimen.build_ready is not True),
            ('confirmed_move_evidence', specimen.move_evidence == 'unknown'),
            ('fast_move', specimen.fast_move is None), ('charged_moves', not specimen.charged_moves),
            ('ivs', specimen.ivs is None), ('cp', specimen.cp is None)) if absent]
        if missing:
            checks.append({**descriptor, 'status': 'missing_confirmed_inputs', 'missing': missing})
            continue
        source = catalog.species.get(specimen.species_id)
        if source is None:
            checks.append({**descriptor, 'status': 'unknown_exact_source_form'})
            continue
        scales_in_battle = ruleset['mega_allowed'] and is_mega_form(source)
        if ruleset['cp_cap'] is not None and specimen.cp > ruleset['cp_cap'] and not scales_in_battle:
            checks.append({**descriptor, 'status': f"outside_{ruleset['cp_cap']}_cp_cap", 'supplied_cp': specimen.cp})
            continue
        if specimen.level is not None and specimen.level > ruleset['maximum_level']:
            checks.append({**descriptor, 'status': 'unsupported_effective_level', 'supplied_level': specimen.level})
            continue
        possible = ([float(specimen.level)] if specimen.level is not None else
                    [half / 2 for half in range(2, int(ruleset['maximum_level'] * 2) + 1)
                     if half / 2 >= source.get('levelFloor', 1) and
                     battle_stats(source, specimen.ivs, half / 2, cpms).cp == specimen.cp])
        possible = [level for level in possible if level >= source.get('levelFloor', 1) and
                    battle_stats(source, specimen.ivs, level, cpms).cp == specimen.cp]
        if not possible:
            checks.append({**descriptor, 'status': 'cp_ivs_level_source_conflict', 'supplied_cp': specimen.cp,
                           'supplied_level': specimen.level})
            continue
        if len(possible) != 1:
            checks.append({**descriptor, 'status': 'ambiguous_effective_level', 'possible_levels': possible})
            continue
        try:
            build = parse_build(catalog, {'species_id': specimen.species_id, 'fast_move': specimen.fast_move,
                'charged_moves': list(specimen.charged_moves), 'ivs': list(specimen.ivs), 'level': possible[0]})
            modeled_member(catalog, build, cpms, ruleset=ruleset)
        except (ValueError, SpecialMechanicRequired) as exc:
            checks.append({**descriptor, 'status': 'source_or_adapter_conflict', 'reason': str(exc)})
            continue
        groups[source.get('dex', specimen.species_id)].add(build)
        matching[build].append(specimen.specimen_id)
        checks.append({**descriptor, 'status': 'eligible_supplied_ready_profile', 'build': build.json(),
                       'supplied_cp': specimen.cp, 'effective_level': possible[0],
                       'level_basis': 'supplied' if specimen.level is not None else 'uniquely_derived_from_supplied_cp_ivs_under_pinned_source',
                       'move_evidence': specimen.move_evidence, 'source_ref': specimen.source_ref,
                       'current_live_eligibility_verified': False})
    return {dex: sorted(values, key=lambda b: digest(b.json())) for dex, values in groups.items()}, dict(matching), checks


def _pool_constraints(catalog, experiment, groups):
    allowed_fields = {'mode', 'format_id', 'cp_cap', 'ruleset_id', 'eligibility_mode', 'charge_strategy_mode', 'anchors', 'candidate_species',
                      'max_candidates', 'search_seed', 'scenarios', 'own_policies',
                      'opponent_policies', 'seeds', 'max_turns', 'max_battles', 'sampling'}
    obj(experiment, allowed_fields, {'mode', 'format_id', 'scenarios'})
    if experiment['mode'] != 'search':
        raise ValueError('Ready-collection search requires mode search with a complete explicit opponent battery')
    effective = deepcopy(experiment)
    species = effective.get('candidate_species')
    if species is not None and (type(species) is not list or not species or
            any(type(s) is not str or s not in catalog.species for s in species) or len(set(species)) != len(species)):
        raise ValueError('candidate_species must contain distinct exact source forms')
    selected = {dex: [b for b in builds if species is None or b.species_id in species]
                for dex, builds in groups.items()}
    anchors = effective.get('anchors', [])
    if type(anchors) is not list or len(anchors) > 3:
        raise ValueError('anchors must contain at most three source members')
    seen = set()
    for anchor in anchors:
        obj(anchor, {'species_id', 'fast_move', 'charged_moves', 'ivs', 'level', 'slot', 'lock_moves'}, {'species_id'})
        sid = text_id(anchor['species_id'])
        if sid not in catalog.species or sid in seen:
            raise ValueError('Anchors require distinct exact source forms')
        seen.add(sid)
        dex = catalog.species[sid].get('dex', sid)
        locked = anchor.get('lock_moves', False)
        if type(locked) is not bool:
            raise ValueError('lock_moves must be an explicit boolean')
        if 'ivs' in anchor or 'level' in anchor or locked:
            parsed = parse_build(catalog, {k: v for k, v in anchor.items() if k not in {'slot', 'lock_moves'}})
            options = [b for b in selected.get(dex, []) if b.species_id == sid and
                       b.fast_move == parsed.fast_move and b.charged_moves == parsed.charged_moves and
                       ('ivs' not in anchor or b.ivs == parsed.ivs) and
                       ('level' not in anchor or b.level == parsed.level)]
        else:
            charges = anchor.get('charged_moves', [])
            if (type(charges) is not list or len(charges) > 2 or
                    any(type(mid) is not str for mid in charges) or len(set(charges)) != len(charges)):
                raise ValueError('Anchored charged moves must be up to two distinct exact IDs')
            if 'fast_move' in anchor:
                text_id(anchor['fast_move'])
            options = [b for b in selected.get(dex, []) if b.species_id == sid and
                       ('fast_move' not in anchor or b.fast_move == anchor['fast_move']) and
                       set(charges) <= set(b.charged_moves)]
        if not options:
            raise ValueError('Anchor has no matching supplied ready specimen: ' + sid)
        selected[dex] = options
    selected = {dex: values for dex, values in selected.items() if values}
    ids = sorted({b.species_id for values in selected.values() for b in values})
    if not ids:
        raise ValueError('No fully supplied, source-compatible ready stat/equipment profiles are available')
    effective['candidate_species'] = ids
    effective['anchors'] = deepcopy(anchors)
    effective['candidate_builds'] = [b.json() for values in selected.values() for b in values]
    census = []
    for sid in ids:
        n = sum(b.species_id == sid for values in selected.values() for b in values)
        census.append({'species_id': sid, 'source_loadouts': n, 'modelable_loadouts': n, 'exceptions': {},
                       'source_released_flag': catalog.species[sid].get('released'),
                       'census_basis': 'deduplicated_supplied_ready_stat_and_equipment_profiles_only'})
    return effective, (selected, census)


def search_ready_collection(catalog, request, roster_data, *, cache=None, progress=None, cancelled=None):
    """Search within actual supplied profiles, rather than filtering global finalists."""
    catalog = Catalog.snapshot(catalog)
    request, roster_data = deepcopy(request), deepcopy(roster_data)
    obj(request, {'schema_version', 'experiment'}, {'schema_version', 'experiment'})
    if type(request['schema_version']) is not int or request['schema_version'] != 1:
        raise ValueError('Ready-collection request schema_version must be 1')
    ruleset = ruleset_preflight(request['experiment'], catalog=catalog)
    groups, matching, checks = ready_specimen_pool(catalog, roster_data, cancelled=cancelled, ruleset=ruleset)
    effective, pool = _pool_constraints(catalog, request['experiment'], groups)
    report = experiment_request(catalog, effective, cache=cache, progress=progress, cancelled=cancelled)
    cpms = load_reference_cpm()
    for row in report['results']:
        team = parse_team(catalog, row['team'])
        if any(build not in matching for build in team):
            raise RuntimeError('Ready-collection engine escaped the supplied stat/equipment pool')
        row['supplied_ready_specimens_by_slot'] = [matching[build] for build in team]
        row['modeled_cp_by_slot'] = [modeled_stats(catalog.species[b.species_id], b, cpms, ruleset).cp for b in team]
    report['collection_scope'] = {'mode': 'explicit_supplied_ready_specimens_only',
        'source_pool_basis': 'actual_equipped_moves_ivs_current_cp_and_effective_level',
        'candidate_species': effective['candidate_species'],
        'supplied_specimens': len(checks), 'eligible_specimens': sum(row['status'] == 'eligible_supplied_ready_profile' for row in checks),
        'distinct_stat_equipment_profiles': sum(len(values) for values in pool[0].values()),
        'stat_and_equipment_powerups_or_changes_applied': False,
        'resources_spent': {}, 'future_build_cost_search_complete': False,
        'original_request': request, 'specimen_checks': checks,
        'global_discovery_modified': False, 'live_format_legality_verified': False,
        'note': 'Separate zero-investment query over supplied ready profiles; omissions are missing facts/conflicts, not species weakness or nonownership.'}
    report['limits'].extend(['Only explicitly supplied ready specimens are searched; global discovery remains independent.',
                            'Effective levels derived from CP/IVs are pinned-source calculations, not new raw ownership or observed game facts.',
                            'No power-up, additional move, TM, evolution, buddy activation or acquisition is proposed; future build/resource search remains open.'])
    return report


def summarize_ready_collection(catalog, report, *, top=5, holdout=None):
    from .run_search import summarize
    summary = summarize(catalog, report, top=top, holdout=holdout)
    scope = report['collection_scope']
    lines = ['\n## Supplied ready-specimen scope',
             f"Eligible supplied profiles: {scope['eligible_specimens']}/{scope['supplied_specimens']}; distinct constrained profiles: {scope['distinct_stat_equipment_profiles']}.",
             'Exact modeled effective levels, IVs and current equipment are retained; no investment is applied.']
    for row in report['results'][:top]:
        lines.append('Team ' + row['team_id'])
        for slot, (member, ids, cp) in enumerate(zip(row['team'], row['supplied_ready_specimens_by_slot'], row['modeled_cp_by_slot']), 1):
            lines.append(f"{slot}. {member['species_id']}: specimen IDs {', '.join(ids)}; effective level {member['level']}; IVs {member['ivs']}; CP {cp}")
    lines.append('Diagnostics (all supplied specimens retained in roster.json):')
    lines.extend('- ' + check['specimen_id'] + ': ' + check['status'] +
                 ('; missing ' + ', '.join(check['missing']) if 'missing' in check else '')
                 for check in scope['specimen_checks'] if check['status'] != 'eligible_supplied_ready_profile')
    return summary + '\n'.join(lines) + '\n'


def main(argv=None):
    import argparse
    import sqlite3
    import sys
    from .run_search import _read, _save
    from .today_log import _private_path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', required=True)
    parser.add_argument('--roster', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--db', default=str(Path.home() / '.cache/countercurrent/experiments.sqlite3'))
    parser.add_argument('--top', type=int, default=5)
    parser.add_argument('--holdout', help='Optional independent frozen later/scenario battery; no policy reselection')
    args = parser.parse_args(argv)
    try:
        from .experiments import count
        count(args.top, 1, 200, 'top')
        catalog = Catalog.pinned(); request = _read(args.request); roster = _read(args.roster)
        holdout_request = _read(args.holdout) if args.holdout else None
        obj(request, {'schema_version', 'experiment'}, {'schema_version', 'experiment'})
        if type(request['schema_version']) is not int or request['schema_version'] != 1:
            raise ValueError('Ready-collection request schema_version must be 1')
        groups, _, _ = ready_specimen_pool(catalog, roster)
        _pool_constraints(catalog, request['experiment'], groups)
        directory = _private_path(Path(args.output_dir) / 'request.json').parent
        directory.mkdir(parents=True, mode=0o700, exist_ok=False)
        render = lambda value: json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n'
        _save(directory, 'request.json', render(request)); _save(directory, 'roster.json', render(roster))
        if holdout_request is not None:
            _save(directory, 'holdout-request.json', render(holdout_request))
        _save(directory, 'manifest.json', render({'schema_version': 1, 'state': 'prepared'}))
        with ExperimentCache(args.db) as cache:
            result = search_ready_collection(catalog, request, roster, cache=cache)
        _save(directory, 'report.json', render(result))
        summary = summarize_ready_collection(catalog, result, top=args.top)
        _save(directory, 'summary.md', summary)
        _save(directory, 'manifest.json', render({'schema_version': 1, 'state': 'discovery_complete',
            'dependencies': result['dependencies'], 'report_file': 'report.json', 'summary_file': 'summary.md'}))
        if holdout_request is not None:
            from .validation import evaluate_frozen
            with ExperimentCache(args.db) as cache:
                held = evaluate_frozen(catalog, result, holdout_request, cache=cache)
            _save(directory, 'holdout.json', render(held))
            summary = summarize_ready_collection(catalog, result, top=args.top, holdout=held)
            _save(directory, 'summary.md', summary)
        _save(directory, 'manifest.json', render({'schema_version': 1, 'state': 'complete',
            'dependencies': result['dependencies'], 'report_file': 'report.json', 'summary_file': 'summary.md',
            'holdout_file': 'holdout.json' if holdout_request is not None else None,
            'collection_scope': result['collection_scope']['mode']}))
        print(summary)
        return 0
    except sqlite3.Error as exc:
        print('Cache storage error: ' + str(exc) + '; use a fresh --db and new output directory.', file=sys.stderr)
        return 1
    except (ValueError, TypeError, KeyError, OSError, RuntimeError) as exc:
        print('Ready-collection search failed: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
