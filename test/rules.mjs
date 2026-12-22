// Fairness checks, played through real key presses: handover, banking, boost grace, opening track, and the move reader.
//   node test/rules.mjs
import { createRequire } from 'module';
const { chromium } = createRequire(import.meta.url)('playwright');
const url = new URL('../index.html', import.meta.url).href;
let failed = 0;
const check = (name, ok, info = '') => { if (!ok) failed++; console.log(ok ? 'ok  ' : 'FAIL', name, info); };
async function open() {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 64, height: 64 } });
  page.on('pageerror', e => { failed++; console.log('PAGE ERROR', e.message); });
  await page.goto(url); await page.waitForFunction(() => window.__rr);
  await page.evaluate(() => { const r = window.__rr; r.Mind.headless = true; r.Scene3D.render = () => {}; r.SAVE.settings.sound = r.SAVE.settings.music = false; r.SAVE.seenHint = true; });
  return { browser, page };
}
async function rules() {
  const { browser, page } = await open();
  const first = await page.evaluate(() => { const { Game, Mind, Track, startRun, frame } = window.__rr; startRun(); Mind.take(); let t = 0; while (!Track.obstacles.some(o => o.mesh.position.z > -1) && t < 30) { frame(1 / 60); t += 1 / 60; } return t; });
  check('something reaches you within 12s of starting', first < 12, `${first.toFixed(1)}s`);
  const before = await page.evaluate(() => window.__rr.Mind.driving);
  await page.keyboard.press('ArrowLeft');
  const after = await page.evaluate(() => [window.__rr.Mind.driving, window.__rr.Player.lane]);
  check('any key takes the wheel back', before && !after[0], `lane ${after[1]}`);
  await page.keyboard.press('m'); check('M hands it over again', await page.evaluate(() => window.__rr.Mind.driving));

  const bank = await page.evaluate(async () => {
    const { Game, Mind, SAVE, startRun, frame, crash } = window.__rr, wait = ms => new Promise(r => setTimeout(r, ms)), S = SAVE.stats, o = {};
    Object.keys(SAVE.missionTiers).length; SAVE.missions = [{ id: 'smash', tier: 4, prog: 0 }]; ['firstRun', 'dist500', 'dist1500', 'coins1k', 'level5', 'level10', 'firstUpg'].forEach(k => SAVE.ach[k] = true);
    SAVE.xp = -1e6; SAVE.coins = 5000;
    startRun(); Mind.take(); for (let i = 0; i < 1200; i++) frame(1 / 60);
    let c = SAVE.coins, runs = S.runs, d = S.distTotal; crash(false); await wait(1000);
    o.mindOnly = [SAVE.coins - c, S.runs - runs, S.distTotal - d];
    startRun(); Game.dist = 400; Game.runCoins = 300; c = SAVE.coins; runs = S.runs; crash(false); await wait(1000); o.first = SAVE.coins - c;
    document.getElementById('reviveBtn').click(); c = SAVE.coins; Game.runCoins += 20; Game.dist += 50; d = S.distTotal; crash(false); await wait(1000);
    o.second = SAVE.coins - c; o.dist = S.distTotal - d; o.runs = S.runs - runs;
    return o;
  });
  check('a run the mind drove earns nothing', bank.mindOnly.every(v => v === 0), JSON.stringify(bank.mindOnly));
  check('a revived run banks each coin once', bank.first === 300 && bank.second === 20 && bank.dist === 50 && bank.runs === 1, JSON.stringify(bank));
  const boost = await page.evaluate(() => {
    const { Game, Mind, startRun, frame } = window.__rr; let n = 0, died = 0; const st = window.setTimeout; window.setTimeout = (f, t) => t === 900 ? 0 : st(f, t);
    for (let i = 0; i < 80; i++) { startRun(); Game.dist = 600 + Math.random() * 2400; Mind.take(); for (let k = 0; k < 300; k++) frame(1 / 60); if (Game.state !== 'run') continue;
      Mind.release(true); Game.powers.boost.t = Game.powers.boost.max = 2.5; n++; for (let k = 0; k < 162 && Game.state === 'run'; k++) frame(1 / 60); if (Game.state !== 'run') died++; }
    return [died, n];
  });
  check('boost never ends inside a wall', boost[0] === 0, `${boost[0]} deaths in ${boost[1]} boosts`);
  await browser.close();
}
/* a pretend person: late, sloppy, and with habits. The reader should learn the habits and beat "always guess the favourite". */
async function reader(name, habit) {
  const { browser, page } = await open();
  const r = await page.evaluate(habit => {
    const { Game, Mind, Track, startRun, frame } = window.__rr, P = () => window.__rr.Player, st = window.setTimeout; window.setTimeout = (f, t) => t === 900 ? 0 : st(f, t);
    const key = k => dispatchEvent(new KeyboardEvent('keydown', { key: k }));
    const sessions = []; let n = 0, hit = 0, tally = [0, 0, 0, 0];
    for (let run = 0; run < 60; run++) {
      startRun(); let cool = 0, react = 0.6;
      while (Game.state === 'run' && Game.dist < 1500) {
        cool -= 1 / 60;
        const lane = P().lane, v = Game.speed, near = l => Track.obstacles.filter(o => !o.dead && (o.type === 'bar' || Math.abs(o.mesh.position.x - [-2.3, 0, 2.3][l]) < 1.2)).map(o => ({ o, t: -o.mesh.position.z / v })).filter(q => q.t > 0 && q.t < react).sort((a, b) => a.t - b.t)[0];
        if (cool <= 0) {
          const q = near(lane), hop = q && ['crate1', 'pit', 'mover'].includes(q.o.type); let k = null;
          if (q && q.o.type === 'bar') { if (!P().grounded) k = 'ArrowDown'; }
          else if (q && hop && P().grounded && Math.random() < habit.hop) { if (q.t < 0.32) k = 'ArrowUp'; }
          else if (q) { const opts = [lane - 1, lane + 1].filter(l => l >= 0 && l <= 2 && !near(l)); if (opts.length) { const go = opts.length === 2 ? (Math.random() < habit.right ? lane + 1 : lane - 1) : opts[0]; k = go > lane ? 'ArrowRight' : 'ArrowLeft'; } else if (P().grounded && q.t < 0.3) k = 'ArrowUp'; }
          else if (Math.random() < 0.004) k = ['ArrowLeft', 'ArrowRight', 'ArrowUp'][Math.floor(Math.random() * 3)];
          if (k) { key(k); cool = 0.25; react = 0.45 + Math.random() * 0.4; }
        }
        frame(1 / 60);
      }
      const q = Mind.read; n += q.n; hit += q.hit; q.tally.forEach((t, i) => tally[i] += t); 
    }
    return { n, hit: Math.round(100 * hit / n), favourite: Math.round(100 * Math.max(...tally) / n) };
  }, habit);
  await browser.close();
  check(`reader beats the favourite-move guess on "${name}"`, r.hit > r.favourite, `${r.hit}% vs ${r.favourite}% over ${r.n} moves`);
}
await Promise.all([rules(), reader('dodges right', { hop: 0.1, right: 0.9 }), reader('jumps everything', { hop: 0.95, right: 0.5 })]);
process.exit(failed ? 1 : 0);
