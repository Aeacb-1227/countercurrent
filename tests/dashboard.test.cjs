// Exercise frontend job state without a browser or third-party dependencies.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const root = path.join(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'countercurrent/web/app.js'), 'utf8');

function harness(fetcher) {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) elements.set(id, {
      value: '', children: [], hidden: true, disabled: false,
      listeners: {}, addEventListener(event, fn) { this.listeners[event] = fn; },
      dispatchEvent(event) { if (this.listeners[event.type]) this.listeners[event.type](event); },
      setAttribute() {},
      replaceChildren(...children) { this.children = children; },
    });
    return elements.get(id);
  }
  element('format').value = 'great-hypothesis';
  element('scenarios').value = '[]';
  element('chance-seeds').value = '0';
  const storage = new Map();
  const context = vm.createContext({
    document: {
      getElementById: element,
      querySelector: () => ({content: 'session-token'}),
      querySelectorAll: () => [],
    },
    localStorage: {
      getItem: key => storage.has(key) ? storage.get(key) : null,
      setItem: (key, value) => { storage.set(key, String(value)); },
      removeItem: key => { storage.delete(key); },
    },
    // Initialization deliberately remains pending: these tests isolate job
    // transitions, not layout, rendering or the catalog bootstrap.
    fetch: (url, args) => url === '/api/catalog' ? new Promise(() => {}) : fetcher(url, args),
    setTimeout: () => 1,
    Event: class { constructor(type) { this.type = type; } },
  });
  vm.runInContext(source, context);
  return {context, element, run: code => vm.runInContext(code, context)};
}

test('league selection sends an explicit matching ruleset and format', () => {
  const h = harness(() => new Promise(() => {}));
  for (const [league, rules] of [['little', 'ordinary_little_500_v1'], ['ultra', 'ordinary_ultra_2500_v1'], ['master', 'ordinary_master_uncapped_v1']]) {
    h.element('ruleset').value = rules;
    h.element('ruleset').listeners.change();
    const request = h.run('request({generated:true})');
    assert.equal(request.ruleset_id, rules);
    assert.equal(request.format_id, league + '-hypothesis');
  }
  for (const [rules, label] of [
    ['mega_great_1500_v1', 'great-mega-hypothesis'],
    ['mega_ultra_2500_v1', 'ultra-mega-hypothesis'],
    ['mega_master_uncapped_v1', 'master-mega-hypothesis'],
    ['mega_halloween_1500_v1', 'mega-halloween-cup-hypothesis'],
  ]) {
    h.element('ruleset').value = rules;
    h.element('ruleset').listeners.change();
    const request = h.run('request({generated:true})');
    assert.equal(request.ruleset_id, rules);
    assert.equal(request.format_id, label);
  }
  assert.equal(
    h.run('rulesetLabel({league:"master",ruleset_id:"mega_master_uncapped_v1",mega_allowed:true,cp_cap:null})'),
    'Master League · Mega Edition · No CP limit',
  );
});

test('behavior range keeps unresolved bounds and labels the declared policy median', () => {
  const h = harness(() => new Promise(() => {}));
  const display = h.run(`behaviorRangeText({
    opponent_behavior_range:{low:[0,0.2],typical:[0.45,0.45],high:[0.95,0.95]},
    best_tested_policy:'protect_cheap',
    policy_results:{protect_cheap:{opponent_policy_bounds:{protect_cheap:[0,0.2], custom:[0.95,0.95]}}}
  })`);
  assert.match(display, /0\.00%–20\.00% \/ 45\.00% \/ 95\.00%/);
  assert.match(display, /median across Protect shields · cheap charge, custom/);
  assert.match(display, /Human frequencies are unknown/);
  assert.equal(h.run('behaviorRangeText({})'), '');
});

test('double tapping holdout submits one job', async () => {
  let submissions = 0, release;
  const h = harness(async url => {
    if (url === '/api/holdout') {
      submissions++;
      await new Promise(resolve => { release = resolve; });
      return {ok: true, json: async () => ({job_id: 'one'})};
    }
    return {ok: true, json: async () => ({status: 'running', done: 0, total: 2})};
  });
  h.run('currentReport = {status:"experimental_full_team_comparison"}');
  const first = h.run('runHoldout()');
  await assert.rejects(h.run('runHoldout()'), /already active/);
  assert.equal(submissions, 1);
  assert.equal(h.element('run').disabled, true);
  release();
  await first;
  assert.equal(h.run('currentJob'), 'one');
  assert.equal(h.run('jobBusy'), true);
});

