// The challenge card, today's ring and the week with four videos a day, at several moments.
const { chromium, devices } = require("playwright"), fs = require("fs"); const out = process.env.OUT || __dirname;
const q0 = JSON.parse(fs.readFileSync(process.env.DOCS + "/data/queue.json"));
let good = 0, bad = 0; const ok = (n, c, m = "") => { c ? good++ : bad++; console.log(c ? "PASS" : "FAIL", n, c ? "" : JSON.stringify(m)); };
const later = (n, q) => { const all = [...q.items, ...q.auto].sort((a, b) => a.ts - b.ts), i = all.findIndex(x => x.state === "ready"); let left = n;      // the n next ones are out
  const done = all.map(x => x.state === "ready" && left-- > 0 ? { ...x, state: "published", published_at: new Date(x.ts * 1000 + 70000).toISOString(), link: "https://www.tiktok.com/@astraquantinutum40k/video/7" } : x);
  return { ...q, items: done.filter(x => !(x.auto && x.state === "ready")), auto: done.filter(x => x.auto && x.state === "ready"), goal: { ...q.goal, done: q.goal.done + n } }; };
const cases = {
  night: { at: "2026-12-27T00:50:00+01:00", q: q0, want: ["Jour 6 / 190", "15 / 755 posts", "Dans les temps", "Défi 4 posts par jour"], today: "0 sur 4" },
  evening: { at: "2026-12-27T21:00:00+01:00", q: later(3, q0), want: ["Jour 6 / 190", "18 / 755 posts", "En avance de 1"], today: "3 sur 4" },
  next: { at: "2026-12-28T09:00:00+01:00", q: later(4, q0), want: ["Jour 7 / 190", "19 / 755 posts", "Dans les temps"], today: "0 sur 4" },
  missing: { at: "2026-12-28T09:00:00+01:00", q: later(3, q0), want: ["18 / 755 posts", "En retard de 1 post"], today: null },
  end: { at: "2027-07-01T09:00:00+02:00", q: { ...later(4, q0), goal: { ...q0.goal, done: 755 } }, want: ["755 / 755 posts", "Défi réussi"], today: null },
  old: { at: "2026-12-26T23:00:00+01:00", q: { ...q0, times: ["13:00", "16:00", "22:00"], goal: { start: "2026-12-22", days: 190, per_day: 3, done: 15 } }, want: ["Jour 5 / 190", "15 / 570 posts", "En avance de 1", "Défi 3 posts par jour"], today: null },
};
(async () => {
  const b = await chromium.launch();
  await Promise.all(Object.entries(cases).flatMap(([name, c]) => ["phone", "computer"].map(async kind => {
    const ctx = await b.newContext({ ...(kind === "phone" ? devices["Pixel 7"] : { viewport: { width: 1366, height: 900 } }), locale: "fr-FR", timezoneId: "Europe/Paris", serviceWorkers: "block" });
    const p = await ctx.newPage(), errors = []; p.on("pageerror", e => errors.push(e.message)); await p.clock.install({ time: new Date(c.at) });
    await p.route("**/data/queue.json*", r => r.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(c.q) }));
    await p.goto("http://127.0.0.1:8123/status.html"); await p.waitForSelector("#challenge:not([hidden])", { timeout: 20000 }); await p.clock.runFor(3000);
    const flat = async s => (await p.locator(s).innerText()).replace(/[\s\u00a0\u202f]+/g, " "); const text = await flat("#challenge");
    for (const w of c.want) ok(`${name} ${kind}: ${w}`, text.toLowerCase().includes(w.toLowerCase()), text);
    if (c.today) ok(`${name} ${kind}: ${c.today}`, (await flat("#today-count")).startsWith(c.today), await flat("#today-count"));
    if (name !== "end" && name !== "old") { const rows = await p.locator(".week-time").allInnerTexts(); ok(`${name} ${kind}: four rows in the week`, rows.join() === "13:00,16:00,20:00,22:00", rows);
      ok(`${name} ${kind}: a video in every coming cell`, await p.locator("#week-card .week-cell.none").count() === 0, await p.locator("#week-card .week-cell.none").count()); }
    ok(`${name} ${kind}: nothing wider than the screen`, await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth)); ok(`${name} ${kind}: no error`, !errors.length, errors.slice(0, 2));
    if (["night", "evening"].includes(name)) { await p.waitForTimeout(1500); await p.screenshot({ path: `${out}/${name}-${kind}.png`, fullPage: kind === "phone" }); const card = p.locator("#week-card"); await card.scrollIntoViewIfNeeded(); await card.screenshot({ path: `${out}/${name}-${kind}-week.png` }); }
    await ctx.close();
  }))); await b.close(); console.log(`${good} good, ${bad} bad`); process.exit(bad ? 1 : 0);
})();
