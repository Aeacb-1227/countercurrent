"""Read saved team screens using only the Python standard library."""
import argparse
import json
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples/box'
PRESETS = {path.stem: path for path in (EXAMPLES / 'cups').glob('*.json')}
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
