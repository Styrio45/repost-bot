// "Bot" screen: mode, reserve, the bot's own statuses and history, this device's alerts.
import { h, $, paris, ago, fmtTime, fmtDayLong, fmtKeyMedium, fmt, toast, upperFirst } from "./util.js";
import { icon } from "./icons.js";
import { data } from "./data.js";
import { native } from "./native.js";
import { autoMode } from "./clips.js";
import { givenUntil } from "./steps.js";
import { STATES, reportedSlots, liveState, isBotAlert } from "./slots.js";
import { statusPill, legendItems, whenText, titleOf } from "./ui.js";
import { createTube } from "./tube.js";
import * as notify from "./notify.js";

export function createBot({ install }) {
  const tube = createTube($("#tube-card"));
  const sig = { mode: "", tiles: "", live: "", recent: "", past: "", device: "", legend: "" };

  function changed(part, value) {
    const key = JSON.stringify(value);
    if (sig[part] === key) return false;
    sig[part] = key;
    return true;
  }

  function modeCard() {
    const bot = data.bot;
    const updated = bot?.updated || data.queue?.updated, stopped = data.queue?.auto && data.queue.stopped, until = givenUntil();
    if (!changed("mode", [autoMode(), stopped, +until, bot === null, +updated, Math.floor(Date.now() / 60_000)])) return;
    const [tone, ico, title, text] = stopped ? ["red", "alert", "Publication automatique arrêtée", `${upperFirst(stopped)}. Les vidéos repartent toutes seules dès que c'est réparé.`]
      : autoMode() ? ["green", "robot", "Publication automatique", "Le bot choisit les vidéos et les programme 3 jours à l'avance. Elles partent toutes seules, en public, puis il vérifie qu'elles sont en ligne. Tu n'as rien à faire."]
      : until ? ["orange", "robot", "Automatique, pour l'instant", `Tes vidéos partent toutes seules, avec leur légende, jusqu'au ${fmtKeyMedium(paris(until).key)} à ${fmtTime(until)}. Pour que ça continue après, donne la clé au bot (onglet Publier).`]
      : ["orange", "send", "Tu publies depuis ton téléphone", "Le bot prépare les vidéos et leur légende. Pour qu'elles partent toutes seules, termine tes étapes dans l'onglet Publier."];
    $("#mode-card").replaceChildren(
      h("div", { class: `mode-ico tone-${tone}` }, icon(ico)),
      h("div", null,
        h("p", { class: "eyebrow" }, "Mode de publication"),
        h("h2", null, title),
        h("p", null, text),
        updated ? h("p", { class: "sub" }, `Infos du bot ${ago(updated)}`) : h("p", { class: "sub" }, "Les infos du bot ne sont pas encore disponibles.")));
  }

  function tiles() {
    const bot = data.bot, items = data.queue?.items || [];
    const ready = bot?.reserve.ready, perDay = data.queue?.times.length || 4;
    const posted = bot?.totals.posted, failed = bot?.totals.failed;
    const waiting = items.filter(c => c.state === "ready").length, given = items.filter(c => c.state === "ready" && c.auto).length;
    const aside = bot?.aside;
    if (!changed("tiles", [ready, bot?.reserve, aside, bot?.totals, waiting, given])) return;
    const tile = (label, value, note) => h("div", { class: "tile" }, h("span", { class: "k" }, label), h("strong", { class: "v" }, value), note ? h("span", { class: "s" }, note) : null);
    const out = [];
    if (data.queue) out.push(tile("Dans la file", fmt(waiting), waiting ? `≈ ${fmt(Math.ceil(waiting / perDay))} jour(s) de posts` : null));
    if (given) out.push(tile("Déjà programmées", fmt(given), "partent même si le bot s'arrête"));
    if (aside) out.push(tile("Liste d'attente", fmt(aside.total - aside.posted),
      aside.held ? `${fmt(aside.held)} attendent ton accord` : `passent en premier · ${fmt(aside.posted)} déjà publiée(s)${aside.apart ? ` · ${fmt(aside.apart)} de côté (mèmes doublés)` : ""}`));
    out.push(tile("Réserve prête", fmt(ready), ready != null ? `≈ ${fmt(Math.floor(ready / perDay))} jour(s) à ${perDay} par jour` : null));
    out.push(tile("Pour plus tard", fmt(bot?.reserve.later), "clips gardés de côté"));
    out.push(tile("Créateurs", fmt(bot?.reserve.creators), "dans la réserve"));
    out.push(tile("Publiés (30 j)", fmt(posted), null));
    out.push(tile("Échecs (30 j)", fmt(failed), posted != null && failed != null && posted + failed ? `${Math.round(posted / (posted + failed) * 100)} % de réussite` : null));
    $("#bot-tiles").replaceChildren(...out);
  }

  const postRow = ({ state, time, title, creator, link, detail }) => h("li", { class: `post tone-edge-${STATES[state].tone}` },
    h("div", { class: "post-top" }, time ? h("b", null, time) : null, statusPill(state, false)),
    h("p", { class: "post-title" }, titleOf({ title })),
    creator ? h("p", { class: "clip-meta" }, "Crédit : @" + creator.replace(/^@/, "")) : null,
    detail ? h("p", { class: "clip-meta" }, detail) : null,
    link ? h("a", { href: link, target: "_blank", rel: "noopener" }, "Voir le post") : null);

  function live() {
    const now = new Date(), today = paris(now).key;
    const slots = reportedSlots(today, data.live);
    if (changed("live", [today, slots.map(s => [s.key, s.state, s.title, s.detail])])) {
      $("#live-list").replaceChildren(...slots.map(s => postRow(isBotAlert(s) ? { ...s, state: "alert" } : { ...s, time: fmtTime(s.at), detail: s.state === "sent" ? "" : s.detail })));
      if (!slots.length) $("#live-list").replaceChildren(h("li", { class: "empty" }, "Le bot n'a rien signalé aujourd'hui."));
    }
    liveStatus(now);
  }

  function liveStatus(now = new Date()) {
    const el = $("#live-status");
    const parts = [];
    if (data.live?.updated) parts.push(`Mis à jour par le bot ${ago(data.live.updated, now)}`);
    if (data.liveError) parts.push(data.liveError);
    else if (data.liveNextAt > Date.now()) parts.push(`prochaine lecture dans ${Math.ceil((data.liveNextAt - Date.now()) / 1000)} s`);
    el.textContent = parts.join(" · ") || "Lecture du statut…";
  }

  function recent() {
    const list = data.bot?.recent || [];
    if (!changed("recent", [list.map(r => [+r.at, r.state, r.title]), paris(new Date()).key])) return;
    const map = { published: "posted", scheduled: "scheduled", failed: "failed" };
    $("#recent").replaceChildren(...list.slice(0, 8).map(r => postRow({ state: map[r.state], time: whenText(r.at), title: r.title, creator: r.creator, link: r.link, detail: r.error })));
    if (!list.length) $("#recent").replaceChildren(h("li", { class: "empty" }, "Aucune publication pour l'instant."));
  }

  function past() {
    const today = paris(new Date()).key;
    const days = new Map();
    for (const e of [...(data.live?.slots || [])].reverse()) {
      const k = paris(e.at).key;
      if (k >= today) continue;
      (days.get(k) || days.set(k, []).get(k)).push(e);
    }
    if (!changed("past", [...days].map(([k, l]) => [k, l.map(e => e.state)]))) return;
    const box = $("#past-list");
    box.replaceChildren(...[...days].slice(0, 7).map(([, list]) => h("section", { class: "day" },
      h("h3", null, upperFirst(fmtDayLong(list[0].at))),
      h("ul", { class: "list" }, list.reverse().map(e => {
        const state = liveState(e);
        if (isBotAlert(e)) return postRow({ ...e, state: "alert" });
        return postRow({ state: state === "unknown" ? "unknown" : state, time: fmtTime(e.at), title: e.title, creator: e.creator, link: e.link, detail: state === "sent" ? "" : e.detail });
      })))));
    if (!days.size) box.replaceChildren(h("p", { class: "empty" }, "Rien à afficher."));
  }

  /* ---------- this device ---------- */
  function device() {
    const info = native.info, app = data.app;
    const permission = notify.supported() ? Notification.permission : "unsupported";
    const standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
    if (!changed("device", [native.available, info && [info.version, info.notifications, info.tiktok, info.updates, info.update], autoMode(), app, permission, notify.enabled(), install.available, standalone])) return;
    const card = (title, ...body) => h("div", { class: "device-item" }, h("h3", null, title), body);
    const btn = (label, iconName, onclick, cls = "") => h("button", { type: "button", class: `btn ${cls}`, onclick }, icon(iconName), label);
    const items = [];
    if (native.available) {
      const outdated = app?.version && app.url && (info?.version ?? 0) < app.version;
      const byHand = outdated && info?.updates === undefined;            // the versions that cannot update themselves
      items.push(card("Application Android", h("p", null, info?.version ? `Version ${info.version} installée.` : "Application installée.",
        info?.updates ? outdated ? " La nouvelle version s'installe toute seule." : " Elle se met à jour toute seule."
          : outdated ? " Une version plus récente est disponible." : ""),
        byHand ? h("a", { class: "btn primary", href: app.url }, icon("download"), "Mettre à jour") : null,
        info?.updates === false ? btn("Autoriser les mises à jour", "refresh", () => native.call("allowUpdates"), "primary") : null,
        info?.update ? btn("Installer la mise à jour", "download", () => native.call("update"), "primary") : null,
        native.has("sync") ? btn("Synchroniser", "refresh", () => { native.call("sync"); toast("Synchronisation lancée."); }) : null));
      items.push(card("Notifications du téléphone",
        h("p", null, info?.notifications === false ? "Désactivées : active-les pour savoir quand une vidéo est en ligne."
          : autoMode() ? "Activées : tu es prévenu quand une vidéo est en ligne, ou si elle est refusée."
          : "Activées : un rappel à chaque créneau, avec la vidéo prête à publier."),
        info?.notifications === false ? btn("Activer", "bell", () => native.call("askNotifications"), "primary") : null,
        native.has("test") ? btn("Envoyer un test", "bell", () => native.call("test")) : null));
    } else {
      let body;
      if (permission === "unsupported") body = [h("p", null, native.inWebView
        ? "Cette version de l'application ne sait pas notifier : installe la nouvelle version, ou ouvre la page dans Chrome."
        : "Ce navigateur ne gère pas les notifications.")];
      else if (permission === "denied") body = [h("p", null, "Notifications bloquées : autorise-les dans les réglages du site, dans ton navigateur.")];
      else if (notify.enabled()) body = [h("p", null, "Activées : à chaque créneau, et quand une publication est confirmée ou manquée, tant que la page reste ouverte."),
        btn("Tester", "bell", () => notify.show("Astra posts", "Les notifications fonctionnent.", "test")),
        btn("Désactiver", "close", () => { notify.disable(); sig.device = ""; device(); })];
      else body = [h("p", null, "Un rappel à chaque créneau et une alerte quand une publication est confirmée ou manquée (page ouverte)."),
        btn("Activer les notifications", "bell", async () => {
          const p = await notify.enable();
          if (p === "granted") toast("Notifications activées.");
          sig.device = ""; device();
        }, "primary")];
      items.push(card("Notifications", body));
      if (!standalone) {
        const ios = /iphone|ipad|ipod/i.test(navigator.userAgent);
        items.push(card("Installer l'application",
          install.available ? h("p", null, "Ajoute-la à ton écran d'accueil ou à ton ordinateur : elle s'ouvre seule et marche hors connexion.")
            : h("p", null, ios ? "Sur iPhone : bouton Partager, puis « Sur l'écran d'accueil »."
              : native.inWebView ? "Tu es déjà dans l'application Android."
              : "Sur ordinateur ou Android avec Chrome : menu du navigateur, puis « Installer l'application »."),
          install.available ? btn("Installer", "download", () => install.prompt(), "primary") : null));
      }
    }
    $("#device").replaceChildren(...items);
  }

  function legend() {
    const keys = ["pending", "confirming", "posted", "retrying", "failed"];
    if (changed("legend", keys)) $("#legend-bot").replaceChildren(...legendItems(keys));
  }

  function render() {
    modeCard();
    tube.render();
    tiles();
    live();
    recent();
    past();
    device();
    legend();
  }
  return { render, tick: liveStatus };
}
