// The 3D never runs away and it rests: one drawing a picture after a flick, none when you leave it alone, none behind a window.
// And the videos you opened do not fill the memory.
const { chromium, devices } = require('playwright');
(async () => {
  const b = await chromium.launch(); let bad = 0;
  const check = (what, ok, d = '') => { if (!ok) bad++; console.log(ok ? 'PASS' : 'FAIL', what, typeof d === 'string' ? d : JSON.stringify(d)); };
  const open = async (tab, host, opt = {}) => {
    const c = await b.newContext({ ...devices['Pixel 7'], locale: 'fr-FR', timezoneId: 'Europe/Paris', serviceWorkers: 'block', ...opt }), p = await c.newPage(), errors = [];
    p.on('pageerror', e => errors.push(e.message)); p.on('console', m => { if (m.type() === 'error' && !/api\.github\.com/.test(m.location().url)) errors.push(m.text().slice(0, 160)); });
    await p.addInitScript(() => {
      const ask = window.requestAnimationFrame.bind(window), context = HTMLCanvasElement.prototype.getContext;
      window.seen = { most: 0, asked: 0, gl: 0 }; let last = 0, n = 0;
      window.requestAnimationFrame = f => { window.seen.asked++; return ask(t => { n = t === last ? n + 1 : 1; last = t; window.seen.most = Math.max(window.seen.most, n); f(t); }); };
      HTMLCanvasElement.prototype.getContext = function (kind, ...rest) { if (/gl/i.test(kind)) window.seen.gl++; return context.call(this, kind, ...rest); };
    });
    await p.goto('http://127.0.0.1:8123/status.html#' + tab); await p.waitForSelector(host + ' .view3d canvas', { timeout: 20000 });
    await p.evaluate(s => document.querySelector(s).scrollIntoView({ block: 'center' }), host); await p.waitForTimeout(2500);
    const cdp = await c.newCDPSession(p), touch = (type, x, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
    const read = () => p.evaluate(s => ({ drawn: document.querySelector(s).frames, ...window.seen }), host);
    const during = async ms => { const a = await read(); await p.waitForTimeout(ms); const z = await read(); return { drawn: z.drawn - a.drawn, asked: z.asked - a.asked }; };
    const flick = async () => {
      const [x, y] = await p.evaluate(s => { const r = document.querySelector(s).getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height * .7]; }, host);
      await p.evaluate(() => { window.seen.most = 0; }); await touch('touchStart', x + 90, y);
      for (let i = 1; i <= 8; i++) { await touch('touchMove', x + 90 - i * 24, y); await p.waitForTimeout(12); }
      await touch('touchEnd'); const r = await during(1500); if (await p.evaluate(() => !!document.querySelector('dialog[open]'))) check('a flick opens nothing', false); return r;
    };
    return { p, c, errors, read, during, flick };
  };
  await Promise.all([
    (async () => {
      const { p, c, errors, read, during, flick } = await open('publier', '#orbit'), moving = await during(1000);
      check('ring: it moves when you arrive', moving.drawn > 12, moving);
      const after = await flick(), { most } = await read();
      check('ring: a flick is followed, one drawing a picture', after.drawn > 25 && after.drawn <= 95 && most <= 2, { ...after, most });
      await p.waitForTimeout(14000); const quiet = await during(2000);       // 9 s awake, then it turns back to the next post
      check('ring: at rest nothing is drawn nor asked', quiet.drawn <= 2 && quiet.asked <= 3, quiet);
      const again = await flick(); check('ring: it wakes under your finger', again.drawn > 25, again);
      await p.waitForTimeout(1500); await p.locator('#orbit .orbit-label').last().tap(); const opened = await p.waitForSelector('dialog[open]', { timeout: 4000 }).catch(() => null);
      check('ring: a tap on a time opens its video, a turn does not', !!opened); await p.waitForTimeout(500);
      const behind = await during(1500); check('ring: nothing behind the video window', behind.drawn === 0, behind);
      await p.keyboard.press('Escape'); await p.waitForTimeout(300); const back = await during(1000); check('ring: it moves again when the window closes', back.drawn > 12, back);
      await p.click('#tab-bot'); await p.waitForTimeout(500); const away = await during(1000);
      check('ring: nothing on another tab, and its memory is given back', away.drawn === 0 && await p.evaluate(() => [...document.querySelectorAll('#orbit canvas')].every(x => !x.width && !x.height)), away);
      check('ring: the graphics chip is not used', (await read()).gl === 0); check('ring: no error', !errors.length, errors.slice(0, 3)); await c.close();
    })(),
    (async () => {
      const { c, errors, read, during, flick } = await open('stats', '#panel-stats .skyline'), still = await during(1000);
      check('towers: nothing is drawn before you touch', still.drawn <= 1, still);
      const after = await flick(), { most } = await read();
      check('towers: a flick is followed, one drawing a picture', after.drawn > 25 && after.drawn <= 95 && most <= 2, { ...after, most });
      const quiet = (await during(1500), await during(1500)); check('towers: at rest nothing is drawn nor asked', quiet.drawn === 0 && quiet.asked <= 2, quiet);
      check('towers: the graphics chip is not used', (await read()).gl === 0); check('towers: no error', !errors.length, errors.slice(0, 3)); await c.close();
    })(),
    (async () => {
      const { c, during } = await open('publier', '#orbit', { reducedMotion: 'reduce' }), still = await during(1500);
      check('ring: no movement for who asked for less of it', still.drawn <= 1, still); await c.close();
    })(),
    (async () => {
      const { p, c } = await open('publier', '#orbit'), cdp = await c.newCDPSession(p);
      const use = async n => { for (let i = 0; i < n; i++) { await p.evaluate(() => scrollTo(0, 0)); await p.click('#hero .thumb'); await p.waitForSelector('dialog[open]'); await p.keyboard.press('Escape'); await p.waitForSelector('dialog:not([open])', { state: 'attached' }); await p.click('#tab-stats'); await p.click('#tab-publier'); } };
      const nodes = async () => { for (let i = 0; i < 3; i++) await cdp.send('HeapProfiler.collectGarbage'); return (await cdp.send('Memory.getDOMCounters')).nodes; };
      await use(3); const before = await nodes(); await use(8); const after = await nodes();
      check('8 more videos opened and closed: nothing of them stays in memory', after - before < 150, { before, after }); await c.close();
    })(),
  ]);
  await b.close(); process.exit(bad ? 1 : 0);
})();
