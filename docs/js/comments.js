// "Avis" screen: what people write under your videos, read and counted by the bot (bot/comments.py).
// Its file is public: numbers only, never the words nor who wrote them. To read them, open the video.
import { h, ago, fmt, fmtKey, plural, store, upperFirst } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { outLink } from "./steps.js";
import { titleOf } from "./ui.js";

const KINDS = { nice: "Ils aiment", wish: "Ils en veulent plus", question: "Questions", bad: "Ils n'aiment pas", ask: "Demandes de suppression", maybe: "À vérifier" };
const REST = { other: "Autres", sticker: "Stickers et images" };
const AWAY = "astra.putAway";                     // [video, ...]: those you have looked at on this device
export const HOW = "Dans TikTok, touche ••• puis « Supprimer ».";

const todo = sure => { const away = store.get(AWAY) || []; return (data.comments?.todo || []).filter(v => v.sure === sure && !away.includes(v.id)); };
/** The videos somebody asks you to take down. */
export const toRemove = () => todo(true);

export function createComments(root) {
  let shown = "";
  const card = (over, title, ...body) => h("article", { class: "card" }, h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, over), h("h2", null, title))), body);
  const tile = (label, value, note) => h("div", { class: "tile" }, h("span", { class: "k" }, label), h("strong", { class: "v" }, value), h("span", { class: "s" }, note));
  const row = (v, tone, text, open, kind, away) => h("li", { class: `post tone-edge-${tone}` }, h("p", { class: "post-title" }, titleOf(v)), h("p", { class: "clip-meta" }, text),
    h("div", { class: "row-actions" }, outLink(open, v.link, kind), h("button", { type: "button", class: "btn small ghost", onclick: () => putAway(v) }, away)));
  function putAway(v) {
    store.set(AWAY, [...(store.get(AWAY) || []), v.id].slice(-100));
    dispatchEvent(new CustomEvent("astra:clips"));                   // the red dot and the first screen too
  }

  function render() {
    const c = data.comments, titles = data.tiktok?.videos || [], ask = toRemove(), check = todo(false);
    const key = JSON.stringify([c && [+c.updated, c.total, c.done], c === undefined, ask.length, check.length, titles.length, Math.floor(Date.now() / 60_000)]);
    if (key === shown) return;
    shown = key;
    if (!c) return root.replaceChildren(h("article", { class: "card" }, h("div", { class: "empty-state" }, icon("chat", "big-ico"),
      h("h2", null, c === undefined ? "Chargement…" : "Bientôt ici"), h("p", null, c === undefined ? "" : "Le bot va lire les commentaires de tes vidéos à son prochain passage."))));
    const bars = names => Object.entries(names).map(([k, label]) => ({ label, n: c.kinds[k] || 0 })).filter(k => k.n).sort((a, b) => b.n - a.n);
    const kinds = [...bars(KINDS), ...bars(REST)], most = Math.max(...kinds.map(k => k.n));
    const best = c.videos.slice(0, 5).map(v => ({ ...v, video: titles.find(t => t.id === v.id) })).filter(v => v.video);
    root.replaceChildren(...[
      h("article", { class: "card mode-card" }, h("div", { class: `mode-ico tone-${ask.length ? "red" : "green"}` }, icon(ask.length ? "trash" : "chat")),
        h("div", null, h("p", { class: "eyebrow" }, "Commentaires"),
          h("h2", null, ask.length ? `${plural(ask.length, "vidéo", "vidéos")} à supprimer` : "Rien à supprimer"),
          h("p", null, ask.length ? `On te le demande en commentaire. TikTok ne laisse aucun robot supprimer une vidéo : ce dernier geste est pour toi. ${HOW}`
            : "Le bot lit tes commentaires toute la journée. Si quelqu'un demande de retirer une vidéo, tu es prévenu, et son créateur n'est plus jamais reposté."),
          ask.length ? h("ul", { class: "list" }, ask.map(v => row(v, "red", `Demandé le ${fmtKey(v.on)}${v.out ? " · créateur bloqué, plus jamais reposté" : ""}`, "Ouvrir la vidéo", "primary", "Pas une demande"))) : null,
          h("p", { class: "sub" }, `Lus ${ago(c.updated)}`))),
      check.length && card("À vérifier", "Peut-être une demande, peut-être une blague", h("ul", { class: "list" },
        check.map(v => row(v, "orange", `Commentaire du ${fmtKey(v.on)}`, "Aller le lire", "", "C'est vu")))),
      h("div", { class: "tiles three" }, tile("En tout", fmt(c.total), "commentaires"), tile("7 jours", fmt(c.week), "commentaires"), tile("Retirées", fmt(c.done), "à la demande")),
      h("div", { class: "two" },
        kinds.length ? card("En tout", "Ce qu'ils disent", h("ul", { class: "bars" }, kinds.map(k => h("li", null, h("span", null, k.label), h("b", null, fmt(k.n)),
          h("div", { class: "meter", "aria-hidden": "true" }, h("i", { style: { width: `${Math.max(2, k.n / most * 100).toFixed(1)}%` } }))))),
          h("p", { class: "sub" }, "Le bot en tient compte : les créateurs qui plaisent passent plus souvent, les autres moins.")) : null,
        h("div", { class: "panel" },
          c.wishes.length ? card("Ces 14 jours", "Ce qu'ils réclament", h("div", { class: "chips" }, c.wishes.map(([w, n]) => h("span", null, `${upperFirst(w)}${n > 1 ? ` × ${n}` : ""}`))),
            h("p", { class: "sub" }, "Les clips sur ces sujets passent en premier.")) : null,
          best.length ? card("Top 5", "Les plus commentées", h("ul", { class: "top-list" }, best.map((v, i) => h("li", null, h("span", { class: "rank" }, String(i + 1)),
            h("div", { class: "top-main" }, h("p", null, h("a", { href: v.video.link, target: "_blank", rel: "noopener" }, titleOf(v.video))), h("p", { class: "clip-meta" }, v.video.creator ? "@" + v.video.creator : "")),
            h("div", { class: "top-value" }, h("strong", null, fmt(v.n))))))) : null)),
    ].filter(Boolean));
  }
  return { render };
}
