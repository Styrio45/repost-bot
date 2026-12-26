"""The export of your former Instagram account (one or several ZIPs, or a folder) -> your list.

    python -I scripts/read_instagram_export.py <repo> <folder for the videos> <zip or folder>...

Reads every video with its text and its date, finds which post of the former account it was
(text, date, then the pictures), leaves out what the list already has, and writes the others in
<folder>/<post id>.mp4 with <folder>/found.json. Changes nothing in the repository.
"""
import calendar
import html
import json
import re
import shutil
import subprocess
import sys
import unicodedata
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

VIDEO = re.compile(r"\.(mp4|mov|m4v|webm)$", re.I)
SKIP = re.compile(r"/(stories|messages|inbox|profile|recently_deleted)[/_.]", re.I)       # not posts
MONTHS = {m: n for n, names in enumerate((
    "jan janv janvier january", "fév févr février feb february fev", "mars mar march", "avr avril apr april", "mai may", "juin jun june",
    "juil juillet jul july", "août aou aoû aug august", "sept sep septembre september", "oct octobre october", "nov novembre november",
    "déc décembre dec december"), 1) for m in names.split()}
AHEAD = (0, -8, -7, 1, 2)          # hours: UTC, Pacific (winter, summer), Paris (winter, summer)
NEVER = {"Dg0ucdGtbng", "Dg0tBccvKhh"}          # these stay out, like the creator you do not want


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").lower()
    return "".join(ch for ch in text if ch.isalnum())


def fix(text: str) -> str:
    """Meta writes é as two letters in its JSON files."""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def plain(title: str) -> str:
    """The title without its credits and hashtags."""
    t = re.sub(r"(?i)[\s.]*\ball credits? (goes )?(to|:).*$", "", re.sub(r"#\S*", "", title or ""))
    t = re.sub(r"(?i)\s*\|+\s*(a )?warhammer( 40[k,0]*)? (comic )?(meme dub|meme|comic dub)( on)?\s*$", "", t.replace("？", "?").replace("＂", '"').replace("\u200b", ""))
    return re.sub(r"\s+", " ", t).strip(" |·")


class Export:
    """All the files, whatever the number of ZIPs. Names start at "media/" or "your_instagram_activity/"."""

    def __init__(self, paths):
        self.files = {}
        for p in map(Path, paths):
            if p.is_dir():
                for f in p.rglob("*"):
                    if f.is_file() and not f.is_symlink():
                        self.files[self.short(f.relative_to(p).as_posix())] = f
            else:
                z = zipfile.ZipFile(p)
                for i in z.infolist():
                    if not i.is_dir():
                        self.files[self.short(i.filename)] = (z, i)

    @staticmethod
    def short(name: str) -> str:
        m = re.search(r"(^|/)((media|your_instagram_activity|content)/.*)", name)
        return m.group(2) if m else name

    def read(self, name: str) -> bytes:
        f = self.files[name]
        return f.read_bytes() if isinstance(f, Path) else f[0].read(f[1])

    def size(self, name: str) -> int:
        f = self.files[name]
        return f.stat().st_size if isinstance(f, Path) else f[1].file_size

    def save(self, name: str, dest: Path) -> None:
        f = self.files[name]
        with (open(f, "rb") if isinstance(f, Path) else zipfile.ZipFile(f[0].filename).open(f[1])) as src, open(dest, "wb") as out:
            shutil.copyfileobj(src, out, 1 << 20)


def in_json(node, texts=(), t=None):
    """Every video of a JSON page, with the texts and the date written next to it."""
    if isinstance(node, list):
        for x in node:
            yield from in_json(x, texts, t)
    elif isinstance(node, dict):
        labels = [x.get("value") for x in node.get("label_values") or [] if isinstance(x, dict)]
        mine = [fix(x) for x in [node.get("title"), node.get("caption"), node.get("value"), *labels] if isinstance(x, str) and x.strip()]
        texts = tuple(mine) + tuple(texts)
        t = node.get("creation_timestamp") or node.get("timestamp") or t
        if isinstance(node.get("uri"), str) and VIDEO.search(node["uri"]):
            yield {"uri": node["uri"], "texts": list(texts), "t": [int(t)] if t else [], "exact": True}
        for v in node.values():
            if isinstance(v, (list, dict)):
                yield from in_json(v, texts, t)


