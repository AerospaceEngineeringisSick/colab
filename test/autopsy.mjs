// Checks the "last way out" claim against the real game instead of the mind's own simulation.
// 1. A clumsy bot plays a seeded run and crashes. The mind names the last moment and the escape.
// 2. The same seed is replayed identically, but the escape is played at that moment: it must survive.
// 3. The same seed again, with random inputs from just after that moment: every attempt must crash.
//   node test/autopsy.mjs [crashes per world]
import { createRequire } from 'module';
const { chromium } = createRequire(import.meta.url)('playwright');
const COUNT = +(process.argv[2] || 10), url = new URL('../index.html', import.meta.url).href;

async function world(id, w) {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 64, height: 64 } });
  page.on('pageerror', e => console.log('PAGE ERROR', e.message));
  await page.goto(url); await page.waitForFunction(() => window.__rr);
  const res = await page.evaluate(({ id, COUNT, w }) => {
    const { Game, Mind, SAVE, Scene3D, Track, startRun, frame } = window.__rr, P = () => window.__rr.Player;
    Mind.headless = true; Scene3D.render = Scene3D.burst = () => {};
    // scenery and sparks draw random numbers too; replace them with a bare clock so a seed fixes the whole run
    let T = 0; Object.defineProperty(Scene3D, 'time', { get: () => T }); Scene3D.update = dt => { T += dt; };
    SAVE.settings.sound = SAVE.settings.music = false; SAVE.world = id; SAVE.level = 40;
    // three.js draws random numbers for the UUID of every new mesh: fill the object pools so none are made mid-run
    startRun(); for (let i = 0; i < 300; i++) Track.spawnChunk(-100, i / 300); Track.clear();
    const st = window.setTimeout; window.setTimeout = (f, t) => t === 900 ? 0 : st(f, t);   // no game-over sheet
    const seeded = s => () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    const act = a => { if (a === 1) P().steer(-1); else if (a === 2) P().steer(1); else if (a === 3) P().jump(); else if (a === 4) P().slam(); };
    // clumsy bot: plays the mind's move most of the time, freezes or fumbles the rest
    function run(seed, moves, until, then) {   // `moves` replays a recorded run instead of thinking again
      Math.random = seeded(seed); const bot = seeded(seed * 7 + 1);
      T = 0; startRun();
      let f = 0, frozen = 0; const made = {};
      while (Game.state === 'run' && f < 60 * 240) {
        if (until !== undefined && f >= until) { const r = then(f - until); if (r) return { f, alive: true }; }
        else if (moves) act(moves[f]);
        else if (f % 6 === 0) {
          if (frozen > 0) frozen--; else if (bot() < 0.03) frozen = 8;
          else { let a = Mind.think().a; if (bot() < 0.02) a = 1 + Math.floor(bot() * 4); act(made[f] = a); }
        }
        frame(1 / 60); f++;
      }
      return { f, alive: Game.state === 'run', made };
    }
    const out = { id, crashes: 0, noWay: 0, escaped: 0, failed: 0, late: 0, lateDied: 0, ago: [], drift: 0 };
    for (let i = 0; out.crashes < COUNT && i < COUNT * 3; i++) {
      const seed = 1000 * w + i + 1;
      const a = run(seed); if (a.alive) continue;
      Mind.verdict(); const p = Mind.post; out.crashes++;
      const again = run(seed, a.made); if (again.f !== a.f) out.drift++;
      if (!p.last) { out.noWay++; continue; }
      const back = Math.round(p.ago * 60), at = a.f - back; out.ago.push(+p.ago.toFixed(3));
      const e = run(seed, a.made, at, k => { if (p.plan[k]) act(p.plan[k]); return k >= back + 50; });
      if (e.alive) out.escaped++; else out.failed++;
      if (back > 1) for (let j = 0; j < 30; j++) {   // one single frame after the last way out
        const r = seeded(seed * 31 + j); out.late++;
        const l = run(seed, a.made, at + 1, k => { if (r() < 0.3) act(1 + Math.floor(r() * 4)); return k >= back + 50; });
        if (!l.alive) out.lateDied++;
      }
    }
    return out;
  }, { id, COUNT, w });
  await browser.close(); return res;
}
const all = await Promise.all(['meadow', 'temple', 'molten', 'frozen'].map(world));
for (const r of all) console.log(r.id.padEnd(7), `crashes ${r.crashes}  escape works ${r.escaped}/${r.escaped + r.failed}  too late: ${r.lateDied}/${r.late} die  no way out ${r.noWay}  replay drift ${r.drift}  last chance ${r.ago.map(a => a.toFixed(2)).join(' ')}s`);
process.exit(all.some(r => r.failed || r.drift) ? 1 : 0);
