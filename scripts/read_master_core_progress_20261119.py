"""Read only fully scored native teams from the dated search cache.

An optional SQLite rowid ceiling reproduces a retained historical checkpoint.
This never assigns a score to an unfinished team and never changes the cache.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import dependencies,validate_battle_result
from countercurrent.experiments import parse_team
from countercurrent.today_log import _private_path
from scripts.run_master_core_beam_20261119 import Runner,advance,score_row,ranking_key


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',required=True,type=Path)
    p.add_argument('--db',required=True,type=Path)
    p.add_argument('--draws',type=int,choices=(150,600),required=True)
    p.add_argument('--max-rowid',type=int,default=2**63-1)
    p.add_argument('--output-dir',required=True,type=Path)
    a=p.parse_args()
    if a.max_rowid<1:p.error('max-rowid must be positive')
    output=_private_path(a.output_dir/'progress.json').parent
    output.mkdir(parents=True,exist_ok=False)
    c=Catalog.pinned();manifest=json.loads((a.source/'manifest.json').read_text())
    if manifest['dependencies']!=dependencies(c):raise ValueError('Source dependency mismatch')
    source='screen8.json' if a.draws==150 else 'stage_A150.json'
    rows=advance(json.loads((a.source/source).read_text()),2 if a.draws==150 else 1)
    sample=json.loads((a.source/'sample600.json').read_text())[:a.draws]
    freq=Counter(s['id'] for s in sample)
    opponents={sid:parse_team(c,team) for sid,team in json.loads((a.source/'opponents.json').read_text()).items()}
    runner=Runner.__new__(Runner);runner.deps=manifest['dependencies']
    complete=[]
    with sqlite3.connect(a.db.resolve().as_uri()+'?mode=ro',uri=True) as db:
        db.execute('BEGIN')
        retained=db.execute('select count(*) from experiments where rowid<=?',(a.max_rowid,)).fetchone()[0]
        for row in rows:
            cells={}
            for sid in freq:
                key=runner.key(row['team'],opponents[sid])
                record=db.execute('select payload,sha256 from experiments where key=? and rowid<=?',(key,a.max_rowid)).fetchone()
                if record is None:break
                payload,sha=record
                if hashlib.sha256(payload.encode()).hexdigest()!=sha:raise ValueError('Cache integrity mismatch')
                value=json.loads(payload);validate_battle_result(value,max_turns=900)
                if value['status']!='resolved':raise ValueError('Unresolved native cell')
                cells[sid]=value
            if len(cells)==len(freq):complete.append(score_row(row,cells,freq))
    complete.sort(key=ranking_key)
    summary=dict(status='checkpoint_only',draws=a.draws,fully_scored_configurations=len(complete),
                 entered_configurations=len(rows),retained_native_cells=retained,max_rowid=a.max_rowid)
    (output/'progress.json').write_text(json.dumps(dict(summary=summary,teams=complete),indent=2)+'\n')
    print('VERIFIED_CHECKPOINT '+json.dumps(summary),flush=True)
    for i,row in enumerate(complete[:10],1):
        print('CHECKPOINT_TEAM '+json.dumps(dict(rank=i,team=row['team'],W=row['strict_wins'],L=row['losses'],
              T=row['ties'],draws=a.draws,score=row['score'],estimated_bo3=row['estimated_bo3'])),flush=True)


if __name__=='__main__':main()