def dates(text: str) -> list[int]:
    """The dates written in a page ("23 déc. 2026 à 18:09", "Dec 23, 2026 6:09 pm"), read as UTC."""
    out = []
    word = r"([^\W\d_]{3,9})\.?"
    clock = r"(?:\s*(?:,|à|at)?\s*(\d{1,2})[:h](\d{2})(?::\d{2})?\s*([ap]\.?m\.?)?)?"
    for rx, order in ((rf"\b(\d{{1,2}})(?:er)?\s+{word}\s+(20\d\d){clock}", "dmy"), (rf"\b{word}\s+(\d{{1,2}}),?\s+(20\d\d){clock}", "mdy")):
        for m in re.finditer(rx, text, re.I):
            d, mo = (m[1], m[2]) if order == "dmy" else (m[2], m[1])
            mo = mo.lower()
            both = (6, 7) if mo == "jui" else (MONTHS.get(mo) or 0,)            # "jui": juin or juillet
            if not both[0]:
                continue
            h, mi = int(m[4] or 12), int(m[5] or 0)
            if m[6]:
                h = h % 12 + (12 if m[6][0].lower() == "p" else 0)
            for mo in both:
                try:
                    datetime(int(m[3]), mo, int(d), h, mi)
                    out.append(calendar.timegm((int(m[3]), mo, int(d), h, mi, 0)))
                except ValueError:
                    pass
    return out


def in_html(page: str):
    """Every video of an HTML page. One white box = one post."""
    for box in re.split(r'(?=<div class="[^"]*uiBoxWhite)', page)[1:]:
        uris = list(dict.fromkeys(html.unescape(u) for u in re.findall(r'(?:src|href)="([^"]+\.(?:mp4|mov|m4v|webm))"', box, re.I)))
        if not uris:
            continue
        exact = [int(datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp()) for x in re.findall(r'<time datetime="([^"]+)"', box)]
        texts = [x for x in (html.unescape(re.sub(r"\s+", " ", x)).strip() for x in re.findall(r">([^<>]+)<", box)) if x]
        t = exact or [x for s in texts for x in dates(s) if len(s) < 60]
        for u in uris:
            yield {"uri": u, "texts": texts, "t": t, "exact": bool(exact)}


def read(export: Export) -> list[dict]:
    """Every post with a video: {"uri", "texts", "t"}, plus the videos no page mentions."""
    out, seen = [], set()
    for name in sorted(export.files):
        if not name.endswith((".json", ".html")) or SKIP.search("/" + name) or not re.search(r"media|content|post|reel|igtv", name, re.I):
            continue
        raw = export.read(name).decode("utf-8", "replace")
        try:
            found = in_json(json.loads(raw)) if name.endswith(".json") else in_html(raw)
            for i in found:
                i["uri"] = Export.short(i["uri"])
                if i["uri"] in export.files and i["uri"] not in seen and not SKIP.search("/" + i["uri"]):
                    seen.add(i["uri"])
                    out.append(i | {"page": name})
        except ValueError as e:
            print(f"page not read: {name}: {e}")
    alone = [n for n in export.files if VIDEO.search(n) and n not in seen and not SKIP.search("/" + n)]
    return out + [{"uri": n, "texts": [], "t": [], "exact": False, "page": None} for n in sorted(alone)]


