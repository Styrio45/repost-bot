// Snapchat: one page per account. What it takes to start, and what Snapchat accepts.
import { h, $ } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { createSteps, giveKey, outLink } from "./steps.js";

const TITLES = { anime: "Animé", foot: "Football" };
const HELP = "https://storrito.com/help-center/how-to-schedule-snapchat-stories-and-spotlight/";
const find = id => data.snap?.accounts.find(a => a.id === id) || { id, name: "" };

function stepsOf(id) {
  if (data.snap === undefined) return [];                   // not read yet
  const a = find(id), s = data.snap?.setup || {};
  return [
    { id: `snap.${id}.seen`, yours: true, sure: a.seen, title: "Montre-moi ce compte",
      text: "Dans notre conversation : écris son nom, puis envoie une vidéo de ton écran où tu fais défiler ton profil public, avec les vues." },
    { id: "snap.tool", yours: true, sure: s.tool, title: "Crée un compte Storrito",
      text: "C'est lui qui publiera. Pas d'abonnement : 0,08 $ par vidéo, soit environ 7 $ par mois et par compte pour 3 vidéos par jour.", actions: [outLink("Ouvrir", "https://storrito.com/")] },
    { id: `snap.${id}.linked`, yours: true, sure: a.linked, title: "Relie ce Snapchat",
      text: "Dans Storrito : « Social Accounts », puis « Continue to Snapchat ». Laisse toutes les permissions.", actions: [outLink("Aide", HELP)] },
    { id: "snap.key", yours: true, sure: s.key, title: "Crée une clé Storrito", text: "Copie-la, ne l'envoie à personne." },
    { id: "snap.given", sure: s.given, ...giveKey("STORRITO_API_KEY", s.problem === "given") },
  ].map(x => (s.problem && x.id === "snap." + s.problem ? { ...x, problem: data.snap.stopped || "À refaire." } : x));
}

const rule = (tone, ico, title, text) => h("li", null, h("span", { class: `rule tone-${tone}` }, icon(ico)), h("p", null, h("strong", null, title), " ", text));

function page(id) {
  const box = h("article", { class: "card setup", hidden: true, "aria-label": `Étapes du compte ${TITLES[id]}` });
  const head = h("article", { class: "card snap-head" });
  $("#panel-" + id).append(
    h("h1", { class: "sr-only" }, `Snapchat : ${TITLES[id]}`), head, box,
    h("article", { class: "card" },
      h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, "Pour garder ton compte"), h("h2", null, "Ce que Snapchat accepte"))),
      h("ul", { class: "rules" },
        rule("green", "check", "Publier tout seul,", "par un outil que tu autorises toi-même, sur ton profil public."),
        rule("orange", "alert", "Reprendre la vidéo d'un créateur,", "avec son crédit et un vrai commentaire en plus. Sans rien ajouter, Snapchat ne la recommande pas."),
        rule("red", "cross", "Les images officielles", "de matchs ou d'animés, et les robots qui copient Snapchat : le compte peut être fermé."))));
  const steps = createSteps({
    box, list: () => stepsOf(id), open: "astra.snapOpen." + id, done: "Tout est fait : ce compte est prêt", checked: "Je vérifie quand tu m'écris.",
    foot: "Commence par la première : je te dis ce qui marche sur ce compte avant que tu dépenses quoi que ce soit.",
  });
  function render() {
    const a = find(id), [tone, ico, text] = a.linked ? ["green", "check", "Relié"] : id === "anime" ? ["blue", "bolt", "On commence par lui"] : ["grey", "later", "Juste après l'animé"];
    head.replaceChildren(
      h("div", null, h("p", { class: "eyebrow" }, "Snapchat"), h("h2", null, TITLES[id]), h("p", { class: "sub" }, a.name ? "@" + a.name : "Pas encore relié")),
      h("span", { class: `pill tone-${tone}` }, icon(ico), h("span", null, text)));
    steps.render();
  }
  return { render };
}

export function createSnap() {
  const pages = {};
  return { render: id => (pages[id] ||= page(id)).render() };
}
