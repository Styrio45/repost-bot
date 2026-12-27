// Pieces shared by the screens: status pills, legend, thumbnails, caption editor, action buttons.
import { h, paris, addDays, fmtTime, fmtDayShort, fmt1, cleanTitle } from "./util.js";
import { icon } from "./icons.js";
import { STATES } from "./slots.js";
import { native } from "./native.js";
import { setCaption, copy, confirmPublished, setSkip, later, saveVideo, openedTikTok, findClip, actionable, UPLOAD_URL } from "./clips.js";
import { enabled as webNotifications } from "./notify.js";

export const titleOf = c => cleanTitle(c.title) || "Clip sans titre";

export function statusPill(state, long = true) {
  const st = STATES[state] || STATES.unknown;
  return h("span", { class: `pill tone-${st.tone}${st.blink ? " blinking" : ""}` }, icon(st.icon), h("span", null, long ? st.label : st.short));
}

export function legendItems(keys) {
  return keys.map(k => h("li", null, statusPill(k)));
}

export function whenText(date, now = new Date()) {
  const day = paris(date).key, today = paris(now).key;
  const label = day === today ? "Aujourd'hui" : day === addDays(today, 1) ? "Demain" : day === addDays(today, -1) ? "Hier" : fmtDayShort(date);
  return `${label} · ${fmtTime(date)}`;
}

export function countdownText(ms) {
  const s = Math.max(0, Math.round(ms / 1000));
  const d = Math.floor(s / 86400), hh = Math.floor((s % 86400) / 3600), mm = Math.floor((s % 3600) / 60), ss = s % 60;
  const two = n => String(n).padStart(2, "0");
  return d ? `${d} j ${two(hh)} h ${two(mm)}` : `${two(hh)}:${two(mm)}:${two(ss)}`;
}

export function sizeText(bytes) {
  if (!bytes) return "";
  return bytes >= 1e6 ? `${fmt1(bytes / 1e6)} Mo` : `${Math.round(bytes / 1e3)} Ko`;
}
export const durationText = s => {
  const t = Math.round(s || 0);
  return !t ? "" : t < 60 ? `${t} s` : `${Math.floor(t / 60)} min ${String(t % 60).padStart(2, "0")}`;
};
export const clipMeta = c => [c.creator && "@" + c.creator.replace(/^@/, ""), durationText(c.duration), sizeText(c.bytes)].filter(Boolean).join(" · ");

export function thumbnail(clip, cls, onOpen) {
  const box = h("button", { type: "button", class: `thumb ${cls}`, "aria-label": `Voir la vidéo : ${titleOf(clip)}`, onclick: onOpen });
  if (clip.thumb) {
    const img = h("img", { src: clip.thumb, alt: "", loading: "lazy", decoding: "async", referrerpolicy: "no-referrer" });
    img.addEventListener("error", () => img.remove());
    box.append(img);
  }
  box.append(h("span", { class: "thumb-play" }, icon("play")));
  if (clip.duration) box.append(h("span", { class: "thumb-time" }, durationText(clip.duration)));
  return box;
}

/** A caption field that saves itself (on the phone app, or in this browser). Read only once
 *  the clip is out of your hands. */
export function captionEditor(getClip, id) {
  const label = h("label", { for: id, class: "field-label" });
  const area = h("textarea", { class: "caption", id, rows: "5" });
  const count = h("span", { class: "count" });
  const reset = h("button", { type: "button", class: "linkbtn" }, "Rétablir l'originale");
  let timer = 0;
  const flush = () => {
    clearTimeout(timer);
    timer = 0;
    const clip = getClip();
    if (clip && !area.readOnly) setCaption(clip, area.value);
  };
  const sync = () => {
    const clip = getClip();
    reset.hidden = !clip || area.readOnly || area.value === clip.caption;
    count.textContent = `${area.value.length} / 2200 caractères`;
    count.classList.toggle("over", area.value.length > 2200);
  };
  area.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(flush, 500); sync(); });
  area.addEventListener("blur", flush);
  addEventListener("pagehide", flush);
  reset.addEventListener("click", () => { const clip = getClip(); if (!clip) return; area.value = clip.caption; setCaption(clip, clip.caption); sync(); });
  return {
    node: h("div", { class: "caption-box" },
      label, area,
      h("div", { class: "caption-foot" }, count, reset)),
    update(clip) {
      area.readOnly = !actionable(clip) && clip.status !== "skipped";
      label.textContent = area.readOnly ? "Légende" : "Légende (modifiable)";
      if (document.activeElement !== area && !timer && area.value !== clip.text) area.value = clip.text;
      sync();
    },
    value: () => area.value,
    /** Saves what you wrote. Without the last line, every window you opened (and its video) stayed in memory. */
    close() { flush(); removeEventListener("pagehide", flush); },
  };
}

