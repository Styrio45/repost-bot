// "Tes étapes": the few things only you can do, once. The app ticks what it sees (its version, the
// permission), the bot ticks what it checked, and you can tick the others yourself.
import { h, store, toast, paris, fmtKeyMedium, fmtTime, upperFirst } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { native } from "./native.js";
import { copyText } from "./clips.js";

const TICKS = "astra.steps";
export const BUFFER = "https://publish.buffer.com/settings/";
export const SECRETS = "https://github.com/Styrio45/repost-bot/settings/secrets/actions/";

export const outLink = (text, href, kind = "") => h("a", { class: `btn small ${kind}`, href, target: "_blank", rel: "noopener" }, text);
const button = (text, run, kind = "") => h("button", { type: "button", class: `btn small ${kind}`, onclick: run }, text);
export const copyButton = (text, what, said) => button(text, () => { copyText(what); toast(said); });

/** Every service has a key, which goes into a GitHub secret. known: the secret exists, with something wrong in it. */
export const giveKey = (name, known, more, what = "la clé toute seule, sans autre texte. ") => ({
  yours: true, title: "Donne la clé au bot",
  text: h("span", null, "Name : ", h("code", null, name), ". Secret : ", what, more),
  actions: [copyButton("Copier le nom", name, "Nom copié"), outLink("Ouvrir", SECRETS + (known ? name : "new"))],
});

/** The last video that is already in Buffer's hands. */
export const givenUntil = () => (data.queue?.items || []).filter(c => c.auto && c.state === "ready").at(-1)?.at || null;

/** What publishing by itself on TikTok needs. */
export function tiktokSteps() {
  const out = [], q = data.queue, info = native.info, app = data.app;
  if (!q) return out;
  const s = q.setup, until = givenUntil();
  if (native.available || native.inWebView) {
    const own = info?.updates !== undefined;                // the versions that update themselves
    out.push({ id: "app", sure: own, key: app?.version, title: "Installe la nouvelle application",
      text: "La dernière fois à la main : télécharge-la" + (native.available ? " et ouvre-la, sans rien désinstaller." : ", désinstalle celle-ci, puis ouvre le fichier téléchargé."),
      actions: [app?.url && h("a", { class: "btn small primary", href: app.url }, "Télécharger")] });
    out.push({ id: "updates", sure: info?.updates === true, title: "Autorise les mises à jour",
      text: "Après, elles s'installent toutes seules : plus jamais rien à réinstaller.",
      actions: [own && button("Autoriser", () => native.call("allowUpdates"), "primary")] });
  }
  out.push(
    { id: "account", yours: true, sure: s.account, title: "Crée un compte Buffer", text: "Le forfait gratuit suffit.", actions: [outLink("Ouvrir", "https://buffer.com")] },
    { id: "tiktok", yours: true, sure: s.tiktok, title: "Ajoute ton TikTok dans Buffer",
      text: `Connecte @${q.account || "astraquantinutum40k"} et choisis la publication automatique, pas les notifications.`, actions: [outLink("Ouvrir", BUFFER + "channels")] },
    { id: "key", yours: true, sure: s.key, title: "Crée une clé Buffer", text: "Toutes les permissions, durée 1 an. Copie-la, ne l'envoie à personne.", actions: [outLink("Ouvrir", BUFFER + "api")] },
    { id: "given", sure: s.given, key: +until, ...giveKey("BUFFER_API_KEY", s.problem === "key" || s.problem === "given",
      until ? h("b", null, `À faire avant le ${fmtKeyMedium(paris(until).key)}, ${fmtTime(until)} : jusque-là, tout est déjà programmé.`) : null) });
  return out.map(x => (s.problem === x.id ? { ...x, problem: upperFirst(q.stopped) || "À refaire." } : x));
}

function toggle(id) {
  const mine = store.get(TICKS) || {};
  store.set(TICKS, { ...mine, [id]: !mine[id] });
}

/** Did you tick this step yourself, on this device? */
export const ticked = id => !!(store.get(TICKS) || {})[id];

/** Fills the card `box` with the steps that list() gives (none: no card). Once all are done, "OK" hides it:
 *  `open` is the name under which this device remembers it. checked: when your own ticks are verified.
 *  one: only the next step is open, the ones after it are a title that you can tap. */
export function createSteps({ box, list, open, done, foot, checked, one }) {
  let sig = "", before = null;
  function render() {
    const mine = store.get(TICKS) || {};
    const steps = list().map(x => ({ ...x, sure: !!x.sure && !x.problem, mine: !!x.yours && !x.sure && !x.problem && !!mine[x.id] }));
    const all = steps.length > 0 && steps.every(x => x.sure);
    if (steps.length && !all) store.set(open, true);
    box.hidden = !steps.length || all && !store.get(open);  // done, and you have seen it
    if (box.hidden) { sig = ""; return; }
    const key = JSON.stringify(steps.map(x => [x.id, x.sure, x.mine, x.problem, x.key]));
    if (key === sig) return;
    sig = key;
    const ready = steps.filter(x => x.sure || x.mine), fresh = new Set(ready.filter(x => before && !before.has(x.id)).map(x => x.id));
    before = new Set(ready.map(x => x.id));
    const next = steps.find(x => !x.sure && !x.mine);
    const row = (x, i) => {
      const ticked = x.sure || x.mine, mark = ticked ? icon("check") : x.problem ? icon("alert") : String(i + 1);
      const cls = `tick${ticked ? " on" : ""}${x.mine ? " mine" : ""}${fresh.has(x.id) ? " pop" : ""}`;
      const text = ticked ? null : h("p", null, x.text), todo = ticked || !x.actions ? null : h("div", { class: "setup-actions" }, x.actions);
      return h("li", { class: ticked ? "done" : x.problem ? "wrong" : "" },
        x.yours && !x.sure
          ? h("button", { type: "button", class: cls, "aria-pressed": String(ticked), "aria-label": `${x.title} : ${ticked ? "décocher" : "cocher"}`, onclick: () => { toggle(x.id); render(); } }, mark)
          : h("span", { class: cls, role: "img", "aria-label": ticked ? "Fait" : "À faire" }, mark),
        one && !ticked && !x.problem && x !== next
          ? h("details", null, h("summary", null, x.title), text, todo)
          : [h("div", null, h("strong", null, x.title), x.problem ? h("p", { class: "why" }, x.problem) : null,
              x.mine ? h("p", null, "Coché par toi. " + checked) : text), todo]);
    };
    box.replaceChildren(
      h("div", { class: "challenge-top" },
        h("p", { class: "eyebrow" }, "À faire une seule fois"),
        h("span", { class: `pill tone-${all ? "green" : "blue"}` }, icon(all ? "check" : "queue"), h("span", null, `${ready.length} sur ${steps.length}`))),
      h("h2", null, all ? done : "Tes étapes"),
      h("div", { class: "meter", role: "progressbar", "aria-label": "Étapes faites", "aria-valuemin": "0", "aria-valuemax": String(steps.length), "aria-valuenow": String(ready.length) },
        h("i", { style: { width: `${ready.length / steps.length * 100}%`, background: all ? "var(--green)" : null } })),
      h("ol", { class: "setup-steps" }, steps.map(row)),
      all ? button("OK, masquer", () => { store.set(open, false); render(); }, "primary") : h("p", { class: "sub" }, foot));
  }
  return { render };
}
