// First screen: the publishing queue. Next video on top with its countdown and the big
// "publish" button, today's orbit, the week, then every video by day.
import { h, $, paris, addDays, daysBetween, keyDate, parisDate, fmtTime, fmtDayLong, fmtKeyLong, fmtKeyMedium, upperFirst, ago, fmt, compact, countUp, store, toast } from "./util.js";
import { icon } from "./icons.js";
import { data, refreshNow, accountReading } from "./data.js";
import { native } from "./native.js";
import { clipList, findClip, heroClip, actionable, publish, confirmPublished, notYet, setSkip, phoneMode } from "./clips.js";
import { STATES, CLIP_STATE, queueSlots, daySlots, nextPost, isBotAlert } from "./slots.js";
import { createOrbit } from "./orbit.js";
import { openClip } from "./sheet.js";
import { statusPill, legendItems, whenText, countdownText, titleOf, clipMeta, thumbnail, captionEditor, clipActions, fileState, stepsBar, inApp } from "./ui.js";
import * as notify from "./notify.js";

const DEFAULT_TIMES = ["13:00", "16:00", "22:00"];
const SEEN_DELAY = 2 * 3600_000;          // time the bot needs to see a post on the profile
const toneOf = c => STATES[CLIP_STATE[c.status]].tone;
const weekdayShort = new Intl.DateTimeFormat("fr-FR", { timeZone: "UTC", weekday: "short" });

