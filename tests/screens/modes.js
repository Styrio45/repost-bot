// The Publish and Bot tabs in every mode: phone, automatic, stopped; app 2.0, 3.0, 3.1; now = a fixed time.
const { chromium, devices } = require('playwright');
const fs = require('fs');
const out = process.env.OUT || __dirname, base = 'http://127.0.0.1:8123/', only = process.argv[2];
const q0 = JSON.parse(fs.readFileSync((process.env.DOCS || __dirname + '/../../docs') + '/data/queue.json'));
const all = [...q0.items, ...(q0.auto || [])].map(x => { const { auto, buffer, ...r } = x; return { ...r, state: 'ready' }; }).sort((a, b) => a.ts - b.ts);
const NOW = new Date('2026-12-22T14:20:00+01:00').getTime();
const slot = (day, h) => new Date(`2026-12-${day}T${h}:00+01:00`).getTime() / 1000;
const plan = []; for (let d = 22; d < 29; d++) for (const h of ['13:00', '16:00', '22:00']) plan.push([d, h]);
const items = all.slice(0, 21).map((x, i) => { const [d, h] = plan[i]; return { ...x, at: `2026-12-${d}T${h}:00+01:00`, ts: slot(d, h) }; });
const auto = n => ({ ...q0, mode: 'auto', items: [{ ...items[0], state: 'published', published_at: '2026-12-22T13:01:10+01:00', link: 'https://www.tiktok.com/@astraquantinutum40k/video/7780000000000000001' }, ...items.slice(1 + n)], auto: items.slice(1, 1 + n).map((x, i) => ({ ...x, auto: true, buffer: 'p' + i })) });
const phone = { ...q0, mode: 'phone', items, auto: [] };
const slots = s => ({ updated: new Date(NOW - 60000).toISOString(), slots: s });
const app = (version, extra) => ({ version, notifications: true, tiktok: true, synced: NOW - 60000, items: Object.fromEntries(items.map(i => [i.id, { file: 'no', progress: null, state: '', t: 0 }])), profile: { followers: 211, likes: 2526, videos: 8, t: NOW - 60000 }, ...extra });
const WV = 'Mozilla/5.0 (Linux; Android 14; Pixel 7; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/131.0 Mobile Safari/537.36';
const cases = {
  'web-auto': { q: auto(9), live: slots({ '2026-12-22T13:00:00+01:00': { state: 'posted', title: items[0].title, creator: items[0].creator, detail: 'publié sur TikTok', link: 'https://www.tiktok.com/x' }, '2026-12-22T16:00:00+01:00': { state: 'pending', title: items[1].title, detail: 'programmé : part tout seul' } }) },
  'app31-auto': { q: auto(9), native: app(4, { updates: true, update: 0 }) },
  'app31-ask': { q: auto(9), native: app(4, { updates: false, update: 0 }), latest: 5 },
  'app31-ready': { q: auto(9), native: app(4, { updates: true, update: 5 }), latest: 5 },
  'app30-phone': { q: { ...phone, setup: { account: true, key: true } }, native: app(3, {}) },
  'app31-bridge': { q: { ...auto(9), mode: 'phone', setup: { account: true, key: true, tiktok: true, given: false } }, native: app(4, { updates: true, update: 0 }), tick: true },
  'app31-done': { q: { ...auto(9), setup: { account: true, key: true, tiktok: true, given: true } }, native: app(4, { updates: true, update: 0 }), open: true },
  'app31-real': { q: q0, native: app(4, { updates: true, update: 0 }), at: Date.now() },
  'web-notiktok': { q: { ...phone, mode: 'auto', stopped: "TikTok n'est pas encore ajouté dans Buffer", setup: { account: true, key: true, tiktok: false, given: true, problem: 'tiktok' } } },
  'app20-phone': { q: phone, wv: true },
  'web-phone': { q: phone },
  'web-stopped': { q: { ...phone, mode: 'auto', stopped: "TikTok est déconnecté dans Buffer : reconnecte-le" }, live: slots({ '2026-12-22T00:00:00+01:00': { state: 'failed', title: 'Publication automatique arrêtée', detail: "TikTok est déconnecté dans Buffer : reconnecte-le" } }) },
  'web-badkey': { q: { ...phone, mode: 'auto', stopped: "Buffer refuse la clé : crées-en une nouvelle, avec toutes les permissions", setup: { account: true, key: false, tiktok: true, given: true, problem: 'key' } } },
  'web-checking': { q: { ...auto(9), items: items.slice(10), auto: items.slice(0, 9).map((x, i) => ({ ...x, auto: true, buffer: 'p' + i })) }, at: NOW - 75 * 60000 },
  'web-replaced': { q: { ...auto(9), items: items.slice(10), auto: items.slice(1, 10).map((x, i) => ({ ...x, auto: true, buffer: 'p' + i })) }, live: slots({ '2026-12-22T13:00:00+01:00': { state: 'failed', title: items[0].title, creator: items[0].creator, detail: 'Video duration is not supported · remplacé à 14:45' } }) },
};
(async () => {
  const browser = await chromium.launch();
  let bad = 0;
  await Promise.all(Object.entries(cases).filter(([n]) => !only || n.match(only)).map(async ([name, c]) => {
    const desktop = name === 'web-phone' || name === 'web-replaced';
    const ctx = await browser.newContext({ ...(desktop ? { viewport: { width: 1366, height: 900 } } : { ...devices['Pixel 7'], deviceScaleFactor: 1 }), locale: 'fr-FR', timezoneId: 'Europe/Paris', serviceWorkers: 'block', ...(c.native || c.wv ? { userAgent: WV } : {}) });
    const page = await ctx.newPage(), errors = [], calls = [];
    page.on('pageerror', e => errors.push('pageerror ' + e.message));
    page.on('console', m => { if (m.type() === 'error' && !/api\.github\.com|403|429|ERR_|Failed to load/.test(m.text() + m.location().url)) errors.push('console ' + m.text()); });
    await page.clock.install({ time: c.at || NOW });
    await page.exposeFunction('noteCall', (...a) => { calls.push(a.join(' ')); });
    if (c.native) await page.addInitScript(info => {
      window.AstraNative = { info: () => JSON.stringify(info) };
      for (const n of ['publish', 'copy', 'caption', 'done', 'skip', 'later', 'save', 'sync', 'test', 'askNotifications', ...(info.version > 3 ? ['allowUpdates', 'update'] : [])]) window.AstraNative[n] = (...a) => { window.noteCall(n, ...a); };
    }, c.native);
    if (c.open) await page.addInitScript(() => localStorage.getItem('astra.stepsOpen') || localStorage.setItem('astra.stepsOpen', 'true'));
    const json = v => ({ status: 200, contentType: 'application/json', body: JSON.stringify(v) });
    await page.route('**/data/queue.json*', r => r.fulfill(json(c.q)));
    await page.route('**/data/app.json*', r => r.fulfill(json({ version: c.latest || 4, url: 'https://github.com/Styrio45/repost-bot/releases/download/app/AstraPosts.apk' })));
    await page.route('https://api.github.com/**', r => c.live ? r.fulfill(json(c.live)) : r.fulfill({ status: 404, body: '' }));
    await page.route('https://github.com/**', r => r.abort());
    await page.goto(base + 'status.html', { waitUntil: 'load' });
    for (let i = 0; i < 6; i++) { await page.clock.runFor(500); await page.waitForTimeout(150); }
    const text = async sel => (await page.locator(sel).allInnerTexts()).join(' | ').replace(/\s+/g, ' ').trim();
    const facts = {
      banners: await text('#banners .banner:visible'), setup: (await page.locator('#setup:visible').count()) ? (await text('#setup')).slice(0, 700) : '',
      hero: (await text('#hero')).slice(0, 400), dock: await text('#dock:visible'), readonly: await page.evaluate(() => document.querySelector('#hero-caption')?.readOnly),
      week: await page.evaluate(() => [...document.querySelectorAll('#week .week-cell:not(.none)')].length),
      pills: await page.evaluate(() => { const n = {}; for (const e of document.querySelectorAll('#agenda .pill')) n[e.textContent] = (n[e.textContent] || 0) + 1; return n; }),
      count: await text('#today-count'), publish: await page.locator('#agenda .publish').count(), steps: await page.locator('.steps3').count(),
    };
    const w = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    if (w[0] > w[1]) errors.push('overflow ' + w);
    await page.screenshot({ path: `${out}/${name}.png`, fullPage: name === 'web-phone' || name === 'app30-phone' || name === 'app31-auto' || name === 'app31-bridge' || name === 'app31-real' });
    if (c.tick) {
      await page.locator('#setup button.tick').last().click(); await page.clock.runFor(1200); await page.waitForTimeout(200);
      facts.ticked = await text('#setup'); await page.screenshot({ path: `${out}/${name}-ticked.png` });
      await page.locator('#setup button.tick').last().click(); await page.clock.runFor(1200);
      facts.unticked = (await text('#setup')).slice(0, 60);
    }
    // open the first upcoming clip in the sheet
    const cell = page.locator('#week .week-cell:not(.none)').nth(2);
    await cell.click(); await page.clock.runFor(400); await page.waitForTimeout(200);
    facts.sheet = (await text('dialog.sheet')).slice(0, 330);
    await page.screenshot({ path: `${out}/${name}-sheet.png` });
    await page.keyboard.press('Escape'); await page.clock.runFor(400); await page.waitForTimeout(200);
    for (const b of await page.locator('#banners button, #setup .setup-actions button').all()) if (/Installer|Autoriser/.test(await b.innerText())) await b.click();
    if (c.open) { await page.locator('#setup button', { hasText: 'OK' }).click(); await page.waitForTimeout(100); facts.closed = await page.locator('#setup:visible').count() === 0; }
    await page.evaluate(() => { location.hash = 'bot'; }); await page.clock.runFor(800); await page.waitForTimeout(200);
    facts.bot = { mode: await text('#mode-card'), tiles: (await text('#bot-tiles')).slice(0, 160), live: (await text('#live-list')).slice(0, 200), device: (await text('#device')).slice(0, 330) };
    await page.screenshot({ path: `${out}/${name}-bot.png` });
    facts.calls = calls.filter(x => /update|allow/i.test(x));
    console.log((errors.length ? 'FAIL ' : 'PASS ') + name, errors.length ? JSON.stringify(errors) : '', '\n' + JSON.stringify(facts, null, 1));
    bad += errors.length;
    await ctx.close();
  }));
  await browser.close();
  process.exit(bad ? 1 : 0);
})();
