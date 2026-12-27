// A network that hangs (metro, lift): the app opens from the device in a few seconds, with the last data. An update still arrives by itself.
const { chromium, devices } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path');
const DOCS = process.env.DOCS || path.join(__dirname, '../../docs'), PORT = 8124, KIND = { html: 'text/html', js: 'text/javascript', css: 'text/css', json: 'application/json', png: 'image/png' };
let hangs = false, wait = 0; const changed = {}, waiting = [], asked = [];
const answer = (q, r) => {
  const name = new URL(q.url, 'http://x').pathname.slice(1);
  if (hangs) return waiting.push([q, r]);                  // connected, but no answer
  asked.push(name);
  const file = path.join(DOCS, name); if (!file.startsWith(DOCS) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'Content-Type': KIND[name.split('.').pop()] || 'application/octet-stream', 'Cache-Control': 'max-age=600' }); r.end(changed[name] ? changed[name](fs.readFileSync(file, 'utf8')) : fs.readFileSync(file));
};
const back = () => { hangs = false; waiting.splice(0).forEach(x => answer(...x)); };      // the late answers arrive
const server = http.createServer((q, r) => (wait ? setTimeout(answer, wait, q, r) : answer(q, r))).listen(PORT, '127.0.0.1');
(async () => {
  const b = await chromium.launch(), c = await b.newContext({ ...devices['Pixel 7'], locale: 'fr-FR', timezoneId: 'Europe/Paris' }), errors = []; let bad = 0;
  await c.route(/github\.com|githubusercontent/, r => r.abort());
  const check = (what, ok, d = '') => { if (!ok) bad++; console.log(ok ? 'PASS' : 'FAIL', what, typeof d === 'string' ? d : JSON.stringify(d)); };
  const url = `http://127.0.0.1:${PORT}/status.html`, title = p => p.evaluate(() => document.querySelector('#hero-title')?.textContent || '');
  const kept = p => p.evaluate(async () => { const names = await caches.keys(); return { names, files: (await (await caches.open(names[0])).keys()).length }; });
  const ready = p => p.waitForFunction(() => document.querySelector('.hero-body #hero-title')?.textContent, null, { timeout: 25000 });
  const page = async () => { const p = await c.newPage(); p.on('pageerror', e => errors.push(e.message)); return p; };
  let p = await page(); await p.goto(url); await ready(p); await p.waitForFunction(() => navigator.serviceWorker.controller, null, { timeout: 20000 }); await p.waitForTimeout(1500);
  const first = await title(p), copy = await kept(p); check('the first time, the device keeps the app and the data', copy.names.length === 1 && copy.files >= 27, copy); await p.close();

  wait = 1200; asked.length = 0; p = await page(); let t = Date.now(); await p.goto(url); await ready(p); const slow = Date.now() - t, files = asked.filter(x => /^js\/|css$/.test(x));
  check('a slow network, nothing new: only the page and the data are asked again', slow < 5000 && !files.length, { ms: slow, files }); await p.close(); wait = 0;

  hangs = true; p = await page(); t = Date.now(); await p.goto(url, { waitUntil: 'commit' }); await ready(p); const took = Date.now() - t;
  check('a network that hangs: the app is there, with its videos, in less than 6 seconds', took < 6000 && await title(p) === first, `${took} ms`);
  await p.click('#tab-stats'); await p.waitForTimeout(800); check('... and its statistics too', await p.evaluate(() => !!document.querySelector('#stats-root .hero-number, #stats-root .tile'))); await p.close();

  changed['status.html'] = x => x.replace('Orbite du jour', 'Une nouvelle page'); back(); p = await page(); t = Date.now(); await p.goto(url); await ready(p);
  check('the network is back: the newest page is shown at once', await p.evaluate(() => document.body.textContent.includes('Une nouvelle page')), `${Date.now() - t} ms`); await p.close();

  changed['sw.js'] = x => x.replace(/const VERSION = "[^"]+"/, 'const VERSION = "astra-newer"'); p = await page(); await p.goto(url); await ready(p);
  for (let i = 0; i < 40 && !(await kept(p)).names.every(x => x === 'astra-newer'); i++) await p.waitForTimeout(500);      // the browser looks for it a few seconds later
  const after = await kept(p); check('an update replaces the whole copy, the old one is deleted', after.names.join() === 'astra-newer' && after.files >= 27, after); await p.close();
  await c.setOffline(true); p = await page(); t = Date.now(); await p.goto(url); await ready(p); check('no network at all: the updated app opens', await p.evaluate(() => document.body.textContent.includes('Une nouvelle page')), `${Date.now() - t} ms`); await c.setOffline(false); await p.close();

  // an old file among the new ones: nothing starts, the page tries once more by itself
  const lone = await b.newContext({ ...devices['Pixel 7'], serviceWorkers: 'block' }), q = await lone.newPage(); let broken = 1; await lone.route(/github\.com|githubusercontent/, r => r.abort());
  await lone.route('**/js/stage.js*', r => (broken-- > 0 ? r.fulfill({ contentType: 'text/javascript', body: 'export const somethingElse = 1;' }) : r.continue()));
  await q.goto(url); await q.waitForFunction(() => document.documentElement.classList.contains('booted'), null, { timeout: 15000 }).catch(() => {});
  check('an old file among the new ones: the page starts again by itself', broken < 0 && await q.evaluate(() => document.documentElement.classList.contains('booted') && !sessionStorage.getItem('astra.again')), String(broken));
  check('no error', !errors.length, errors.slice(0, 3)); await b.close(); server.close(); process.exit(bad ? 1 : 0);
})().catch(e => { console.log('FAIL', e.message.slice(0, 300)); process.exit(1); });
