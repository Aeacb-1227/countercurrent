"""Read saved team screens using only the Python standard library."""
import argparse
import json
import shlex
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples/box'
PRESETS = {path.stem: path for path in (EXAMPLES / 'cups').glob('*.json')}
FORMATS = {
    'little': 'ordinary_little_500_v1',
    'great': 'ordinary_great_1500_v1', 'great-mega': 'mega_great_1500_v1',
    'ultra': 'ordinary_ultra_2500_v1', 'ultra-mega': 'mega_ultra_2500_v1',
    'master': 'ordinary_master_uncapped_v1', 'master-mega': 'mega_master_uncapped_v1',
}
SCREEN_NAMES = [*FORMATS, *sorted(PRESETS.keys() - FORMATS.keys())]
FIELDS = ('wins', 'ties', 'lead_losses', 'recovery_wins', 'opening_knockouts', 'opening_recoveries')


def index_orders(pool, rows):
    """Store counts by ordered build indices, preserving the original rank order."""
    return {','.join(str(pool.index(build)) for build in row['team']):
            [row[field] for field in FIELDS] for row in rows}


def saved_rows(report):
    index = report.get('order_index')
    if index is None:
        return report['baseline']
    if report['index_fields'] != list(FIELDS) or len(index) != report['baseline_orders']:
        raise ValueError('Incomplete or incompatible order index')
    pool, total = report['box'], report['weight']
    rows = []
    for key, counts in index.items():
        ids = [int(n) for n in key.split(',')]
        if len(ids) != 3 or len(set(ids)) != 3 or min(ids) < 0 or max(ids) >= len(pool):
            raise ValueError('Invalid build indices')
        row = dict(zip(FIELDS, counts, strict=True))
        losses = row['lead_losses']
        row.update(team=[pool[n] for n in ids], losses=total-row['wins']-row['ties'],
                   recovery_rate=row['recovery_wins']/losses if losses else None,
                   score=(row['wins'] + row['ties']/2)/total)
        rows.append(row)
    return rows


def query(report, *, lead=None, core=(), ranking='best', minimum=1, top=1):
    rows = saved_rows(report)
    matches = []
    for row in rows:
        ids = [b['species_id'] for b in row['team']]
        if (lead and ids[0] != lead) or not set(core).issubset(ids):
            continue
        matches.append(row)
    matches.sort(key=lambda r: (-r['score'], -r['recovery_wins'], -r['opening_recoveries']))
    if ranking == 'recovery':
        matches = [r for r in matches if r['lead_losses'] >= minimum]
        matches.sort(key=lambda r: (-r['recovery_rate'], -r['recovery_wins']))
    elif ranking in ('safe-swap', 'closer'):
        slot = 1 if ranking == 'safe-swap' else 2
        groups = {}
        for row in matches:
            groups.setdefault(row['team'][slot]['species_id'], []).append(row)
        matches = [dict(species_id=sid, orders=len(group), best=group[0],
                        mean_score=sum(r['score'] for r in group)/len(group))
                   for sid, group in groups.items()]
        matches.sort(key=lambda r: (-r['mean_score'], -r['orders']))
    return dict(format=report['format'], cup=report['cup'], mode=report['mode'],
                panel_key=report['panel_key'], ranking=ranking, saved_orders=len(rows),
                complete=len(rows) == report['baseline_orders'], matches=len(matches),
                results=matches[:top])


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name', nargs='?', help='Saved league or cup name')
    parser.add_argument('--report', type=Path)
    parser.add_argument('--mode', choices=('box', 'meta'))
    parser.add_argument('--lead')
    parser.add_argument('--core', nargs='+', default=[])
    parser.add_argument('--rank', choices=('best', 'safe-swap', 'closer', 'recovery'), default='best')
    parser.add_argument('--min-losses', type=int, default=1)
    parser.add_argument('--top', type=int)
    args = parser.parse_args(argv)
    if bool(args.report) == bool(args.name):
        parser.error('Choose a saved name or --report')
    if args.min_losses < 1 or (args.top is not None and args.top < 1):
        parser.error('Counts must be positive')
    path = args.report
    if args.name:
        if not args.name.replace('-', '').isalnum():
            parser.error('Invalid saved name')
        path = EXAMPLES / ('meta' if args.mode == 'meta' else 'baselines') / (args.name + '.json')
    try:
        report = json.loads(path.read_text())
        if args.mode and args.mode != report['mode']:
            raise ValueError('Report mode mismatch')
        if args.name and (report['cup'] or report['format'], report['mode']) != (args.name, args.mode or 'box'):
            raise ValueError('Unexpected report format or mode')
        result = query(report, lead=args.lead, core=args.core, ranking=args.rank,
                       minimum=args.min_losses, top=args.top or (1 if args.rank == 'best' else 5))
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, ZeroDivisionError) as exc:
        parser.error(f'Cannot query {path}: {exc}')


def inventory():
    """Inspect the public baseline directories without importing the simulator."""
    folders = {'box': 'baselines', 'meta': 'meta'}
    registered = SCREEN_NAMES
    extras = {path.stem for folder in folders.values()
              for path in (EXAMPLES / folder).glob('*.json')} - set(registered)
    for name in [*registered, *sorted(extras)]:
        for mode, folder in folders.items():
            path = EXAMPLES / folder / (name + '.json')
            if name in extras and not path.exists():
                continue
            relative = f'examples/box/{folder}/{path.name}'
            command = shlex.join(['python', '-m', 'countercurrent.box', name, '--mode', mode,
                                  '--output', relative]) if name in registered else None
            item = dict(name=name, mode=mode, path=relative, regenerate=command)
            try:
                report = json.loads(path.read_text())
                if (report['cup'] or report['format'], report['mode']) != (name, mode):
                    raise ValueError('Report identity mismatch')
                result = query(report)
                best = result['results'][0]
                team = [build['species_id'] for build in best['team']]
                if len(team) != 3 or not all(isinstance(s, str) for s in team):
                    raise ValueError('Expected three species IDs')
                if not 0 <= best['score'] <= 1:
                    raise ValueError('Expected a score between zero and one')
                item.update(status='saved' if result['complete'] else 'shortlist',
                            team=team, score=best['score'], orders=result['saved_orders'])
            except FileNotFoundError:
                item.update(status='missing')
            except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, ZeroDivisionError) as exc:
                item.update(status='invalid', error=str(exc))
            yield item


def status(argv):
    parser = argparse.ArgumentParser(description='List saved teams and commands to refresh public reports.')
    parser.add_argument('--json', action='store_true', help='Emit a machine-readable array')
    args = parser.parse_args(argv)
    items = list(inventory())
    if args.json:
        print(json.dumps(items, indent=2, allow_nan=False))
        return
    print('FORMAT       MODE   SCORE    TOP TEAM (lead / second / third)')
    for item in items:
        label = f"{item['name']:<12} {item['mode']:<5}"
        if 'team' in item:
            note = ' (shortlist only)' if item['status'] == 'shortlist' else ''
            print(f"{label} {item['score']:7.2%}   {' / '.join(item['team'])}{note}")
        else:
            print(f"{label} {item['status']} {item.get('error', '')}".rstrip())
        print('  ' + (item['regenerate'] or 'Custom report, no registered preset'))


COMMANDS = {'query': main, 'status': status, 'summary': status}
