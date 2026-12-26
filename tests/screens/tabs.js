// The 3D ring is still drawn after a visit to each of the other tabs.
const { chromium, devices } = require('playwright');
(async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ ...devices['Pixel 7'] })).newPage(), errors = []; let bad = 0;
  const check = (what, ok, d = '') => { if (!ok) bad++; console.log(ok ? 'PASS' : 'FAIL', what, ok ? '' : JSON.stringify(d)); };
  p.on('pageerror', e => errors.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/api\.github\.com/.test(m.location().url)) errors.push(m.text().slice(0, 200)); });
  await p.goto('http://127.0.0.1:8123/status.html', { waitUntil: 'load' }); await p.waitForSelector('#orbit .gl canvas', { timeout: 20000 });
  const look = async name => {          // the size of the picture: an empty ring gives a much smaller file
    const [x, y, width, height] = await p.evaluate(async () => { const o = document.querySelector('#orbit'); o.scrollIntoView({ block: 'center' }); await new Promise(r => setTimeout(r, 1200)); const r = o.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; });
    return (await p.screenshot({ path: `${process.env.OUT || __dirname}/ring-${name}.png`, clip: { x, y, width, height } })).length;
  };
  await p.waitForTimeout(2500); const first = await look('start');
  for (const t of ['bot', 'stats', 'archive']) {
    await p.click('#tab-' + t); await p.waitForTimeout(1500); await p.click('#tab-publier'); await p.waitForTimeout(700);
    const size = await look('after-' + t); check('the ring after the tab ' + t, size > first * .6, [first, size]);
  }
  check('no error', !errors.length, errors.slice(0, 3)); await b.close(); process.exit(bad ? 1 : 0);
})();
