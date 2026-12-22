// Snapchat: one page per account. The steps to publish there with our own tool, and what Snapchat accepts.
import { h, $, fmt, upperFirst } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { copyButton, createSteps, giveKey, outLink, ticked } from "./steps.js";

const TOOL = "Astra Publisher";
const PAGE = "https://styrio45.github.io/repost-bot/snapchat.html";       // the redirect URI of our app: Snapchat wants exactly this one
const MAIL = "profile-api-dev-support@snapchat.com";                     // the team of this API (its "Announcements" page)
const SUPPORT = "https://businesshelp.snapchat.com/s/contactsupport";
const SITE = "https://my.snapchat.com/";                                 // Snapchat's own page to schedule by hand
const NAMES = { anime: "Animé", foot: "Football" };                      // before the data is there
const find = id => data.snap?.accounts.find(a => a.id === id) || { id, name: "", title: NAMES[id] || id };

const sentence = t => t && upperFirst(t) + (/[.!?]$/.test(t) ? "" : ".");

/** Snapchat's own login page, where you allow our tool for one account. */
const loginUrl = id => "https://accounts.snapchat.com/login/oauth2/authorize?" + new URLSearchParams({
  response_type: "code", client_id: data.snap.clientId, redirect_uri: PAGE, scope: "snapchat-profile-api", state: id });

/** The bot answers this GitHub issue in a minute (.github/workflows/snapchat.yml). */
const CHECK = "https://github.com/Styrio45/repost-bot/issues/new?" + new URLSearchParams({
  title: "Relier Snapchat : clés", body: "Ne change rien : appuie sur « Create ». Le bot essaie les deux clés et te répond ici en une minute." });

/** What you send to Snapchat, or null while something is missing. */
function request() {
  const s = data.snap, named = s?.accounts.filter(a => a.name) || [];
  if (!s?.clientId || !named.length) return null;
  return `Hello,

Please allowlist my OAuth app for the Public Profile API (scope snapchat-profile-api), including Profile Asset Management: media upload, Spotlights, Stories and their statistics.

App name: ${TOOL}
OAuth client ID: ${s.clientId}
Website: ${PAGE}

Intended use: ${TOOL} is a private tool. I am its only user, and it is not sold or offered to anybody else. It publishes on my own Public Profiles:
${named.map(a => `- @${a.name}${a.followers ? ` (${a.followers.toLocaleString("en-US")} subscribers)` : ""}`).join("\n")}
It uploads short videos, schedules them as Spotlights (three a day at most on each profile), then reads their status and statistics. When a video was made by another creator, the description credits them. It only uses your official API: no scraping, no messages, no automatic views, likes or follows.

I have no Snap point of contact. Could you pass this on to the team that manages this allowlist, and tell me what else you need?

Thank you`;
}

