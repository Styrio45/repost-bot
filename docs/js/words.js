// Who wrote under your videos, and what; who is on your blacklist. The bot's files are public, so it closes each
// comment and each name (bot/vault.py), and your code opens them. You give it once; it stays on this device and is
// never sent anywhere.
import { store } from "./util.js";
import { data, subscribe } from "./data.js";

const CODE = "astra.code", ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551n;
const EC = { name: "ECDH", namedCurve: "P-256" };
const str = v => (typeof v === "string" ? v : "");
const bytes = text => Uint8Array.from(atob(text), c => c.charCodeAt(0));
const text64 = b => btoa(String.fromCharCode(...b)).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
const sha = async b => new Uint8Array(await crypto.subtle.digest("SHA-256", b));

/** The code in what you pasted (XXXX-XXXX-XXXX-XXXX, even with words around it), "" if there is none. */
export function codeIn(pasted) {
  const all = String(pasted).toUpperCase(), found = all.match(/(?:^|[^0-9A-Z])((?:[0-9A-Z]{4}[–—-]){3}[0-9A-Z]{4})(?![0-9A-Z])/)?.[1] ?? all;
  const code = found.replace(/[^0-9A-Z]/g, "").replace(/[IL]/g, "1").replaceAll("O", "0");
  return code.length === 16 ? code : "";
}

/** The key behind a code. reader: the lock that the bot used. An error when they do not go together. */
async function keyOf(code, reader) {
  const hash = await sha(new TextEncoder().encode("astra-repost:" + code)), point = bytes(reader);
  const n = hash.reduce((sum, b) => sum * 256n + BigInt(b), 0n) % (ORDER - 1n) + 1n;
  const d = n.toString(16).padStart(64, "0").match(/../g).map(x => parseInt(x, 16));
  return crypto.subtle.importKey("jwk", { kty: "EC", crv: "P-256", d: text64(d), x: text64(point.slice(1, 33)), y: text64(point.slice(33)) }, EC, false, ["deriveBits"]);
}

/** The print of a name, as in the bot (variety.hidden): the same for "@Some.Name" and "somename". */
async function printOf(name) {
  const who = name.toLowerCase().replace(/[^a-z0-9]/g, "");
  return who && [...await sha(new TextEncoder().encode(who))].slice(0, 8).map(b => b.toString(16).padStart(2, "0")).join("");
}

/** What stands in a closed box. */
async function unbox(key, box) {
  const raw = bytes(box), once = raw.slice(0, 65);
  const shared = await crypto.subtle.deriveBits({ name: "ECDH", public: await crypto.subtle.importKey("raw", once, EC, false, []) }, key, 256);
  const lock = await crypto.subtle.importKey("raw", await sha(new Uint8Array([...new Uint8Array(shared), ...once])), "AES-GCM", false, ["decrypt"]);
  return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: "AES-GCM", iv: new Uint8Array(12) }, lock, raw.slice(65))));
}
async function comment(key, { id, at, box }) {
  const x = await unbox(key, box);
  return { id, at, video: str(x.video), title: str(x.title), by: str(x.by), print: await printOf(str(x.by)), text: str(x.text).trim(), kind: str(x.kind), maker: x.maker === true, reply: x.reply === true };
}

async function account(key, { id, box, n }) {
  const x = await unbox(key, box), names = (Array.isArray(x.names) ? x.names : []).map(str).filter(Boolean);
  return names.length ? { id, n, names, why: str(x.why), on: str(x.on) } : null;
}
/** What the code opens of a file, null if that is nothing. */
async function all(code, file, boxes, read) {
  const key = code && boxes?.length ? await keyOf(code, file.for).catch(() => null) : null;
  const open = key ? (await Promise.all(boxes.map(b => read(key, b).catch(() => null)))).filter(Boolean) : [];
  return open.length ? open : null;
}

/** list: the comments, newest first; black: those of your blacklist, the last one first; null as long as they are not
 *  open. wrong: this device's code opens nothing. n: changes with them. */
export const said = { list: null, black: null, wrong: false, n: 0 };
let turn = 0;
async function open() {
  const mine = ++turn, { words, black } = data, code = str(store.get(CODE));
  const [list, who] = await Promise.all([all(code, words, words?.boxes, comment), all(code, black, black?.who, account)]);
  if (mine === turn) {                                        // (otherwise a newer file is being opened)
    Object.assign(said, { list: list?.sort((a, b) => b.at - a.at) ?? null, black: who?.sort((a, b) => b.on.localeCompare(a.on)) ?? null,
      wrong: !!(code && (words?.boxes.length || black?.who.length) && !list && !who), n: said.n + 1 });
    dispatchEvent(new CustomEvent("astra:clips"));
  }
  return !!(list || who);
}
subscribe(kind => { if (kind === "words" || kind === "black") open(); });

/** Tries a code. Kept on this device if it opens something. */
export async function give(code) {
  const before = store.get(CODE);
  store.set(CODE, code);
  const good = await open();
  if (!good) store.set(CODE, before);
  return good;
}
