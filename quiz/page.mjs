// Builds one page that holds everything a quiz needs: fonts, free drawings (Fluent Emoji, Circle Flags: MIT) and the questions.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const need = createRequire(import.meta.url), here = f => new URL(f, import.meta.url);
/** Playwright with the Chrome of this machine, or PW = the name of another Playwright, with its own browser. */
export const open = () => process.env.PW ? need(process.env.PW).chromium.launch() : need("playwright-core").chromium.launch({ channel: "chrome" });
const emoji = need("@iconify-json/fluent-emoji/icons.json"), flags = need("@iconify-json/circle-flags/icons.json");
const ALWAYS = { ball: "soccer-ball", devil: "smiling-face-with-horns", point: "backhand-index-pointing-down", crown: "crown" };
const TITLES = { street: ["Bungee", "bungee/files/bungee-latin-400-normal.woff2"], arcade: ["Bungee", "bungee/files/bungee-latin-400-normal.woff2"], board: ["Permanent Marker", "permanent-marker/files/permanent-marker-latin-400-normal.woff2"] };

const icon = (set, name) => set.icons[name] || set.icons[set.aliases?.[name]?.parent];
export const known = what => what.startsWith("flag:") ? !!icon(flags, what.slice(5)) : what.startsWith("kit:") || !!icon(emoji, ALWAYS[what] || what);
function svg(what) {
  const flag = what.startsWith("flag:"), set = flag ? flags : emoji, i = icon(set, flag ? what.slice(5) : ALWAYS[what] || what); if (!i) throw Error("no picture " + what);
  const w = i.width || set.width || 32, h = i.height || set.height || 32;
  return "data:image/svg+xml;base64," + Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="512" height="512" viewBox="${i.left || 0} ${i.top || 0} ${w} ${h}">${i.body}</svg>`).toString("base64");
}
/** Every picture named somewhere in the video. */
export function pictures(show) {
  const out = new Set(Object.keys(ALWAYS)), see = (x, key) => {
    if (typeof x === "string") { if (["pic", "pics"].includes(key) || key === "clues") out.add(x); if (key === "flag") out.add("flag:" + x); }
    else if (Array.isArray(x)) x.forEach(y => see(y, key)); else if (x) for (const [k, y] of Object.entries(x)) see(y, k);
  };
  see(show); return [...out].filter(p => !p.startsWith("kit:"));
}
const face = (name, file, range) => `@font-face{font-family:"${name}";src:url(data:font/woff2;base64,${readFileSync(need.resolve("@fontsource/" + file)).toString("base64")}) format("woff2")${range ? `;unicode-range:${range}` : ""}}`;
export function page(show) {
  const pics = Object.fromEntries(pictures(show).map(p => [p.split(":").pop(), svg(p)]));
  const faces = [face("Anton", "anton/files/anton-latin-400-normal.woff2", "U+0000-00FF,U+2000-206F"), face("Anton", "anton/files/anton-latin-ext-400-normal.woff2", "U+0100-024F")], fonts = ["Anton"];
  if (TITLES[show.look] && show.theme === "foot") { faces.push(face(...TITLES[show.look])); fonts.push(TITLES[show.look][0]); }
  if (show.theme === "anime") {
    faces.push(face("Bangers", "bangers/files/bangers-latin-400-normal.woff2")); fonts.push("Bangers", "Dela Gothic One");
    const css = readFileSync(need.resolve("@fontsource/dela-gothic-one/index.css"), "utf8"); for (const m of css.matchAll(/url\(\.\/files\/([^)]+\.woff2)\)[^}]*?unicode-range:\s*([^;}]+)/g)) faces.push(face("Dela Gothic One", "dela-gothic-one/files/" + m[1], m[2]));
  }
  const script = f => `<script>${readFileSync(here(f), "utf8")}</script>`, data = x => JSON.stringify(x).replaceAll("<", "\\u003c");
  return `<!doctype html><meta charset="utf-8"><style>${faces.join("")}body{margin:0;background:#000}</style><canvas id="c" width="1080" height="1920"></canvas>${["engine.js", show.theme + ".js", "games.js", "eyes.js"].map(script).join("")}<script>start(${data(show)},${data(pics)},${data(fonts)})</script>`;
}
