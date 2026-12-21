'use strict';
const $ = id => document.getElementById(id);
const token = document.querySelector('meta[name="countercurrent-token"]').content;
let catalog, species, moves, currentJob, currentReport, discoveryJobId, journal, traitRequest;
let jobBusy=false, cancelOnSubmit=false;
const policyNames = {whole_battle:'Whole-battle Charged Attack planner',pvpoke_style_reply:'PvPoke-style reply (optional)',survival_protect:'Survival: throw, bank or farm · protect shields',survival_preserve:'Survival: throw, bank or farm · preserve shields',bank_for_coverage_protect:'Bank for coverage · protect shields',bank_for_coverage_preserve:'Bank for coverage · preserve shields',catch_guard_protect:'Catch delay · protect shields',catch_guard_preserve:'Catch delay · preserve shields',public_endgame_protect:'Check charge races before delaying · protect shields',public_endgame_preserve:'Check charge races before delaying · preserve shields',disguise_first_protect:'Use Disguise first · preserve real shields',disguise_fast_pressure:'Fast pressure against Disguise',revealed_matchup_protect:'Revealed fast matchup · protect shields',revealed_matchup_preserve:'Revealed fast matchup · preserve shields',protect_cheap:'Protect shields · cheap charge',preserve_expensive:'Preserve shields · expensive charge',bank_then_throw:'Bank energy · expensive charge',pivot_first:'Immediate first pivot',post_charge_pivot:'Pivot after charged sequence',sacrifice:'Sacrifice with no shields',typed_pressure_protect:'Visible typing · protect shields',typed_pressure_preserve:'Visible typing · preserve shields',public_threat_pressure:'Public threat · typed pressure and revealed switches',public_rollout_switch:'Public rollout switching · counterplay shields and charges'};
const el = (tag, text, cls) => {const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
const clear = id => $(id).replaceChildren();
const showError = error => {$('error').textContent=error.message||String(error);$('error').hidden=false;$('error').scrollIntoView?.({block:'nearest',behavior:'smooth'});};
const guarded = fn => async event => {$('error').hidden=true;try{await fn(event);}catch(e){showError(e);}};
async function api(path, payload){const response=await fetch(path,{method:payload===undefined?'GET':'POST',headers:{'X-Countercurrent-Token':token,...(payload===undefined?{}:{'Content-Type':'application/json'})},...(payload===undefined?{}:{body:JSON.stringify(payload)})});const result=await response.json();if(!response.ok)throw new Error(result.error||'Request failed');return result;}
function download(name, value){const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));const a=el('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function details(value,title='Inspect complete source and assumptions'){const d=el('details');d.append(el('summary',title),el('pre',JSON.stringify(value,null,2)));return d;}
function badge(text,warning=false){return el('span',text,'badge'+(warning?' warning':''));}
function moveName(id){return moves.get(id)?.name||id;}
function nice(id){return species.get(id)?.name||id;}
function teamName(team){return team.map(x=>nice(x.species_id)).join(' / ');}
function readJSON(id){try{return JSON.parse($(id).value);}catch{throw new Error('Enter valid JSON in '+id.replaceAll('-',' '));}}
function splitIDs(value){return value.split(',').map(x=>x.trim()).filter(Boolean);}
function makeSelect(label,cls){const l=el('label',label),s=el('select');s.className=cls;l.append(s);return [l,s];}
function fillMoves(card,sid,build){const p=species.get(sid);for(const cls of ['fast','c1','c2']){const select=card.querySelector('.'+cls);select.replaceChildren();const ids=cls==='fast'?p?.fast:p?.charged;if(cls==='c2')select.append(new Option('One charged slot only',''));for(const mid of ids||[])select.append(new Option(moveName(mid)+(p.elite.includes(mid)?' · Elite source flag':''),mid));if(build)select.value=cls==='fast'?build.fast_move:(build.charged_moves[cls==='c1'?0:1]||'');else if(cls==='c2'&&ids?.length>1)select.value=ids[1];}const mega=card.querySelector('.mega-level');mega.replaceChildren(new Option('Default (3)',''));for(const level of p?.mega_levels||[])mega.append(new Option(String(level),String(level)));mega.value=build?.mega_level??'';mega.parentElement.hidden=!p?.mega_levels?.length;card.querySelector('.member-name').textContent=p?p.types.filter(x=>x!=='none').join(' / '):'Choose an exact form';}
function memberCard(slot){const card=el('div',undefined,'member');card.dataset.slot=slot;card.append(el('div',['LEAD · 01','SECOND MEMBER · 02','THIRD MEMBER · 03'][slot],'slot'));const label=el('label','Species / exact form'),input=el('input');input.className='species';input.setAttribute('list','species-list');input.placeholder='Search name or exact source ID';label.append(input);card.append(label,el('p','Choose an exact form','member-name muted'));for(const [label,cls] of [['Fast Attack','fast'],['Charged Attack 1','c1'],['Charged Attack 2','c2']])card.append(makeSelect(label,cls)[0]);const checks=el('div',undefined,'checks');for(const [label,cls] of [['Anchor species','anchor'],['Lock moves','lock-moves'],['Lock position','lock-position']]){const l=el('label',label),c=el('input');c.type='checkbox';c.className=cls;l.prepend(c);if(cls==='anchor')l.classList.add('anchor-label');checks.append(l);}card.append(checks);const ivs=el('details'),ivFields=el('div',undefined,'iv-fields');ivs.append(el('summary','Optional specimen stats'),el('p','Leave all three IVs blank for the source reference. With exact IVs, leave level blank to use the ruleset default or enter the effective level, including a Best Buddy boost.','muted'));for(const [name,cls] of [['Attack','iv-attack'],['Defense','iv-defense'],['HP','iv-hp']]){const l=el('label',name),n=el('input');n.type='number';n.min='0';n.max='15';n.step='1';n.inputMode='numeric';n.className=cls;l.append(n);ivFields.append(l);}const levelLabel=el('label','Effective level'),level=el('input');level.type='number';level.min='1';level.max='51';level.step='0.5';level.className='level';levelLabel.append(level);ivFields.append(levelLabel);const [megaLabel]=makeSelect('Mega Level','mega-level');megaLabel.hidden=true;ivs.append(ivFields,megaLabel);card.append(ivs);input.addEventListener('change',()=>{let p=species.get(input.value);if(!p){const matches=[...species.values()].filter(x=>x.name.toLowerCase()===input.value.toLowerCase());if(matches.length===1)p=matches[0];}if(p){input.value=p.id;fillMoves(card,p.id);}else fillMoves(card,'');});return card;}
function cards(){return [...$('team').children];}
function readIVs(card){const raw=['iv-attack','iv-defense','iv-hp'].map(cls=>card.querySelector('.'+cls).value.trim());if(raw.every(v=>v===''))return undefined;if(raw.some(v=>!/^\d{1,2}$/.test(v)||Number(v)>15))throw new Error('Enter all three IVs as whole numbers from 0 to 15, or leave all three blank');return raw.map(Number);}
function readMember(card){const sid=card.querySelector('.species').value;if(!species.has(sid))throw new Error('Choose a known exact source form in each required slot');const charged=[card.querySelector('.c1').value,card.querySelector('.c2').value].filter(Boolean);if(!charged.length||!card.querySelector('.fast').value)throw new Error('Select exact attacks');if(new Set(charged).size!==charged.length)throw new Error('The two charged attacks must differ');const ivs=readIVs(card),rawLevel=card.querySelector('.level').value,rawMegaLevel=card.querySelector('.mega-level').value;
  const level=Number(rawLevel),megaLevel=Number(rawMegaLevel);
  if(rawLevel&&(!ivs||level<1||level>51||!Number.isInteger(level*2)))throw new Error('Level requires all three IVs and a half-level from 1 to 51');
  if(rawMegaLevel&&!species.get(sid).mega_levels?.includes(megaLevel))throw new Error('Choose a Mega Level supported by the exact form');
  return {species_id:sid,fast_move:card.querySelector('.fast').value,charged_moves:charged,...(ivs?{ivs}:{}),...(rawLevel?{level}:{}),...(rawMegaLevel?{mega_level:megaLevel}:{})};}
function readTeam(){return cards().map(readMember);}
function fillTeam(team){cards().forEach((card,i)=>{card.querySelector('.species').value=team[i].species_id;fillMoves(card,team[i].species_id,team[i]);['iv-attack','iv-defense','iv-hp'].forEach((cls,j)=>{card.querySelector('.'+cls).value=team[i].ivs?.[j]??'';});card.querySelector('.level').value=team[i].level??'';});}
function fixtureTeam(){return [{species_id:'quagsire',fast_move:'MUD_SHOT',charged_moves:['AQUA_TAIL','STONE_EDGE']},{species_id:'melmetal',fast_move:'THUNDER_SHOCK',charged_moves:['ROCK_SLIDE','SUPER_POWER']},{species_id:'altaria',fast_move:'DRAGON_BREATH',charged_moves:['SKY_ATTACK','DRAGON_PULSE']}];}
function loadDemo(){$('mode').value='review';$('scenario-source').value='custom';$('advanced-lab').open=true;modeControls();fillTeam(fixtureTeam());$('scenarios').value=JSON.stringify([{id:'fictional-mirror',basis:'hypothesis',team:fixtureTeam()},{id:'fictional-counterplay',basis:'adversarial',team:[{species_id:'feraligatr',fast_move:'SHADOW_CLAW',charged_moves:['HYDRO_CANNON','ICE_BEAM']},{species_id:'dunsparce',fast_move:'ROLLOUT',charged_moves:['DRILL_RUN','ROCK_SLIDE']},{species_id:'whimsicott',fast_move:'FAIRY_WIND',charged_moves:['SEED_BOMB','MOONBLAST']}]}],null,2);$('pool').value='quagsire,melmetal,altaria,dunsparce,whimsicott,feraligatr';$('trade-input').value=JSON.stringify({species_id:'dunsparce',left:{fast_move:'BITE',charged_moves:['DRILL_RUN','ROCK_SLIDE']},right:{fast_move:'ROLLOUT',charged_moves:['DRILL_RUN','ROCK_SLIDE']}},null,2);$('job-status').textContent='Fictional example loaded. No ownership, observed opponent frequency or recommended team is implied.';}
function request({generated=false}={}){const mode=$('mode').value,r={mode:mode==='review'?'review':'search',format_id:$('format').value.trim(),ruleset_id:$('ruleset')?.value||'ordinary_great_1500_v1',eligibility_mode:$('eligibility-mode')?.value||'source_released',max_candidates:Number($('budget').value),search_seed:Number($('seed').value),...(generated?{}:{scenarios:readJSON('scenarios')}),own_policies:[...document.querySelectorAll('.own-policy:checked')].map(x=>x.value),opponent_policies:[...document.querySelectorAll('.opp-policy:checked')].map(x=>x.value),seeds:splitIDs($('chance-seeds').value).map(Number)};r.charge_strategy_mode=$('charge-strategy-mode')?.value||'full_equipment';if(r.charge_strategy_mode==='all_subsets'||r.charge_strategy_mode==='shield_phases')r.max_battles=100000;const pool=splitIDs($('pool').value);if(pool.length)r.candidate_species=pool;if(mode==='review'){r.team=readTeam();r.locked_slots=cards().flatMap((c,i)=>c.querySelector('.anchor').checked?[i]:[]);}if(mode==='core'){r.anchors=cards().flatMap((c,i)=>{if(!c.querySelector('.anchor').checked)return [];const m=readMember(c),a={species_id:m.species_id};if(c.querySelector('.lock-moves').checked){a.fast_move=m.fast_move;a.charged_moves=m.charged_moves;a.lock_moves=true;}if(m.ivs||m.mega_level){if(!a.lock_moves)throw new Error('Lock moves for a core member with exact specimen stats');Object.assign(a,m);}if(c.querySelector('.lock-position').checked)a.slot=i;return [a];});if(!r.anchors.length)throw new Error('Select at least one anchored species');}return r;}
function setBusy(value){
  jobBusy=value;
  $('run').disabled=value;
  for(const button of document.querySelectorAll('.holdout-button'))button.disabled=value;
  if(!value)cancelOnSubmit=false;
}
async function cancelJob(){
  if(currentJob){
    await api('/api/cancel',{job_id:currentJob});
  }else if(jobBusy){
    cancelOnSubmit=true;
    $('job-status').textContent='Cancellation requested. Waiting for submission to finish…';
  }
}
async function run(){
  if(jobBusy)throw new Error('An experiment is already active');
  const generated=$('scenario-source').value==='generated',r=request({generated});
  setBusy(true);
  currentReport=null;
  discoveryJobId=null;
  clear('roster-results');
  $('progress').hidden=false;
  $('progress').value=0;
  $('cancel').hidden=false;
  $('job-status').textContent='Preparing the declared candidate pool…';
  clear('results');
  try{
    const adaptive=$('search-process').value==='adaptive';
    const submitted=await api(
      generated?'/api/guided-search':adaptive?'/api/optimize':'/api/experiment',
      generated?{experiment:r,rounds:adaptive?Number($('optimization-rounds').value):1,
        beam_width:3,scenario_count:Number($('scenario-count').value),
        scenario_seed:Number($('scenario-seed').value)}
        :adaptive?{experiment:r,rounds:Number($('optimization-rounds').value),beam_width:3}:r
    );
    currentJob=submitted.job_id;
    if(cancelOnSubmit){
      cancelOnSubmit=false;
      try{
        await cancelJob();
      }catch(e){
        showError(e);
      }
    }
    await poll();
  }catch(e){
    currentJob=null;
    setBusy(false);
    $('cancel').hidden=true;
    throw e;
  }
}
async function poll(){
  if(!currentJob) return;
  const jobId=currentJob;
  try{
    const job=await api('/api/jobs/'+jobId);
    $('job-status').textContent=job.total
      ? `${job.status}: ${job.done} / ${job.total} battery cells`
      : `${job.status}: enumerating source candidates`;
    if(job.total){
      $('progress').max=job.total;
      $('progress').value=job.done;
    }
    if(['queued','running'].includes(job.status)){
      setTimeout(poll,700);
      return;
    }
    setBusy(false);
    $('cancel').hidden=true;
    $('resume').hidden=true;
    currentJob=null;
    if(job.status!=='complete') throw new Error(job.error||job.status);
    if(job.result.status==='frozen_policy_out_of_battery_evaluation'){
      renderHoldout(job.result);
    }else{
      currentReport=job.result;
      discoveryJobId=jobId;
      renderResults(job.result);
    }
  }catch(e){
    if(currentJob){
      $('resume').hidden=false;
      $('job-status').textContent='Connection interrupted. Resume checking this job. Completed cells remain cached.';
    }else{
      setBusy(false);
      $('cancel').hidden=true;
    }
    showError(e);
  }
}
function metric(value,label){const m=el('div',undefined,'metric');m.append(el('strong',value),el('span',label));return m;}
function rulesetLabel(rules){
  const cups={mega_halloween_1500_v1:'Mega Halloween Cup',mountain_great_1500_v1:'Mountain Cup'};
  const name=cups[rules.ruleset_id]||
    ({great:'Great League',little:'Little Cup',ultra:'Ultra League',master:'Master League'}[rules.league]||rules.ruleset_id)+(rules.mega_allowed?' · Mega Edition':'');
  return name+' · '+(rules.cp_cap===null?'No CP limit':rules.cp_cap+' CP');
}
function specimenLabel(member){
  const parts=[member.ivs?'IVs '+member.ivs.join('/'):'reference IVs'];
  if(member.level!==undefined)parts.push('level '+member.level);
  if(species.get(member.species_id)?.mega_levels?.length)parts.push('Mega Level '+(member.mega_level??3));
  return parts.join(' · ');
}
function bounds(b){return b.map(x=>x.toFixed(3)).join(' – ');}
function behaviorRangeText(row){
  const range=row.opponent_behavior_range;
  if(!range)return '';
  const percent=number=>(number*100).toFixed(2)+'%';
  const scores=['low','typical','high'].map(label=>{
    const [lower,upper]=range[label];
    return lower===upper?percent(lower):percent(lower)+'–'+percent(upper);
  });
  const policies=Object.keys(row.policy_results[row.best_tested_policy].opponent_policy_bounds);
  return 'Behavior range (low / typical / high) · '+scores.join(' / ')+
    '. Typical is the median across '+policies.map(policy=>policyNames[policy]||policy).join(', ')+
    '. Human frequencies are unknown.';
}

function accessNote(moves, moveId){const row=(moves||[]).find(item=>item.move_id===moveId);if(!row)return '';const marks=(row.access_classes||[]).filter(name=>name!=='source_declared_slot');return marks.length?` (${marks.map(name=>name.replace('source_','')).join(', ')})`:'';}
function renderResults(report){const out=$('results');out.replaceChildren();out.append(el('h2','Experimental comparison'),badge('Full 3v3 battery'),badge('Unvalidated game trajectories',true));if(report.ruleset){const manifest=report.ruleset.release_manifest,cite=manifest&&manifest.citation;const source=cite&&cite.upstream_timestamp?` Release status is PvPoke's pokemon.released flag on snapshot ${cite.upstream_timestamp} (${(cite.catalog_sha256||'').slice(0,12)}).`:'';out.append(el('p',`Applied rules: ${rulesetLabel(report.ruleset)} · ${report.ruleset.eligibility_mode==='source_all'?'all source forms for research':'source-released forms'}.${source} Elite and legacy marks are source access classes. Current TM access and live legality remain unverified.`));}out.append(el('p','The order below describes only this declared battery. Utility ranges include unresolved cases; they are not GBL win probabilities or statistical confidence intervals.'));const exportButton=el('button','Export reproducible report');exportButton.onclick=()=>download('countercurrent-experiment.json',report);out.append(exportButton);const holdout=el('button','Evaluate frozen policies on new scenarios');holdout.className='holdout-button';holdout.onclick=guarded(runHoldout);out.append(holdout);const c=report.coverage,metrics=el('div',undefined,'metrics');metrics.append(metric(String(report.results.length),'Candidate teams tested'),metric(String(report.battery_cells),'Full-team battery cells'),metric(c.exhaustive_in_declared_modelable_pool||c.exhaustive_in_declared_edit_pool?'Complete':'Bounded','Declared modeled search coverage'));out.append(metrics);if(report.opponent_generation){out.append(el('p','Compared against '+report.opponent_generation.generated_teams+' automatically sampled hypothetical teams. This is not the live meta.'),details({generation:report.opponent_generation,scenarios:report.request.scenarios},'Exact automatic opponents and sampling coverage'));}if(report.optimization){out.append(el('p',report.optimization.rounds_completed+' optimization rounds · '+report.optimization.unique_declared_cells+' distinct battery cells · '+report.optimization.stop_reason.replaceAll('_',' ')),details(report.optimization,'Optimization history, parent edits and original request'));}for(const row of report.results){const box=el('article',undefined,'result-card'),title=el('div',undefined,'result-title');title.append(el('h3',teamName(row.team)),badge(row.team_id===report.original_team_id?'Original retained':row.edit?.kind?.replaceAll('_',' ')||'Source hypothesis'));box.append(title);const save=el('button','Save this team locally');save.onclick=guarded(()=>saveSelectedTeam(row,report));box.append(save);const table=el('table'),head=el('tr');for(const h of ['Member','Fast Attack','Charged Attacks'])head.append(el('th',h));table.append(head);row.team.forEach((m,index)=>{const legal=(row.source_legality||[])[index];const tr=el('tr');const release=legal&&legal.source_release_flag===false?' · source released flag false':'';tr.append(el('td',nice(m.species_id)+' · '+specimenLabel(m)+release),el('td',moveName(m.fast_move)+accessNote(legal&&legal.moves,m.fast_move)),el('td',m.charged_moves.map(move=>moveName(move)+accessNote(legal&&legal.moves,move)).join(' / ')));table.append(tr);});box.append(table);const m=el('div',undefined,'metrics');m.append(metric(bounds(row.battery_utility_bounds),'Best tested policy · utility bounds'),metric(row.robust_tested_policy_lower_bound.toFixed(3),'Worst tested opposing policy · lower bound'),metric(`${row.resolved_cells}/${row.total_cells}`,'Resolved / declared cells'));const behavior=behaviorRangeText(row);box.append(m);if(behavior)box.append(el('p',behavior));box.append(el('p','Research policy: '+policyNames[row.best_tested_policy]+'. Each policy uses declared decision rules; visible-typing policies adapt charges and replacements; revealed-matchup policies also react to observed Fast Attacks. None has been learned from human play.'));if(row.best_tested_charge_phases)box.append(el('p','Frozen shield-phase Charged Attack use: '+row.best_tested_charge_phases.map(slot=>'shields '+slot.shielded.map(moveName).join(' / ')+'; open '+slot.open.map(moveName).join(' / ')).join(' — ')+'. Equipped attacks remain listed above. One commitment is used for the whole battery.'));if(row.best_tested_charge_allowlists)box.append(el('p','Frozen Charged Attack use: '+row.best_tested_charge_allowlists.map(moves=>moves.map(moveName).join(' / ')).join('; ')+'. Equipped attacks remain listed above.'));if(row.paired_delta_bounds_vs_original_same_policy)box.append(el('p','Paired change vs original under identical policies, seeds and opponents: '+bounds(row.paired_delta_bounds_vs_original_same_policy)));const scenarios=el('table');for(const [id,b] of Object.entries(row.scenario_bounds)){const tr=el('tr');tr.append(el('td',id),el('td',bounds(b)));scenarios.append(tr);}box.append(scenarios);if(Object.keys(row.unresolved_reasons).length)box.append(el('p','Unresolved: '+JSON.stringify(row.unresolved_reasons)));box.append(details(row,'Policy sensitivity, failure paths and complete details'));out.append(box);}out.append(details({dependencies:report.dependencies,coverage:report.coverage,limits:report.limits},'Search census, excluded mechanics, dependencies and limitations'));}
function renderAudit(report){const out=$('results');out.replaceChildren(el('h2','Mechanical pressure audit'),badge('Source-derived facts'));for(const t of report.team){const card=el('article',undefined,'result-card');card.append(el('h3',nice(t.species_id)),el('p',`${moveName(t.fast_move_id)}: ${t.fast_move_energy_gain} energy every ${t.fast_move_turns} turns`));for(const m of t.charged_moves)card.append(el('p',`${moveName(m.move_id)}: ${m.energy_cost} energy; first energy milestone ${m.first_charge_turns} fast-move turns`));out.append(card);}for(const t of report.threats){out.append(el('p',`${nice(t.species_id)}: ${t.super_effective_answer_count} super-effective charged coverage options${t.sole_super_effective_answer_if_any?'; sole option '+nice(t.sole_super_effective_answer_if_any):''}. Type coverage does not establish who wins.`));}out.append(details(report));}
async function audit(){const scenario=$('scenario-source').value==='generated'?currentReport?.request.scenarios:readJSON('scenarios');if(!scenario)throw new Error('Run a team comparison first to create the automatic opponents, or choose explicit scenarios in Advanced');if(!Array.isArray(scenario))throw new Error('Opponent scenarios must be an array');const threats=[...new Set(scenario.flatMap(s=>s.team.map(m=>m.species_id)))];renderAudit(await api('/api/audit',{format_id:$('format').value,ruleset_id:$('ruleset')?.value||'ordinary_great_1500_v1',team:readTeam(),threats}));}
function selectedTraits(id){return [...$(id).querySelectorAll('input:checked')].map(x=>x.value);}
async function traits(next=false){if(!next){traitRequest={mode:$('trait-mode').value,require_species_traits:selectedTraits('species-traits'),max_missing_species_traits:Number($('near').value),limit:20};const sid=$('trait-species').value.trim();if(sid)traitRequest.species_id=sid;if(traitRequest.mode==='loadout'){traitRequest.require_loadout_traits=selectedTraits('loadout-traits');traitRequest.max_missing_loadout_traits=Number($('near').value);}else if(selectedTraits('loadout-traits').length)throw new Error('Choose Exact movesets to search move properties');}const r=await api('/api/traits',traitRequest);const out=$('trait-results');out.replaceChildren(el('p',`${r.page_size} results on this page · ${r.search_loadouts_evaluated_this_page} loadouts evaluated. ${r.scan_budget_exhausted?'Scan budget reached; continue to inspect later candidates.':''}`));for(const row of r.results){const box=el('article',undefined,'result-card');box.append(el('h3',nice(row.species_id)));if(row.fast_move)box.append(el('p',moveName(row.fast_move)+' · '+(row.charged_moves||[]).map(moveName).join(' / ')));const pills=el('div',undefined,'pill-list');for(const tag of row.traits||[])pills.append(badge(tag.replaceAll('_',' ')));box.append(pills,details(row,'Exact metrics and source flags'));out.append(box);}$('trait-next').hidden=!r.next_cursor;if(r.next_cursor){traitRequest={...traitRequest,cursor:r.next_cursor,expected_source_sha256:r.canonical_source_sha256,expected_query_sha256:r.query_sha256};}out.append(details(r,'Page provenance and coverage'));}
async function replay(){const r=await api('/api/replay',readJSON('replay-input'));const out=$('replay-results');out.replaceChildren(el('h2','Information available at each decision'));for(const d of r.decisions){const box=el('article',undefined,'decision');box.append(badge('Turn '+d.turn),el('h3',d.choice),el('p','Known opponents: '+d.known_opponent_by_first_sighting.map(x=>x?nice(x):'Unknown').join(' / ')),el('p',`${d.unknown_opponent_count} opponents still unseen. Future reveals were not backfilled.`));box.append(details(d,'Known moves, timestamped state and energy estimates'));out.append(box);}out.append(details(r));}
function replayDemo(){const today=$('log-date').value;$('replay-input').value=JSON.stringify({battle_id:'fictional-example',observed_date:today,format_id:'great-hypothesis',source_kind:'synthetic',events:[{turn:0,kind:'opponent_reveal',opponent_seen_index:0,species_id:'quagsire'},{turn:0,kind:'own_state_observation',own_hp:120,own_energy:0,own_shields:2,opponent_shields:2},{turn:10,kind:'decision',choice:'shield'},{turn:12,kind:'opponent_reveal',opponent_seen_index:1,species_id:'melmetal'},{turn:15,kind:'decision',choice:'switch'},{turn:50,kind:'opponent_reveal',opponent_seen_index:2,species_id:'altaria'},{turn:80,kind:'end',result:'loss'}]},null,2);}
async function saveLog(){const team=readTeam(),rating=$('log-rating').value;await api('/api/log',{observed_date:$('log-date').value,format_id:$('format').value,league:$('log-league').value||null,your_team:team.map(x=>x.species_id),your_movesets:team.map(x=>[x.fast_move,...x.charged_moves]),opponents_seen:splitIDs($('log-opponents').value),result:$('log-result').value,rating_before:rating===''?null:Number(rating),notes:$('log-notes').value});$('log-opponents').value='';$('log-notes').value='';await refreshLog();}
async function refreshLog(){journal=await api('/api/log?format_id='+encodeURIComponent($('format').value));const out=$('log-results');out.replaceChildren(el('h2',`${journal.report.distinct_battles} recorded battles`),el('p',`${journal.report.results.W} wins · ${journal.report.results.L} losses · ${journal.report.results.T} ties. Unknown opponents remain censored.`));for(const record of journal.records.slice().reverse()){const box=el('article',undefined,'result-card');box.append(badge(record.result),el('h3',`${record.observed_date} · ${record.opponents_seen.map(nice).join(' / ')}`),el('p','Played: '+record.your_team.map(nice).join(' / ')));const del=el('button','Delete this record');del.onclick=guarded(async()=>{if(!window.confirm('Delete this local record? Exported copies and backups remain.'))return;await api('/api/log-delete',{battle_id:record.battle_id});await refreshLog();});box.append(del,details(record));out.append(box);}out.append(details(journal.report,'Descriptive report, sample support and limitations'));}
async function refreshMeta(){const meta=await api('/api/meta-log?format_id='+encodeURIComponent($('meta-format').value)+'&league='+encodeURIComponent($('meta-league').value));const out=$('meta-results');out.replaceChildren(el('h2',meta.summary.complete_opponent_teams+' complete opposing teams'),el('p','Opponent evidence only; no personal results. Descriptive, uploader-selected sample, not a population frequency estimate.'));for(const record of meta.records.slice().reverse().slice(0,100)){const item=el('article',undefined,'result-card');item.append(el('h3',[record.opp_lead,record.opp_second,record.opp_third].map(nice).join(' / ')),el('p','Reported '+record.reported_date+' · '+record.source_kind));out.append(item);}if(meta.diagnostics?.length){out.append(el('p','Some saved records were excluded from meta. They remain saved. Review the diagnostics and repair guidance.'),details(meta.diagnostics,'Excluded records'),el('p','Export a backup before correcting a record. Duplicate opponent entries can be deleted in Personal journal and entered again. For an invalid imported row, correct the indicated line in a backed-up meta file. For older journal records with an unknown league, add a verified league in a backed-up journal file, or import a separate opponent-only report with the verified league.'));}out.append(details(meta.summary,'Team, lead and species occurrence counts'));}
async function importMeta(){const records=readJSON('meta-import-input');if(!Array.isArray(records))throw new Error('Import a JSON array of complete opponent records');await api('/api/meta-log-import',{records});$('meta-import-input').value='';await refreshMeta();}
function upload(input,target){$(input).addEventListener('change',guarded(async()=>{const file=$(input).files[0];if(!file)return;if(file.size>8*1024*1024)throw new Error('File exceeds 8 MiB');$(target).value=await file.text();}));}
async function init(){catalog=await api('/api/catalog');species=new Map(catalog.species.map(p=>[p.id,p]));moves=new Map(catalog.moves.map(m=>[m.id,m]));for(const p of catalog.species){const option=el('option');option.value=p.id;option.label=p.name;$('species-list').append(option);}for(let i=0;i<3;i++)$('team').append(memberCard(i));cards()[0].querySelector('.anchor').checked=true;cards()[0].querySelector('.lock-moves').checked=true;modeControls();for(const [id,name] of Object.entries(policyNames)){for(const side of (id==='pvpoke_style_reply'?['opp']:['own','opp'])){const l=el('label',(side==='own'?'You: ':'Opponent: ')+name),input=el('input');input.type='checkbox';input.className=side+'-policy';input.value=id;input.checked=side==='own'?id==='whole_battle':['protect_cheap','preserve_expensive'].includes(id);l.prepend(input);$('policies').append(l);}}for(const [container,key] of [['species-traits','species_traits'],['loadout-traits','loadout_traits']])for(const t of catalog.traits[key]){const l=el('label',t.id.replaceAll('_',' ')),input=el('input');input.type='checkbox';input.value=t.id;l.title=t.definition;l.prepend(input);$(container).append(l);}const d=new Date();$('log-date').value=new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,10);$('behavior-input').placeholder=$('behavior-input').placeholder.replace('2026-10-10',$('log-date').value);await restoreWorkspace();const status=await api('/api/status');$('source-results').append(el('div',undefined,'metrics'));$('source-results').firstChild.append(metric(String(status.source.species_count),'Pinned source forms'),metric(String(status.source.move_count),'Pinned source moves'),metric('Disabled','Certified strategic rankings'));$('source-results').append(details(status,'Source hashes, published schedule and validation status'));}
for(const button of document.querySelectorAll('[data-tab]'))button.addEventListener('click',()=>{for(const section of document.querySelectorAll('.tab'))section.hidden=section.id!==button.dataset.tab;for(const b of document.querySelectorAll('[data-tab]'))b.classList.toggle('active',b===button);$('error').hidden=true;});
$('resume').onclick=guarded(async()=>{$('resume').hidden=true;await poll();});$('demo').onclick=guarded(loadDemo);$('run').onclick=guarded(run);$('audit').onclick=guarded(audit);$('cancel').onclick=guarded(cancelJob);$('trait-search').onclick=guarded(()=>traits());$('trait-next').onclick=guarded(()=>traits(true));$('trade-run').onclick=guarded(async()=>{const result=await api('/api/tradeoff',readJSON('trade-input'));$('trade-result').replaceChildren(el('h3','Gained: '+result.gained_move_specific_traits_with_right.join(', ')),el('p','Lost: '+result.lost_move_specific_traits_with_right.join(', ')),details(result));});$('replay-demo').onclick=guarded(replayDemo);$('replay-run').onclick=guarded(replay);$('behavior-run').onclick=guarded(async()=>{$('behavior-results').replaceChildren(details(await api('/api/behavior',readJSON('behavior-input')),'Held-out metrics and evidence support'));});$('log-save').onclick=guarded(saveLog);$('log-refresh').onclick=guarded(refreshLog);$('log-export').onclick=guarded(async()=>{await refreshLog();download('countercurrent-journal.private.json',journal.records);});$('meta-refresh').onclick=guarded(refreshMeta);$('meta-import').onclick=guarded(importMeta);upload('meta-file','meta-import-input');upload('replay-file','replay-input');upload('behavior-file','behavior-input');guarded(init)();