test('holdouts reuse the saved discovery job ID even when its report exceeds the upload limit', async () => {
  const submitted = [];
  const report = {format_id: 'great-hypothesis', status: 'experimental_full_team_comparison',
    battleDetails: 'x'.repeat(9 * 1024 * 1024)};
  const h = harness(async (url, args) => {
    if (url === '/api/jobs/discovery') return {ok: true, json: async () => ({status: 'complete', result: report})};
    if (url === '/api/jobs/holdout') return {ok: true, json: async () => ({
      status: 'complete', result: {status: 'frozen_policy_out_of_battery_evaluation'},
    })};
    submitted.push([url, JSON.parse(args.body)]);
    assert.ok(args.body.length < 1024);
    return {ok: true, json: async () => ({job_id: 'holdout'})};
  });
  h.run('renderResults=()=>{};renderHoldout=()=>{};currentJob="discovery";setBusy(true)');
  await h.run('poll()');
  await h.run('runHoldout()');
  h.element('scenario-source').value = 'generated';
  await h.run('runHoldout()');
  assert.deepEqual(submitted.map(([url]) => url), ['/api/holdout', '/api/guided-holdout']);
  for (const [, body] of submitted) {
    assert.equal(body.discovery_job_id, 'discovery');
    assert.equal(body.discovery, undefined);
  }
});

test('connection failure preserves the active job and permits polling to resume', async () => {
  let offline = true;
  const h = harness(async () => {
    if (offline) throw new Error('offline');
    return {ok: true, json: async () => ({status: 'cancelled', error: 'Cancelled'})};
  });
  h.run('currentJob="one";setBusy(true)');
  await h.run('poll()');
  assert.equal(h.run('currentJob'), 'one');
  assert.equal(h.run('jobBusy'), true);
  assert.equal(h.element('resume').hidden, false);
  assert.equal(h.element('run').disabled, true);
  offline = false;
  await h.element('resume').onclick();
  assert.equal(h.run('currentJob'), null);
  assert.equal(h.run('jobBusy'), false);
  assert.equal(h.element('resume').hidden, true);
});

test('Cancel during submission is sent once for the returned job before polling', async () => {
  const calls = [];
  let finishSubmission;
  const h = harness(async (url, args) => {
    calls.push(url);
    if (url === '/api/experiment') {
      await new Promise(resolve => { finishSubmission = resolve; });
      return {ok: true, json: async () => ({job_id: 'submitted'})};
    }
    if (url === '/api/cancel') {
      assert.deepEqual(JSON.parse(args.body), {job_id: 'submitted'});
      return {ok: true, json: async () => ({status: 'cancellation_requested'})};
    }
    assert.equal(url, '/api/jobs/submitted');
    return {ok: true, json: async () => ({status: 'cancelled', error: 'Cancelled'})};
  });
  h.run('request=()=>({mode:"review"})');
  const submitting = h.element('run').onclick();
  assert.equal(h.element('cancel').hidden, false);
  await h.element('cancel').onclick();
  await h.element('cancel').onclick();
  assert.deepEqual(calls, ['/api/experiment']);

  finishSubmission();
  await submitting;
  assert.deepEqual(calls, ['/api/experiment', '/api/cancel', '/api/jobs/submitted']);
  assert.equal(h.element('run').disabled, false);
  assert.equal(h.element('cancel').hidden, true);
});

test('failed submission releases controls', async () => {
  const h = harness(async () => ({ok: false, json: async () => ({error: 'queue full'})}));
  h.run('request=()=>({mode:"review"})');
  await assert.rejects(h.run('run()'), /queue full/);
  assert.equal(h.run('jobBusy'), false);
  assert.equal(h.element('run').disabled, false);
  assert.equal(h.element('cancel').hidden, true);
});

test('multi-round selection submits the optimizer request through the existing job flow', async () => {
  let submitted;
  const h = harness(async (url, args) => {
    if (url === '/api/optimize') {
      submitted = JSON.parse(args.body);
      return {ok: true, json: async () => ({job_id: 'optimizer'})};
    }
    return {ok: true, json: async () => ({status: 'running', done: 1, total: 20})};
  });
  h.element('search-process').value = 'adaptive';
  h.element('optimization-rounds').value = '3';
  h.run('request=()=>({mode:"review",max_candidates:12})');
  await h.run('run()');
  assert.deepEqual(submitted, {experiment:{mode:'review',max_candidates:12},rounds:3,beam_width:3});
  assert.equal(h.run('currentJob'), 'optimizer');
});

