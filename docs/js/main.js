// Entry point: the two spaces (TikTok, Snapchat) and their tabs, clock, connection pill, data updates, the Android hooks and the service worker.
import { $, h, fmtDayLong, fmtClock, ago, plural, reducedMotion } from "./util.js";
import { fillIcons, icon } from "./icons.js";
import { data, subscribe, start, loadArchive, refreshFiles } from "./data.js";
import { native } from "./native.js";
import { clipList, prune } from "./clips.js";
import { createPublish } from "./publish.js";
import { createStats } from "./stats.js";
import { createBot } from "./bot.js";
import { createSnap } from "./snap.js";
import { createComments, toRemove } from "./comments.js";
import { refreshClip } from "./sheet.js";
import * as notify from "./notify.js";

const SPACES = { tiktok: ["publier", "stats", "avis", "bot", "archive"], snap: ["anime", "foot"] };
const TABS = Object.values(SPACES).flat(), spaceOf = tab => Object.keys(SPACES).find(s => SPACES[s].includes(tab));
const last = {};                                // the tab you left in each space (a new Snapchat account adds its own)
let current = null, deferredInstall = null;

/* ---------- install button (Chrome on computer and Android) ---------- */
const install = {
  get available() { return !!deferredInstall; },
  async prompt() {
    if (!deferredInstall) return;
    deferredInstall.prompt();
    await deferredInstall.userChoice;
    deferredInstall = null;
    update();
  },
};
addEventListener("beforeinstallprompt", e => { e.preventDefault(); deferredInstall = e; update(); });
addEventListener("appinstalled", () => { deferredInstall = null; update(); });

fillIcons();
const publish = createPublish();
const bot = createBot({ install }), snap = createSnap(), comments = createComments($("#panel-avis"));
let tiktok = null, archive = null;

/* ---------- statistics views (built on first visit) ---------- */
function feedTikTok() {
  const d = data.tiktok;
  if (!tiktok || d === undefined) return;
  tiktok.update(d && {
    posts: d.videos, history: d.history, account: d.account, username: d.account.username,
    followers: d.account.followers ?? [...d.history].reverse().find(r => r.followers != null)?.followers ?? null,
    asOf: d.updated || new Date(), ref: new Date(),
  });
}
function feedArchive() {
  const d = data.insta;
  if (!archive || d === undefined) return;
  archive.update(d && {
    posts: d.posts, history: null, followers: d.profile.followers, username: d.profile.username,
    asOf: d.generated || new Date(), ref: d.generated || new Date(),
  });
}

/* ---------- rendering ---------- */
let queued = 0;
function update() {
  if (queued) return;
  queued = setTimeout(() => {
    queued = 0;
    if (current === "publier") publish.render();
    if (current === "bot") bot.render();
    if (current === "avis") comments.render();
    $("#tab-avis").classList.toggle("todo", toRemove().length > 0);
    if (spaceOf(current) === "snap") snap.render(current);
    refreshClip();
  }, 0);
}
function reminders() {
  notify.remind(clipList());
}

subscribe(kind => {
  if (kind === "tiktok") feedTikTok();
  if (kind === "insta") feedArchive();
  if (kind === "snap") addAccounts();
  if (kind === "mix") tiktok?.refreshMix();
  if (["snap", "stock", "comments", "tube"].includes(kind)) update();
  if (["queue", "bot", "live", "app", "tiktok"].includes(kind)) {
    if (kind === "queue") prune();
    if (!native.available) { notify.check(data); reminders(); }   // the app notifies by itself
    update();
  }
  if (kind === "conn" || kind === "liveError") { connection(); update(); }
});
addEventListener("astra:clips", update);

/* ---------- tabs ---------- */
/** The first cards rise one after the other: only those you see, each one costs the phone a layer. */
function enter(panel) {
  if (reducedMotion()) return;
  [...panel.querySelectorAll(".card, .tile")].slice(0, 5).forEach((card, i) => card.animate(
    [{ opacity: 0, transform: "translateY(14px)" }, { opacity: 1, transform: "none" }],
    { duration: 380, delay: i * 45, easing: "cubic-bezier(.2, .8, .2, 1)", fill: "backwards" }));
}
function show(tab) {
  if (!TABS.includes(tab)) tab = "publier";
  if (tab === current) return;
  const space = spaceOf(tab);
  current = last[space] = tab;
  document.documentElement.dataset.tab = tab;
  for (const b of document.querySelectorAll(".spaces button")) b.setAttribute("aria-pressed", String(b.dataset.space === space));
  for (const t of TABS) {
    const panel = $("#panel-" + t), button = $("#tab-" + t);
    panel.hidden = t !== tab;
    button.hidden = spaceOf(t) !== space;
    button.setAttribute("aria-selected", String(t === tab));
    button.tabIndex = t === tab ? 0 : -1;
  }
  publish.setActive(tab === "publier");
  if (tab === "stats") {
    if (!tiktok) { tiktok = createStats($("#stats-root"), { kind: "tiktok" }); tiktok.waiting(); }
    tiktok.setActive(true);
    feedTikTok();
  } else tiktok?.setActive(false);
  if (tab === "archive") {
    if (!archive) { archive = createStats($("#archive-root"), { kind: "insta" }); archive.waiting(); }
    archive.setActive(true);
    feedArchive();
    loadArchive();
  } else archive?.setActive(false);
  if (tab === "bot") bot.render();
  if (tab === "avis") comments.render();
  if (space === "snap") snap.render(tab);
  enter($("#panel-" + tab));
  scrollTo(0, 0);
}

