// one phone picture of the tiles of the "Bot" page. usage: tile.js
const { chromium, devices } = require("playwright"); (async () => { const b = await chromium.launch(), bad = [];
  const c = await b.newContext({ ...devices["Pixel 7"], locale: "fr-FR", timezoneId: "Europe/Paris" }), p = await c.newPage(); p.on("pageerror", e => bad.push(e.message));
  await p.goto("http://127.0.0.1:8123/status.html#bot"); await p.waitForTimeout(2500);
  const t = p.locator(".tile", { hasText: "Liste d'attente" }).first(); console.log("tile:", await t.count(), (await t.innerText().catch(e => e.message)).replace(/\n/g, " | "));
  await t.scrollIntoViewIfNeeded(); await p.waitForTimeout(900); await p.screenshot({ path: (process.env.OUT || __dirname) + "/tile.png" });
  console.log("wide:", await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth]), "errors", bad.length); console.log(bad.length ? "FAIL" : "PASS", "the tile of the waiting list", bad.slice(0, 3).join()); await b.close(); process.exit(bad.length ? 1 : 0); })();
