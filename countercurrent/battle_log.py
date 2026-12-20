"""Summarize GBL shorthand logs and export weighted opponents for Box."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re

from .box_query import FORMATS
from .catalog import Catalog, load_reference_cpm
from .cup_config import name_variants, species_name_index
from .season_overlay import DAYDREAM_DESTINATIONS


RATING = re.compile(r'-(\d+)|rating\s*:\s*(\d+)', re.IGNORECASE)
SET_HEADER = re.compile(r'set\s+\d+\s*:?\s*(?:#.*)?', re.IGNORECASE)
RESULT_END = re.compile(r'(.+?)\s+([WLT])(?:\s+(\(.*\)|#.*))?')
RESULT_START = re.compile(r'([WLT])(?:\s*:\s*|\s+)(.+)')
UNKNOWN = {'', '?', '-', 'unknown', 'incomplete'}


@dataclass(frozen=True)
class Battle:
    result: str
    opponents: tuple[str | None, ...]
    team: tuple[str, ...] | None
    lead: str | None
    note: str | None = None


@dataclass(frozen=True)
class BattleSet:
    battles: tuple[Battle, ...]
    notes: tuple[str, ...]
    rating_after: int | None


def slots(value):
    return tuple(part.strip() for part in re.split(r'[,/]', value))


def parse_log(source, *, team=None, lead=None):
    """Read ordered opponent slots and explicit owner context from shorthand."""
    if team is not None and (len(team) != 3 or any(x.casefold() in UNKNOWN for x in team)):
        raise ValueError('Team requires three named members')
    sets, battles, notes = [], [], []

    def finish(rating=None):
        if battles or notes or rating is not None:
            sets.append(BattleSet(tuple(battles), tuple(notes), rating))
        battles.clear()
        notes.clear()

    for number, raw in enumerate(source.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if rating := RATING.fullmatch(line):
            finish(int(rating.group(1) or rating.group(2)))
            continue
        if SET_HEADER.fullmatch(line):
            # Carry a preamble forward to the first set.
            if battles:
                finish()
            continue
        key, separator, value = line.partition(':')
        if key.casefold() == 'team' and separator:
            new_team = slots(value)
            if len(new_team) == 1 and new_team[0].casefold() in UNKNOWN:
                new_team = None
            elif len(new_team) != 3 or any(x.casefold() in UNKNOWN for x in new_team):
                raise ValueError(f'Line {number}: Team requires three named members')
            if new_team != team:
                lead = None
            team = new_team
            continue
        if key.casefold() == 'lead' and separator:
            lead = value.strip()
            if lead.casefold() in UNKNOWN:
                lead = None
            continue

        if line.startswith(('#', '(')):
            notes.append(line)
            continue
        note = None
        if match := RESULT_END.fullmatch(line):
            lineup, result, note = match.groups()
        elif match := RESULT_START.fullmatch(line):
            result, lineup = match.groups()
            lineup, _, note = lineup.partition(' #')
        elif line in {'W', 'L', 'T'}:
            result, lineup = line, '?'
        else:
            notes.append(line)
            continue
        opponents = tuple(x if x.casefold() not in UNKNOWN else None for x in slots(lineup))
        if len(opponents) > 3:
            raise ValueError(f'Line {number}: expected at most three opponent slots')
        battles.append(Battle(result, opponents + (None,) * (3 - len(opponents)),
                              team, lead, note or None))
    finish()
    return tuple(sets)


class SpeciesNames:
    def __init__(self, catalog):
        self.ids = catalog.species
        self.index = defaultdict(set)
        for name, ids in species_name_index(catalog).items():
            self.index[self.key(name)].update(ids)
            if form := re.fullmatch(r'(.+) \((Mega(?: [XY])?|Primal|Shadow|Purified)\)', name):
                base, modifier = form.groups()
                self.index[self.key(f'{modifier} {base}')].update(ids)

    @staticmethod
    def key(name):
        return ' '.join(re.findall(r'[^\W_]+|[♂♀]', name.casefold()))

    def resolve(self, name):
        if name in self.ids:
            return name
        normalized = name.title()
        candidates = set()
        for variant in name_variants(normalized):
            candidates.update(self.index[self.key(variant)])
        if len(candidates) == 1:
            return next(iter(candidates))
        return None

    def label(self, name):
        return (self.resolve(name) or name) if name is not None else None


def rate(results):
    total = sum(results.values())
    return dict(battles=total, wins=results['W'], losses=results['L'], ties=results['T'],
                win_rate=results['W'] / total if total else None)


def summarize(sets, names):
    totals = Counter()
    groups = {key: defaultdict(Counter) for key in
              ('own_teams', 'own_leads', 'opponent_teams', 'opponent_leads', 'opponent_species')}
    set_rows = []
    unresolved = set()
    incomplete = 0
    for battle_set in sets:
        results = Counter(b.result for b in battle_set.battles)
        totals.update(results)
        set_rows.append(dict(**rate(results), rating_after=battle_set.rating_after,
                             notes=battle_set.notes,
                             battle_notes=[dict(battle=i, text=b.note)
                                           for i, b in enumerate(battle_set.battles, 1) if b.note]))
        for battle in battle_set.battles:
            opponents = tuple(map(names.label, battle.opponents))
            unresolved.update(label for label in opponents if label is not None and label not in names.ids)
            if battle.team:
                team = tuple(sorted(map(names.label, battle.team)))
                groups['own_teams'][team][battle.result] += 1
            if battle.lead:
                groups['own_leads'][names.label(battle.lead)][battle.result] += 1
            if all(opponents):
                groups['opponent_teams'][opponents][battle.result] += 1
            else:
                incomplete += 1
            if opponents[0]:
                groups['opponent_leads'][opponents[0]][battle.result] += 1
            for opponent in set(opponents) - {None}:
                groups['opponent_species'][opponent][battle.result] += 1

    report = dict(**rate(totals), sets=set_rows, incomplete_opponent_battles=incomplete,
                  unresolved_opponent_names=sorted(unresolved))
    for key, rows in groups.items():
        row_key = 'team' if key.endswith('teams') else 'species'
        report[key] = [dict({row_key: label}, **rate(results))
                       for label, results in sorted(rows.items(),
                                                    key=lambda item: (-sum(item[1].values()), item[0]))]
    for row in report['opponent_species']:
        row['frequency'] = row['battles'] / report['battles']
    return report


def export_meta(sets, names, catalog, fmt):
    """Build a Box panel weighted only by occurrences of complete legal trios."""
    from .box import reference_kits
    from .experiments import modeled_stats, parse_build, parse_team, team_json
    from .rulesets import require_format_forms, require_released, ruleset_preflight
    from research_engine.battle_state_core import SpecialMechanicRequired

    rules = ruleset_preflight(dict(format_id=fmt, ruleset_id=FORMATS[fmt]), catalog=catalog)
    kits = reference_kits(rules['league'])
    cpms = load_reference_cpm()
    builds = {}
    build_errors = {}
    fallback = set()

    def get_build(sid):
        if sid in build_errors:
            raise ValueError(build_errors[sid])
        if sid not in builds:
            try:
                require_released(catalog, [sid], rules['eligibility_mode'], context='Box export')
                require_format_forms(catalog, [sid], rules, context='Box export')
                kit = kits.get(sid)
                if kit:
                    try:
                        build = parse_build(catalog, kit)
                    except ValueError:
                        kit = None
                if not kit:
                    moves = catalog.move_sets(sid)
                    if not moves:
                        raise ValueError(f'No legal moveset for {sid}')
                    move_set = moves[0]
                    build = parse_build(catalog, dict(species_id=sid, fast_move=move_set.fast_move,
                                                      charged_moves=list(move_set.charged_moves)))
                    fallback.add(sid)
                modeled_stats(catalog.species[sid], build, cpms, rules)
                builds[sid] = build
            except (ValueError, SpecialMechanicRequired) as exc:
                build_errors[sid] = str(exc)
                raise ValueError(str(exc)) from exc
        return builds[sid]

    counts, skipped = Counter(), Counter()
    for battle_set in sets:
        for battle in battle_set.battles:
            if None in battle.opponents:
                skipped['incomplete opponent lineup'] += 1
                continue
            ids = tuple(map(names.resolve, battle.opponents))
            if None in ids:
                unknown = ', '.join(label for label, sid in zip(battle.opponents, ids) if sid is None)
                skipped[f'unresolved opponent: {unknown}'] += 1
                continue
            try:
                team = parse_team(catalog, [get_build(sid).json() for sid in ids])
            except ValueError as exc:
                skipped[str(exc)] += 1
                continue
            counts[team] += 1
    rows = [dict(team=team_json(team), weight=count) for team, count in counts.items()]
    exported_ids = {build.species_id for team in counts for build in team}
    return rows, dict(format=fmt, battles=sum(counts.values()), distinct_teams=len(rows),
                      excluded=dict(sorted(skipped.items())),
                      fallback_kits=sorted(fallback & exported_ids))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('--team', type=slots, help='Initial three named teammates, comma-separated')
    parser.add_argument('--lead', help='Initial known lead')
    parser.add_argument('--format', choices=FORMATS, help='Box format for the custom meta')
    parser.add_argument('--meta-out', type=Path)
    args = parser.parse_args(argv)
    if bool(args.meta_out) != bool(args.format):
        parser.error('--format and --meta-out must be supplied together')
    try:
        if args.meta_out and args.meta_out.resolve() == args.input.resolve():
            raise ValueError('Meta output must differ from the input log')
        sets = parse_log(args.input.read_text(encoding='utf-8-sig'), team=args.team, lead=args.lead)
        catalog = Catalog.pinned(season=DAYDREAM_DESTINATIONS)
        names = SpeciesNames(catalog)
        report = summarize(sets, names)
        if args.meta_out:
            rows, diagnostics = export_meta(sets, names, catalog, args.format)
            if not rows:
                raise ValueError(f"No Box-compatible opponent teams: {diagnostics['excluded']}")
            with args.meta_out.open('x', encoding='utf-8') as stream:
                json.dump(dict(format=args.format, teams=rows), stream, indent=2)
                stream.write('\n')
            report['meta_export'] = diagnostics
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
