"""Audit completed native cells and render public-only core-search results."""
from pathlib import Path
import argparse
from collections import Counter
import csv
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache, dependencies, validate_battle_result
from scripts.run_master_core_beam_20261119 import Runner, ranking_key
from countercurrent.experiments import parse_team
from countercurrent.today_log import _private_path
from research_engine.battle_state_core import Move


def render(source,db,output):
    manifest=json.loads((source/'manifest.json').read_text())
    if manifest['status']!='completed':
        raise ValueError('Search has no completed final result')
    catalog=Catalog.pinned()
    if manifest['dependencies']!=dependencies(catalog):
        raise ValueError('Current source differs from the completed run')
    results=json.loads((source/'results.json').read_text())
    sample=json.loads((source/'sample600.json').read_text())
    sample_hash=hashlib.sha256(json.dumps([s['id'] for s in sample],separators=(',',':')).encode()).hexdigest()
    if sample_hash!=manifest['sample_sha256'] or len(sample)!=600:
        raise ValueError('Sample mismatch')
    opponents=json.loads((source/'opponents.json').read_text())
    freq=Counter(s['id'] for s in sample)
    by_scenario={s['id']:s for s in sample}
    teams=results['all_teams']
    candidate_forms=len({b['species_id'] for row in teams for b in row['team']})
    opponent_forms=len({b['species_id'] for team in opponents.values() for b in team})
    if len(teams)!=61 or len({tuple(r['trio']) for r in teams})!=61:
        raise ValueError('Final trio coverage mismatch')
    if teams!=sorted(teams,key=ranking_key) or results['top10']!=teams[:10]:
        raise ValueError('Leaderboard ordering mismatch')
    if len(results['by_core'])!=21:
        raise ValueError('Core coverage mismatch')
    for group in results['by_core']:
        if group['teams']!=[r for r in teams if set(group['core'])<=set(r['trio'])]:
            raise ValueError('Core alternatives mismatch')
    runner=Runner.__new__(Runner);runner.deps=manifest['dependencies']
    audited=0
    catch_draws={'a':0,'b':0}
    with ExperimentCache(db) as cache:
        for row in teams:
            if (sum(b['level']==51 for b in row['team'])!=1 or
                    any(b['level'] not in (50,51) or b['ivs']!=[15,15,15] or
                        len(b['charged_moves'])!=2 for b in row['team'])):
                raise ValueError('Final specimen reference mismatch')
            cells={}
            for sid in freq:
                value=cache.get(runner.key(row['team'],parse_team(catalog,opponents[sid])))
                if value is None:
                    raise ValueError('Missing final native cell: '+row['id']+'/'+sid)
                validate_battle_result(value,max_turns=900)
                if value['status']!='resolved':
                    raise ValueError('Unresolved final cell')
                cells[sid]=value;audited+=1
                if row is teams[0]:
                    for side in catch_draws:
                        if any(e.startswith(side+':tree_catch_attempt:') for e in value['events']):
                            catch_draws[side]+=freq[sid]
            wins=sum(freq[s] for s,v in cells.items() if v['winner']=='a')
            losses=sum(freq[s] for s,v in cells.items() if v['winner']=='b')
            ties=sum(freq[s] for s,v in cells.items() if v['winner'] is None)
            p=(wins+ties/2)/600
            if (wins,losses,ties)!=(row['strict_wins'],row['losses'],row['ties']) or p!=row['score']:
                raise ValueError('Summary differs from native cells')
            if abs(row['estimated_bo3']-(3*p*p-2*p*p*p))>1e-14:
                raise ValueError('Set estimate formula mismatch')
            if row['matchups']!=[dict(scenario_id=s,occurrences=freq[s],utility=v['utility'])
                                 for s,v in cells.items()]:
                raise ValueError('Matchup details differ from native cells')
    print('AUDIT_OK '+json.dumps(dict(teams=len(teams),native_final_cells=audited,
          scored_draws_per_team=600,sample_id_sha256=sample_hash)),flush=True)
    print('NATIVE_CATCH_AUDIT '+json.dumps(dict(best_team_draws_with_attempt=catch_draws,draws=600)),flush=True)
    def name(s):return catalog.species[s]['speciesName']
    def move(mid):return catalog.moves[mid]['name']
    def trio(row):return ' / '.join(name(b['species_id'])+(' [BB]' if b['level']==51 else '') for b in row['team'])
    def kit(b):
        extra=catalog.species[b['species_id']].get('extraChargedMoves',[]) if 'mega_level' in b else []
        return name(b['species_id'])+(' [BB]' if b['level']==51 else '')+': '+move(b['fast_move'])+' | '+' + '.join(move(m) for m in b['charged_moves'])+(' | automatic '+', '.join(move(m) for m in extra) if extra else '')
    def pct(x):return f'{100*x:.2f}%'
    def rationale(sid,fast,charged,ref):
        parts=[]
        if fast!=ref['fast_move']:
            new,old=(Move.from_gm(catalog.moves[mid]) for mid in (fast,ref['fast_move']))
            parts.append(f'{new.move_type.title()} fast damage; energy/turn {new.energy_gain}/{new.turns} versus {old.energy_gain}/{old.turns} on {move(ref["fast_move"])}')
        added=set(charged)-set(ref['charged_moves'])
        removed=set(ref['charged_moves'])-set(charged)
        def charge(mid):
            m=Move.from_gm(catalog.moves[mid]);stab=' STAB' if m.move_type in catalog.species[sid]['types'] else ' coverage'
            return f'{move(mid)} ({m.move_type.title()}{stab}, {m.energy_cost} energy)'
        if added:parts.append('Adds '+', '.join(charge(mid) for mid in sorted(added))+' instead of '+', '.join(charge(mid) for mid in sorted(removed)))
        return '; '.join(parts)
    csv_path=output/'MASTER_CORE_RESULTS_2026-11-19.csv'
    columns=['rank','lead','reserve_1','reserve_2','lead_kit','reserve_1_kit','reserve_2_kit',
             'strict_wins','losses','ties','draws','weighted_win_equivalent_rate','estimated_bo3_rate','bo3_at_least_60_percent','candidate_id']
    with csv_path.open('w',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=columns,lineterminator='\n');writer.writeheader()
        for i,row in enumerate(teams,1):
            writer.writerow(dict(rank=i,lead=name(row['team'][0]['species_id']),
                reserve_1=name(row['team'][1]['species_id']),reserve_2=name(row['team'][2]['species_id']),
                lead_kit=kit(row['team'][0]),reserve_1_kit=kit(row['team'][1]),reserve_2_kit=kit(row['team'][2]),
                strict_wins=row['strict_wins'],losses=row['losses'],ties=row['ties'],draws=600,
                weighted_win_equivalent_rate=row['score'],estimated_bo3_rate=row['estimated_bo3'],
                bo3_at_least_60_percent=row['estimated_bo3']>=.6,candidate_id=row['id']))
    text=['# Mega Master core results — 19 November 2026','',
          '**Completed bounded native search: 61 trios across 21 cores. These are best-tested configurations, not an exhaustive optimum or calibrated live win probabilities.**','',
          f'Every final team uses the identical fixed seed-0 600-draw sample (251 distinct opponent scenarios). Evaluated coverage: {candidate_forms} candidate forms and {opponent_forms} sampled opponent forms; other eligible forms remain unsearched. Repeated draws retain occurrence weight and reuse cells. All 15,311 final native cell payloads were independently reloaded, integrity/protocol checked and used to recompute the table.','',
          'Format: `mega_master_uncapped_v1`. Own `shield_tree_lookahead`; opponent `experienced`; chance seed 0; CMP ties a; shield-tree depth 1; charge horizon 8; cap 900; repository default shield-error hypotheses 5% on both sides. Hundo L50 reference builds with one L51 Best Buddy, marked **[BB]**. Source Super Max Mega extra moves and Mega Level 4 retained where applicable. **Reserve positions are not validated safe swap or closer roles: the stay switch policies still permit native outcome-tree catches and do not validate general pivot roles.**','',
          'Win rate below means weighted win-equivalent rate `(wins + ties/2)/600`; the exact W/L/T is included. Estimated best-of-three uses `3p²−2p³`, treating ties as half a win and assuming independent identical games. **✓ means this conditional BO3 estimate reaches 60%; it does not establish a live 60% set rate.**','',
          '## Top ten on all 600 draws','',
          '| Rank | Lead → reserve 1 → reserve 2 | W/L/T | Win-equivalent | Estimated BO3 | ≥60% BO3 |',
          '|---:|---|---:|---:|---:|:---:|']
    for i,row in enumerate(teams[:10],1):
        text.append(f"| {i} | {trio(row)} | {row['strict_wins']}/{row['losses']}/{row['ties']} | {pct(row['score'])} | {pct(row['estimated_bo3'])} | {'✓' if row['estimated_bo3']>=.6 else ''} |")
    text+=['','### Exact top-ten kits','']
    for i,row in enumerate(teams[:10],1):
        text.append(f"{i}. "+'; '.join(kit(b) for b in row['team']))
    rank={r['id']:i for i,r in enumerate(teams,1)}
    text+=['','## Alternatives for every tested core','',
           'Every listed third member was actually scored on the same 600 draws with its complete selected team kit. Numbers refer to full-trio rank in the companion CSV; that file contains all exact moves and tested lead orders.','',
           '| Core | Third-member alternatives, highest tested score first |','|---|---|']
    for group in results['by_core']:
        options=[]
        for row in group['teams']:
            third=next(s for s in row['trio'] if s not in group['core'])
            options.append(f"#{rank[row['id']]} {name(third)} ({pct(row['score'])}; BO3 {pct(row['estimated_bo3'])}{'; ✓' if row['estimated_bo3']>=.6 else ''})")
        text.append('| '+' + '.join(name(s) for s in group['core'])+' | '+'; '.join(options)+' |')
    text+=['','## Best tested team: heaviest losing opponent teams','',
           'Ordered source variants are grouped by the same unordered opponent trio. Loss weight is lost draw occurrences divided by 600; it is not a species counterfactual attribution.','',
           '| Opponent trio | Loss draws / total draws against that trio | Lost share of full sample |','|---|---:|---:|']
    worst={}
    for case in teams[0]['matchups']:
        key=tuple(sorted(by_scenario[case['scenario_id']]['species_ids']))
        bucket=worst.setdefault(key,[0,0]);bucket[1]+=case['occurrences']
        if case['utility']==0:bucket[0]+=case['occurrences']
    for ids,(loss,total) in sorted(worst.items(),key=lambda p:(-p[1][0],p[0]))[:10]:
        if loss:text.append('| '+' / '.join(name(s) for s in ids)+f' | {loss}/{total} | {pct(loss/600)} |')
    members=json.loads((ROOT/'data/meta/2026-11-19-ml-kits.json').read_text())['members']
    changed={}
    for i,row in enumerate(teams,1):
        for b in row['team']:
            ref=members[b['species_id']]['recommended']
            if (b['fast_move'],sorted(b['charged_moves']))!=(ref['fast_move'],sorted(ref['charged_moves'])):
                key=(b['species_id'],b['fast_move'],tuple(b['charged_moves']))
                changed.setdefault(key,[]).append(i)
    text+=['','## Selected kits differing from PvPoke','',
           'These kits won their joint-team screening/150-draw comparisons among the advancing candidates. The move types, costs and energy pacing below come from the pinned engine data and explain the coverage/tempo alternatives tested. Other kits were not exhaustively rechecked on all 600, so these are not isolated move-effect or globally best-moveset claims.','',
           '| Pokémon and selected kit | PvPoke recommended kit | Coverage/tempo change from pinned move data | Full-trio ranks |','|---|---|---|---|']
    for (sid,fast,charged),ranks in sorted(changed.items()):
        ref=members[sid]['recommended']
        reason=rationale(sid,fast,charged,ref)
        text.append('| '+name(sid)+': '+move(fast)+' / '+' + '.join(move(m) for m in charged)+
                    ' | '+move(ref['fast_move'])+' / '+' + '.join(move(m) for m in ref['charged_moves'])+
                    ' | '+reason.replace('|','/')+' | '+', '.join('#'+str(i) for i in ranks)+' |')
    if not changed:text+=['','No selected final kits differ from the frozen PvPoke recommendations.']
    text+=['','## Coverage, data issue, and limits','',
           'The original exhaustive multi-day estimate was not a minimum for finding useful ML teams. This bounded run starts all 403 joint kit products with three leads (1,209 configurations), keeps the exact top two per trio on 8 draws using safe upper bounds, then the exact top one of those two on 150 draws, then scores all 61 survivors on all 600 draws. Bounds save work without changing screening winners; initial heuristic screening can still eliminate a team that would do better on the larger sample.','',
           'This changes the original exhaustive request: no exhaustive 600-draw recheck of every kit, no other buddy placements, no alternative bench ordering, and no opposite-CMP sensitivity. Unsearched choices remain unknown. The 600 draws include the screening prefixes, so this is not an independent holdout and selection optimism remains. The companion CSV includes all four observed third options where the menu has four, rather than dropping every core to one globally popular lineup.','',
           'Public meta refresh includes Primal Kyogre and the broader Mega field. The 50% current-rotation / 25% earlier-rotation / 25% published season-party mixture is a disclosed recency/source hypothesis; the public samples are selective and possibly overlap. Opponent equipment, IVs, Best Buddy and party-order assumptions are modeled rather than inferred as observed facts. The GL `weighted_evidence` loader has no ML battery; this is the separate frozen ML battery documented in the source report.','',
           '**Known data issue:** current Shadow Magnezone recommends Magnet Bomb, which is absent from the pinned engine catalog. Its one scenario occurs in 3/600 draws and explicitly uses Volt Switch / Wild Charge / Mirror Shot. No one-charge build is used. For a fixed final team, changing the result of all affected draws can change its sample score by at most 0.5 percentage points; candidate selection can also change.','',
           '**Engine issue fixed before this run:** Master Super Max previously incorrectly added two stat levels. L50/L51 now remain L50/L51; the charged Mega multiplier remains. Regression failure/pass output is in `MASTER_SUPERMAX_FIX_2026-11-19.md`.','',
           '**Model limitations:** every native result retains `eligible_for_strategic_ranking=False`. Independent live-game parity is unverified; bounded shield rollouts include perfect-state/equipment assumptions and uncalibrated error rates. The switch policy is stay; the outcome tree can attempt catches at incoming-charge boundaries, but a general skilled pivot policy is not validated. No live rating or build-readiness guarantee is made.','',
           f"Native event audit for the best tested team: own catch attempts appear in {catch_draws['a']}/600 draw occurrences, and opponent attempts in {catch_draws['b']}/600. These are attempts recorded by the engine, not verified human timing. The switch clock uses the owner's MEASURED, non-official 10.0-second charge animation (9.6–10.6-second range) and 3.5-second form animation (3.1–3.9-second range). No duration-sensitivity run was performed.",'',
           '## Actual execution proof','',
           'The first scheduling attempt was deliberately interrupted with exit 130 after 2,653 native payloads were retained, to install exact screening bounds; any uncached in-flight work is not counted. The first resumed execution later stopped mid-Stage A, at opponent 69 of 114 distinct scenarios, with 19,160 native cells retained. Its process handle became unavailable and the saved log contains no error explaining why. At that cutoff 61 configurations had complete 150-draw scores and no 600-draw results existed; the provisional checkpoint was committed. The same resume command was then executed again from that retained cache. All output/cache paths were outside the repo.','',
           '```bash',
           'python3 -u scripts/run_master_core_beam_20261119.py --output-dir /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --rankings /workspace/scratch/115934d528eb/cc_work/rankings.json --workers 8',
           'python3 -u scripts/run_master_core_beam_20261119.py --output-dir /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --rankings /workspace/scratch/115934d528eb/cc_work/rankings.json --workers 8 --resume',
           '```','',
           f"Retained distinct native payloads: **{manifest['native_cache_rows']}**; executed and retained in the final resumed invocation: **{manifest['native_executed_this_invocation']}**; final resumed invocation wall seconds: **{manifest['seconds']:.6f}**. This is not total wall time across the interrupted attempts. All 61 final configurations have complete 600-draw results. Initial no-bound plan was 30,961 new distinct cells; the actual cache count above includes bound savings.", '',
           'Key stdout below is copied verbatim from the run log; complete public aggregate stdout is in `MASTER_CORE_RUN_2026-11-19.txt`.','', '```text']
    log=(source.parent/'core-beam.log').read_text()
    text += [line for line in log.splitlines() if line.startswith(('BOUNDED_SEARCH_PLANNED_COUNTS','ETA_','RACE_PLAN','RACE_COMPLETE','STAGE_PLAN','STAGE_COMPLETE','SEARCH_COMPLETE'))]
    text+=['```','', 'Final dependency fingerprints:','', '```json',json.dumps(manifest['dependencies'],indent=2),'```','',
           'Sample ID sequence SHA256: `'+sample_hash+'`. Full native event/cache records remain outside Git. Committed CSV/Markdown/log contain only public aggregate scenarios, complete tested kits and summaries.','',
           'Audit command:','', '```bash',
           'python3 scripts/render_master_core_results_20261119.py --source /workspace/scratch/115934d528eb/cc_work/core-beam --db /workspace/scratch/115934d528eb/cc_work/core-beam-cache.sqlite3 --output-dir '+str(output),
           '```','', '```text', 'AUDIT_OK '+json.dumps(dict(teams=61,native_final_cells=audited,scored_draws_per_team=600,sample_id_sha256=sample_hash)),'```','']
    (output/'MASTER_CORE_RESULTS_2026-11-19.md').write_text('\n'.join(text))
    logs=[]
    for filename in ('core-beam-initial.log','core-beam-before-cutoff.log','core-beam.log'):
        file=source.parent/filename
        if file.exists():logs.append('Recorded stdout: '+filename+'\n\n'+file.read_text())
    (output/'MASTER_CORE_RUN_2026-11-19.txt').write_text('\n\n'.join(logs))
    print('RENDERED_RESULTS '+json.dumps(dict(top10=len(teams[:10]),core_groups=len(results['by_core']),
          csv_rows=len(teams),output_dir=str(output))),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,required=True);p.add_argument('--db',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
    output=_private_path(a.output_dir/'report.md').parent;output.mkdir(parents=True,exist_ok=False)
    render(a.source,a.db,output)


if __name__=='__main__':main()