test('search progress reports a stage before battle counts exist', async () => {
  const h = harness(async () => ({ok: true, json: async () => ({status: 'running', done: 0, total: null, stage: 'candidates'})}));
  h.run('currentJob="one";setBusy(true)');
  await h.run('poll()');
  assert.match(h.element('progress-stage').textContent, /Picking candidate teams/);
  h.run('renderJobProgress({status:"running", done:40, total:2288, stage:"pool"})');
  assert.match(h.element('progress-stage').textContent, /Reading the Pokémon pool: 40 of 2288/);
  assert.equal(h.run('currentJob'), 'one');
});

test('all literal UI references exist exactly once in the actual HTML', () => {
  const html = fs.readFileSync(path.join(root, 'countercurrent/web/index.html'), 'utf8');
  const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
  assert.equal(ids.length, new Set(ids).size, 'duplicate HTML IDs');
  for (const match of source.matchAll(/\$\('([^']+)'\)/g)) {
    assert.ok(ids.includes(match[1]), 'missing element ' + match[1]);
  }
});

function ivCard(values = ['', '', '']) {
  const inputs = {
    '.species': {value: 'quagsire'}, '.fast': {value: 'MUD_SHOT'},
    '.c1': {value: 'AQUA_TAIL'}, '.c2': {value: 'STONE_EDGE'},
    '.anchor': {checked: true}, '.lock-moves': {checked: true},
    '.lock-position': {checked: true}, '.level': {value: ''}, '.mega-level': {value: ''},
  };
  ['attack', 'defense', 'hp'].forEach((name, i) => {inputs['.iv-' + name] = {value: values[i]};});
  return {querySelector: selector => inputs[selector], inputs};
}

test('optional IV fields distinguish reference, explicit zeros and invalid partial input', () => {
  const h = harness(async () => {});
  h.run('species = new Map([["quagsire", {}]])');
  h.context.card = ivCard();
  assert.equal(h.run('readMember(card).ivs'), undefined);
  h.context.card = ivCard(['0', '15', '14']);
  assert.equal(h.run('JSON.stringify(readMember(card).ivs)'), '[0,15,14]');
  for (const bad of [['0', '', '14'], ['-1', '2', '3'], ['16', '2', '3'], ['1.5', '2', '3']]) {
    h.context.card = ivCard(bad);
    assert.throws(() => h.run('readMember(card)'), /all three IVs/);
  }
});

test('core requests retain explicit IVs only with the required exact moves lock', () => {
  const h = harness(async () => {});
  h.context.card = ivCard(['0', '15', '14']);
  h.element('mode').value = 'core';
  h.run('species = new Map([["quagsire", {}]]); cards = () => [card]');
  assert.equal(h.run('JSON.stringify(request().anchors[0].ivs)'), '[0,15,14]');
  assert.equal(h.run('request().anchors[0].slot'), 0);
  h.context.card.inputs['.lock-moves'].checked = false;
  assert.throws(() => h.run('request()'), /Lock moves/);
});

test('loading a reference example clears prior explicit IV inputs', () => {
  const h = harness(async () => {});
  h.context.card = ivCard(['1', '2', '3']);
  h.run('cards = () => [card]; fillMoves = () => {}; fillTeam([{species_id:"quagsire"}])');
  assert.equal(h.run('readIVs(card)'), undefined);
});

