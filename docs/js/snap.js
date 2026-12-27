// Snapchat: one page per account. The steps to publish there with our own tool, and what Snapchat accepts.
import { h, $, fmt, fmtDayShort, fmtKeyLong, fmtTime, plural, toast, upperFirst } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { copyText } from "./clips.js";
import { native } from "./native.js";
import { openVideo } from "./sheet.js";
import { copyButton, createSteps, giveKey, outLink, ticked } from "./steps.js";
import { thumbnail, whenText } from "./ui.js";

const TOOL = "Astra Publisher";
const PAGE = "https://styrio45.github.io/repost-bot/snapchat.html";       // the redirect URI of our app: Snapchat wants exactly this one
const MAIL = "profile-api-dev-support@snapchat.com";                     // the team of this API (its "Announcements" page)
const SUPPORT = "https://businesshelp.snapchat.com/s/contactsupport";
const BUSINESS = "https://business.snapchat.com/";                       // its "Détails de l'entreprise" is where a tool is declared
const SITE = "https://my.snapchat.com/";                                 // Snapchat's own page to schedule by hand
const NAMES = { anime: "Animé", foot: "Football" };                      // before the data is there
const find = id => data.snap?.accounts.find(a => a.id === id) || { id, name: "", title: NAMES[id] || id };

const sentence = t => t && upperFirst(t) + (/[.!?]$/.test(t) ? "" : ".");

/** Snapchat's own login page, where you allow our tool for one account. */
const loginUrl = id => "https://accounts.snapchat.com/login/oauth2/authorize?" + new URLSearchParams({
  response_type: "code", client_id: data.snap.clientId, redirect_uri: PAGE, scope: "snapchat-profile-api", state: id });

/** The bot answers this GitHub issue in a minute (.github/workflows/snapchat.yml). */
const tell = (what, does) => "https://github.com/Styrio45/repost-bot/issues/new?" + new URLSearchParams({
  title: "Relier Snapchat : " + what, body: `Ne change rien : appuie sur « Create ». ${does}` });
const CHECK = tell("clés", "Le bot essaie les deux clés et te répond ici en une minute.");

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
It uploads short videos, schedules them as Spotlights (three a day at most on each profile), then reads their status and statistics. When a video was made by another creator, I have their permission and the description credits them. It only uses your official API: no scraping, no messages, no automatic views, likes or follows.

I have no Snap point of contact. Could you pass this on to the team that manages this allowlist, and tell me what else you need?

Thank you`;
}

function stepsOf(id) {
  if (data.snap === undefined) return [];                                // not read yet
  const a = find(id), s = data.snap?.setup || {}, text = request(), open = s.approved || ticked("snap.approved");
  const keys = giveKey("SNAP_KEYS", s.problem === "given", "Ensuite, appuie sur « Vérifier ».", "l'identifiant client Snap, et la clé secrète client Snap juste en dessous. ");
  return [
    { id: `snap.${id}.name`, sure: a.name, title: "Donne-moi le nom de ce compte", text: "Écris-le dans notre conversation, comme sur ton profil public." },
    { id: "snap.pro", yours: true, sure: s.pro, title: "Ouvre un compte pro Snapchat",
      text: "Gratuit, sans aucune publicité à acheter. Plus simple sur ordinateur. Connecte-toi avec ton Snapchat animé.", actions: [outLink("Ouvrir", "https://ads.snapchat.com/")] },
    { id: "snap.app", yours: true, sure: s.app, title: "Déclare notre outil",
      text: "Plus simple sur ordinateur. Dans le menu de cette page : « Détails de l'entreprise » puis, plus bas, « + OAuth App ». La première fois, accepte les conditions, puis recommence. Colle le nom, et l'adresse dans « URI de redirection ». Garde la dernière page ouverte : la clé secrète ne s'affiche qu'une fois.",
      actions: [outLink("Ouvrir", BUSINESS), copyButton("Copier le nom", TOOL, "Nom copié"), copyButton("Copier l'adresse", PAGE, "Adresse copiée")] },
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

/** What your own videos say about what works on this account. */
function study(x) {
  return [
    h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, x.counted ? `Tes ${fmt(x.videos)} vidéos, toutes regardées` : `Tes ${x.videos} dernières vidéos`), h("h2", null, "Ce qui marche chez toi"))),
    h("ol", { class: "top-list" }, x.best.map((b, i) => h("li", null, h("span", { class: "rank" }, String(i + 1)),
      h("div", { class: "top-main" }, h("p", null, b.title)), h("div", { class: "top-value" }, h("strong", null, fmt(b.views)), h("span", { class: "sub" }, "vues"))))),
    h("p", { class: "sub" }, x.counted ? `Snapchat n'affiche les vues que de tes ${x.counted} dernières Spotlight : la moitié en ont ${fmt(x.middle)} ou moins.` : `La moitié de tes vidéos ont ${fmt(x.middle)} vues ou moins.`),
    h("ul", { class: "rules" },
      x.good && rule("green", "check", ...x.good), x.bad && rule("red", "cross", ...x.bad),
      x.full && rule("orange", "alert", `${x.full[1] - x.full[0]} vidéos sur ${x.full[1]} ne remplissent pas l'écran${x.side ? `, dont ${x.side} couchées sur le côté` : ""} :`,
        "Snapchat ne met pas en avant les vidéos avec des bandes noires. On ne prendra que du plein écran, bien droit."),
      x.batch && rule("orange", "alert", `Jusqu'à ${x.batch} vidéos d'un coup :`, "on en mettra une à la fois, chacune avec son propre titre.")),
    h("p", { class: "sub" }, `Lu sur ton profil public le ${fmtKeyLong(x.on)}.`)];
}

