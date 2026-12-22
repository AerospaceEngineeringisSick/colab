// Puts the mind through the real game (not a copy of it) in headless Chromium, faster than real time.
//   node test/mind.mjs [runs per world] [metres per run]
import { createRequire } from 'module';
import { fileURLToPath } from 'url';
const { chromium } = createRequire(import.meta.url)('playwright');
const RUNS = +(process.argv[2] || 3), GOAL = +(process.argv[3] || 3000);
const url = new URL('../index.html', import.meta.url).href;

async function world(id) {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 64, height: 64 } });
  page.on('pageerror', e => console.log('PAGE ERROR', e.message));
  await page.goto(url); await page.waitForFunction(() => window.__rr);
  const out = [];
  for (let i = 0; i < RUNS; i++) out.push(await page.evaluate(({ id, GOAL }) => {
    const { Game, Mind, SAVE, Scene3D, Track, startRun, frame } = window.__rr;
    Mind.headless = true; Scene3D.render = () => {};
    SAVE.settings.sound = SAVE.settings.music = false; SAVE.world = id; SAVE.level = 40;
    startRun(); Mind.take();
    let ms = 0, thinks = 0, boxed = 0, power = '', since = 0;
    while (Game.state === 'run' && Game.dist < GOAL) {
      const t = performance.now(), r0 = Mind.last.r; frame(1 / 60);
      if (Mind.last.r !== r0) { ms += performance.now() - t; thinks++; if (!Mind.last.r.ok) boxed++; }
      if (Game.powers.boost.t > 0) since = 0; else since += 1 / 60;
    }
    const near = Track.obstacles.filter(o => Math.abs(o.mesh.position.z) < 12).map(o => `${o.type}@${o.lane}:${o.mesh.position.z.toFixed(1)}`);
    const res = { id, dist: Math.round(Game.dist), dead: Game.state !== 'run', coins: Game.runCoins, ms: +(ms / thinks).toFixed(1), tight: Mind.last.tight, boxed, sinceBoost: +since.toFixed(2), near };
    if (res.dead) { res.y = +window.__rr.Player.y.toFixed(2); res.lane = window.__rr.Player.lane; res.why = Mind.verdict()?.text; }
    return res;
  }, { id, GOAL }));
  await browser.close();
  return out;
}
const all = (await Promise.all(['meadow', 'temple', 'molten', 'frozen'].map(world))).flat();
for (const r of all) console.log(r.dead ? 'DIED ' : 'alive', r.id.padEnd(7), String(r.dist).padStart(6) + 'm', `${r.ms}ms/think`, `tight ${r.tight} boxed ${r.boxed}`, r.dead ? JSON.stringify({ y: r.y, lane: r.lane, sinceBoost: r.sinceBoost, near: r.near, why: r.why }) : '');
const dead = all.filter(r => r.dead).length;
console.log(`${all.length} runs, ${(all.reduce((a, r) => a + r.dist, 0) / 1000).toFixed(1)} km, ${dead} deaths`);
process.exit(dead ? 1 : 0);
