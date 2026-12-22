// The bridge to the Android app (window.AstraNative). Every method is optional: browsers and
// old app versions have none of it, and nothing here may ever throw.
const api = () => window.AstraNative;
let cached = null, cachedRaw = null;

export const native = {
  get available() { return !!api(); },
  get inWebView() { return /; wv\)/.test(navigator.userAgent); },
  has(name) {
    try { return typeof api()?.[name] === "function"; } catch { return false; }
  },
  call(name, ...args) {
    if (!this.has(name)) return false;
    try { api()[name](...args); return true; }
    catch (e) { console.warn(`AstraNative.${name} : ${e.message}`); return false; }
  },
  /** Re-reads info(); true when something changed. */
  refresh() {
    if (!this.has("info")) return false;
    try {
      const raw = api().info();
      if (raw === cachedRaw) return false;
      cachedRaw = raw;
      const value = JSON.parse(raw);
      cached = value && typeof value === "object" ? value : null;
      return true;
    } catch (e) {
      console.warn(`AstraNative.info : ${e.message}`);
      return false;
    }
  },
  get info() {
    if (cachedRaw === null) this.refresh();
    return cached;
  },
};
