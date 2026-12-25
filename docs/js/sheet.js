// One clip in a dialog: video preview, caption, actions. Android's back button closes it.
import { h, clear, fmtFullDate, fmtTime } from "./util.js";
import { icon } from "./icons.js";
import { findClip, publish, notYet, confirmPublished, actionable } from "./clips.js";
import { statusPill, whenText, titleOf, clipMeta, captionEditor, clipActions, fileState } from "./ui.js";
import { CLIP_STATE } from "./slots.js";

let dialog = null, current = null, editor = null, parts = null, signature = "";

function ensure() {
  if (dialog) return;
  dialog = h("dialog", { class: "sheet", "aria-labelledby": "sheet-title" });
  document.body.append(dialog);
  dialog.addEventListener("click", e => { if (e.target === dialog) closeClip(); });   // tap outside
  dialog.addEventListener("cancel", e => { e.preventDefault(); closeClip(); });
  dialog.addEventListener("close", release);
  addEventListener("popstate", () => { if (dialog.open && !history.state?.sheet) dialog.close(); });
}

function release() {
  editor?.flush();
  const video = dialog.querySelector("video");
  if (video) { video.pause(); video.querySelectorAll("source").forEach(x => x.remove()); video.load(); }
  clear(dialog);
  current = editor = parts = null;
  signature = "";
}

function media(clip) {
  const box = h("div", { class: "sheet-media" });
  const fallback = () => {
    box.replaceChildren(clip.thumb ? h("img", { src: clip.thumb, alt: "Aperçu de la vidéo", referrerpolicy: "no-referrer" }) : h("span", { class: "no-thumb" }, icon("play")),
      h("p", { class: "note" }, "Aperçu vidéo indisponible ici."));
  };
  if (!clip.video) { fallback(); return box; }
  const video = h("video", { controls: true, playsinline: true, preload: "none", poster: clip.thumb || null, "aria-label": "Aperçu de la vidéo" });
  const source = h("source", { src: clip.video, type: "video/mp4" });
  source.addEventListener("error", fallback);
  video.addEventListener("error", fallback);
  video.append(source);
  box.append(video);
  return box;
}

const layout = (status, clip, title, ...below) => h("div", { class: "sheet-box" },
  h("div", { class: "sheet-head" }, status,
    h("button", { type: "button", class: "btn ghost icon-only", "aria-label": "Fermer", onclick: closeClip }, icon("close"))),
  media(clip), h("h2", { id: "sheet-title" }, title), ...below);
function show() {
  if (dialog.open) return;
  dialog.showModal();
  history.pushState({ ...history.state, sheet: true }, "", location.href);
}

/** Any other video in the same dialog: `status` above it, and `below` what goes under its title. */
export function openVideo(clip, status, ...below) {
  ensure();
  if (dialog.open) release();
  dialog.append(layout(h("div", { class: "sheet-status" }, status), clip, clip.title, ...below));
  show();
}

export function openClip(id) {
  const clip = findClip(id);
  if (!clip) return;
  ensure();
  if (dialog.open) release();
  current = id;
  editor = captionEditor(() => findClip(current), "sheet-caption");
  parts = {
    status: h("div", { class: "sheet-status" }),
    info: h("div", { class: "sheet-info" }),
    file: h("div"),
    actions: h("div"),
    main: h("div", { class: "sheet-main" }),
  };
  dialog.append(layout(parts.status, clip, titleOf(clip), parts.info, parts.file, editor.node, parts.main, parts.actions));
  update(clip);
  show();
}

export function closeClip() {
  if (!dialog?.open) return;
  if (history.state?.sheet) history.back();     // popstate closes it
  else dialog.close();
}

function update(clip) {
  editor.update(clip);
  const next = JSON.stringify([clip.status, clip.file, clip.progress, clip.link, clip.at, new Date().getDate()]);
  if (next === signature) return;
  signature = next;
  parts.status.replaceChildren(statusPill(CLIP_STATE[clip.status]), h("span", { class: "when" }, whenText(clip.at)));
  parts.info.replaceChildren(
    h("p", { class: "meta" }, clipMeta(clip) || "Vidéo de la communauté"),
    clip.source ? h("p", { class: "meta" }, h("a", { href: clip.source, target: "_blank", rel: "noopener" }, "Voir la vidéo d'origine")) : "");
  parts.file.replaceChildren(fileState(clip) || "");
  parts.main.replaceChildren();
  if (clip.status === "published") {
    parts.main.append(h("p", { class: "done-note" }, icon("check"),
      `Publié${clip.publishedAt ? ` le ${fmtFullDate(clip.publishedAt)} à ${fmtTime(clip.publishedAt)}` : ""}.`,
      clip.link ? h("a", { class: "btn primary", href: clip.link, target: "_blank", rel: "noopener" }, "Voir sur TikTok") : ""));
  } else if (clip.status === "seen") {
    parts.main.append(h("p", { class: "done-note" }, icon("check"),
      "Ton téléphone a vu la vidéo sur ton profil. Le lien s'ajoutera quand le bot l'aura vue aussi."));
  } else if (clip.status === "handed") {
    parts.main.append(h("div", { class: "confirm" }, h("strong", null, "C'est publié ?"),
      h("button", { type: "button", class: "btn yes", onclick: () => confirmPublished(findClip(current)) }, icon("check"), "Oui"),
      h("button", { type: "button", class: "btn", onclick: () => notYet(findClip(current)) }, "Pas encore")));
  }
  if (actionable(clip)) {
    parts.main.append(h("button", { type: "button", class: "btn primary big publish", onclick: () => publish(findClip(current), editor.value()) },
      icon("send"), clip.status === "handed" ? "Relancer la publication" : "Publier sur TikTok"));
  }
  parts.actions.replaceChildren(clipActions(clip, editor.value));
}

/** Keep an open sheet in step with new data. */
export function refreshClip() {
  if (!dialog?.open || !current) return;
  const clip = findClip(current);
  if (!clip) return closeClip();
  update(clip);
}