function modeControls(){const mode=$('mode').value;for(const [i,c] of cards().entries()){c.hidden=mode==='search'||(mode==='core'&&i>0&&!c.querySelector('.anchor').checked&&!c.querySelector('.species').value);const label=c.querySelector('.anchor-label');label.lastChild.textContent=mode==='review'?'Keep exact slot':'Include in core';for(const cls of ['lock-moves','lock-position'])c.querySelector('.'+cls).parentElement.hidden=mode!=='core';}for(const b of document.querySelectorAll('[data-goal]'))b.setAttribute('aria-pressed',String(b.dataset.goal===mode));$('audit').hidden=mode!=='review';$('add-anchor').hidden=mode!=='core'||cards().every(c=>!c.hidden);$('goal-help').textContent=mode==='core'?'Choose your core Pokémon. The search fills the other slots. Uncheck Include in core to let a member change.':mode==='review'?'Enter all three members. Your original team stays in the comparison.':'Search across the modelable source pool. Add your roster afterward to check which tested teams you own.';$('run').textContent=mode==='core'?'Find teammates':mode==='review'?'Compare team changes':'Discover teams';}
for(const button of document.querySelectorAll('[data-goal]'))button.onclick=()=>{$('mode').value=button.dataset.goal;if(button.dataset.goal==='core'){cards()[0].querySelector('.anchor').checked=true;cards()[0].querySelector('.lock-moves').checked=true;}modeControls();};
$('add-anchor').onclick=()=>{const card=cards().find(c=>c.hidden);if(card){card.querySelector('.anchor').checked=true;card.querySelector('.lock-moves').checked=true;}modeControls();};
$('scenario-source').addEventListener('change',()=>{if($('scenario-source').value==='custom')$('advanced-lab').open=true;});
$('mode').addEventListener('change',modeControls);

