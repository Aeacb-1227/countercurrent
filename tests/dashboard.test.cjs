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
      replaceChildren(...children) { this.children = children; },
    });
    return elements.get(id);
  }
  element('format').value = 'great-hypothesis';
  element('scenarios').value = '[]';
  element('chance-seeds').value = '0';
  const context = vm.createContext({
    document: {
      getElementById: element,
      querySelector: () => ({content: 'session-token'}),
      querySelectorAll: () => [],
    },
    // Initialization deliberately remains pending: these tests isolate job
    // transitions, not layout, rendering or the catalog bootstrap.
    fetch: (url, args) => url === '/api/catalog' ? new Promise(() => {}) : fetcher(url, args),
    setTimeout: () => 1,
  });
  vm.runInContext(source, context);
  return {context, element, run: code => vm.runInContext(code, context)};
}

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

test('failed submission releases controls', async () => {
  const h = harness(async () => ({ok: false, json: async () => ({error: 'queue full'})}));
  h.run('request=()=>({mode:"review"})');
  await assert.rejects(h.run('run()'), /queue full/);
  assert.equal(h.run('jobBusy'), false);
  assert.equal(h.element('run').disabled, false);
  assert.equal(h.element('cancel').hidden, true);
});

test('all literal UI references exist exactly once in the actual HTML', () => {
  const html = fs.readFileSync(path.join(root, 'countercurrent/web/index.html'), 'utf8');
  const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
  assert.equal(ids.length, new Set(ids).size, 'duplicate HTML IDs');
  for (const match of source.matchAll(/\$\('([^']+)'\)/g)) {
    assert.ok(ids.includes(match[1]), 'missing element ' + match[1]);
  }
});