test('team and core requests preserve explicit levels and source-supported Mega Levels', () => {
  const h = harness(async () => {});
  const card = ivCard(['15', '15', '15']);
  h.context.card = card;
  card.inputs['.species'].value = 'mewtwo_mega_y';
  card.inputs['.fast'].value = 'PSYCHO_CUT';
  card.inputs['.c1'].value = 'PSYSTRIKE';
  card.inputs['.c2'].value = 'SHADOW_BALL';
  card.inputs['.level'].value = '51';
  card.inputs['.mega-level'].value = '4';
  h.element('mode').value = 'core';
  h.run('species = new Map([["mewtwo_mega_y", {mega_levels:[1,2,3,4]}]]); cards = () => [card]');
  assert.equal(h.run('readTeam()[0].level'), 51);
  assert.equal(h.run('readTeam()[0].mega_level'), 4);
  assert.equal(h.run('request().anchors[0].level'), 51);
  assert.equal(h.run('request().anchors[0].mega_level'), 4);
  assert.equal(h.run('specimenLabel(readTeam()[0])'), 'IVs 15/15/15 · level 51 · Mega Level 4');
  card.inputs['.level'].value = '49.25';
  assert.throws(() => h.run('readTeam()'), /half-level/);
  card.inputs['.level'].value = '50.5';
  h.run('species.get("mewtwo_mega_y").mega_levels.pop()');
  assert.throws(() => h.run('readTeam()'), /supported by the exact form/);
});

test('ownership projection sends only team identity after discovery, without scores or policy edits', () => {
  const h = harness(async () => {});
  h.run('currentReport={request:{format_id:"great-hypothesis"},results:[{team_id:"a",team:[{species_id:"talonflame"}],score:999,best_tested_policy:"protect_cheap"}]};ownedRoster={flags:[{species_id:"talonflame",ownership_state:"owned_confirmed"}],specimens:[]}');
  const payload=JSON.parse(h.run('JSON.stringify(rosterOverlayPayload())'));
  assert.deepEqual(payload.teams,[{team_id:'a',team:[{species_id:'talonflame'}]}]);
  assert.equal(payload.roster.flags[0].species_id,'talonflame');
  assert.equal(h.run('currentReport.results[0].score'),999);
});
test('roster comparison requires a completed discovery report', () => {
  const h = harness(async () => {});
  assert.throws(() => h.run('rosterOverlayPayload()'), /Complete a Team Lab/);
});

test('guided core requests do not require opponent JSON and preserve selected moves', () => {
  const h=harness(async()=>{});
  h.element('scenarios').value='';
  h.element('mode').value='core';
  h.context.card=ivCard();
  h.run('species=new Map([["quagsire",{}]]);cards=()=>[card]');
  const request=JSON.parse(h.run('JSON.stringify(request({generated:true}))'));
  assert.equal(request.scenarios,undefined);
  assert.equal(request.anchors[0].species_id,'quagsire');
  assert.equal(request.anchors[0].lock_moves,true);
});

test('automatic opponent mode submits a guided job with explicit sample settings', async () => {
  let submitted;
  const h=harness(async(url,args)=>{
    if(url==='/api/guided-search'){submitted=JSON.parse(args.body);return {ok:true,json:async()=>({job_id:'guided'})};}
    return {ok:true,json:async()=>({status:'running',done:0,total:4})};
  });
  h.element('scenario-source').value='generated';
  h.element('scenario-count').value='4';h.element('scenario-seed').value='1701';
  h.element('search-process').value='adaptive';h.element('optimization-rounds').value='3';
  h.run('request=({generated})=>({mode:"search",generated})');
  await h.run('run()');
  assert.equal(submitted.scenario_count,4);assert.equal(submitted.scenario_seed,1701);
  assert.equal(submitted.rounds,3);assert.equal(submitted.experiment.generated,true);
  assert.equal(h.run('currentJob'),'guided');
});

test('automatic frozen evaluation chooses a new fixed opponent seed without opponent JSON', async () => {
  let submitted;
  const h=harness(async(url,args)=>{
    if(url==='/api/guided-holdout'){submitted=JSON.parse(args.body);return {ok:true,json:async()=>({job_id:'new-battery'})};}
    return {ok:true,json:async()=>({status:'running',done:0,total:4})};
  });
  h.element('scenario-source').value='generated';h.element('scenario-count').value='4';
  h.element('scenarios').value='';
  h.run('currentReport={format_id:"great-hypothesis",opponent_generation:{seed:1701}}');
  await h.run('runHoldout()');
  assert.equal(submitted.request.scenario_seed,1702);
  assert.equal(submitted.request.scenarios,undefined);
});

