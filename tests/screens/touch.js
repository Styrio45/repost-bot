const { chromium, devices } = require('playwright');
const { PNG } = (() => { try { return require('pngjs'); } catch { return {}; } })();
(async () => {
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  let bad = 0; const check = (w, ok, d = '') => { if (!ok) bad++; console.log(ok ? 'PASS' : 'FAIL', w, d); };
  for (const [name, opt] of [['phone', devices['Pixel 7']], ['computer', { viewport: { width: 1440, height: 900 } }]]) {
    const c = await b.newContext(opt), p = await c.newPage(), errors = [];
    p.on('pageerror', e => errors.push(e.message));
    p.on('console', m => { if (m.type() === 'error' && !/api\.github\.com/.test(m.location().url)) errors.push(m.text().slice(0, 160)); });
    await p.goto('http://127.0.0.1:8123/status.html'); await p.waitForSelector('#orbit .gl canvas', { timeout: 20000 });
    await p.waitForTimeout(3000);
    const box = async sel => p.evaluate(s => { const e = document.querySelector(s); e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }, sel);
    const labels = () => p.evaluate(() => [...document.querySelectorAll('#orbit .orbit-label')].map(e => e.style.transform || (e.style.left + e.style.top)).join('|'));
    let [x, y, w, h] = await box('#orbit'); await p.waitForTimeout(400);
    const before = await labels(); await p.waitForTimeout(150);
    await p.mouse.move(x + w / 2, y + h * .75); await p.mouse.down(); for (let i = 1; i <= 8; i++) { await p.mouse.move(x + w / 2 + i * 14, y + h * .75); await p.waitForTimeout(16); }
    const dragging = await p.evaluate(() => document.querySelector('#orbit .gl').classList.contains('dragging'));
    await p.mouse.up(); await p.waitForTimeout(100);
    check(name + ': drag turns the orbit', dragging && before !== await labels() && !(await p.evaluate(() => document.querySelector('#orbit .gl').classList.contains('dragging'))));
    // the capture goes to the surface, and the number of canvases stays one
    check(name + ': one canvas in the page', await p.evaluate(() => document.querySelectorAll('.gl canvas').length) === 1);
    // tap a tower
    await p.click('#tab-stats'); await p.waitForTimeout(3000);
    [x, y, w, h] = await box('#panel-stats .gl'); await p.waitForTimeout(1500);
    let hit = false;
    for (const [dx, dy] of [[.4, .45], [.45, .5], [.35, .5], [.5, .55], [.55, .5], [.6, .5], [.42, .4], [.66, .45], [.3, .5], [.7, .55]]) {
      await p.mouse.click(x + w * dx, y + h * dy); await p.waitForTimeout(150);
      const t = await p.evaluate(() => { const e = document.querySelector('#panel-stats .sky-detail, #panel-stats [class*=detail]:not([hidden])'); return e && !e.hidden ? e.textContent.trim().slice(0, 90) : ''; });
      if (t) { hit = t; break; }
    }
    check(name + ': a tap on a tower opens its card', !!hit, hit);
    check(name + ': the canvas moved to Stats', await p.evaluate(() => !!document.querySelector('#panel-stats .gl canvas') && !document.querySelector('#orbit .gl canvas')));
    // context lost, then restored, while on Stats; then back to the orbit
    await p.evaluate(async () => {
      const g = document.querySelector('.gl canvas').getContext('webgl2'), x = g.getExtension('WEBGL_lose_context');
      x.loseContext(); await new Promise(r => setTimeout(r, 400)); x.restoreContext(); await new Promise(r => setTimeout(r, 1200));
    });
    const shot = async (sel, file) => { const [x, y, w, h] = await box(sel); await p.waitForTimeout(900); await p.screenshot({ path: `${process.env.OUT || __dirname}/${name}-${file}.png`, clip: { x, y, width: w, height: h } }); };
    await shot('#panel-stats .gl', 'stats-restored');
    await p.click('#tab-publier'); await p.waitForTimeout(800); await shot('#orbit', 'orbit-restored');
    // resize while here
    const vp = p.viewportSize(); await p.setViewportSize({ width: vp.width - 60, height: vp.height }); await p.waitForTimeout(500); await shot('#orbit', 'orbit-resized'); await p.setViewportSize(vp);
    check(name + ': no error', !errors.length, errors.slice(0, 3).join(' / '));
    await c.close();
  }
  await b.close(); process.exit(bad ? 1 : 0);
})();
