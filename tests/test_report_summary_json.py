"""Pytest coverage of both offline entry points and the shared digest schema."""
import json
import os
import subprocess
import sys

from countercurrent import cli, report_summary as digest

ROOT = digest.EXAMPLES.parent
SNAPSHOTS = digest.BATTLES.parent


def inputs():
    return (digest._read(digest.BASELINES / 'great.json'),
            digest._read(digest.BATTLES), digest._read(digest.TRADES))


def test_cli_snapshots_and_render_roundtrip():
    data = cli.run(['report-summary'])
    saved = (SNAPSHOTS / 'digest.json').read_bytes()
    assert data == json.loads(saved)
    assert digest.render_json(data).encode() == saved
    # The published Markdown fixture predates the three Season 29 cup presets.
    legacy = json.loads(saved)
    legacy['baselines'] = [b for b in legacy['baselines']
                           if b['cup'] not in {'championship', 'fighting', 'jungle'}]
    assert digest.render_markdown(legacy).encode() == (SNAPSHOTS / 'digest.md').read_bytes()
    assert data['schema_version'] == 1
    assert {b['format'] for b in data['baselines']} == set(digest.FORMATS)
    assert {b['cup'] for b in data['baselines'] if b['cup']} == set(digest.box_query.PRESETS)
    for row in data['baselines']:
        assert len(row['team']) == 3
        assert row['wins'] + row['losses'] + row['ties'] == row['weight']
        assert row['score'] == (row['wins'] + row['ties']/2)/row['weight']


def test_no_simulator_network_database_or_subprocess_in_saved_cli():
    code = """
import runpy, sys
def deny(event, args):
    if event in ('socket.connect', 'sqlite3.connect', 'subprocess.Popen'):
        raise AssertionError(event)
sys.addaudithook(deny)
sys.argv = ['cli', 'report-summary', '--json']
runpy.run_module('countercurrent.cli', run_name='__main__')
assert not any(name.startswith('research_engine') for name in sys.modules)
assert not {'sqlite3', 'countercurrent.catalog', 'countercurrent.experiments',
            'countercurrent.box', 'countercurrent.trade_list', 'countercurrent.battle_log'} & sys.modules.keys()
"""
    out = subprocess.check_output([sys.executable, '-B', '-c', code], cwd=ROOT)
    assert out == (SNAPSHOTS / 'digest.json').read_bytes()


def test_renderers_stable_across_entry_points_and_hash_seeds():
    for module, prefix, seed in [('countercurrent.cli', ['report-summary'], '19'),
                                 ('countercurrent.report_summary', [], '73')]:
        for fmt in ('json', 'markdown'):
            result = subprocess.check_output(
                [sys.executable, '-B', '-m', module, *prefix, '--format', fmt],
                env=dict(os.environ, PYTHONHASHSEED=seed), cwd=ROOT)
            snapshot = (SNAPSHOTS / 'digest.json').read_bytes()
            expected = snapshot if fmt == 'json' else digest.render_markdown(json.loads(snapshot)).encode()
            assert result == expected


def test_custom_inputs_and_fresh_output(tmp_path, capsys):
    import pytest

    base, stats, trades = inputs()
    stats['sample'] = trades['sample'] = False
    paths = [tmp_path / f'{i}.json' for i in range(3)]
    for path, value in zip(paths, [base, stats, trades]):
        path.write_text(json.dumps(value), encoding='utf-8-sig')
    args = ['--baseline', str(paths[0]), '--battle-summary', str(paths[1]),
            '--trade-list', str(paths[2]), '--top', '1', '--json']
    out = tmp_path / 'result.json'
    digest.main([*args, '-o', str(out)])
    assert not capsys.readouterr().out
    assert out.stat().st_mode & 0o077 == 0
    expected = digest.build_summary([base], stats, trades, top=1)
    assert json.loads(out.read_bytes()) == expected
    assert expected == cli.run(['report-summary', *args])
    for target in [*paths, out]:
        before = target.read_bytes()
        with pytest.raises(SystemExit) as error:
            digest.main([*args, '-o', str(target)])
        assert error.value.code == 2
        assert target.read_bytes() == before


def test_projection_keeps_counts_and_omits_private_data():
    base, stats, trades = inputs()
    stats.update(sets=[dict(notes=['secret'], rating_after=2378)], own_teams=['secret'],
                 unresolved_opponent_names=['secret'], meta_export={'format': 'ultra'})
    stats['opponent_species'].append(dict(species='secret', battles=6))
    for row in trades['priorities']:
        for scan in row['copies']:
            scan['index'] = 'secret' + scan['index']
    summary = digest.build_summary([base], stats, trades, top=1)
    season = summary['season']
    assert season['format'] == 'ultra'
    assert season['unresolved_count'] == 1
    assert season['incomplete_opponent_battles'] == 2
    assert season['win_rate'] == 3/6
    assert season['opponent_species'][0]['share'] == 4/6
    assert season['opponent_leads'][0]['win_rate'] == 2/3
    for key in ('opponent_leads', 'opponent_species'):
        assert len(season[key]) == 1
    assert len(summary['trades']['priorities']) == 1
    assert len(summary['trades']['power_up_groups']) == 1
    for output in (digest.render_json(summary), digest.render_markdown(summary)):
        assert 'secret' not in output and '2378' not in output


def test_empty_season_and_no_open_priorities():
    base, stats, trades = inputs()
    stats.update(battles=0, wins=0, losses=0, ties=0, incomplete_opponent_battles=0,
                 sets=[], opponent_species=[], opponent_leads=[])
    trades.update(priorities=[], scan_count=0, review_scans=[])
    data = digest.build_summary([base], stats, trades)
    assert data['season']['win_rate'] is None
    assert data['season']['opponent_species'] == []
    assert data['trades']['priorities'] == data['trades']['power_up_groups'] == []


def test_ordering_and_saved_gain_semantics():
    base, stats, trades = inputs()
    cup = digest._read(digest.BASELINES / 'holiday.json')
    first = trades['priorities'][0]
    first['upgrades'][0]['gain_pp'] = None
    first['upgrades'][1]['gain_pp'] = 0
    before = digest.build_summary([cup, base], stats, trades)
    stats['opponent_leads'].reverse()
    stats['opponent_species'].reverse()
    after = digest.build_summary([base, cup], stats, trades)
    assert digest.render_json(before) == digest.render_json(after)
    gains = before['trades']['priorities'][0]['upgrades']
    assert gains[0]['gain_pp'] is None and gains[1]['gain_pp'] == 0
    assert 'GL first team, GL Mega unchanged' in digest.render_markdown(after)


def test_corrupt_json_input_rejected_before_writing(tmp_path, capsys):
    import pytest

    base, stats, trades = inputs()
    source = tmp_path / 'input.json'
    out = tmp_path / 'output.json'
    trades['priorities'][0]['upgrades'][0]['gain_pp'] = float('nan')
    for option, invalid in [('--baseline', dict(base, weight=False)),
                            ('--battle-summary', dict(stats, battles=987)),
                            ('--trade-list', trades)]:
        source.write_text(json.dumps(invalid))
        with pytest.raises(SystemExit) as exc:
            digest.main([option, str(source), '--json', '-o', str(out)])
        assert exc.value.code == 2 and not out.exists()
        assert 'Traceback' not in capsys.readouterr().err