test('workspace restore reloads saved roster and historical selections', async () => {
  const h=harness(async()=>({ok:true,json:async()=>({sections:{roster:{status:'available',revision:3,value:{flags:[{species_id:'quagsire',ownership_state:'owned_confirmed'}],specimens:[]}},teams:{status:'available',revision:2,value:[{team_id:'saved',team:[]}]}}})}));
  h.run('renderRoster=()=>{};renderSavedTeams=()=>{}');
  await h.run('restoreWorkspace()');
  assert.equal(h.run('ownedRoster.flags[0].species_id'),'quagsire');
  assert.equal(h.run('savedTeams[0].team_id'),'saved');
  assert.equal(h.run('workspaceRevisions.roster'),3);
});

test('failed local roster save preserves displayed ownership and revision', async () => {
  const h=harness(async()=>({ok:false,json:async()=>({error:'Workspace changed in another tab'})}));
  h.run('ownedRoster={flags:[{species_id:"quagsire"}],specimens:[]};workspaceRevisions.roster=3;renderRoster=()=>{}');
  await assert.rejects(h.run('updateRoster({flags:[],specimens:[]})'),/another tab/);
  assert.equal(h.run('ownedRoster.flags[0].species_id'),'quagsire');
  assert.equal(h.run('workspaceRevisions.roster'),3);
  assert.equal(h.run('workspaceBusy'),false);
});

test('overlapping local saves cannot silently overwrite one another', async () => {
  let finish,requests=0;
  const h=harness(async()=>{requests++;return new Promise(resolve=>{finish=()=>resolve({ok:true,json:async()=>({revision:1,value:{flags:[],specimens:[]}})});});});
  h.run('workspaceRevisions.roster=0');
  const pending=h.run('saveWorkspace("roster",{flags:[],specimens:[]})');
  await assert.rejects(h.run('saveWorkspace("roster",{flags:[],specimens:[]})'),/already in progress/);
  assert.equal(requests,1);finish();await pending;
  assert.equal(h.run('workspaceBusy'),false);
});

test('corrupt stored roster cannot become an editable empty replacement', async () => {
  const h=harness(async()=>({ok:true,json:async()=>({sections:{roster:{status:'unavailable',revision:null,value:null,error:'checksum mismatch'},teams:{status:'available',revision:0,value:[]}}})}));
  h.run('renderRoster=()=>{};renderSavedTeams=()=>{}');
  await h.run('restoreWorkspace()');
  await assert.rejects(h.run('saveWorkspace("roster",{flags:[],specimens:[]})'),/Reload/);
  assert.equal(h.run('workspaceRevisions.roster'),null);
});

test('battle-log picker lists every Mega league format', () => {
  const html = fs.readFileSync(path.join(root, 'countercurrent/web/index.html'), 'utf8');
  for (const value of ['great-mega', 'ultra-mega', 'master-mega']) {
    assert.match(html, new RegExp('value="' + value + '"'));
  }
});

test('storage review tab loads search-string results from a saved CSV', async () => {
  const html = fs.readFileSync(path.join(root, 'countercurrent/web/index.html'), 'utf8');
  assert.match(html, /data-tab="storage"/);
  assert.match(html, /id="storage"/);
  assert.match(html, /Storage review/);
  let submitted;
  const h = harness(async (url, args) => {
    if (url === '/api/storage-review' && args?.body) {
      submitted = JSON.parse(args.body);
      return {ok: true, json: async () => ({status: 'ready', scan_count: 1, cached: false, counts: {keep: 1, transfer: 0, edge: 0}, copies: [], search_blocks: []})};
    }
    return {ok: true, json: async () => ({status: 'missing_scans'})};
  });
  h.run('renderStorageReview=()=>{};renderStorageFilters=()=>{}');
  await h.run('loadStorageReview({csv:"Index,Name\\n1,Azumarill",save:true})');
  assert.deepEqual(submitted, {csv: 'Index,Name\n1,Azumarill', save: true});
});

test('trade list tab scores all six formats from a saved CSV', async () => {
  const html = fs.readFileSync(path.join(root, 'countercurrent/web/index.html'), 'utf8');
  assert.match(html, /data-tab="tradelist"/);
  assert.match(html, /id="tradelist"/);
  for (const label of ['GL', 'GL Mega', 'UL', 'UL Mega', 'ML', 'ML Mega']) {
    assert.match(html, new RegExp(label));
  }
  let submitted;
  const h = harness(async (url, args) => {
    if (url === '/api/trade-list' && args?.body) {
      submitted = JSON.parse(args.body);
      return {ok: true, json: async () => ({status: 'ready', scan_count: 1, cached: false})};
    }
    return {ok: true, json: async () => ({status: 'missing_scans', formats: []})};
  });
  h.run('renderTradeList=()=>{};renderTradeFilters=()=>{}');
  await h.run('loadTradeList({csv:"Index,Name\\n1,Azumarill",save:true})');
  assert.deepEqual(submitted, {csv: 'Index,Name\n1,Azumarill', save: true});
  await h.run('loadTradeList()');
  assert.match(h.element('trade-list-status').textContent, /No saved CSV yet|Saved CSV/);
});

