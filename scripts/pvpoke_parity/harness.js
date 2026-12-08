// Load PvPoke's own battle code in Node, with a Game Master file we choose.
// Usage: require('./harness.js')(pvpokeDir, gamemasterPath) -> vm context
// Only the battle files are loaded. No browser, no network.
const fs = require('fs');
const vm = require('vm');

module.exports = function load(pvpokeDir, gamemasterPath) {
  const data = JSON.parse(fs.readFileSync(gamemasterPath, 'utf8'));
  const noop = () => {};
  const jq = function () {
    return { insertAfter: noop, eq: () => ({}), length: 0, on: noop, find: () => jq(),
             val: noop, html: noop, append: noop };
  };
  const queue = [];
  jq.ajax = (o) => { queue.push(o); };
  jq.getJSON = noop;
  jq.each = (a, f) => { for (const k in a) f(k, a[k]); };
  const ctx = {
    console: { log: noop, error: console.error, warn: noop }, $: jq, jQuery: jq,
    host: 'localhost', webRoot: '', siteVersion: '1',
    settings: { gamemaster: 'gamemaster', defaultIVs: 'gamemaster', animateTimeline: 0,
                matrixDirection: 'row', hotMoveThreshold: 0 },
    window: {}, document: {}, Math, JSON, Array, Object, String, Number, parseInt,
    parseFloat, isNaN, Date, setTimeout, clearTimeout,
  };
  ctx.window = ctx;
  vm.createContext(ctx);
  const base = pvpokeDir.replace(/\/$/, '') + '/src/js/';
  for (const f of ['GameMaster.js', 'pokemon/Pokemon.js', 'pokemon/Player.js',
                   'battle/DamageCalculator.js', 'battle/timeline/TimelineEvent.js',
                   'battle/timeline/TimelineAction.js', 'battle/actions/ActionLogic.js',
                   'battle/Battle.js']) {
    vm.runInContext(fs.readFileSync(base + f, 'utf8'), ctx, { filename: f });
  }
  vm.runInContext('var gm = GameMaster.getInstance();', ctx);
  // GameMaster asks for its JSON with $.ajax. Answer after the object exists.
  while (queue.length) {
    const o = queue.shift();
    if (o.url.includes('gamemaster')) o.success(JSON.parse(JSON.stringify(data)));
    else if (o.error) o.error({}, 'not loaded in this harness');
  }
  return ctx;
};
