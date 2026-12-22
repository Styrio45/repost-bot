// Builds one page that holds everything a quiz needs: fonts, free drawings (Fluent Emoji, Circle Flags: MIT) and the questions.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const need = createRequire(import.meta.url), here = f => new URL(f, import.meta.url);
const emoji = need("@iconify-json/fluent-emoji/icons.json"), flags = need("@iconify-json/circle-flags/icons.json");
const svg = (set, name) => { const i = set.icons[name] || set.icons[set.aliases?.[name]?.parent]; if (!i) throw Error("no picture " + name); const w = i.width || set.width || 32, h = i.height || set.height || 32;
  return "data:image/svg+xml;base64," + Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="512" height="512" viewBox="${i.left || 0} ${i.top || 0} ${w} ${h}">${i.body}</svg>`).toString("base64"); };
const face = (name, file, range) => `@font-face{font-family:"${name}";src:url(data:font/woff2;base64,${readFileSync(need.resolve(file)).toString("base64")}) format("woff2")${range ? `;unicode-range:${range}` : ""}}`;
export function page(quizzes, id) {
  const q = quizzes[id], pics = Object.fromEntries([...Object.entries(q.pictures).map(([k, v]) => [k, svg(emoji, v)]), ...q.flags.map(f => [f, svg(flags, f)])]);
  const fonts = [face("Anton", "@fontsource/anton/files/anton-latin-400-normal.woff2", "U+0000-00FF"), face("Anton", "@fontsource/anton/files/anton-latin-ext-400-normal.woff2", "U+0100-024F"), face("Bangers", "@fontsource/bangers/files/bangers-latin-400-normal.woff2")];
  if (id === "anime") { const css = readFileSync(need.resolve("@fontsource/dela-gothic-one/index.css"), "utf8"); for (const m of css.matchAll(/url\(\.\/files\/([^)]+\.woff2)\)[^}]*?unicode-range:\s*([^;}]+)/g)) fonts.push(face("Dela Gothic One", "@fontsource/dela-gothic-one/files/" + m[1], m[2])); }
  return `<!doctype html><meta charset="utf-8"><style>${fonts.join("")}body{margin:0;background:#000}</style><canvas id="c" width="1080" height="1920"></canvas><script>window.QUIZ=${JSON.stringify(q.quiz)};window.PICS=${JSON.stringify(pics)}</script><script>${readFileSync(here("engine.js"), "utf8")}</script><script>${readFileSync(here(q.scene), "utf8")}</script>`;
}