test('Update meta posts an empty payload instead of hardcoded Great League', async () => {
  let submitted;
  const h = harness(async (url, args) => {
    if (url === '/api/meta-update') {
      submitted = JSON.parse(args.body);
      return {ok: true, json: async () => ({ok: true, last_updated: '2026-12-28T00:00:00Z', catalog_changed: false, overlay: {}})};
    }
    return {ok: true, json: async () => ({})};
  });
  await h.run('updateMeta()');
  assert.deepEqual(submitted, {});
  assert.match(h.element('meta-update-status').textContent, /Meta updated/);
});

test('switching to Master during a Master Mega week turns Mega on', () => {
  const h = harness(() => new Promise(() => {}));
  h.element('ruleset').value = 'ordinary_great_1500_v1';
  h.element('ruleset').listeners.change = () => {};
  h.run('scheduleData={mega_default:{master:true}}; pickerLeague="master"; pickerCup=null; pickerCupRuleset=null; pickerMega=!!(scheduleData.mega_default[pickerLeague]); applyPicker()');
  assert.equal(h.element('ruleset').value, 'mega_master_uncapped_v1');
  assert.equal(h.element('mega-toggle').checked, true);
});

test('supported past cups select their own ruleset instead of always Halloween', () => {
  const h = harness(() => new Promise(() => {}));
  h.element('ruleset').listeners.change = () => {};
  h.run('selectCup({id:"jungle",supported:true,ruleset_id:"ordinary_great_1500_v1",mega:false})');
  assert.equal(h.run('pickerCup'), 'jungle');
  assert.equal(h.element('ruleset').value, 'ordinary_great_1500_v1');
  h.run('selectCup({id:"mega-halloween",supported:true,ruleset_id:"mega_halloween_1500_v1",mega:true})');
  assert.equal(h.element('ruleset').value, 'mega_halloween_1500_v1');
});

test('pending workspace reload blocks edits until its snapshot is installed', async () => {
  let finish,requests=0;
  const h=harness(async()=>{requests++;return new Promise(resolve=>{finish=()=>resolve({ok:true,json:async()=>({sections:{roster:{status:'available',revision:3,value:{flags:[],specimens:[]}},teams:{status:'available',revision:0,value:[]}}})});});});
  h.run('renderRoster=()=>{};renderSavedTeams=()=>{};workspaceRevisions.roster=2');
  const pending=h.run('restoreWorkspace()');
  await assert.rejects(h.run('saveWorkspace("roster",{flags:[],specimens:[]})'),/already in progress/);
  assert.equal(requests,1);finish();await pending;
  assert.equal(h.run('workspaceRevisions.roster'),3);
  assert.equal(h.run('workspaceBusy'),false);
});

const STALE_JOB = 'aaaaaaaaaaaaaaaaaaaaaaaa';

test('page-load reconnect to a deleted saved job clears idle UI without an error banner', async () => {
  const polls = [];
  const h = harness(async url => {
    polls.push(url);
    return {ok: false, json: async () => ({error: 'Unknown or deleted job'})};
  });
  h.context.window = {};
  h.context.localStorage.setItem('wincon-job', STALE_JOB);
  h.element('error').hidden = true;
  await h.run('reconnectSavedJob()');
  assert.deepEqual(polls, ['/api/jobs/' + STALE_JOB]);
  assert.equal(h.context.localStorage.getItem('wincon-job'), null);
  assert.equal(h.run('currentJob'), null);
  assert.equal(h.run('jobBusy'), false);
  assert.equal(h.element('run').disabled, false);
  assert.equal(h.element('cancel').hidden, true);
  assert.equal(h.element('resume').hidden, true);
  assert.equal(h.element('progress-panel').hidden, true);
  assert.equal(h.element('error').hidden, true);
  assert.equal(h.element('job-status').textContent, '');
});

