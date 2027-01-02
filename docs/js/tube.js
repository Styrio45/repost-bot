// « YouTube d'abord »: the videos that the bot chose on YouTube, those that your computer has brought (pc/astra.ps1), and
// the one line to paste there, once (pc/installer.ps1).
import { h, ago, cleanTitle, daysBetween, extLink, fmt, fmtKeyDay, paris, plural } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { native } from "./native.js";
import { copyButton } from "./steps.js";

export const LINE = "irm https://raw.githubusercontent.com/Styrio45/repost-bot/main/pc/installer.ps1 | iex";
const PAGE = "styrio45.github.io/repost-bot/status.html";
const SILENT = 3 * 864e5;                         // after that time without your computer, the card says so
const FIRST = 3 * 36e5;                           // linked, and still no video after that time: it was stopped on the way
const SOON = 5;                                   // days before its key to GitHub ends (one made by hand: GitHub's sign-in has no end)
const KINDS = { "voice-over": "scène des livres", lore: "lore", animation: "animation", edit: "edit", meme: "mème", game: "jeu" };
const length = sec => (sec >= 60 ? `${Math.floor(sec / 60)} min${sec % 60 ? ` ${String(Math.round(sec % 60)).padStart(2, "0")}` : ""}` : `${Math.round(sec)} s`);

export function createTube(root) {
  let shown = "", open = false;

  const top = (tone, title, text) => h("div", { class: "tube-top" }, h("div", { class: `mode-ico tone-${tone}` }, icon("computer")),
    h("div", null, h("p", { class: "eyebrow" }, "YouTube d'abord"), h("h2", null, title), h("p", null, text)));

  /** The three gestures on the computer. */
  function steps() {
    const phone = native.available || native.inWebView || matchMedia("(pointer: coarse)").matches;
    const step = (i, title, ...body) => h("li", null, h("span", { class: "tick" }, String(i)), h("div", null, h("strong", null, title), body));
    return h("ol", { class: "setup-steps" },
      step(1, "Ouvre PowerShell", h("p", null, "Sur ton ordinateur : touche Windows, écris powershell, puis Entrée.")),
      step(2, "Colle cette ligne, puis Entrée", h("code", { class: "line" }, LINE), copyButton("Copier la ligne", LINE, "Ligne copiée"),
        phone ? h("p", null, "Pour la copier là-bas, ouvre cette page sur ton ordinateur : ", h("b", null, PAGE)) : null),
      step(3, "Reste devant l'écran une minute", h("p", null, "S'il demande ton accord, la page de GitHub s'ouvre : colle le code (Ctrl+V), puis « Authorize github ». Quand il dit « C'est fini », tout se fait tout seul.")));
  }

  /** Where your computer stands: colour, title, text, and if the three gestures are to be done (again). */
  function where(t, now) {
    const { pc, wanted, ready } = t;
    if (!pc) return ["orange", "Il manque ton ordinateur", `Le robot a choisi ${plural(wanted.length, "vidéo", "vidéos")} sur YouTube. YouTube les refuse aux serveurs : ton ordinateur les télécharge, le robot fait tout le reste.`, true];
    const away = now - pc.seen, left = pc.until ? daysBetween(paris(new Date(now)).key, pc.until) : Infinity;
    if (pc.say === "blocked") return ["orange", "L'installation s'est arrêtée", "Le robot sait où ça bloque. Écris « bloqué » à Claude : pas besoin de photo."];
    if (left <= SOON) return ["orange", left < 0 ? "L'accès de ton ordinateur est fini" : "L'accès de ton ordinateur finit bientôt",
      `${left < 0 ? "Il s'est arrêté" : "Il s'arrête"} le ${fmtKeyDay(pc.until)}. Colle la même ligne encore une fois et donne ton accord sur GitHub : après, il ne finit plus.`, true];
    if (pc.say === "start" && away > FIRST) return ["orange", "Ton ordinateur s'est arrêté en route", "Il est relié au robot, mais aucune vidéo n'est arrivée. Colle la même ligne encore une fois.", true];
    if (away > SILENT && wanted.length) return ["orange", `Ton ordinateur n'est pas passé depuis ${fmt(Math.floor(away / 864e5))} jours`, `Allume-le une heure : il fait le reste tout seul.${ready ? "" : " En attendant, ta liste et TikTok continuent."}`];
    if (pc.say === "start") return ["green", "Ton ordinateur est relié", "Il télécharge ses premières vidéos."];
    if (pc.say === "trouble") return ["orange", "Ton ordinateur a un souci", "Il réessaie tout seul. Si ça dure, écris-le à Claude : le robot sait pourquoi."];
    return ["green", ready ? plural(ready, "vidéo YouTube prête", "vidéos YouTube prêtes") : "Ton ordinateur s'en occupe",
      pc.say === "pause" ? "YouTube demande une pause : ton ordinateur réessaie tout seul dans quelques heures." : `Ton ordinateur est passé ${ago(pc.seen)}. Il travaille tout seul dès qu'il est allumé.`];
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
    const now = Date.now(), key = JSON.stringify([t, Math.floor(now / 60_000)]);
    if (key === shown) return;
    shown = key;
    const n = t.wanted.length, [tone, title, text, paste] = where(t, now), said = title.startsWith(fmt(t.ready));
    const rest = [t.ready && !said && plural(t.ready, "prête", "prêtes"), t.waiting && `${fmt(t.waiting)} dans la file`, n && `${fmt(n)} à télécharger`, t.posted && plural(t.posted, "déjà publiée", "déjà publiées")].filter(Boolean);
    root.replaceChildren(...[top(tone, title, text), paste && steps(), !t.pc && h("p", { class: "sub" }, "Une seule fois. En attendant, ta liste et TikTok continuent."),
      t.pc && rest.length ? h("p", { class: "tube-rest" }, rest.join(" · ")) : null, n ? chosen(t) : null].filter(Boolean));
  }
  return { render };
}