def posts(repo: Path) -> list[dict]:
    """The videos of the former account: id, texts, date, creator, views, pictures' fingerprints."""
    def code(u):
        return u.rstrip("/").split("/")[-1]
    hist = [p for p in json.loads((repo / "data/history.json").read_text(encoding="utf-8"))["posted"] if (p.get("results") or {}).get("instagram")]
    stats = {code(p["link"]): p for p in json.loads((repo / "docs/stats.json").read_text(encoding="utf-8"))["posts"]}
    out, used = [], set()

    def utc(x):
        return int(datetime.fromisoformat(x).timestamp())
    for p in hist:
        c = code(p["url"]) if "instagram.com" in p["url"] else None
        s = stats.get(c) or next((x for x in stats.values() if not c and x["title"][:18].lower() == p["title"][:18].lower()), {})
        i = c or (code(s["link"]) if s else p["key"])
        used.add(i)
        out.append({"id": i, "title": p["title"], "who": (p.get("uploader") or s.get("credit") or "").strip(), "views": s.get("views") or 0,
                    "t": utc(p["posted_at"] if c or not s else s["t"]), "hashes": p.get("hashes") or [], "texts": {norm(p["title"]), norm(s.get("title") or "")} - {""}})
    for c, s in stats.items():
        if c not in used and s["type"] == "REELS":
            out.append({"id": c, "title": s["title"], "who": (s.get("credit") or "").strip(), "views": s.get("views") or 0, "t": utc(s["t"]),
                        "hashes": [], "texts": {norm(s["title"])} - {""}})
    return out


def match(items: list[dict], known: list[dict]) -> dict:
    """{post id: item}, by text and date. The clock of the pages is not said: the one that fits the most posts is taken."""
    def same_text(i, p):
        return any(len(x) >= 12 and any(norm(s).startswith(x[:100]) for s in i["texts"]) for x in p["texts"])
    pairs = [(n, m, same_text(i, p)) for n, i in enumerate(items) for m, p in enumerate(known)]
    text = {(n, m) for n, m, ok in pairs if ok}

    def gap(n, m, ahead):
        return min((abs(t - (0 if items[n]["exact"] else ahead * 3600) - known[m]["t"]) for t in items[n]["t"]), default=9e9)
    clock = max(AHEAD, key=lambda a: sum(gap(n, m, a) <= 600 for n, m in text)) if text else 0
    if clock in (-8, -7):                       # the Pacific clock changes twice a year
        def near(n, m):
            return min(gap(n, m, -8), gap(n, m, -7))
    elif clock in (1, 2):
        def near(n, m):
            return min(gap(n, m, 1), gap(n, m, 2))
    else:
        def near(n, m):
            return gap(n, m, clock)
    scored = []
    for n in range(len(items)):
        for m in range(len(known)):
            g, ok = near(n, m), (n, m) in text
            if ok and g <= 2 * 86400 or g <= 600:
                scored.append((-(2 * ok + (g <= 600) + (g <= 120)), g, n, m))
    out, taken = {}, set()
    for s, g, n, m in sorted(scored):
        if n not in taken and known[m]["id"] not in out:
            taken.add(n)
            out[known[m]["id"]] = items[n] | {"by": ("text" if (n, m) in text else "date"), "gap": int(g)}
    return out


def pictures(repo: Path, video: Path, work: Path) -> list[str]:
    sys.path.insert(0, str(repo))
    from bot import dedupe, media
    d = work / video.stem
    try:
        return dedupe.frame_hashes(media.frames(str(video), d))
    except Exception:
        return []
    finally:
        shutil.rmtree(d, ignore_errors=True)


def far(a: list[str], b: list[str]) -> list[int]:
    """For each picture of b, how far the closest picture of a is (0 = the same, 32 = nothing in common)."""
    return [min(bin(int(x, 16) ^ int(y, 16)).count("1") for x in a) for y in b] if a and b else []