function go(tab) {
  if (tab === current) return scrollTo({ top: 0, behavior: reducedMotion() ? "auto" : "smooth" });
  // one history entry away from the first screen: Android's back button returns there
  if (current === "publier") history.pushState({ tab }, "", "#" + tab);
  else if (tab === "publier" && history.state?.tab) return history.back();
  else history.replaceState(history.state?.tab ? { tab } : null, "", "#" + tab);
  show(tab);
}
addEventListener("popstate", () => show(location.hash.slice(1) || "publier"));

const tablist = $(".tabs");
/** An account that snap.json has and this page does not know yet gets its tab and its panel. */
function addAccounts() {
  const all = data.snap?.accounts || [];
  for (const { id, title, icon: ico } of all.filter(a => !TABS.includes(a.id))) {
    SPACES.snap.push(id);
    TABS.push(id);
    tablist.append(h("button", { type: "button", role: "tab", id: "tab-" + id, "data-tab": id, "aria-controls": "panel-" + id,
      "aria-selected": "false", tabindex: "-1", hidden: spaceOf(current) !== "snap" }, icon(ico), h("span", null, title)));
    $("#main").append(h("section", { class: "panel", id: "panel-" + id, role: "tabpanel", "aria-labelledby": "tab-" + id, hidden: true }));
  }
  if (all.length) $("[data-space=snap] small").textContent = plural(all.length, "compte", "comptes");
  const wanted = location.hash.slice(1);
  if (wanted !== current && SPACES.snap.includes(wanted)) show(wanted);      // opened on an account it did not know yet
}
tablist.addEventListener("click", e => { const b = e.target.closest("[data-tab]"); if (b) go(b.dataset.tab); });
tablist.addEventListener("keydown", e => {
  const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
  if (!step) return;
  e.preventDefault();
  const tabs = SPACES[spaceOf(current)], next = tabs[(tabs.indexOf(current) + step + tabs.length) % tabs.length];
  go(next);
  $("#tab-" + next).focus();
});
$(".spaces").addEventListener("click", e => {
  const b = e.target.closest("[data-space]");
  if (b && b.dataset.space !== spaceOf(current)) go(last[b.dataset.space] || SPACES[b.dataset.space][0]);
});
$(".brand").addEventListener("click", e => { e.preventDefault(); go("publier"); });

/* ---------- clock and connection ---------- */
function connection(now = new Date()) {
  const pill = $("#conn"), label = pill.querySelector("span");
  const stamps = [data.queue?.updated, data.bot?.updated, data.tiktok?.updated, data.liveAt ? new Date(data.liveAt) : null].filter(Boolean);
  let state, text;
  if (navigator.onLine === false) [state, text] = ["offline", "Hors ligne"];
  else if (data.liveAt && now - data.liveAt < 3 * 60_000) [state, text] = ["live", "En ligne"];
  else if (stamps.length) [state, text] = ["stale", `Données ${ago(new Date(Math.max(...stamps)), now)}`];
  else if (data.queue === undefined || data.bot === undefined) [state, text] = ["loading", "Connexion…"];
  else [state, text] = ["error", "Pas de données"];
  pill.dataset.state = state;
  if (label.textContent !== text) label.textContent = text;
}
function tick() {
  if (document.hidden) return;
  const now = new Date();
  $("#clock").textContent = `${fmtDayLong(now)} · ${fmtClock(now)}`;
  connection(now);
  if (current === "publier") publish.tick(now);
  if (current === "bot") bot.tick();
  if (current === "stats") tiktok?.tick();
}

/* ---------- Android app ---------- */
let filesAt = 0;
const markApp = () => document.documentElement.classList.toggle("in-app", native.has("publish"));
function appChanged() {
  if (!native.refresh()) return;
  markApp();
  update();
  tiktok?.refreshAccount();
}
window.onAstra = () => {
  appChanged();
  if (Date.now() - filesAt > 30_000) { filesAt = Date.now(); refreshFiles(); }
};
setInterval(() => { if (!document.hidden && native.available) appChanged(); }, 15_000);      // it calls onAstra itself: only in case
document.addEventListener("visibilitychange", () => {
  if (document.hidden) return;
  appChanged();
  tick();
  update();
});

/* slot times pass: statuses change and browser reminders ring (the app has its own) */
setInterval(() => {
  if (!native.available) reminders();
  if (!document.hidden) update();
}, 15_000);

/* ---------- start ---------- */
markApp();
show(location.hash.slice(1) || "publier");
start();
setInterval(tick, 1000);
tick();
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(e => console.warn("Hors connexion indisponible :", e.message));
document.documentElement.classList.add("booted");
try { sessionStorage.removeItem("astra.again"); } catch { /* private mode */ }