const KIND = { anime: "an anime page", foot: "a football page" };
/** What you send to a creator: the same words for everybody. */
const ask = a => `Hi! I run ${KIND[a.id] || "a page"} on Snapchat (@${a.name}) and I love your videos. Can I post some of them there? ` +
  "I will write your name in the description, add a short comment of my own, and take a video down as soon as you ask. If that's OK, just answer yes. Thank you!";

const pill = (tone, ico, text) => h("span", { class: `pill tone-${tone}` }, icon(ico), h("span", null, text));

/** In the order the bot takes them: two reposts, then a quiz (bot/snap.py, following). */
function inOrder(wait, before) {
  const theirs = wait.filter(v => v.creator), ours = wait.filter(v => !v.creator), last = before.map(v => !!v.creator).slice(-2), out = [];
  while (theirs.length || ours.length) {
    const quiz = ours.length && (!theirs.length || last.length > 1 && last.slice(-2).every(Boolean));
    out.push((quiz ? ours : theirs).shift());
    last.push(!!out.at(-1).creator);
  }
  return out;
}

const kindOf = v => (v.creator ? `Repost · @${v.creator}` : "Quiz");
function play(a, v) {
  const yours = v.state === "hand";                                      // already given to your phone: the bot never uses it again
  openVideo(v, pill("blue", "queue", "Prête"),
    h("p", { class: "meta" }, `${kindOf(v)} · pour @${a.name || a.title}`), h("p", { class: "caption-text" }, v.caption),
    h("div", { class: "setup-actions" }, outLink("Télécharger", v.video, "primary"), copyButton("Copier le texte", v.caption, "Texte copié"),
      yours ? null : outLink("Je l'ai postée", tell(`postée ${a.id} ${v.id}`, "Le bot note que cette vidéo est publiée, et en prépare une autre."))),
    yours ? null : h("p", { class: "note" }, (a.linked ? "Elle part toute seule." : "Ton téléphone te la proposera à son tour.")
      + " Si tu la postes toi-même avant, dis-le au bot avec le dernier bouton : il ne la donnera pas une deuxième fois."));
}

/* ---------- from your phone, as long as Snapchat has not opened its door to our tool ---------- */
const OPENS = 6;                                                         // the version of the app that opens Snapchat with a video

/** The videos to post yourself on this account: the one to post now on top, and what the app did with each. */
function byHand(a, now = new Date()) {
  const app = native.available ? native.info?.items : null;
  const all = (a.items || []).filter(v => v.state === "hand" && now - v.at < 48 * 3600_000).sort((x, y) => x.at - y.at)
    .map(v => ({ ...v, opened: ["handed", "done"].includes(app?.[v.id]?.state), when: whenText(v.at, now), due: v.at <= now }));
  const left = all.filter(v => !v.opened), first = left.findLast(v => v.due) || left[0];
  return { all, first, rest: all.filter(v => v !== first) };
}

