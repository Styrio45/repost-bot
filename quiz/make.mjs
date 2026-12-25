// node make.mjs <show.json> <out.mp4>: draws every picture of a quiz, computes its sound, and puts them together.
// The show comes from bot/quiz.py. A small picture for the app is written next to the video (out.jpg).
// Needs ffmpeg, Chrome and Python with numpy and scipy (PY = which one).
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from "node:fs";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { tmpdir, cpus } from "node:os";
import { join } from "node:path";
import { open, page } from "./page.mjs";

const run = promisify(execFile), here = f => new URL(f, import.meta.url);
const [file, out] = process.argv.slice(2), FPS = 30, LOUD = -14; if (!file || !out) { console.error("node make.mjs <show.json> <out.mp4>"); process.exit(2); }
const show = JSON.parse(readFileSync(file, "utf8")), dir = mkdtempSync(join(tmpdir(), "quiz-")), html = join(dir, "page.html"), wav = join(dir, "sound.wav"), began = Date.now();
const since = () => Math.round((Date.now() - began) / 1000), picture = i => join(dir, `f${String(i).padStart(5, "0")}.jpg`);
let plan, sound, next = 0;

/** One browser that draws the next picture nobody has taken yet, until there is none left. */
async function painter() {
  const browser = await open();
  try {
    const tab = await browser.newPage(), errors = []; tab.on("pageerror", e => errors.push(e.message));
    await tab.goto("file://" + html); await tab.waitForFunction(() => window.ready, null, { timeout: 30000 }).catch(e => { throw Error(errors[0] || e.message); });
    if (!plan) {   // the first one ready also tells what to play, and when
      plan = await tab.evaluate(() => ({ length: scene.length, events: scene.events, marks: scene.marks }));
      sound = run(process.env.PY || "python3", [here("sound.py").pathname, show.theme, JSON.stringify(plan), wav, String(show.seed || 1)]); sound.catch(() => {});
    }
    for (let i; (i = next++) < plan.length * FPS;) writeFileSync(picture(i), Buffer.from(await tab.evaluate(t => shot(t, .94), i / FPS), "base64"));
    if (errors.length) throw Error(errors[0]);
  } finally { await browser.close(); }
}

try {
  writeFileSync(html, page(show));
  await Promise.all(Array.from({ length: Number(process.env.CREW) || Math.min(4, cpus().length) }, painter)); await sound;
  const drawn = since(), { stderr } = await run("ffmpeg", ["-hide_banner", "-i", wav, "-af", "ebur128", "-f", "null", "-"], { maxBuffer: 1 << 26 }), loud = Number([...stderr.matchAll(/I:\s+(-?[\d.]+) LUFS/g)].pop()?.[1]);
  if (!Number.isFinite(loud)) throw Error("the sound could not be measured");
  await run("ffmpeg", ["-y", "-loglevel", "error", "-framerate", String(FPS), "-i", join(dir, "f%05d.jpg"), "-i", wav,
    "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-af", `volume=${(LOUD - loud).toFixed(2)}dB,alimiter=limit=0.72:attack=3:release=60:level=false`,
    "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-maxrate", "7M", "-bufsize", "14M", "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
    "-c:a", "aac", "-b:a", "192k", "-t", String(plan.length), "-movflags", "+faststart", out]);
  await run("ffmpeg", ["-y", "-loglevel", "error", "-i", picture(Math.round(1.25 * FPS)), "-vf", "scale=360:-2", "-q:v", "4", out.replace(/\.mp4$/, "") + ".jpg"]);
  console.log(out, plan.length, "s, pictures in", drawn, "s, ready in", since(), "s");
} finally { rmSync(dir, { recursive: true, force: true }); }