async function runHoldout(){
  if(jobBusy) throw new Error('An experiment is already active');
  if(!currentReport) throw new Error('Run discovery first');
  const generated=$('scenario-source').value==='generated';
  const request={
    format_id:currentReport.format_id||$('format').value,
    seeds:splitIDs($('chance-seeds').value).map(Number),
    opponent_policies:[...document.querySelectorAll('.opp-policy:checked')].map(x=>x.value),
  };
  if(generated){
    request.scenario_count=Number($('scenario-count').value);
    const seed=currentReport.opponent_generation?.seed??Number($('scenario-seed').value);
    request.scenario_seed=(seed+1)%(2**31);
  }else{
    request.scenarios=readJSON('scenarios');
  }
  const parent=discoveryJobId ? {discovery_job_id:discoveryJobId} : {discovery:currentReport};
  setBusy(true);
  try{
    const response=await api(generated?'/api/guided-holdout':'/api/holdout',{...parent,request});
    currentJob=response.job_id;
    $('cancel').hidden=false;
    $('progress').hidden=false;
    $('job-status').textContent='Evaluating frozen policies on new scenarios…';
    await poll();
  }catch(e){
    currentJob=null;
    setBusy(false);
    $('cancel').hidden=true;
    throw e;
  }
}
function renderHoldout(report){const out=$('results');out.replaceChildren(el('h2','Frozen-policy evaluation'),badge('Policies fixed before this test'),el('p','Results remain in discovery order. No policy was selected again using these test opponents. New-scenario sensitivity does not establish calibrated GBL predictions.'));for(const row of report.results_in_frozen_discovery_order_not_test_ranked){const card=el('article',undefined,'result-card');card.append(el('h3',teamName(row.team)),el('p','Frozen policy: '+policyNames[row.best_tested_policy]),metric(bounds(row.battery_utility_bounds),'New-scenario utility bounds'));const behavior=behaviorRangeText(row);if(behavior)card.append(el('p',behavior));card.append(details(row));out.append(card);}const button=el('button','Export frozen-policy evaluation');button.onclick=()=>download('countercurrent-holdout.json',report);out.append(button,details(report.declared_evidence_split,'Evidence split declarations and authentication limits'));if(report.opponent_generation)out.append(details({generation:report.opponent_generation,request:report.generated_evaluation_request},'Exact new hypothetical opponents · not live population validation'));}

