"""Executable coverage ledger: catalog inventory is never a battle proof.

Every form/loadout is classified by the actual battle adapter for the chosen
ruleset. Optional short full-team trajectories exercise each modelable entry.
The finite feed remains distinct from an independently complete release history.
"""
import argparse
from collections import Counter
from dataclasses import replace
import json

from .catalog import Catalog, load_reference_cpm
from .experiment_cache import dependencies
from .experiments import Build, POLICIES, make_side, source_pool
from .rulesets import RULESETS, default_format_label, ruleset_preflight
from .season_overlay import SEASONS
from research_engine.ordinary_team_battle import run_battle


def audit_battle_coverage(catalog, *, ruleset_id='ordinary_great_1500_v1', exercise_entries=False):
    label = default_format_label(ruleset_id)
    rules = ruleset_preflight(dict(format_id=label, ruleset_id=ruleset_id), catalog=catalog)
    groups, census = source_pool(catalog, ruleset=rules)
    excluded = Counter()
    gaps = []
    for row in census:
        for reason, count in row['exceptions'].items():
            excluded[reason] += count
            expected = (reason in {'source_unreleased_under_selected_eligibility',
                'mega_not_allowed_by_ruleset', 'outside_little_evolution_rules', 'outside_cup_type_restriction'}
                or reason.startswith('No valid CP-cap'))
            if not expected:
                gaps.append(dict(species_id=row['species_id'], reason=reason, loadouts=count))
    entered = []
    if exercise_entries:
        # Deterministic ordinary partners, selected for compatibility rather
        # than competitive strength. These are explicitly software fixtures.
        if ruleset_id == 'mountain_great_1500_v1':
            probes = [('swinub', 'POWDER_SNOW', 'BODY_SLAM'), ('geodude', 'ROCK_THROW', 'DIG'),
                      ('skarmory', 'AIR_SLASH', 'BRAVE_BIRD'), ('drilbur', 'MUD_SLAP', 'ROCK_TOMB')]
        else:
            probes = [('bulbasaur','VINE_WHIP','SEED_BOMB'),('weedle','BUG_BITE','STRUGGLE'),
                      ('caterpie','BUG_BITE','STRUGGLE'),('wurmple','BUG_BITE','STRUGGLE')]
        by_form = {}
        for choices in groups.values():
            for build in choices:
                by_form.setdefault(build.species_id, build)
        cpms = load_reference_cpm()
        for sid, build in sorted(by_form.items()):
            partners = [Build(s, f, (m,)) for s, f, m in probes
                        if s in catalog.species and catalog.species[s]['dex'] != catalog.species[sid]['dex']]
            team = (build, *partners[:2])
            a = make_side(catalog, team, cpms, ruleset=rules)
            # Start at 100 energy to exercise a charged action as well as fast
            # resolution. The fixture is not a fresh-game strategy forecast.
            lead = a.current
            a = a.replace_member(replace(lead, combatant=replace(lead.combatant, energy=100)))
            b = make_side(catalog, tuple(partners[:3]), cpms, ruleset=rules)
            trace = run_battle(a, b, POLICIES['protect_cheap'], POLICIES['protect_cheap'],
                               max_turns=12, chance_seed=0)
            entered.append(dict(species_id=sid, turns=trace.turns, reason=trace.reason,
                                events=len(trace.events), equipment=build.json()))
    return dict(schema_version=1, ruleset_id=ruleset_id, dependencies=dependencies(catalog),
        battle_catalog_supplement=catalog.raw.get('battle_catalog'),
        **({"season_overlay": catalog.raw["season_overlay"]} if "season_overlay" in catalog.raw else {}),
        inventory_forms=len(catalog.species), released_inventory_forms=sum(p['released'] for p in catalog.species.values()),
        modelable_forms=sum(r['modelable_loadouts'] > 0 for r in census),
        modelable_equipment_profiles=sum(r['modelable_loadouts'] for r in census),
        exception_equipment_counts=dict(excluded), model_gaps=gaps,
        all_catalog_forms_classified=len(census)==len(catalog.species),
        no_unexpected_model_exclusions=not gaps,
        complete_independent_historical_obtainability_verified=False,
        all_ivs_teams_and_strategies_exhausted=False,
        entry_trajectory_checks=entered, census=census)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ruleset-id',choices=RULESETS,default='ordinary_great_1500_v1')
    parser.add_argument('--exercise-entries',action='store_true')
    parser.add_argument('--require-no-model-gaps',action='store_true')
    parser.add_argument("--season", choices=SEASONS, help="Apply a reviewed season data overlay")
    args=parser.parse_args()
    report=audit_battle_coverage(Catalog.pinned(season=args.season),ruleset_id=args.ruleset_id,
                                exercise_entries=args.exercise_entries)
    print(json.dumps(report,sort_keys=True,indent=2))
    if args.require_no_model_gaps and not report['no_unexpected_model_exclusions']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
