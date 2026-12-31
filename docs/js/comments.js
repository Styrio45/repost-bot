// "Avis" screen: what people write under your videos, read and counted by the bot (bot/comments.py), and your
// blacklist (bot/leftout.py). The numbers are for everybody. Who it is, is for you only: words.js opens it with your code.
import { h, ago, cleanTitle, fmt, fmtKey, plural, store, toast, upperFirst } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { outLink } from "./steps.js";
import { titleOf } from "./ui.js";
import { said, give, codeIn } from "./words.js";

const KINDS = { nice: "Ils aiment", wish: "Ils en veulent plus", question: "Questions", bad: "Ils n'aiment pas", ask: "Demandes de suppression", maybe: "À vérifier" };
const REST = { other: "Autres", sticker: "Stickers et images" };
const ONE = { nice: ["Compliment", "green"], wish: ["En redemande", "blue"], question: ["Question", "blue"], bad: ["Critique", "grey"], ask: ["Demande la suppression", "red"], maybe: ["À vérifier", "orange"] };
const MORE = 20;                                  // comments shown at a time
const WHY = { asked: "A demandé le retrait", copy: "Avait pris la vidéo de quelqu'un d'autre", you: "Tu n'en veux pas", adult: "Pas pour tout public" };
const FEW = 5;                                    // accounts of the blacklist shown at first
const AWAY = "astra.putAway";                     // [video, ...]: those you have looked at on this device
export const HOW = "Dans TikTok, touche ••• puis « Supprimer ».";

const todo = sure => { const seen = store.get(AWAY) || []; return (data.comments?.todo || []).filter(v => v.sure === sure && !seen.includes(v.id)); };
/** The videos somebody asks you to take down. */
export const toRemove = () => todo(true);

/** Something of your code's is still closed on this device. */
const closed = () => !!(data.words?.boxes.length && !said.list || data.black?.who.length && !said.black);
const nameOf = x => (x.by ? "@" + x.by : "Quelqu'un"), away = (text, href) => h("a", { href, target: "_blank", rel: "noopener" }, text);
/** A name that opens their TikTok page. */
const person = x => (/^[\w.]{1,40}$/.test(x.by) ? away(nameOf(x), "https://www.tiktok.com/@" + x.by) : h("b", null, nameOf(x)));
/** The comments that ask for it, the first one first. Empty as long as your code has not opened them. */
export const whoAsks = v => (said.list || []).filter(x => x.video === v.id && x.kind === (v.sure ? "ask" : "maybe")).reverse()
  .map(x => ({ ...x, name: nameOf(x), short: x.text.length > 90 ? x.text.slice(0, 88).trim() + "…" : x.text }));