def middle(d: list[int]) -> int:
    return sorted(d)[len(d) // 2] if d else 99


def settle(found: list[dict], known: list[dict], have: set) -> None:
    """Two posts with the same text a minute apart, a video without a text: the pictures say whose video it is."""
    for f in found:
        if f.get("error") or not f["hashes"] or middle(f["far"]) <= 8:
            continue
        best = min(known, key=lambda p: middle(far(f["hashes"], p["hashes"])))
        d = far(f["hashes"], best["hashes"])
        if middle(d) <= 6 and best["id"] != f["id"]:
            f.update(id=best["id"], far=d, by="pictures", title=best["title"], clean=plain(best["title"]), who=best["who"], views=best["views"], listed=best["id"] in have)


def main(repo, out, *paths):
    repo, out = Path(repo).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    export, known = Export(paths), posts(repo)
    items = read(export)
    listed = json.loads((repo / "data/aside.json").read_text(encoding="utf-8"))["clips"]
    have = {i for c in listed if (c["platform"] == "tiktok" or c.get("file")) and not c.get("gone") for i in c.get("was", [])}
    print(f"{len(export.files)} files, {sum(bool(VIDEO.search(n)) for n in export.files)} videos, {len(items)} of posts, "
          f"{sum(export.size(i['uri']) for i in items) / 1e9:.2f} GB")
    pairs, by = match(items, known), {p["id"]: p for p in known}
    for n, i in enumerate(x for x in items if x["uri"] not in {p["uri"] for p in pairs.values()}):       # no known post
        pairs[f"?{n}"] = i | {"by": "nothing", "gap": 0}
        by[f"?{n}"] = {"id": f"?{n}", "title": max(i["texts"], key=len, default=""), "who": "", "views": 0, "hashes": []}
    todo = [i for i in pairs if i not in have and i not in NEVER and "lichkean" not in norm(by[i]["who"] + by[i]["title"] + " ".join(pairs[i]["texts"]))]
    work = out / "work"

    def one(i):
        name = i.replace("?", "unknown-")
        raw, dest = out / f"{name}.raw", out / f"{name}.mp4"
        export.save(pairs[i]["uri"], raw)
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy",
                            "-map_metadata", "-1", "-movflags", "+faststart", str(dest)], capture_output=True, text=True)
        if r.returncode:                        # another container: converted
            r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-map", "0:v:0", "-map", "0:a:0?", "-map_metadata", "-1",
                                "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(dest)], capture_output=True, text=True)
        raw.unlink()
        if r.returncode:
            return {"id": i, "error": r.stderr[-200:]}
        from_repo = pictures(repo, dest, work)
        d = far(from_repo, by[i]["hashes"])
        p = by[i]
        return {"id": i, "file": dest.name, "bytes": dest.stat().st_size, "by": pairs[i]["by"], "gap": pairs[i]["gap"], "far": d, "hashes": from_repo,
                "title": p["title"], "clean": plain(p["title"]), "who": p["who"], "views": p["views"], "text": max(pairs[i]["texts"], key=len, default=""), "uri": pairs[i]["uri"]}
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(one, todo))
    settle(found, known, have)
    for f in found:                                 # the names, after the pictures had their say
        if not f.get("error") and f["file"] != f"{f['id'].replace('?', 'unknown-')}.mp4":
            (out / f["file"]).rename(out / f"{f['id']}.tmp")
            f["file"] = f"{f['id']}.mp4"
    for tmp in out.glob("*.tmp"):
        tmp.rename(tmp.with_suffix(".mp4"))
    twice = [i for i, n in Counter(f["id"] for f in found).items() if n > 1]
    if twice:
        print("::two videos for one post:", twice)
    done = {f["id"] for f in found if not f.get("error")}
    alone = [f for f in found if f["id"].startswith("?")]
    found = [f for f in found if not f["id"].startswith("?")]
    lost = [p for p in known if p["id"] not in done and p["id"] not in have and p["id"] not in NEVER]
    (out / "found.json").write_text(json.dumps({"found": found, "unknown": alone,
                                                "missing": [{k: p[k] for k in ("id", "title", "who", "views")} for p in lost]}, ensure_ascii=False, indent=1), encoding="utf-8")
    good = [f for f in found if not f.get("error")]
    sure = [f for f in good if f["far"] and sorted(f["far"])[len(f["far"]) // 2] <= 8]
    print(f"{len(have & set(pairs)) + len(found)} posts recognised ({sum(x['by'] == 'text' for x in pairs.values())} by text); {len(have & set(pairs))} were in the list already; "
          f"{len(good)} new, {sum(f['bytes'] for f in good) / 1e6:.0f} MB; pictures: {len(sure)} the same, "
          f"{sum(bool(f['far']) and f not in sure for f in good)} different, {sum(not f['far'] for f in good)} unknown; "
          f"{len(found) - len(good)} unreadable; {len(alone)} videos are no known post; still missing: {len(lost)}")
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
