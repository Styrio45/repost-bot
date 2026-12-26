// The new cards of a Snapchat account: pictures of the page, then the player.
const { chromium, devices } = require('playwright'); const what = process.argv[2] || 'foot', out = (process.env.OUT || __dirname) + `/reels-${what}-`;
(async () => { const b = await chromium.launch(); const errors = [];
  for (const [name, view] of Object.entries({ phone: { ...devices['Pixel 7'], deviceScaleFactor: 1.5 }, computer: { viewport: { width: 1366, height: 900 } } })) {
    const c = await b.newContext({ ...view, locale: 'fr-FR', timezoneId: 'Europe/Paris', serviceWorkers: 'block' }), p = await c.newPage(); p.on('pageerror', e => errors.push(name + ' ' + e.message)); p.on('console', m => { if (m.type() === 'error' && !/404|403|api\.github/.test(m.text() + m.location().url)) errors.push(name + ' ' + m.text()); });
    await p.goto('http://127.0.0.1:8123/status.html#' + what); await p.waitForTimeout(1500); await p.screenshot({ path: out + name + '.png', fullPage: name === 'phone' });
    await p.locator('#panel-' + what + ' .reel').first().click(); await p.waitForTimeout(700); await p.screenshot({ path: out + name + '-open.png' });
    console.log(name, await p.evaluate(() => ({ wide: document.documentElement.scrollWidth - innerWidth, open: !!document.querySelector('dialog[open]'), title: document.querySelector('#sheet-title')?.textContent, links: [...document.querySelectorAll('dialog a')].map(a => a.textContent + ' ' + a.href) })));
    await p.goBack(); await p.waitForTimeout(400); console.log(name, 'closed by back:', await p.evaluate(() => !document.querySelector('dialog[open]') && location.hash)); await c.close(); }
  await b.close(); console.log(errors.length ? 'FAIL' : 'PASS', what + ': the player, without an error', errors.length ? errors : ''); process.exit(errors.length ? 1 : 0); })();
