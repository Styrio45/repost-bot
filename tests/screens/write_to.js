// Where to tap to write to a creator: the real page on a phone, with two circles.
const { chromium, devices } = require('playwright'); const S = process.env.OUT || __dirname;
(async () => { const b = await chromium.launch();
  const c = await b.newContext({ ...devices['Pixel 7'], locale: 'fr-FR', timezoneId: 'Europe/Paris', serviceWorkers: 'block' }), p = await c.newPage();
  await p.goto('http://127.0.0.1:8123/status.html#foot'); await p.waitForTimeout(1500);
  const write = p.locator('#panel-foot >> text="Lui écrire"').first(), yes = p.locator('#panel-foot >> text="Il a dit oui"').first(); await write.scrollIntoViewIfNeeded(); await p.waitForTimeout(400);
  await p.evaluate(() => { const e = [...document.querySelectorAll('#panel-foot button, #panel-foot a')].find(x => x.textContent.trim() === 'Lui écrire'); scrollBy(0, e.getBoundingClientRect().top - innerHeight * .5); }); await p.waitForTimeout(900);
  const box = async l => { const r = await l.evaluate(e => { const x = (e.closest('a,button') || e).getBoundingClientRect(); return { x: x.x, y: x.y, w: x.width, h: x.height }; }); return r; };
  const A = await box(write), B = await box(yes); console.log(A, B);
  await p.evaluate(([A, B]) => { const o = document.createElement('div'); o.style.cssText = 'position:fixed;inset:0;z-index:99999;pointer-events:none'; const ring = (r, n) => `<div style="position:absolute;left:${r.x - 7}px;top:${r.y - 7}px;width:${r.w + 14}px;height:${r.h + 14}px;border:4px solid #ff2d3d;border-radius:18px;box-sizing:border-box;box-shadow:0 0 0 2px #fff6"></div><div style="position:absolute;left:${n === 1 ? r.x - 20 : r.x + r.w - 6}px;top:${r.y - 18}px;width:26px;height:26px;border-radius:50%;background:#ff2d3d;color:#fff;font:700 17px/26px system-ui;text-align:center">${n}</div>`; o.innerHTML = ring(A, 1) + ring(B, 2); document.body.append(o); }, [A, B]);
  await p.screenshot({ path: S + '/ecrire.png' }); await b.close(); })();
