// Line icons drawn for this app (24x24, stroke = currentColor).
import { s } from "./util.js";

const PATHS = {
  orbit: ["M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Z", "M3.5 16.5c-1.2-2.1 1.8-5.5 6.7-7.6s10-2.1 11.2 0-1.8 5.5-6.7 7.6-10 2.1-11.2 0Z", "M19 6.5h.01"],
  chart: ["M4 4v16h16", "M7.5 15.5l4-4.5 3 2.5 5-6"],
  archive: ["M4 8h16v11a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1Z", "M3 4h18v4H3Z", "M10 12h4"],
  clock: ["M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z", "M12 7v5l3 2"],
  loader: ["M12 3a9 9 0 1 0 9 9", "M12 8v4l2.5 1.5"],
  eye: ["M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z", "M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Z"],
  check: ["M4.5 12.5l5 5L19.5 7"],
  retry: ["M20 12a8 8 0 0 1-13.7 5.6", "M4 12a8 8 0 0 1 13.7-5.6", "M17.8 2.8v3.8H14", "M6.2 21.2v-3.8H10"],
  cross: ["M6 6l12 12", "M18 6L6 18"],
  inbox: ["M4 13l2.5-8h11L20 13v6H4Z", "M4 13h4.5l1.5 2.5h4l1.5-2.5H20"],
  calendar: ["M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z", "M4 10h16", "M8 3v4", "M16 3v4"],
  question: ["M9.3 9a2.8 2.8 0 1 1 3.9 2.6c-.8.4-1.2 1-1.2 1.9v.5", "M12 17.5h.01"],
  bell: ["M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15Z", "M10 20.5a2 2 0 0 0 4 0"],
  download: ["M12 4v11", "M7.5 10.5L12 15l4.5-4.5", "M5 19.5h14"],
  refresh: ["M20 11A8 8 0 0 0 5.6 7.2", "M4 13a8 8 0 0 0 14.4 3.8", "M5 3.5v4h4", "M19 20.5v-4h-4"],
  external: ["M14 4h6v6", "M20 4l-9 9", "M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"],
  info: ["M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z", "M12 11v5", "M12 7.8h.01"],
  alert: ["M12 3.5L2.5 20h19Z", "M12 10v4.5", "M12 17.2h.01"],
  bolt: ["M13 2.5L4.5 14H11l-1 7.5L18.5 10H12Z"],
  skip: ["M5 5.5l8 6.5-8 6.5Z", "M17 5v14"],
  play: ["M8 5.5v13l11-6.5Z"],
  copy: ["M9 9h10a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1Z", "M16 9V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v9a1 1 0 0 0 1 1h3"],
  send: ["M20.5 3.5L3 11l7 3 3 7Z", "M20.5 3.5L10 14"],
  later: ["M12 4a8.5 8.5 0 1 0 8.5 8.5", "M12 8v4.5l3 2", "M17 3h4l-4 4h4"],
  queue: ["M4 6h12", "M4 11h12", "M4 16h7", "M16 14l5 3.5-5 3.5Z"],
  robot: ["M6 9h12a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2Z", "M12 9V5", "M12 3.5h.01", "M9 14h.01", "M15 14h.01", "M9.5 17h5"],
  close: ["M6 6l12 12", "M18 6L6 18"],
  cube: ["M12 3l8 4.5v9L12 21l-8-4.5v-9Z", "M4 7.5l8 4.5 8-4.5", "M12 12v9"],
  camera: ["M4.5 7.5h3l1.5-2.5h6l1.5 2.5h3a1 1 0 0 1 1 1V18a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1V8.5a1 1 0 0 1 1-1Z", "M12 9.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z"],
  star: ["M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9-4.3-4.1 5.9-.8Z"],
  ball: ["M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z", "M12 8.2l3.7 2.7-1.4 4.3H9.7l-1.4-4.3Z", "M12 8.2V3.5", "M15.7 10.9l4.5-1.5", "M14.3 15.2l2.8 3.8", "M9.7 15.2l-2.8 3.8", "M8.3 10.9L3.8 9.4"],
  phone: ["M8 3h8a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Z", "M11 18h2"],
  table: ["M4 5h16v14H4Z", "M4 10h16", "M4 14.5h16", "M10 5v14"],
};

export function icon(name, cls = "ico") {
  return s("svg", { class: cls, viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false" },
    (PATHS[name] || PATHS.question).map(d => s("path", { d })));
}

/** Fill the <svg data-icon="..."> placeholders of the HTML shell. */
export function fillIcons(root = document) {
  for (const el of root.querySelectorAll("svg[data-icon]")) el.replaceWith(icon(el.dataset.icon));
}
