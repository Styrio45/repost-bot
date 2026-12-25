// node note.mjs <note.json> <out.png>: a line of our own and the name of the creator, see-through, to lay over their video.
// note.json: { theme, look, note, credit }
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { open, page } from "./page.mjs";

const [file, out] = process.argv.slice(2), dir = mkdtempSync(join(tmpdir(), "note-")), html = join(dir, "page.html"), browser = await open();
try {
  writeFileSync(html, page(JSON.parse(readFileSync(file, "utf8"))));
  const tab = await browser.newPage(); await tab.goto("file://" + html); await tab.waitForFunction(() => window.ready, null, { timeout: 30000 });
  writeFileSync(out, Buffer.from(await tab.evaluate(() => shot(0)), "base64"));
} finally { await browser.close(); rmSync(dir, { recursive: true, force: true }); }