test('Reconnect to search after a lost connection also drops a deleted saved job', async () => {
  const h = harness(async () => ({ok: false, json: async () => ({error: 'Unknown or deleted job'})}));
  h.context.localStorage.setItem('wincon-job', STALE_JOB);
  h.run(`currentJob='${STALE_JOB}';jobOrigin='saved';setBusy(true);showProgress(true)`);
  h.element('cancel').hidden = false;
  h.element('resume').hidden = false;
  h.element('progress-panel').hidden = false;
  h.element('progress-stage').textContent = 'Lost connection to the search';
  h.element('job-status').textContent = 'Reconnect to keep checking this search.';
  await h.element('resume').onclick();
  assert.equal(h.context.localStorage.getItem('wincon-job'), null);
  assert.equal(h.run('currentJob'), null);
  assert.equal(h.run('jobBusy'), false);
  assert.equal(h.element('run').disabled, false);
  assert.equal(h.element('cancel').hidden, true);
  assert.equal(h.element('resume').hidden, true);
  assert.equal(h.element('progress-panel').hidden, true);
  assert.equal(h.element('error').hidden, true);
});

test('a job started in this session still reports an unexpected missing-job error', async () => {
  const h = harness(async () => ({ok: false, json: async () => ({error: 'Unknown or deleted job'})}));
  h.run(`currentJob='${STALE_JOB}';jobOrigin='session';setBusy(true);showProgress(true)`);
  h.context.localStorage.setItem('wincon-job', STALE_JOB);
  h.element('cancel').hidden = false;
  await h.run('poll()');
  assert.equal(h.element('error').hidden, false);
  assert.equal(h.element('error').textContent, 'Unknown or deleted job');
  assert.equal(h.run('currentJob'), null);
  assert.equal(h.run('jobBusy'), false);
  assert.equal(h.element('cancel').hidden, true);
  assert.equal(h.element('resume').hidden, true);
  assert.equal(h.context.localStorage.getItem('wincon-job'), null);
});

test('an invalid saved job ID is discarded on load without polling', async () => {
  const polls = [];
  const h = harness(async url => { polls.push(url); return {ok: true, json: async () => ({})}; });
  h.context.localStorage.setItem('wincon-job', 'not-a-job');
  await h.run('reconnectSavedJob()');
  assert.deepEqual(polls, []);
  assert.equal(h.context.localStorage.getItem('wincon-job'), null);
  assert.equal(h.run('jobBusy'), false);
  assert.equal(h.element('error').hidden, true);
});

test('page-load reconnect keeps polling a saved job that is still running', async () => {
  const polls = [];
  const h = harness(async url => {
    polls.push(url);
    return {ok: true, json: async () => ({status: 'running', done: 1, total: 4, stage: 'battles'})};
  });
  h.context.localStorage.setItem('wincon-job', STALE_JOB);
  await h.run('reconnectSavedJob()');
  assert.deepEqual(polls, ['/api/jobs/' + STALE_JOB]);
  assert.equal(h.run('currentJob'), STALE_JOB);
  assert.equal(h.run('jobBusy'), true);
  assert.equal(h.context.localStorage.getItem('wincon-job'), STALE_JOB);
  assert.equal(h.element('error').hidden, true);
});

test('best-team format helper keeps Mega and Little Cup distinct', () => {
  const h = harness(() => new Promise(() => {}));
  h.run('bestLeague="master"; bestMega=true;');
  assert.equal(h.run('bestFormat()'), 'master-mega');
  h.run('bestLeague="little"; bestMega=true;');
  assert.equal(h.run('bestFormat()'), 'little');
  h.run('bestCup="fighting";');
  assert.equal(h.run('bestFormat()'), 'fighting');
});

test('workspace restore does not poll a saved job ID', async () => {
  const urls = [];
  const h = harness(async url => {
    urls.push(url);
    return {ok: true, json: async () => ({sections: {roster: {status: 'available', revision: 1, value: {flags: [], specimens: []}}, teams: {status: 'available', revision: 1, value: []}}})};
  });
  h.context.localStorage.setItem('wincon-job', STALE_JOB);
  h.run('renderRoster=()=>{};renderSavedTeams=()=>{}');
  await h.run('restoreWorkspace()');
  assert.deepEqual(urls, ['/api/workspace']);
  assert.equal(h.context.localStorage.getItem('wincon-job'), STALE_JOB);
});