export function createPublish() {
  const hero = $("#hero"), dock = $("#dock"), week = $("#week"), agenda = $("#agenda"), banners = $("#banners");
  const orbit = createOrbit($("#orbit"), { onSelect: pickSlot });
  const detail = $("#orbit-detail");
  let heroKey = null, parts = null, editor = null, target = null, slots = [], selected = null;
  const sig = { dock: "", agenda: "", week: "", orbit: "", banners: "", legend: "", challenge: "", account: "" };

  $("#refresh").addEventListener("click", () => {
    native.call("sync");
    const wait = refreshNow();
    toast(wait ? `File actualisée. Statut en direct dans ${wait} s.` : "Actualisé.");
  });

  /* ---------- the challenge (top) and the account figures (orbit card) ---------- */
  let shownAccount = null, ageNode = null;
  function renderChallenge(now) {
    const box = $("#challenge"), goal = phoneMode() ? data.queue?.goal : null;
    box.hidden = !goal;
    if (!goal) return;
    const total = goal.days * goal.perDay, today = paris(now).key;
    const times = data.queue.times.length ? data.queue.times : DEFAULT_TIMES;
    let day = 0, expected = 0, note, tone = "grey", iconName = "calendar";
    if (!goal.start) note = "Commence à ta première publication";
    else if (today < goal.start) note = `Commence le ${fmtKeyMedium(goal.start)}`;
    else {
      day = Math.min(goal.days, daysBetween(goal.start, today) + 1);
      const [y, m, d] = today.split("-").map(Number);
      const passed = times.filter(t => { const [hh, mm] = t.split(":").map(Number); return now - parisDate(y, m, d, hh, mm) > SEEN_DELAY; }).length;
      const over = daysBetween(goal.start, today) >= goal.days;
      expected = over ? total : Math.min(total, (day - 1) * goal.perDay + Math.min(goal.perDay, passed));
      const late = expected - goal.done;
      if (goal.done >= total) [note, tone, iconName] = ["Défi réussi", "green", "check"];
      else if (over) [note, tone, iconName] = [`Terminé, il manque ${fmt(total - goal.done)}`, "grey", "info"];
      else if (late > 0) [note, tone, iconName] = [`En retard de ${fmt(late)} post${late > 1 ? "s" : ""}`, "orange", "alert"];
      else [note, tone, iconName] = [late < 0 ? `En avance de ${fmt(-late)}` : "Dans les temps", "green", "check"];
    }
    const key = JSON.stringify([goal, day, note, expected]);
    if (key === sig.challenge) return;
    sig.challenge = key;
    const share = v => `${Math.min(100, (v / total) * 100).toFixed(2)}%`;
    box.replaceChildren(
      h("div", { class: "challenge-top" },
        h("p", { class: "eyebrow" }, `Défi ${goal.perDay} posts par jour`),
        h("span", { class: `pill tone-${tone}` }, icon(iconName), h("span", null, note))),
      h("p", { class: "challenge-count" },
        h("strong", null, day ? `Jour ${day}` : "Jour 0"), h("span", null, ` / ${goal.days}`),
        h("strong", { class: "posts" }, fmt(goal.done)), h("span", null, ` / ${fmt(total)} posts`)),
      h("div", { class: "meter", role: "progressbar", "aria-label": "Posts réalisés", "aria-valuemin": "0", "aria-valuemax": String(total), "aria-valuenow": String(goal.done) },
        h("i", { style: { width: share(goal.done) } }),
        day ? h("b", { style: { left: share(expected) }, title: `Attendu à ce jour : ${fmt(expected)}` }) : null));
  }

  function renderAccountStrip() {
    const strip = $("#account-strip"), r = accountReading();
    strip.hidden = !r || (r.followers == null && r.likes == null && r.videos == null);
    if (strip.hidden) return;
    const values = [r.followers, r.likes, r.videos];
    const key = JSON.stringify([values, r.by]);
    if (key !== sig.account) {
      sig.account = key;
      const parts = [["abonnés", r.followers], ["likes", r.likes], ["vidéos", r.videos]].map(([label, value], i) => {
        const n = h("strong"), before = shownAccount?.[i];
        countUp(n, value, compact, 900, before ?? 0);
        const d = before != null && value != null ? value - before : 0;
        return h("span", { class: "figure" }, n, " " + label, d ? h("b", { class: `delta ${d > 0 ? "up" : "down"}`, "aria-hidden": "true" }, (d > 0 ? "+" : "") + fmt(d)) : null);
      });
      shownAccount = values;
      ageNode = h("span", { class: "age" });
      strip.replaceChildren(icon("chart"), h("span", { class: "figures" }, parts), ageNode);
    }
    const age = r.at ? `${r.by === "phone" ? "lu sur ton téléphone" : "relevé"} ${ago(r.at)}` : "";
    if (ageNode.textContent !== age) ageNode.textContent = age;
  }

  /* ---------- banners ---------- */
  function renderBanners(now) {
    const list = [], info = native.info, app = data.app;
    const banner = (key, tone, iconName, text, ...actions) => list.push({ key, node: h("div", { class: `banner tone-${tone}` }, icon(iconName), h("p", null, text), h("div", { class: "banner-actions" }, actions)) });
    if ((native.available || native.inWebView) && app?.version && app.url && (info?.version ?? 0) < app.version)
      banner("update", "blue", "download", native.available ? "Nouvelle version de l'application"
        : "Nouvelle application, avec les rappels à l'heure. Télécharge-la, désinstalle celle-ci, puis ouvre le fichier téléchargé.",
        h("a", { class: "btn small primary", href: app.url }, "Télécharger"));
    if (info && info.notifications === false)
      banner("notif", "orange", "bell", "Les notifications de l'application sont désactivées : tu ne seras pas prévenu aux créneaux.",
        h("button", { type: "button", class: "btn", onclick: () => native.call("askNotifications") }, "Activer"));
    if (info && info.tiktok === false)
      banner("tiktok", "red", "alert", "TikTok n'est pas installé sur ce téléphone.");
    if (!native.available && notify.supported() && Notification.permission === "default" && !store.get("astra.noNotifBanner"))
      banner("web-notif", "blue", "bell", "Sois prévenu à chaque créneau de publication.",
        h("button", { type: "button", class: "btn primary", onclick: async () => { await notify.enable(); sig.banners = ""; render(); } }, "Activer les notifications"),
        h("button", { type: "button", class: "linkbtn", onclick: () => { store.set("astra.noNotifBanner", true); sig.banners = ""; render(); } }, "Plus tard"));
    if (!phoneMode())
      banner("auto", "green", "robot", "Publication automatique activée : le bot publie tout seul, en public. Rien à faire ici.");
    const alert = (data.live?.slots || []).find(e => isBotAlert(e) && paris(e.at).key === paris(now).key);
    if (alert)
      banner("bot " + alert.detail, "orange", "alert", [alert.title, alert.detail].filter(Boolean).join(" : "));
    const updated = data.queue?.updated;
    if (phoneMode() && updated && now - updated > 30 * 3600_000)
      banner("stale", "orange", "alert", `Dernière mise à jour de la file ${ago(updated, now)}. Le bot a peut-être un problème.`);
    const key = list.map(b => b.key).join() + (app?.version ?? "");
    if (key !== sig.banners) { sig.banners = key; banners.replaceChildren(...list.map(b => b.node)); }
    banners.hidden = !list.length;
  }

  /* ---------- hero ---------- */
  function placeholder(title, text, iconName = "queue") {
    const key = "empty:" + title + text;
    if (heroKey === key) return;
    editor?.flush();
    heroKey = key; parts = null; editor = null; target = null;
    hero.className = "card hero empty-hero";
    hero.replaceChildren(h("div", { class: "empty-state" }, icon(iconName, "big-ico"), h("h2", { id: "hero-title" }, title), h("p", null, text)));
    renderDock(null);
  }

  function countdownBox() {
    return h("div", { class: "countdown" }, h("span", { class: "countdown-label" }), h("strong", { class: "countdown-digits" }));
  }

  function buildHero(clip) {
    editor?.flush();
    heroKey = clip.id;
    editor = captionEditor(() => findClip(heroKey), "hero-caption");
    parts = {
      pill: h("div"), when: h("span", { class: "when" }), countdown: countdownBox(),
      title: h("h2", { id: "hero-title" }), meta: h("p", { class: "meta" }), file: h("div"), actions: h("div"), sig: "",
    };
    hero.replaceChildren(
      h("div", { class: "hero-head" }, h("div", null, h("p", { class: "eyebrow" }, "Prochaine vidéo"), parts.pill), parts.when),
      parts.countdown,
      h("div", { class: "hero-body" },
        thumbnail(clip, "hero-thumb", () => openClip(heroKey)),
        h("div", { class: "hero-info" }, parts.title, parts.meta, parts.file)),
      editor.node,
      parts.actions);
  }

  function updateHero(clip, now) {
    editor.update(clip);
    target = clip;
    const next = JSON.stringify([clip.status, clip.file, clip.progress, clip.title, +clip.at, clip.creator, paris(now).key]);
    if (next !== parts.sig) {
      parts.sig = next;
      hero.className = `card hero tone-edge-${toneOf(clip)}`;
      parts.pill.replaceChildren(statusPill(CLIP_STATE[clip.status]));
      parts.when.textContent = whenText(clip.at, now);
      parts.title.textContent = titleOf(clip);
      parts.meta.textContent = clipMeta(clip);
      parts.file.replaceChildren(fileState(clip) || "");
      parts.actions.replaceChildren(clipActions(clip, editor.value));
    }
    tickHero(now);
    renderDock(clip);
  }

  function tickHero(now) {
    if (!parts || !target) return;
    const [label, digits] = parts.countdown.children;
    const ms = target.at - now;
    let l, d;
    if (target.status === "scheduled") { l = "Créneau dans"; d = countdownText(ms); }
    else if (target.status === "due") { l = `Prévu à ${fmtTime(target.at)}`; d = "Maintenant"; }
    else if (target.status === "missed") { l = `Prévu ${whenText(target.at, now).toLowerCase()}`; d = "À publier"; }
    else if (target.status === "handed") { l = "Tu as ouvert TikTok"; d = "C'est publié ?"; }
    else if (target.status === "auto") { l = "Publication automatique dans"; d = countdownText(ms); }
    else { l = "Le bot regarde ton profil"; d = "Vérification"; }
    if (label.textContent !== l) label.textContent = l;
    if (digits.textContent !== d) digits.textContent = d;
    parts.countdown.classList.toggle("urgent", target.status === "due" || target.status === "missed");
  }

  /* Buffer mode: the bot publishes by itself, just show what comes next */
  function autoHero(now) {
    const next = nextPost(now, data.bot);
    if (!next) return placeholder("Publication automatique", "Le bot publie tout seul. Aucun créneau à venir pour l'instant.", "robot");
    const key = "auto:" + next.at.getTime() + next.title;
    if (heroKey !== key) {
      editor?.flush();
      heroKey = key; editor = null;
      parts = { countdown: countdownBox() };
      hero.className = "card hero tone-edge-orange";
      hero.replaceChildren(
        h("div", { class: "hero-head" }, h("div", null, h("p", { class: "eyebrow" }, "Prochain post automatique"), statusPill("scheduled")), h("span", { class: "when" }, whenText(next.at, now))),
        parts.countdown,
        h("h2", { id: "hero-title" }, next.title ? titleOf(next) : "Vidéo choisie par le bot au moment du post"),
        h("p", { class: "meta" }, next.creator ? "@" + next.creator : ""));
      renderDock(null);
    }
    target = { at: next.at, status: "auto" };
    tickHero(now);
  }

  function renderHero(list, now) {
    if (!phoneMode()) return autoHero(now);
    if (data.queue === undefined) return placeholder("Chargement de la file…", "");
    if (!data.queue) return placeholder("La file n'est pas encore là", "Dès que le bot l'a préparée, les vidéos à publier apparaissent ici.");
    if (!list.length) return placeholder("La file est vide", "Le bot ajoute les prochaines vidéos automatiquement.");
    const clip = heroClip(list, now);
    if (!clip) return placeholder("Tout est fait ✓", "Aucune vidéo à publier pour l'instant.", "check");
    if (heroKey !== clip.id) buildHero(clip);
    updateHero(clip, now);
  }

  /* the big button, always under the thumb on a phone */
  function renderDock(clip) {
    const key = clip ? clip.id + clip.status : "";
    dock.hidden = !clip || !(actionable(clip) || clip.status === "checking");
    if (key === sig.dock) return;
    sig.dock = key;
    dock.replaceChildren();
    if (!clip) return;
    const id = clip.id;
    if (clip.status === "handed") {
      dock.append(h("div", { class: "confirm" },
        h("strong", null, "C'est publié ?"),
        h("button", { type: "button", class: "btn yes big", onclick: () => confirmPublished(findClip(id)) }, icon("check"), "Oui"),
        h("button", { type: "button", class: "btn big", onclick: () => notYet(findClip(id)) }, "Pas encore")));
    } else if (actionable(clip)) {
      dock.append(h("button", { type: "button", class: "btn primary big publish", onclick: () => publish(findClip(id), editor?.value()) },
        icon("send"), "Publier sur TikTok"));
    } else if (clip.status === "checking") {
      dock.append(h("p", { class: "dock-note" }, statusPill("checking")));
    }
  }

  /* ---------- orbit ---------- */
  function renderOrbit(list, now) {
    const today = paris(now).key;
    slots = phoneMode()
      ? (data.queue ? queueSlots(today, { clips: list, times: data.queue.times.length ? data.queue.times : DEFAULT_TIMES, live: data.live, now }) : [])
      : daySlots(today, { bot: data.bot, live: data.live, now });
    slots = slots.filter(s => !isBotAlert(s));
    const key = JSON.stringify(slots.map(s => [s.key, +s.at, s.state, s.title])) + selected;
    if (key !== sig.orbit) { sig.orbit = key; orbit.update(slots); }
    $("#today-label").textContent = fmtDayLong(now);
    const done = slots.filter(s => s.state === "posted" || s.state === "seen").length, total = slots.filter(s => s.state !== "empty" && s.state !== "unknown").length;
    $("#today-count").textContent = total ? `${done} sur ${total} ${total > 1 ? "publiées" : "publiée"}` : "Aucune vidéo prévue aujourd'hui";
  }

  function pickSlot(key) {
    const slot = slots.find(s => s.key === key);
    if (slot?.id) return openClip(slot.id);
    selected = slot ? key : null;
    orbit.select(selected);
    detail.hidden = !slot;
    if (!slot) return;
    detail.replaceChildren(
      h("div", null, h("b", null, fmtTime(slot.at)), " ", statusPill(slot.state)),
      h("p", null, slot.title ? titleOf(slot) : slot.detail || "Aucune information pour ce créneau."),
      slot.link ? h("a", { href: slot.link, target: "_blank", rel: "noopener" }, "Voir le post") : "",
      h("button", { type: "button", class: "btn ghost icon-only", "aria-label": "Fermer", onclick: () => pickSlot(null) }, icon("close")));
  }

  /* ---------- week calendar ---------- */
  function renderWeek(list, now) {
    const card = $("#week-card");
    card.hidden = !phoneMode() || !data.queue;
    if (card.hidden) return;
    const times = data.queue.times.length ? data.queue.times : DEFAULT_TIMES;
    const today = paris(now).key, days = [0, 1, 2, 3, 4, 5, 6].map(i => addDays(today, i));
    const at = (day, time) => { const [y, m, d] = day.split("-").map(Number), [hh, mm] = time.split(":").map(Number); return parisDate(y, m, d, hh, mm); };
    const cells = days.map(day => times.map(t => list.find(c => Math.abs(c.at - at(day, t)) < 30 * 60_000) || null));
    card.hidden = !cells.some(d => d.some(Boolean));      // nothing planned yet: no empty grid
    const key = today + JSON.stringify(cells.map(d => d.map(c => c && [c.id, c.status])));
    if (key === sig.week) return;
    sig.week = key;
    const grid = h("div", { class: "week-grid" });
    grid.append(h("span"));
    days.forEach((day, i) => grid.append(h("span", { class: "week-day" + (i ? "" : " today") }, weekdayShort.format(keyDate(day)), h("b", null, String(Number(day.slice(8)))))));
    times.forEach((time, row) => {
      grid.append(h("span", { class: "week-time" }, time));
      days.forEach((day, i) => {
        const clip = cells[i][row];
        if (!clip) return grid.append(h("span", { class: "week-cell none", role: "img", "aria-label": `${fmtKeyLong(day)} ${time} : aucune vidéo` }));
        const st = STATES[CLIP_STATE[clip.status]];
        grid.append(h("button", {
          type: "button", class: `week-cell tone-${st.tone}${st.blink ? " blinking" : ""}`, dataset: { focus: "week-" + clip.id },
          "aria-label": `${fmtKeyLong(day)} ${time} : ${st.label}, ${titleOf(clip)}`, title: `${st.label} : ${titleOf(clip)}`,
          onclick: () => openClip(clip.id),
        }, icon(st.icon)));
      });
    });
    keepFocus(week, () => week.replaceChildren(grid));
  }

  /* ---------- every video, by day ---------- */
  function rowAction(clip) {
    const id = clip.id;
    if (clip.status === "handed") return [
      h("button", { type: "button", class: "btn yes small", onclick: () => confirmPublished(findClip(id)) }, "Oui"),
      h("button", { type: "button", class: "btn small", onclick: () => notYet(findClip(id)) }, "Non"),
    ];
    if (actionable(clip)) return h("button", { type: "button", class: "btn small publish", dataset: { focus: "pub-" + id }, onclick: () => publish(findClip(id)) }, icon("send"), "Publier");
    if (clip.status === "published" && clip.link) return h("a", { class: "btn small", href: clip.link, target: "_blank", rel: "noopener" }, icon("external"), "Voir");
    if (clip.status === "skipped") return h("button", { type: "button", class: "btn small", onclick: () => setSkip(findClip(id), false) }, "Remettre");
    if (clip.status === "checking") return h("button", { type: "button", class: "btn small", onclick: () => notYet(findClip(id)) }, "Annuler");
    return null;
  }

  function row(clip) {
    return h("li", { class: `clip tone-edge-${toneOf(clip)}` },
      thumbnail(clip, "small", () => openClip(clip.id)),
      h("button", { type: "button", class: "clip-main", dataset: { focus: "open-" + clip.id }, onclick: () => openClip(clip.id) },
        h("span", { class: "clip-top" }, h("b", null, fmtTime(clip.at)), statusPill(CLIP_STATE[clip.status], clip.status === "seen")),
        h("span", { class: "clip-title" }, titleOf(clip)),
        h("span", { class: "clip-meta" }, clipMeta(clip))),
      h("div", { class: "clip-act" }, rowAction(clip)),
      !inApp() && ["scheduled", "due", "missed"].includes(clip.status)
        ? stepsBar(clip, () => findClip(clip.id)?.text ?? clip.text, "row-steps") : null);
  }

  const group = (title, clips, extra = "") => h("section", { class: "day " + extra },
    h("h3", null, title, h("span", null, String(clips.length))), h("ul", { class: "clips" }, clips.map(row)));

  function renderAgenda(list, now) {
    if (!phoneMode()) return autoAgenda(now);
    const today = paris(now).key;
    const key = today + JSON.stringify(list.map(c => [c.id, c.status, c.title, +c.at, c.thumb]));
    if (key === sig.agenda) return;
    sig.agenda = key;
    const late = list.filter(c => paris(c.at).key < today && ["due", "missed", "handed"].includes(c.status));
    const days = new Map();
    for (const c of list) {
      const k = paris(c.at).key;
      if (k >= today) (days.get(k) || days.set(k, []).get(k)).push(c);
    }
    const past = list.filter(c => paris(c.at).key < today && !late.includes(c)).reverse();
    const dayName = k => (k === today ? "Aujourd'hui" : k === addDays(today, 1) ? "Demain" : upperFirst(fmtKeyLong(k).replace(/ \d{4}$/, "")));
    const all = [...days];
    const nodes = [];
    if (late.length) nodes.push(group("En retard", late, "late"));
    nodes.push(...all.slice(0, 4).map(([k, c]) => group(dayName(k), c)));
    const rest = all.slice(4);
    const openState = new Set([...agenda.querySelectorAll("details[open]")].map(d => d.dataset.name));
    const fold = (name, title, content) => h("details", { class: "fold", dataset: { name }, open: openState.has(name) }, h("summary", null, title), content);
    if (rest.length) nodes.push(fold("later", `Plus tard (${rest.reduce((n, [, c]) => n + c.length, 0)} vidéos)`, rest.map(([k, c]) => group(dayName(k), c))));
    if (past.length) nodes.push(fold("past", `Déjà passées (${past.length})`, h("ul", { class: "clips" }, past.slice(0, 40).map(row))));
    keepFocus(agenda, () => agenda.replaceChildren(...nodes));
  }

  function autoAgenda(now) {
    const items = (data.bot?.queue || []).filter(q => q.at > now);
    const key = "auto" + JSON.stringify(items.map(q => [+q.at, q.title]));
    if (key === sig.agenda) return;
    sig.agenda = key;
    agenda.replaceChildren(items.length ? h("section", { class: "day" }, h("h3", null, "File du bot"), h("ul", { class: "clips" }, items.map(q =>
      h("li", { class: "clip tone-edge-orange auto" }, h("div", { class: "clip-main" },
        h("span", { class: "clip-top" }, h("b", null, whenText(q.at, now)), statusPill("scheduled", false)),
        h("span", { class: "clip-title" }, titleOf(q)),
        h("span", { class: "clip-meta" }, q.creator ? "@" + q.creator : "")))))) : h("p", { class: "empty" }, "La file du bot est vide."));
  }

  function keepFocus(box, redraw) {
    const key = box.contains(document.activeElement) ? document.activeElement.dataset.focus : null;
    redraw();
    if (key) box.querySelector(`[data-focus="${key}"]`)?.focus({ preventScroll: true });
  }

  function legend() {
    const keys = phoneMode() ? ["scheduled", "due", "handed", "checking", "posted", ...(native.available ? ["seen"] : []), "missed", "skipped"]
      : ["pending", "working", "confirming", "posted", "retrying", "failed"];
    if (keys.join() !== sig.legend) { sig.legend = keys.join(); $("#legend-publier").replaceChildren(...legendItems(keys)); }
  }

  function render() {
    const now = new Date();
    const list = phoneMode() ? clipList(now) : [];
    renderBanners(now);
    renderChallenge(now);
    renderAccountStrip();
    renderHero(list, now);
    renderOrbit(list, now);
    renderWeek(list, now);
    renderAgenda(list, now);
    legend();
  }

  function tick(now) {
    // the slot time just passed: statuses change
    if (target && target.status === "scheduled" && target.at <= now) return render();
    if (target && target.status === "auto" && target.at <= now) return render();
    tickHero(now);
    renderAccountStrip();
  }

  return {
    render, tick,
    setActive(value) { orbit.setActive(value); if (value) render(); },
  };
}
