// « Ce qui marche »: what each kind of video brings you, and how many of it the bot posts a week because of that.
// The bot counts (bot/trends.py); this only shows it.
import { h, fmt, fmt1, plural, cleanTitle, extLink, ago } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";

const KINDS = {
  "voice-over": ["Narration des livres", "La narration des livres marche le mieux", "La narration des livres est devant, de peu"],
  lore: ["Lore expliqué", "Le lore expliqué marche le mieux", "Le lore expliqué est devant, de peu"],
  animation: ["Animations", "Les animations marchent le mieux", "Les animations sont devant, de peu"],
  edit: ["Edits", "Les edits marchent le mieux", "Les edits sont devant, de peu"],
  meme: ["Mèmes", "Les mèmes marchent le mieux", "Les mèmes sont devant, de peu"],
  other: ["Autres"],
  dub: ["Mèmes doublés par des voix"],
};
const FEW = 3;                                  // with fewer videos than that, nothing is said about a kind
const ARROW = { up: "▲", down: "▼", flat: "■" };
/** « de narration des livres, d'edits et de mèmes » */
const some = kinds => kinds.map(r => KINDS[r.kind][0].toLowerCase()).map(t => (/^[aeiouyéè]/.test(t) ? "d'" : "de ") + t).join(", ").replace(/, (?=[^,]*$)/, " et ");

/** 1.3 -> « 30 % de plus que d'habitude » */
function against(r) {
  if (!r.videos) return { tone: "flat", text: "pas encore de chiffres" };
  const x = r.attraction, off = Math.round(Math.abs(x - 1) * 100);
  if (x >= 2) return { tone: "up", text: `${fmt1(x)} fois plus que d'habitude` };
  if (off < 5) return { tone: "flat", text: "comme d'habitude" };
  return { tone: x > 1 ? "up" : "down", text: `${off}\u00a0% de ${x > 1 ? "plus" : "moins"} que d'habitude` };
}

export function createMix() {
  let shown = "", open = false;
  const say = h("div", { class: "mix-say" }), list = h("ul", { class: "mix-list" }), never = h("p", { class: "mix-never" });
  const button = h("button", { type: "button", class: "btn ghost small" }), table = h("div", { class: "tablewrap", hidden: true });
  const node = h("article", { class: "card mix" },
    h("header", { class: "card-head" }, h("p", { class: "eyebrow" }, "Ce qui marche")), say, list, never,
    h("details", { class: "how" }, h("summary", null, "Comment le robot choisit ?"),
      h("p", { class: "sub" }, "Il compare chaque vidéo à celles publiées autour du même jour : ses vues, puis ses likes, commentaires, partages et enregistrements. Elle compte 24 heures après sa sortie, et les plus récentes comptent plus."),
      h("p", { class: "sub" }, "Un genre qui attire plus a plus de place dans la semaine, un genre qui baisse en a moins. Si la narration baisse, les mèmes remontent un peu. Une seule vidéo qui explose ne suffit pas, et chaque genre garde une petite place.")),
    h("div", { class: "growth-foot" }, button), table);
  button.addEventListener("click", () => { open = !open; rows(); });

  function row(r, most) {
    const a = against(r), best = r.best && cleanTitle(r.best.title, 70), change = r.week - r.usual;
    return h("li", { dataset: { kind: r.kind } },
      h("p", { class: "mix-top" }, h("span", null, KINDS[r.kind][0]), h("strong", null, fmt(r.week)), h("small", null, "par semaine")),
      h("div", { class: "mix-bar", "aria-hidden": "true" }, h("i", { style: { width: `${(r.week / most * 100).toFixed(1)}%` } }), change ? h("b", { style: { left: `${(r.usual / most * 100).toFixed(1)}%` } }) : null),
      h("p", { class: "mix-note" }, h("b", { class: `trend-${a.tone}`, "aria-hidden": "true" }, ARROW[a.tone]), ` ${a.text}`,
        r.videos ? ` · ${plural(r.videos, "vidéo", "vidéos")}` : "", change ? ` · ${fmt(r.usual)} au départ` : ""),
      r.trend === "up" || r.trend === "down" ? h("p", { class: "mix-note" }, h("b", { class: `trend-${r.trend}`, "aria-hidden": "true" }, ARROW[r.trend]), r.trend === "up" ? " en hausse cette semaine" : " en baisse cette semaine") : null,
      best && r.videos >= FEW ? h("p", { class: "mix-note" }, "La meilleure : ", extLink(r.best.link, best), ` (${plural(r.best.views, "vue", "vues")})`) : null);
  }

  /** The same figures in a table. */
  function rows() {
    button.replaceChildren(icon("table"), open ? "Masquer le tableau" : "Voir en tableau");
    button.setAttribute("aria-expanded", String(open));
    table.hidden = !open;
    if (open) table.replaceChildren(h("table", null,
      h("thead", null, h("tr", null, h("th", { scope: "col" }, "Genre"), ["Vidéos", "Vues", "Réactions", "Attrait", "Par sem."].map(t => h("th", { scope: "col", class: "n" }, t)))),
      h("tbody", null, data.mix.kinds.map(r => h("tr", null, h("td", null, KINDS[r.kind][0]),
        [fmt(r.videos), fmt(r.views), fmt(r.reactions), r.videos ? `×${fmt1(r.attraction)}` : "—", fmt(r.week)].map(t => h("td", { class: "n" }, t)))))),
      h("p", { class: "sub" }, `Vues et réactions : la vidéo du milieu de chaque genre, sur ${data.mix.days} jours.`));
  }

  function render() {
    const m = data.mix;
    node.hidden = !m;
    if (!m) return;
    const key = JSON.stringify(m);
    if (key === shown) return;
    shown = key;
    const live = m.kinds.filter(r => r.week || r.usual), told = m.kinds.find(r => r.kind === "dub");
    const known = live.filter(r => r.videos >= FEW && r.kind !== "other").sort((a, b) => b.attraction - a.attraction), [top, second] = known;
    const ahead = top?.attraction >= 1.05, clear = ahead && top.attraction >= 1.1 * (second?.attraction ?? 1);
    const more = live.filter(r => r.week > r.usual), less = live.filter(r => r.week < r.usual);
    say.replaceChildren(
      h("h2", null, ahead ? KINDS[top.kind][clear ? 1 : 2] : known.length ? "Aucun genre ne dépasse les autres" : "Pas encore assez de vidéos"),
      h("p", null, more.length || less.length ? `D'après tes ${fmt(m.videos)} dernières vidéos, le robot change la semaine : ${[more.length && `plus ${some(more)}`, less.length && `moins ${some(less)}`].filter(Boolean).join(", ")}.`
        : `D'après tes ${fmt(m.videos)} dernières vidéos, le robot garde le mélange de départ.`));
    const most = Math.max(...live.flatMap(r => [r.week, r.usual]), 1);
    list.replaceChildren(...live.slice().sort((a, b) => b.week - a.week).map(r => row(r, most)));
    never.hidden = !told;
    if (told) never.replaceChildren(h("b", null, "Jamais : "), "les mèmes doublés par des voix, comme tu l'as demandé.", m.aside ? ` ${plural(m.aside, "vidéo de ta liste reste", "vidéos de ta liste restent")} de côté.` : "");
    rows();
  }
  return { node, render };
}