export function createComments(root) {
  let shown = "", filter = "words", many = MORE, everybody = false;
  const card = (over, title, ...body) => h("article", { class: "card" }, h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, over), h("h2", null, title))), body);
  const tile = (label, value, note) => h("div", { class: "tile" }, h("span", { class: "k" }, label), h("strong", { class: "v" }, value), h("span", { class: "s" }, note));
  const row = (v, tone, text, open, kind, done) => h("li", { class: `post tone-edge-${tone}` }, h("p", { class: "post-title" }, titleOf(v)),
    whoAsks(v).slice(0, 3).map(x => h("p", { class: "said", dir: "auto" }, person(x), ` : « ${x.text} »`)), h("p", { class: "clip-meta" }, text),
    h("div", { class: "row-actions" }, outLink(open, v.link, kind), h("button", { type: "button", class: "btn small ghost", onclick: () => putAway(v) }, done)));
  function putAway(v) {
    store.set(AWAY, [...(store.get(AWAY) || []), v.id].slice(-100));
    dispatchEvent(new CustomEvent("astra:clips"));                   // the red dot and the first screen too
  }

  /* ---------- your code, once ---------- */
  const field = h("input", { type: "text", id: "code", placeholder: "Colle ton code ici", autocomplete: "off", autocapitalize: "characters", spellcheck: "false", enterkeyhint: "done", oninput: () => codeIn(field.value) && tryCode() });
  const trouble = h("p", { class: "sub", role: "status" });
  const lock = card("Pseudos et messages", "Lis tes commentaires ici", h("p", null, "Cette page est publique, donc le bot les ferme à clé : toi seul peux les ouvrir. Une seule fois par appareil."),
    h("form", { class: "code-form", onsubmit: e => { e.preventDefault(); tryCode(); } }, h("label", { for: "code", class: "field-label" }, "Ton code, dans ta discussion avec Claude"), field,
      h("button", { class: "btn primary", type: "submit" }, "Ouvrir")), trouble);
  async function tryCode() {
    const code = codeIn(field.value), open = code && await give(code);
    if (open) { field.blur(); field.value = trouble.textContent = ""; toast("C'est ouvert. Ton code ne te sera plus demandé ici."); render(); }
    else trouble.textContent = code ? "Ce code n'ouvre rien. Copie-le encore une fois, en entier." : "Il manque quelque chose : le code a 4 groupes de 4 signes.";
  }

  /* ---------- who is never reposted ---------- */
  function blacklist() {
    const n = data.black.who.length, who = said.black || [], more = who.length > FEW + 1 && !everybody;
    return card(`${plural(n, "compte", "comptes")} pour toujours`, "Ta liste noire",
      h("p", null, "Le bot ne reposte plus jamais leurs vidéos, même s'ils changent de pseudo ou si quelqu'un d'autre les remet en ligne."),
      who.length ? h("ul", { class: "list people" }, (more ? who.slice(0, FEW) : who).map(x => h("li", { class: "post" },
        h("div", { class: "post-top" }, person({ by: x.names[0] }), /^\d{4}-\d{2}-\d{2}$/.test(x.on) ? h("time", { datetime: x.on }, `depuis le ${fmtKey(x.on)}`) : null),
        h("p", { class: "clip-meta" }, [WHY[x.why], x.n ? plural(x.n, "vidéo reconnue", "vidéos reconnues") : "reconnu à son nom"].filter(Boolean).join(" · ")),
        x.names.length > 1 ? h("p", { class: "clip-meta" }, `Autres pseudos : ${x.names.slice(1).map(a => "@" + a).join(", ")}`) : null))) : null,
      more ? h("button", { type: "button", class: "btn more", onclick: () => { everybody = true; render(); } }, `Voir les ${fmt(who.length - FEW)} autres`) : null,
      h("p", { class: "sub" }, who.length ? "Tu veux y mettre quelqu'un ? Donne son pseudo à Claude." : "Colle ton code juste au-dessus pour voir qui c'est."));
  }

  /* ---------- the comments ---------- */
  function comment(x, titles) {
    const [label, tone] = ONE[x.kind] || ["", "grey"], out = data.comments.out.includes(x.print), gone = data.comments.gone.includes(x.video), known = titles.find(t => t.id === x.video), title = known ? titleOf(known) : cleanTitle(x.title);
    const link = known?.link || (x.video && `https://www.tiktok.com/@${data.tiktok?.account.username || "astraquantinutum40k"}/video/${x.video}`);
    return h("li", { class: `post tone-edge-${gone ? "grey" : tone}` },
      h("div", { class: "post-top" }, person(x),
        x.maker || out ? h("span", { class: out ? "who out" : "who" }, !out ? "créateur de la vidéo" : x.maker ? "créateur bloqué" : "bloqué") : null, h("time", { datetime: x.at.toISOString() }, ago(x.at))),
      x.kind === "sticker" ? h("p", { class: "said none" }, "Un sticker ou une image") : h("p", { class: "said", dir: "auto" }, x.text),
      h("p", { class: "clip-meta" }, label && `${label} · `, gone ? "vidéo supprimée : " : x.reply ? "en réponse, sous " : "sous ",
        gone || !link ? `« ${title || "ta vidéo"} »` : away(`« ${title || "ta vidéo"} »`, link)));
  }
  function list(titles) {
    const kinds = { words: ["Messages", x => x.kind !== "sticker"], ask: ["Demandes", x => x.kind === "ask" || x.kind === "maybe"], question: ["Questions"], wish: ["En redemandent"], nice: ["Compliments"], bad: ["Critiques"], sticker: ["Stickers"] };
    const sorted = Object.entries(kinds).map(([k, [label, is = x => x.kind === k]]) => ({ k, label, all: said.list.filter(is) })).filter(f => f.all.length);
    const now = sorted.find(f => f.k === filter) || sorted[0], pick = (k, n) => { filter = k; many = n; render(); };
    return card(plural(said.list.length, "commentaire", "commentaires"), "Ce qu'on t'écrit",
      sorted.length > 1 ? h("div", { class: "seg small", role: "group", "aria-label": "Quels commentaires" }, sorted.map(f => h("button", { type: "button", "aria-pressed": String(f === now), onclick: () => pick(f.k, MORE) }, `${f.label} ${fmt(f.all.length)}`))) : null,
      h("ul", { class: "list talk" }, now.all.slice(0, many).map(x => comment(x, titles))),
      now.all.length > many ? h("button", { type: "button", class: "btn more", onclick: () => pick(now.k, many + MORE) }, `Voir ${fmt(Math.min(MORE, now.all.length - many))} de plus`) : null);
  }

  function render() {
    const c = data.comments, titles = data.tiktok?.videos || [], ask = toRemove(), check = todo(false);
    const key = JSON.stringify([c && [+c.updated, c.total, c.gone.length], c === undefined, ask.length, check.length, titles.length, Math.floor(Date.now() / 60_000), said.n, filter, many, everybody, data.words?.boxes.length, data.black?.who.length]);
    if (key === shown || document.activeElement === field && closed()) return;       // (you are typing your code)
    shown = key;
    if (!c) return root.replaceChildren(h("article", { class: "card" }, h("div", { class: "empty-state" }, icon("chat", "big-ico"),
      h("h2", null, c === undefined ? "Chargement…" : "Bientôt ici"), h("p", null, c === undefined ? "" : "Le bot va lire les commentaires de tes vidéos à son prochain passage."))));
    if (said.wrong && !trouble.textContent) trouble.textContent = "Le code a changé : colle le nouveau.";
    const bars = names => Object.entries(names).map(([k, label]) => ({ label, n: c.kinds[k] || 0 })).filter(k => k.n).sort((a, b) => b.n - a.n);
    const kinds = [...bars(KINDS), ...bars(REST)], most = Math.max(...kinds.map(k => k.n));
    const best = c.videos.slice(0, 5).map(v => ({ ...v, video: titles.find(t => t.id === v.id) })).filter(v => v.video);
    root.replaceChildren(...[
      h("article", { class: "card mode-card" }, h("div", { class: `mode-ico tone-${ask.length ? "red" : "green"}` }, icon(ask.length ? "trash" : "chat")),
        h("div", null, h("p", { class: "eyebrow" }, "Commentaires"),
          h("h2", null, ask.length ? `${plural(ask.length, "vidéo", "vidéos")} à supprimer` : "Rien à supprimer"),
          h("p", null, ask.length ? `On te le demande en commentaire. TikTok ne laisse aucun robot supprimer une vidéo : ce dernier geste est pour toi. ${HOW}`
            : "Le bot lit tes commentaires toute la journée. Si quelqu'un demande de retirer une vidéo, tu es prévenu, et son créateur va sur ta liste noire."),
          ask.length ? h("ul", { class: "list" }, ask.map(v => row(v, "red", `Demandé le ${fmtKey(v.on)}${v.out ? " · créateur sur ta liste noire, plus jamais reposté" : ""}`, "Ouvrir la vidéo", "primary", "Pas une demande"))) : null,
          h("p", { class: "sub" }, `Lus ${ago(c.updated)}`))),
      closed() ? lock : null,
      check.length && card("À vérifier", "Peut-être une demande, peut-être une blague", h("ul", { class: "list" },
        check.map(v => row(v, "orange", `Commentaire du ${fmtKey(v.on)}`, whoAsks(v).length ? "Ouvrir la vidéo" : "Aller le lire", "", "C'est vu")))),
      data.black?.who.length ? blacklist() : null,
      said.list && list(titles),
      h("div", { class: "tiles three" }, tile("En tout", fmt(c.total), "commentaires"), tile("7 jours", fmt(c.week), "commentaires"), tile("Retirées", fmt(c.gone.length), "à la demande")),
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
    const bar = root.querySelector(".seg"), on = bar?.querySelector("[aria-pressed=true]");        // the chosen one stays in sight
    if (on) bar.scrollLeft = on.offsetLeft - bar.offsetLeft - (bar.clientWidth - on.offsetWidth) / 2;
  }
  return { render };
}