function toPost({ a, first, rest, way }) {
  const post = (v, label, cls) => (way === "app"
    ? h("button", { type: "button", class: "btn " + cls, onclick: () => native.call("publish", v.id) }, label)
    : h("button", { type: "button", class: "btn " + cls, onclick: () => play(a, v) }, "Voir la vidéo"));
  return [
    h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, `Sur @${a.name}`), h("h2", null, first ? "À poster" : "Tout est posté")),
      first ? pill(first.due ? "orange" : "blue", "clock", first.due ? "Maintenant" : first.when) : pill("green", "check", "Fait")),
    first && h("div", { class: "hero-body" }, thumbnail(first, "hero-thumb", () => play(a, first)),
      h("div", { class: "hero-info" }, h("h3", null, first.title),
        way === "app" ? h("ol", { class: "todo" }, h("li", null, "Touche le bouton : Snapchat s'ouvre avec la vidéo."), h("li", null, "Vérifie que c'est le compte ", h("strong", null, a.name), "."),
          h("li", null, "Choisis Spotlight, colle le texte (déjà copié) et envoie."))
          : h("p", { class: "sub" }, way === "old" ? "L'application se met à jour toute seule. Ensuite, un bouton ouvrira Snapchat avec la vidéo."
            : "Ouvre l'application sur ton téléphone : un bouton y ouvre Snapchat avec la vidéo."))),
    first && post(first, "Poster sur Snapchat", "primary big"),
    rest.length ? h("ol", { class: "top-list" }, rest.map(v => h("li", null,
      h("div", { class: "top-main" }, h("p", null, v.title), h("p", { class: "sub" }, v.opened ? "Ouverte dans Snapchat" : v.when)),
      v.opened ? h("button", { type: "button", class: "btn small ghost", onclick: () => (way === "app" ? native.call("publish", v.id) : play(a, v)) }, "Recommencer") : post(v, "Poster", "small")))) : null];
}

/** The videos that wait for this account. */
function next({ a, wait }) {
  return [
    h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, "Fabriquées par le bot"), h("h2", null, "Tes prochaines vidéos")),
      pill("green", "check", plural(wait.length, "prête", "prêtes"))),
    h("p", { class: "sub" }, (a.linked ? "Elles partent toutes seules, trois par jour." : "Trois par jour : ton téléphone te prévient et ouvre Snapchat avec la vidéo.")
      + " Dès qu'une vidéo part, le bot en prépare une autre."),
    h("ul", { class: "reels" }, wait.map(v => h("li", null, thumbnail(v, "reel", () => play(a, v)), h("strong", null, v.title), h("span", { class: "sub" }, kindOf(v)))))];
}

const DONE = { ready: ["blue", "queue", "Bientôt"], given: ["orange", "clock", "Programmée"], live: ["green", "check", "En ligne"],
  posted: ["green", "check", "Postée par toi"], refused: ["red", "cross", "Refusée"] };
/** What was published, or is about to be. */
function sent(items) {
  return [
    h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, "Sur Snapchat"), h("h2", null, "Tes publications"))),
    h("ol", { class: "top-list" }, [...items].sort((x, y) => y.at - x.at).slice(0, 12).map(v => h("li", null,
      h("div", { class: "top-main" }, h("p", null, v.link ? h("a", { href: v.link, target: "_blank", rel: "noopener" }, v.title) : v.title),
        h("p", { class: "sub" }, `${upperFirst(fmtDayShort(v.at))}, ${fmtTime(v.at)} · ${kindOf(v)}${v.why ? " · " + v.why : ""}`)),
      v.views != null ? h("div", { class: "top-value" }, h("strong", null, fmt(v.views)), h("span", { class: "sub" }, "vues")) : pill(...DONE[v.state] || DONE.ready))))];
}

/** The creators whose videos fit: nothing of theirs goes out before they said yes. */
function creators(a) {
  const yes = a.creators.filter(c => c.yes).length;
  return [
    h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, "Des vidéos dans ton style"), h("h2", null, "Demande-leur l'accord")),
      yes ? pill("green", "check", `${yes} d'accord`) : null),
    h("p", { class: "sub" }, "Un seul « oui », et le bot reposte ses vidéos tout seul, avec son nom. « Lui écrire » copie le message et ouvre son TikTok : appuie sur Message, puis colle. Messages fermés ? Passe au suivant."),
    h("ul", { class: "asks" }, a.creators.map(c => h("li", null,
      h("div", null, h("strong", null, "@" + c.name), h("p", { class: "sub" }, c.about)),
      h("div", { class: "setup-actions" }, outLink("Voir", c.link), c.yes ? pill("green", "check", "D'accord") : [
        h("a", { class: "btn small primary", href: `https://www.tiktok.com/@${c.name}`, target: "_blank", rel: "noopener",
          onclick: () => { copyText(ask(a)); toast("Message copié : colle-le dans la conversation", 6000); } }, "Lui écrire"),
        outLink("Il a dit oui", tell(`accord ${a.id} ${c.name}`, "Le bot note cet accord et prépare ses vidéos."))]))))];
}