function stepsOf(id) {
  if (data.snap === undefined) return [];                                // not read yet
  const a = find(id), s = data.snap?.setup || {}, text = request(), open = s.approved || ticked("snap.approved");
  const keys = giveKey("SNAP_KEYS", s.problem === "given", "Ensuite, appuie sur « Vérifier ».", "le Client ID, et la Client Secret Key juste en dessous. ");
  return [
    { id: `snap.${id}.seen`, yours: true, sure: a.seen, title: "Montre-moi ce compte",
      text: "Dans notre conversation : écris son nom, puis envoie une vidéo de ton écran où tu fais défiler ton profil public, avec les vues." },
    { id: "snap.pro", yours: true, sure: s.pro, title: "Ouvre un compte pro Snapchat",
      text: "Gratuit, sans aucune publicité à acheter. Plus simple sur ordinateur. Connecte-toi avec ton Snapchat animé.", actions: [outLink("Ouvrir", "https://ads.snapchat.com/")] },
    { id: "snap.app", yours: true, sure: s.app, title: "Déclare notre outil",
      text: "En haut à gauche : « Business Dashboard », « Business Details », puis « + OAuth App ». Colle ce nom et cette adresse. Garde la dernière page ouverte : la clé secrète ne s'affiche qu'une fois.",
      actions: [copyButton("Copier le nom", TOOL, "Nom copié"), copyButton("Copier l'adresse", PAGE, "Adresse copiée")] },
    { id: "snap.given", sure: s.given, ...keys, title: "Donne les deux clés au bot", actions: [...keys.actions, outLink("Vérifier", CHECK)] },
    { id: "snap.asked", yours: true, sure: s.asked, key: text, title: "Envoie la demande à Snapchat",
      text: text ? "Un e-mail à leur équipe, déjà écrit : il ne reste qu'à l'envoyer. Pas de réponse après une semaine ? Copie le message dans leur aide."
        : "L'e-mail s'écrit tout seul, dès que le bot a les clés et le nom du compte.",
      actions: text && [
        h("a", { class: "btn small primary", href: `mailto:${MAIL}?subject=${encodeURIComponent("Public Profile API: allowlist request for " + TOOL)}&body=${encodeURIComponent(text.replace(/\n/g, "\r\n"))}` }, "Écrire l'e-mail"),
        copyButton("Copier le message", text, "Message copié"), outLink("Ouvrir l'aide", SUPPORT)] },
    { id: "snap.approved", yours: true, sure: s.approved, title: "Snapchat donne son accord",
      text: "Là, c'est à eux : ils n'annoncent pas de délai et peuvent refuser. Coche quand ils disent oui. En attendant, leur site programme déjà tes vidéos à l'avance, gratuitement, mais à la main.",
      actions: [outLink("Ouvrir leur site", SITE)] },
    { id: `snap.${id}.linked`, sure: a.linked, problem: sentence(a.problem), key: open, title: "Relie ce compte",
      text: open ? "Accepte sur Snapchat, connecté avec ce compte-là. Une seule fois." : "Un seul bouton, dès que Snapchat a dit oui.",
      actions: open && data.snap?.clientId && [outLink("Relier", loginUrl(id), "primary")] },
  ].map(x => (s.problem && x.id === "snap." + s.problem ? { ...x, problem: sentence(data.snap.stopped || "à refaire") } : x));
}

const rule = (tone, ico, title, text) => h("li", null, h("span", { class: `rule tone-${tone}` }, icon(ico)), h("p", null, h("strong", null, title), " ", text));

function page(id) {
  const title = find(id).title;
  const box = h("article", { class: "card setup", hidden: true, "aria-label": `Étapes du compte ${title}` });
  const head = h("article", { class: "card snap-head" });
  $("#panel-" + id).append(
    h("h1", { class: "sr-only" }, `Snapchat : ${title}`), head, box,
    h("article", { class: "card" },
      h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, "Pour garder ton compte"), h("h2", null, "Ce que Snapchat accepte"))),
      h("ul", { class: "rules" },
        rule("green", "check", "Publier tout seul,", "avec un outil qu'ils ont validé, sur ton profil public."),
        rule("orange", "alert", "Reprendre la vidéo d'un créateur,", "avec son crédit et un vrai commentaire en plus. Sans rien ajouter, Snapchat ne la recommande pas."),
        rule("red", "cross", "Les images officielles", "de matchs ou d'animés, et les robots qui copient Snapchat : le compte peut être fermé."))));
  const steps = createSteps({
    box, list: () => stepsOf(id), open: "astra.snapOpen." + id, one: true, done: "Tout est fait : ce compte est prêt", checked: "Je vérifie quand tu m'écris.",
    foot: "Notre outil est gratuit et à nous seuls. Ses étapes ne se font qu'une fois : pour un nouveau compte, il ne restera qu'à le relier.",
  });
  function render() {
    const a = find(id), first = (data.snap?.accounts[0]?.id || "anime") === id;
    const [tone, ico, text] = a.linked ? ["green", "check", "Relié"] : first ? ["blue", "bolt", "On commence par lui"] : ["grey", "later", "Ensuite"];
    head.replaceChildren(
      h("div", null, h("p", { class: "eyebrow" }, "Snapchat"), h("h2", null, a.title),
        h("p", { class: "sub" }, a.name ? `@${a.name}${a.followers ? ` · ${fmt(a.followers)} abonnés` : ""}` : "Pas encore relié")),
      h("span", { class: `pill tone-${tone}` }, icon(ico), h("span", null, text)));
    steps.render();
  }
  return { render };
}

export function createSnap() {
  const pages = {};
  return { render: id => (pages[id] ||= page(id)).render() };
}
