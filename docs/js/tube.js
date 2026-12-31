// « YouTube d'abord »: the videos that the bot chose on YouTube, those that your computer has brought (pc/astra.ps1), and
// the one line to paste there, once (pc/installer.ps1).
import { h, ago, cleanTitle, extLink, fmt, plural } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { native } from "./native.js";
import { copyButton } from "./steps.js";

export const LINE = "irm https://raw.githubusercontent.com/Styrio45/repost-bot/main/pc/installer.ps1 | iex";
const PAGE = "styrio45.github.io/repost-bot/status.html";
const SILENT = 3 * 864e5;                         // after that time without your computer, the card says so
const KINDS = { "voice-over": "scène des livres", lore: "lore", animation: "animation", edit: "edit", meme: "mème", game: "jeu" };
const length = sec => (sec >= 60 ? `${Math.floor(sec / 60)} min${sec % 60 ? ` ${String(Math.round(sec % 60)).padStart(2, "0")}` : ""}` : `${Math.round(sec)} s`);

export function createTube(root) {
  let shown = "", open = false;

  const top = (tone, ico, title, ...text) => h("div", { class: "tube-top" }, h("div", { class: `mode-ico tone-${tone}` }, icon(ico)),
    h("div", null, h("p", { class: "eyebrow" }, "YouTube d'abord"), h("h2", null, title), text.filter(Boolean).map(t => h("p", null, t))));

  /** The three gestures on the computer. */
  function steps() {
    const phone = native.available || native.inWebView || matchMedia("(pointer: coarse)").matches;
    const step = (i, title, ...body) => h("li", null, h("span", { class: "tick" }, String(i)), h("div", null, h("strong", null, title), body));
    return h("ol", { class: "setup-steps" },
      step(1, "Ouvre PowerShell", h("p", null, "Sur ton ordinateur : touche Windows, écris powershell, puis Entrée.")),
      step(2, "Colle cette ligne, puis Entrée", h("code", { class: "line" }, LINE), copyButton("Copier la ligne", LINE, "Ligne copiée"),
        phone ? h("p", null, "Pour la copier là-bas, ouvre cette page sur ton ordinateur : ", h("b", null, PAGE)) : null),
      step(3, "Attends « C'est fini »", h("p", null, "2 minutes. Après, tout se fait tout seul dès qu'il est allumé.")));
  }

  /** What was chosen, to look at it before it goes out. */
  function chosen(t) {
    const box = h("details", { class: "how", open, ontoggle: () => { open = box.open; } }, h("summary", null, `Voir les ${plural(t.wanted.length, "vidéo choisie", "vidéos choisies")}`),
      h("ul", { class: "list" }, t.wanted.map(v => h("li", { class: "post" }, h("p", { class: "post-title" }, extLink("https://www.youtube.com/watch?v=" + v.id, cleanTitle(v.title, 90) || "Sans titre")),
        h("p", { class: "clip-meta" }, [v.example && "ton exemple, elle passe en premier", v.by && "@" + v.by.replace(/^@/, ""), KINDS[v.kind], v.sec && length(v.sec)].filter(Boolean).join(" · "))))));
    return box;
  }

  function render() {
    const t = data.tube;
    root.hidden = !t;
    if (!t) return;
    const away = t.pc ? Date.now() - t.pc.seen : 0, silent = away > SILENT && t.wanted.length > 0;
    const key = JSON.stringify([t, silent, Math.floor(Date.now() / 60_000)]);
    if (key === shown) return;
    shown = key;
    const n = t.wanted.length, rest = [t.waiting && `${fmt(t.waiting)} dans la file`, n && `${fmt(n)} à télécharger`, t.posted && plural(t.posted, "déjà publiée", "déjà publiées")].filter(Boolean);
    const body = !t.pc ? [
      top("orange", "computer", "Il manque ton ordinateur", `Le robot a choisi ${plural(n, "vidéo", "vidéos")} sur YouTube. YouTube les refuse aux serveurs : ton ordinateur les télécharge, le robot fait tout le reste.`),
      steps(), h("p", { class: "sub" }, "Une seule fois. En attendant, ta liste et TikTok continuent."),
    ] : [
      silent ? top("orange", "computer", `Ton ordinateur n'est pas passé depuis ${fmt(Math.floor(away / 864e5))} jours`, "Allume-le une heure : il fait le reste tout seul.", t.ready ? "" : "En attendant, ta liste et TikTok continuent.")
        : top("green", "computer", t.ready ? plural(t.ready, "vidéo YouTube prête", "vidéos YouTube prêtes") : "Ton ordinateur s'en occupe",
          t.pc.say === "pause" ? "YouTube demande une pause : ton ordinateur réessaie tout seul dans quelques heures." : `Ton ordinateur est passé ${ago(t.pc.seen)}. Il travaille tout seul dès qu'il est allumé.`),
      rest.length || silent && t.ready ? h("p", { class: "tube-rest" }, [silent && t.ready && plural(t.ready, "prête", "prêtes"), ...rest].filter(Boolean).join(" · ")) : null,
    ];
    root.replaceChildren(...[...body, n ? chosen(t) : null].filter(Boolean));
  }
  return { render };
}
