// node run_pvpoke.js <pvpokeDir> <gamemaster.json> <cases.json> <out.json> [--bait]
// Runs each case through PvPoke's Battle.simulate() and writes final HP.
// Shield baiting and move-timing optimization are turned off so the run
// tests battle mechanics, not PvPoke's AI preferences.
const fs = require('fs');
const vm = require('vm');
const [pvpokeDir, gmPath, casesPath, outPath, ...flags] = process.argv.slice(2);
// --bait turns on PvPoke's default shield baiting for the shield fixtures.
const BAIT = flags.includes('--bait');
const ctx = require('./harness.js')(pvpokeDir, gmPath);
ctx.CASES = JSON.parse(fs.readFileSync(casesPath, 'utf8')).cases;
ctx.BAIT = BAIT;
vm.runInContext(`
var OUT = [];
function mk(l, i, b, shields) {
  var p = new Pokemon(l.species_id, i, b);
  p.initialize(b.getCP());
  p.setShadowType(l.shadow ? 'shadow' : 'normal');
  p.levelCap = 51;
  p.ivs.atk = l.ivs[0]; p.ivs.def = l.ivs[1]; p.ivs.hp = l.ivs[2];
  p.setLevel(l.level, true);
  p.selectMove('fast', l.fast_move);
  p.selectMove('charged', l.charged_moves[0], 0);
  if (l.charged_moves.length > 1) p.selectMove('charged', l.charged_moves[1], 1);
  else p.selectMove('charged', 'none', 1);
  p.setShields(shields);
  p.baitShields = BAIT ? 1 : 0;
  p.optimizeMoveTiming = false;
  return p;
}
for (var c of CASES) {
  var b = new Battle(); b.setCP(c.cp_cap);
  var p1 = mk(c.a, 0, b, c.shields[0]), p2 = mk(c.b, 1, b, c.shields[1]);
  b.setNewPokemon(p1, 0, false); b.setNewPokemon(p2, 1, false);
  b.simulate();
  var pokemon = [p1, p2];
  var timeline = b.getTimeline();
  var charges = timeline.filter(e => e.type.startsWith('charged ')).map(e => {
    var move = pokemon[e.actor].chargedMoves.find(m => m.name === e.name);
    if (!move) throw new Error('Unknown timeline Charged Attack: ' + e.name);
    return [e.turn, 'ab'[e.actor], move.moveId];
  });
  var row = { hp_a: p1.hp, hp_b: p2.hp, attack_a: p1.stats.atk, hp_max_a: p1.stats.hp,
              attack_b: p2.stats.atk, hp_max_b: p2.stats.hp,
              energy_a: p1.energy, energy_b: p2.energy, shields_a: p1.shields, shields_b: p2.shields,
              turns: b.getTurns() - 1, charges,
              moves_a: [p1.fastMove.moveId].concat(p1.chargedMoves.map(m => m.moveId)),
              moves_b: [p2.fastMove.moveId].concat(p2.chargedMoves.map(m => m.moveId)) };
  if (c.shields.some(Boolean)) {
    row.shield_uses = timeline.filter(e => e.type === 'shield').map(e => [e.turn, 'ab'[e.actor]]);
  }
  OUT.push(row);
}
`, ctx);
fs.writeFileSync(outPath, JSON.stringify(ctx.OUT));
console.log('PvPoke cases run: ' + ctx.OUT.length);