// Explicit saved ownership. Never passed to global discovery or optimization.
let ownedRoster={flags:[],specimens:[]},savedTeams=[],workspaceRevisions={roster:null,teams:null},workspaceBusy=false;
async function restoreWorkspace(){if(workspaceBusy)throw new Error('A local save is in progress');workspaceBusy=true;try{const state=await api('/api/workspace');const issues=[];for(const kind of ['roster','teams']){const section=state.sections[kind];workspaceRevisions[kind]=section.revision;if(section.status!=='available'){issues.push(section.error);continue;}if(kind==='roster')ownedRoster=section.value;else savedTeams=section.value;}renderRoster();renderSavedTeams();$('workspace-status').textContent=issues.length?issues.join('; '):'Saved on this device. Roster and selected teams survive refresh and server restart.';}finally{workspaceBusy=false;}}
async function saveWorkspace(kind,value){if(workspaceBusy)throw new Error('A local save is already in progress; try again when it completes');if(!Number.isInteger(workspaceRevisions[kind]))throw new Error('Reload the saved workspace before editing this section');workspaceBusy=true;try{const saved=await api('/api/workspace-save',{kind,value,expected_revision:workspaceRevisions[kind]});workspaceRevisions[kind]=saved.revision;return saved.value;}finally{workspaceBusy=false;}}
async function updateRoster(value){ownedRoster=await saveWorkspace('roster',value);renderRoster();}
function renderSavedTeams(){const out=$('saved-teams');out.replaceChildren(el('h2','Saved team selections'),el('p','Historical selections, not current analyses. Reevaluate them under current source/rules and opponents.'));for(const row of savedTeams){const box=el('article',undefined,'result-card');box.append(el('h3',row.title||teamName(row.team)),el('p',row.format_id),details(row,'Exact equipment, strategy and saved provenance'));const exp=el('button','Export selection');exp.onclick=()=>download('countercurrent-selected-team.private.json',row);const del=el('button','Remove selection');del.onclick=guarded(async()=>{savedTeams=await saveWorkspace('teams',savedTeams.filter(t=>t.team_id!==row.team_id||t.format_id!==row.format_id));renderSavedTeams();});box.append(exp,del);out.append(box);}}
async function saveSelectedTeam(row,report){const selection={team_id:row.team_id,format_id:report.format_id,team:row.team,title:teamName(row.team),policy:row.best_tested_policy,source_run_id:report.run_id,source_dependencies:report.dependencies,...(row.best_tested_charge_phases?{charge_phases:row.best_tested_charge_phases}:row.best_tested_charge_allowlists?{charge_allowlists:row.best_tested_charge_allowlists}:{})};const next=savedTeams.filter(t=>t.team_id!==selection.team_id||t.format_id!==selection.format_id);next.push(selection);savedTeams=await saveWorkspace('teams',next);renderSavedTeams();}
function renderRoster(){const out=$('roster-list');out.replaceChildren();const ids=[...new Set([...ownedRoster.flags.map(x=>x.species_id),...ownedRoster.specimens.map(x=>x.species_id)])];for(const id of ids){const row=el('p',nice(id)+' '),remove=el('button','Remove');remove.onclick=guarded(async()=>{const next=structuredClone(ownedRoster);next.flags=next.flags.filter(x=>x.species_id!==id);next.specimens=next.specimens.filter(x=>x.species_id!==id);await updateRoster(next);});row.append(remove);out.append(row);}out.append(details(ownedRoster,'Ownership flags and exact specimen details'));clear('roster-results');}
async function addOwnedForm(){const id=$('roster-species').value.trim();if(!species.has(id))throw new Error('Choose an exact form from the Pokémon list');const next=structuredClone(ownedRoster);next.flags=next.flags.filter(x=>x.species_id!==id);next.flags.push({species_id:id,ownership_state:'owned_confirmed'});await updateRoster(next);$('roster-species').value='';}
function rosterOverlayPayload(){if(!currentReport||!currentReport.results)throw new Error('Complete a Team Lab comparison first. Ownership is checked after discovery.');return {format_id:currentReport.request.format_id,teams:currentReport.results.map(x=>({team_id:x.team_id,team:x.team})),roster:ownedRoster};}
async function compareRoster(){const payload=rosterOverlayPayload(),r=await api('/api/roster-overlay',payload),out=$('roster-results');out.replaceChildren(el('h2','Collection matches in discovery order'),el('p','No scores or policies were changed. Owned forms may still need different moves or investment.'));for(const row of r.teams_in_input_order){const box=el('article',undefined,'result-card');box.append(el('h3',row.members.map(m=>nice(m.species_id)).join(' / ')),badge(row.all_forms_owned?'All three forms owned':'Ownership needs review',!row.all_forms_owned));for(const m of row.members)box.append(el('p',nice(m.species_id)+': '+m.readiness_state.replaceAll('_',' ')+(m.requested_ivs?' · requested IV match '+(m.moves_and_requested_ivs_confirmed?'confirmed':'unconfirmed'):'')));box.append(details(row,'Move gaps, IV checks and specimen matches'));out.append(box);}out.append(details(r.limits,'Scope and remaining checks'));}
$('roster-add').onclick=guarded(addOwnedForm);$('roster-compare').onclick=guarded(compareRoster);$('roster-export').onclick=()=>download('countercurrent-roster.private.json',ownedRoster);$('roster-clear').onclick=guarded(()=>updateRoster({flags:[],specimens:[]}));$('workspace-reload').onclick=guarded(restoreWorkspace);$('saved-teams-export').onclick=()=>download('countercurrent-selected-teams.private.json',savedTeams);
$('roster-file').addEventListener('change',guarded(async()=>{const file=$('roster-file').files[0];if(!file)return;if(file.size>8*1024*1024)throw new Error('File exceeds 8 MiB');const imported=JSON.parse(await file.text());if(!imported||!Array.isArray(imported.flags)||!Array.isArray(imported.specimens))throw new Error('Choose an exported Countercurrent roster JSON file');await api('/api/roster-validate',{roster:imported});await updateRoster(imported);}));

$('ruleset')?.addEventListener('change',()=>{
  const [family,league]=$('ruleset').value.split('_');
  const cupLabels={mega_halloween_1500_v1:'mega-halloween-cup-hypothesis',mountain_great_1500_v1:'mountain-cup-hypothesis'};
  $('format').value=cupLabels[$('ruleset').value]||
    league+(family==='mega'?'-mega':'')+'-hypothesis';
});