function page(id) {
  const title = find(id).title;
  const box = h("article", { class: "card setup", hidden: true, "aria-label": `Étapes du compte ${title}` });
  const head = h("article", { class: "card snap-head" });
  const [now, reels, out, asks, seen] = Array.from({ length: 5 }, () => h("article", { class: "card snap-card", hidden: true }));
  $("#panel-" + id).append(
    h("h1", { class: "sr-only" }, `Snapchat : ${title}`), head, now, reels, out, asks, box, seen,
    h("article", { class: "card" },
      h("header", { class: "card-head" }, h("div", null, h("p", { class: "eyebrow" }, "Pour garder ton compte"), h("h2", null, "Ce que Snapchat accepte"))),
      h("ul", { class: "rules" },
        rule("green", "check", "Publier tout seul,", "avec un outil qu'ils ont validé, sur ton profil public."),
        rule("orange", "alert", "Reprendre la vidéo d'un créateur,", "avec son accord, son crédit et un vrai commentaire en plus. Sans rien ajouter, Snapchat ne la montre qu'à tes abonnés."),
        rule("red", "cross", "Les images officielles", "de matchs ou d'animés, et les robots qui copient Snapchat : le compte peut être fermé."))));
  const steps = createSteps({
    box, list: () => stepsOf(id), open: "astra.snapOpen." + id, one: true, done: "Tout est fait : ce compte est prêt", checked: "Je vérifie quand tu m'écris.",
    foot: "Notre outil est gratuit et à nous seuls. Ses étapes ne se font qu'une fois : pour un nouveau compte, il ne restera qu'à le relier.",
  });
  const shown = {};
  /** Drawn again only when it changed: your finger may be on it. */
  function fill(card, what, draw) {
    const key = JSON.stringify(what || null);
    card.hidden = !what;
    if (what && shown[draw.name] !== key) card.replaceChildren(...draw(what).filter(Boolean));
    shown[draw.name] = key;
  }
  function render() {
    const a = find(id), s = data.snap?.setup || {}, first = (data.snap?.accounts[0]?.id || "anime") === id, mine = byHand(a);
    const [tone, ico, text] = a.linked ? ["green", "check", "Relié"] : s.approved ? ["blue", "bolt", "Prêt à relier"] : mine.all.length ? ["blue", "phone", "Depuis ton téléphone"]
      : s.asked ? ["orange", "clock", "Snapchat réfléchit"]
      : first ? ["blue", "bolt", "On commence par lui"] : ["grey", "later", "Ensuite"];
    head.replaceChildren(
      h("div", null, h("p", { class: "eyebrow" }, "Snapchat"), h("h2", null, a.title),
        h("p", { class: "sub" }, a.name ? `@${a.name}${a.followers ? ` · ${fmt(a.followers)} abonnés` : ""}` : "Pas encore relié")),
      h("span", { class: `pill tone-${tone}` }, icon(ico), h("span", null, text)));
    const used = new Set(a.items?.map(v => v.id)), wait = inOrder((data.stock?.[id] || []).filter(v => !used.has(v.id)), a.items || []);
    const way = !native.has("publish") ? "web" : (native.info?.version || 0) < OPENS ? "old" : "app";
    fill(now, mine.all.length && { a: { id, name: a.name, title: a.title }, first: mine.first, rest: mine.rest, way }, toPost);
    fill(reels, wait.length && { a: { id, name: a.name, title: a.title, linked: a.linked }, wait }, next);
    const known = a.items?.filter(v => v.state !== "hand");
    fill(out, known?.length && known, sent);
    fill(asks, a.creators?.length && { id, name: a.name, creators: a.creators }, creators);
    fill(seen, a.study, study);
    steps.render();
  }
  return { render };
}

export function createSnap() {
  const pages = {};
  return { render: id => (pages[id] ||= page(id)).render() };
}
