// "Tes étapes": the few things only you can do, once. The app ticks what it sees (its version, the
// permission), the bot ticks what it checked with Buffer, and you can tick the others yourself.
import { h, $, store, toast, paris, fmtKeyMedium, fmtTime, upperFirst } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { native } from "./native.js";
import { copyText } from "./clips.js";

const TICKS = "astra.steps", OPEN = "astra.stepsOpen";
export const BUFFER = "https://publish.buffer.com/settings/";
export const SECRETS = "https://github.com/Styrio45/repost-bot/settings/secrets/actions/";

export const outLink = (text, href, kind = "") => h("a", { class: `btn small ${kind}`, href, target: "_blank", rel: "noopener" }, text);
const button = (text, run, kind = "") => h("button", { type: "button", class: `btn small ${kind}`, onclick: run }, text);

/** The last video that is already in Buffer's hands. */
export const givenUntil = () => (data.queue?.items || []).filter(c => c.auto && c.state === "ready").at(-1)?.at || null;

function list() {
  const out = [], q = data.queue, s = q.setup, info = native.info, app = data.app;
  if (native.available || native.inWebView) {
    const own = info?.updates !== undefined;                // the versions that update themselves
    out.push({ id: "app", sure: own, title: "Installe la nouvelle application",
      text: "La dernière fois à la main : télécharge-la" + (native.available ? " et ouvre-la, sans rien désinstaller." : ", désinstalle celle-ci, puis ouvre le fichier téléchargé."),
      actions: [app?.url && h("a", { class: "btn small primary", href: app.url }, "Télécharger")] });
    out.push({ id: "updates", sure: info?.updates === true, title: "Autorise les mises à jour",
      text: "Après, elles s'installent toutes seules : plus jamais rien à réinstaller.",
      actions: [own && button("Autoriser", () => native.call("allowUpdates"), "primary")] });
  }
  const until = givenUntil();
  out.push(
    { id: "account", yours: true, sure: s.account, title: "Crée un compte Buffer", text: "Le forfait gratuit suffit.", actions: [outLink("Ouvrir", "https://buffer.com")] },
    { id: "tiktok", yours: true, sure: s.tiktok, title: "Ajoute ton TikTok dans Buffer",
      text: `Connecte @${q.account || "astraquantinutum40k"} et choisis la publication automatique, pas les notifications.`, actions: [outLink("Ouvrir", BUFFER + "channels")] },
    { id: "key", yours: true, sure: s.key, title: "Crée une clé Buffer", text: "Toutes les permissions, durée 1 an. Copie-la, ne l'envoie à personne.", actions: [outLink("Ouvrir", BUFFER + "api")] },
    { id: "given", yours: true, sure: s.given, title: "Donne la clé au bot",
      text: h("span", null, "Name : ", h("code", null, "BUFFER_API_KEY"), ". Secret : la clé copiée. ",
        until ? h("b", null, `À faire avant le ${fmtKeyMedium(paris(until).key)}, ${fmtTime(until)} : jusque-là, tout est déjà programmé.`) : null),
      actions: [button("Copier le nom", () => { copyText("BUFFER_API_KEY"); toast("Nom copié"); }), outLink("Ouvrir", SECRETS + (s.problem === "key" || s.problem === "given" ? "BUFFER_API_KEY" : "new"))] });
  const mine = store.get(TICKS) || {};
  return out.map(x => {
    const problem = s.problem === x.id ? upperFirst(q.stopped) || "À refaire." : "";
    return { ...x, problem, sure: !!x.sure && !problem, mine: !!x.yours && !x.sure && !problem && !!mine[x.id] };
  });
}

function toggle(id) {
  const mine = store.get(TICKS) || {};
  store.set(TICKS, { ...mine, [id]: !mine[id] });
}

export function createSteps() {
  const box = $("#setup");
  let sig = "", before = null;
  function render() {
    const steps = data.queue ? list() : [];
    const all = steps.length > 0 && steps.every(x => x.sure);
    if (steps.length && !all) store.set(OPEN, true);
    box.hidden = !steps.length || all && !store.get(OPEN);  // done, and you have seen it
    if (box.hidden) { sig = ""; return; }
    const key = JSON.stringify([steps.map(x => [x.id, x.sure, x.mine, x.problem]), data.app?.version, +givenUntil()]);
    if (key === sig) return;
    sig = key;
    const done = steps.filter(x => x.sure || x.mine).length, fresh = new Set(steps.filter(x => before && !before.has(x.id) && (x.sure || x.mine)).map(x => x.id));
    before = new Set(steps.filter(x => x.sure || x.mine).map(x => x.id));
    const row = (x, i) => {
      const ticked = x.sure || x.mine, mark = ticked ? icon("check") : x.problem ? icon("alert") : String(i + 1);
      const cls = `tick${ticked ? " on" : ""}${x.mine ? " mine" : ""}${fresh.has(x.id) ? " pop" : ""}`;
      return h("li", { class: ticked ? "done" : x.problem ? "wrong" : "" },
        x.yours && !x.sure
          ? h("button", { type: "button", class: cls, "aria-pressed": String(ticked), "aria-label": `${x.title} : ${ticked ? "décocher" : "cocher"}`, onclick: () => { toggle(x.id); render(); } }, mark)
          : h("span", { class: cls, role: "img", "aria-label": ticked ? "Fait" : "À faire" }, mark),
        h("div", null, h("strong", null, x.title),
          x.problem ? h("p", { class: "why" }, x.problem) : null,
          x.mine ? h("p", null, "Coché par toi. Le bot vérifie à son prochain passage.") : ticked ? null : h("p", null, x.text)),
        ticked ? null : h("div", { class: "setup-actions" }, x.actions));
    };
    box.replaceChildren(
      h("div", { class: "challenge-top" },
        h("p", { class: "eyebrow" }, "À faire une seule fois"),
        h("span", { class: `pill tone-${all ? "green" : "blue"}` }, icon(all ? "check" : "queue"), h("span", null, `${done} sur ${steps.length}`))),
      h("h2", null, all ? "Tout est fait : tes vidéos partent toutes seules" : "Tes étapes"),
      h("div", { class: "meter", role: "progressbar", "aria-label": "Étapes faites", "aria-valuemin": "0", "aria-valuemax": String(steps.length), "aria-valuenow": String(done) },
        h("i", { style: { width: `${done / steps.length * 100}%`, background: all ? "var(--green)" : null } })),
      h("ol", { class: "setup-steps" }, steps.map(row)),
      all ? button("OK, masquer", () => { store.set(OPEN, false); render(); }, "primary")
        : h("p", { class: "sub" }, "Pourquoi Buffer ? TikTok n'autorise la publication automatique en public qu'aux applications qu'il a validées. Buffer en fait partie, gratuitement."));
  }
  return { render };
}