function button(label, iconName, onclick, cls = "") {
  return h("button", { type: "button", class: `btn ${cls}`, onclick }, icon(iconName), h("span", null, label));
}
function linkButton(label, iconName, href, cls = "", extra = {}) {
  return h("a", { class: `btn ${cls}`, href, target: "_blank", rel: "noopener", ...extra }, icon(iconName), h("span", null, label));
}

export const inApp = () => native.has("publish") || native.has("save");

/** Browser (computer): post a clip by hand in three numbered steps. */
export function stepsBar(clip, getText, cls = "") {
  const step = (n, node) => (node.prepend(h("b", { class: "num", "aria-hidden": "true" }, String(n))), h("li", null, node));
  const plain = (label, attrs) => h("a", { class: "btn", target: "_blank", rel: "noopener", ...attrs }, h("span", null, label));
  return h("ol", { class: `steps3 ${cls}`, "aria-label": "Publier en trois étapes" },
    step(1, clip.video ? plain("Télécharger la vidéo", { href: clip.video, download: "" })
      : h("button", { type: "button", class: "btn", disabled: true }, h("span", null, "Vidéo indisponible"))),
    step(2, h("button", { type: "button", class: "btn", onclick: () => copy(findClip(clip.id) || clip, getText()) }, h("span", null, "Copier la légende"))),
    step(3, plain("Ouvrir TikTok", { href: UPLOAD_URL, onclick: () => setTimeout(() => openedTikTok(clip.id), 300) })));
}

/** The other actions of a clip (the big "publish" button is separate). */
export function clipActions(clip, getText) {
  if (clip.status === "auto" || clip.status === "sending") {
    return h("div", { class: "clip-actions" }, h("p", { class: "done-note alone" }, icon("robot"), h("span", null,
      clip.status === "auto" ? "Rien à faire : elle part à l'heure prévue, en public." : "Rien à faire : le bot regarde qu'elle est bien en ligne.")),
      clip.auto ? h("div", { class: "actions" }, linkButton("Voir dans Buffer", "external", "https://publish.buffer.com")) : null);
  }
  const isApp = inApp();
  const done = ["published", "seen", "checking"].includes(clip.status);
  const row = h("div", { class: "actions" });
  if (isApp) {
    row.append(button("Copier la légende", "copy", () => copy(clip, getText())));
    if (native.has("save")) row.append(button("Enregistrer la vidéo", "download", () => saveVideo(clip)));
    else if (clip.video) row.append(linkButton("Télécharger la vidéo", "download", clip.video, "", { download: "" }));
  }
  if (!done && clip.status !== "handed") row.append(button("C'est publié", "check", () => confirmPublished(clip)));
  if (clip.status === "skipped") row.append(button("Remettre", "refresh", () => setSkip(clip, false)));
  else if (!done) row.append(button("Passer", "skip", () => setSkip(clip, true)));
  if (!done && clip.status !== "skipped" && (native.has("later") || webNotifications())) {
    const select = h("select", { class: "btn later", "aria-label": "Me le rappeler plus tard" },
      h("option", { value: "" }, "Rappel plus tard…"),
      [[30, "dans 30 min"], [60, "dans 1 h"], [180, "dans 3 h"], [1440, "demain"]].map(([v, l]) => h("option", { value: String(v) }, l)));
    select.addEventListener("change", () => { if (select.value) later(clip, Number(select.value)); select.value = ""; });
    row.append(select);
  }
  return h("div", { class: "clip-actions" }, isApp ? null : stepsBar(clip, getText), row.childNodes.length ? row : null);
}

/** File already on the phone, or downloading (Android app only). */
export function fileState(clip) {
  if (!clip.file || clip.status === "auto" || clip.status === "sending") return null;
  if (clip.file === "yes") return h("p", { class: "file ok" }, icon("check"), "Vidéo prête sur ton téléphone");
  if (clip.file === "loading") {
    const p = Math.max(0, Math.min(100, Math.round(clip.progress ?? 0)));
    return h("div", { class: "file" }, h("span", null, `Téléchargement de la vidéo… ${p} %`),
      h("progress", { max: "100", value: String(p), "aria-label": "Téléchargement" }));
  }
  return h("p", { class: "file" }, icon("download"), "Vidéo pas encore téléchargée");
}
