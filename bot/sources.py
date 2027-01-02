"""List and download candidate clips from YouTube and TikTok with yt-dlp."""
import io
import os
import re
import zipfile
from pathlib import Path

import requests

from yt_dlp import YoutubeDL

from . import youtube
from .variety import CREDITED, left_out, maker

GIVEN = "files"      # branch of this repository with the videos you gave yourself
LAST_ERROR = ""
EMPTY: set = set()   # TikTok creators read this time that gave no video


def _cookies() -> dict:
    """The cookies for one yt-dlp instance only: each rewrites its copy when it closes, and parallel
    reads of one shared file broke it (and printed pieces of it in the log)."""
    path = os.environ.get("YTDLP_COOKIES_FILE")
    if not path or not Path(path).exists():
        return {}
    return {"cookiefile": io.StringIO(Path(path).read_text(encoding="utf-8", errors="ignore"))}


def _base_opts() -> dict:
    return {"quiet": True, "no_warnings": True, "ignoreerrors": True} | _cookies()


def _tiktok_secuid(url: str) -> str | None:
    """yt-dlp sometimes can't read a TikTok profile page ("secondary user ID");
    find the account's secUid in the page ourselves and use tiktokuser:<secUid>."""
    try:
        html = requests.get(url, timeout=20, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"}).text
    except Exception:
        return None
    m = re.search(r'"secUid":"([^"]+)"', html)
    return m.group(1) if m else None


def _extract(url: str, opts: dict):
    with YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info and "tiktok.com/@" in url:
        sec = _tiktok_secuid(url)
        if sec:
            with YoutubeDL(opts | _cookies()) as ydl:   # the first instance used up its copy
                info = ydl.extract_info(f"tiktokuser:{sec}", download=False)
            if info and not info.get("uploader"):
                info["uploader"] = url.rstrip("/").split("@")[-1]
    return info


def _blocked_page(cfg: dict, url: str) -> bool:
    """The page of a creator who is left out, or who only makes what you never want: no reason to visit it."""
    who = re.search(r"/@([^/?]+)", url)
    return bool(who) and (left_out(cfg, who.group(1)) or maker(cfg, {"uploader": who.group(1)}) in ((cfg.get("variety") or {}).get("never") or []))


def profile_creator_urls(cfg: dict) -> list[str]:
    """TikTok profiles of every creator credited on your account (whole history),
    best performers first; names that aren't TikTok handles are skipped."""
    import json
    p = Path(__file__).resolve().parent.parent / "data" / "account_profile.json"
    if not p.exists():
        return []
    creators = json.loads(p.read_text()).get("creators", {})
    have = {u.rstrip("/").split("@")[-1].lower() for u in cfg["sources"].get("tiktok") or [] if "@" in u}
    ranked = sorted(creators.items(), key=lambda kv: (-kv[1].get("score", 0), -kv[1].get("posts", 0)))
    urls = []
    for name, _ in ranked:
        h = name.strip().lstrip("@").strip(".")
        if re.fullmatch(r"[a-z0-9._]{3,24}", h) and h not in have and h not in ("warhammer", "og", "creator") \
                and not left_out(cfg, h):
            urls.append(f"https://www.tiktok.com/@{h}")
    return urls[: cfg["sources"].get("max_profile_creators", 40)]


DISCOVERED = Path(__file__).resolve().parent.parent / "data" / "discovered_creators.json"


def discovered_creator_urls(cfg: dict) -> list[str]:
    """Each day: the best discovered creators + creators not tested yet + a random slice, and those
    who make scenes with voices, stories or animations."""
    import json
    import random
    from datetime import date
    if not DISCOVERED.exists():
        return []
    found = {h: r for h, r in json.loads(DISCOVERED.read_text(encoding="utf-8")).items()
             if not r.get("dead") and not left_out(cfg, h)}
    n = cfg["sources"].get("discovered_per_day", 20)
    ranked = sorted(found.items(), key=lambda kv: -kv[1].get("score", 0))
    untested = [kv for kv in ranked if not kv[1].get("tested")]
    tested = [kv for kv in ranked if kv[1].get("tested")]
    pick = tested[: n // 3] + untested[: n // 3]
    rest = [kv for kv in ranked if kv not in pick]
    random.Random(date.today().isoformat()).shuffle(rest)
    pick += rest[: n - len(pick)]
    pick += [kv for kv in ranked if kv[1].get("voice", 0) >= 2 and kv not in pick][: cfg["sources"].get("voice_per_day", 25)]
    return [f"https://www.tiktok.com/@{h}" for h, _ in pick]


def _handle(c: dict) -> str:
    m = re.search(r"tiktok\.com/@([^/?]+)", c.get("url") or "")
    h = m.group(1) if m else (c.get("uploader_handle") or c.get("uploader") or "")
    return h.strip().lstrip("@").lower()


def learn_creators(cfg: dict, candidates: list[dict]) -> int:
    """Grow the creator database continuously:
    - creators whose clips were just read are scored on how many of them fit your account
      (Warhammer, English); after 2 reads with nothing that fits they are dropped
    - every @mention in a fitting clip's caption (credits, duets, collabs) becomes a new
      creator to test
    Returns the number of new creators added."""
    import json
    import math
    from datetime import date
    from . import language, variety
    from .judge import judge_free
    known = {u.rstrip("/").split("@")[-1].lower()
             for u in (cfg["sources"].get("tiktok") or []) + profile_creator_urls(cfg) if "@" in u}
    found = json.loads(DISCOVERED.read_text(encoding="utf-8")) if DISCOVERED.exists() else {}
    today = date.today().isoformat()
    added = 0
    seen_now = {}
    for c in candidates:
        if c["platform"] != "tiktok":
            continue
        ok = judge_free(cfg, c)["fit_score"] >= cfg["style"]["min_fit_score"] and not language.check(cfg, c) \
            and not variety.blocked(cfg, c) and not variety.refused(cfg, c)
        h = _handle(c)
        if re.fullmatch(r"[a-z0-9._]{3,24}", h) and h not in known and not left_out(cfg, h):
            st = seen_now.setdefault(h, {"ok": 0, "views": 0, "topics": set(), "voice": 0})
            if ok:
                st["ok"] += 1
                st["voice"] += variety.kind(cfg, c) in ("voice-over", "lore", "animation")
                st["views"] = max(st["views"], int(c.get("views") or 0))
                st["topics"].add(variety.topic(cfg, c.get("title", "")) or "général")
        if ok:   # creators mentioned in a fitting clip: new ones to test
            text, voice = f"{c.get('title', '')} {c.get('description', '')}".lower(), variety.voice(cfg, c)
            for m in re.findall(r"@([a-z0-9._]{3,24})", text):
                m = m.strip(".")
                if len(m) >= 3 and m not in known and m not in found and not left_out(cfg, m):
                    # voice actors name the others in their captions: these are read first
                    found[m] = {"clips": 0, "views": 0, "score": 2 if voice else 1, "first_seen": today, "via": "mention",
                                "tested": False, "misses": 0}
                    added += 1
    for h, st in seen_now.items():
        row = found.get(h)
        if row is None:
            if not st["ok"]:
                continue
            row = found[h] = {"clips": 0, "views": 0, "score": 0, "first_seen": today, "via": "seen", "misses": 0}
            added += 1
        row["tested"] = True
        row["last_read"] = today
        if st["ok"]:
            row["clips"] = row.get("clips", 0) + st["ok"]
            row["views"] = max(row.get("views", 0), st["views"])
            row["topics"] = sorted(set(row.get("topics", [])) | st["topics"])[:8]
            if st["voice"]:
                row["voice"] = st["voice"]             # scenes, stories and animations among the videos just read
            row["misses"] = 0
            row.pop("dead", None)
        else:
            row["misses"] = row.get("misses", 0) + 1
            if row["misses"] >= 2:
                row["dead"] = True                 # nothing for your account: stop reading it
        # more fitting clips and more views = better; log scale so one viral clip doesn't dominate
        row["score"] = round(row.get("clips", 0) * 5 + math.log10(max(row.get("views", 0), 1)) * 10, 1)
    for h in EMPTY:
        row = found.get(h)
        if row and h not in seen_now:
            row["tested"] = True
            row["misses"] = row.get("misses", 0) + 1
            if row["misses"] >= 2 and not row.get("clips"):
                row["dead"] = True                     # never gave a video: free its place
    if found:
        DISCOVERED.parent.mkdir(exist_ok=True)
        keep = dict(sorted(found.items(), key=lambda kv: (bool(kv[1].get("dead")), -kv[1].get("score", 0)))
                    [: cfg["sources"].get("discovered_max", 300)])
        DISCOVERED.write_text(json.dumps(keep, indent=1, ensure_ascii=False), encoding="utf-8")
    return added


def _list_one(platform: str, url: str, limit: int) -> list[dict]:
    if platform == "youtube" and "/@" in url:       # (a scene of the novels is as good three years later)
        limit = max(limit, 60)
    opts = _base_opts() | {"extract_flat": "in_playlist", "playlistend": limit, "socket_timeout": 20}
    try:
        info = _extract(url, opts)
    except Exception as e:  # one broken source shouldn't stop the run
        print(f"[sources] {url}: {str(e)[:150]}")
        return []
    if not info:
        print(f"[sources] {url}: nothing returned")
        return []
    out = []
    for e in list(info.get("entries") or [info])[:limit]:
        if not e or not e.get("id"):
            continue
        vid_url = e.get("webpage_url") or e.get("url") or ""
        if platform == "tiktok" and not vid_url.startswith("http"):
            vid_url = f"https://www.tiktok.com/@{info.get('uploader') or '_'}/video/{e['id']}"
        if platform == "youtube" and not vid_url.startswith("http"):
            vid_url = f"https://www.youtube.com/watch?v={e['id']}"
        out.append({
            "key": f"{platform}:{e['id']}",
            "platform": platform,
            "url": vid_url,
            "title": e.get("title") or "",
            "uploader": e.get("uploader") or e.get("channel") or info.get("uploader") or "",
            "uploader_handle": e.get("uploader_id") or e.get("channel_id") or platform == "youtube" and info.get("uploader_id") or "",
            "duration": e.get("duration"),
            "description": (e.get("description") or "")[:500],
            "source": url,
            "views": e.get("view_count") or 0,
            "timestamp": e.get("timestamp"),
        })
    print(f"[sources] {url}: {len(out)} videos")
    return out


def hashtags(*texts: str) -> list[str]:
    """Every hashtag in the texts, in order, once each (case-insensitive)."""
    out, seen = [], set()
    for tag in re.findall(r"#\w+", " ".join(t or "" for t in texts)):
        if tag.lower() not in seen:
            seen.add(tag.lower())
            out.append(tag)
    return out


def creator_tags(title: str, description: str) -> list[str]:
    """The creator's own hashtags. A title cut with "..." may end on half a hashtag: dropped."""
    return hashtags(re.sub(r"\S*(\.\.\.|…)\s*$", "", title or ""), description)


def list_candidates(cfg: dict, tube: list[str] | None = None) -> list[dict]:
    """All sources are read in parallel (about 150 accounts/hashtags/searches). tube: the pages of YouTube to read,
    from GitHub: your computer downloads what is found there (bot/youtube.py)."""
    import time
    from concurrent.futures import ThreadPoolExecutor
    src = cfg["sources"]
    limit = src.get("per_source_limit", 15)
    extra = profile_creator_urls(cfg) + discovered_creator_urls(cfg)
    jobs = [("youtube", u) for u in src.get("youtube") or []]
    if os.environ.get("GITHUB_ACTIONS") == "true":
        jobs = [("youtube", u) for u in tube or []]
    jobs += [("tiktok", u) for u in (src.get("tiktok") or []) + extra]
    jobs = [(where, u) for where, u in jobs if not _blocked_page(cfg, u)]
    t0 = time.time()
    with ThreadPoolExecutor(src.get("parallel_sources", 10)) as ex:
        results = list(ex.map(lambda j: _list_one(j[0], j[1], limit), jobs))
    out = [c for r in results for c in r]
    global EMPTY
    EMPTY = set()
    if sum(bool(r) for r in results) > len(results) / 2:       # not when TikTok is down for everyone
        EMPTY = {u.rstrip("/").split("@")[-1].lower() for (_, u), r in zip(jobs, results) if not r and "@" in u}
    print(f"[sources] {len(jobs)} sources read in {time.time() - t0:.0f}s, {len(out)} videos")
    return out


class _Remote(io.RawIOBase):
    """A file of a GitHub release, read piece by piece: a video is taken out of a big ZIP without
    downloading the ZIP."""

    def __init__(self, url: str, headers: dict):
        r = requests.get(url, headers=headers, timeout=60, allow_redirects=False)      # -> its address for a few minutes
        r.raise_for_status()
        self.url, self.at = r.headers["Location"], 0
        r = requests.get(self.url, headers={"Range": "bytes=0-0"}, timeout=60)
        r.raise_for_status()
        self.size = int(r.headers["Content-Range"].rsplit("/", 1)[1])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.at

    def seek(self, to: int, whence: int = 0) -> int:
        self.at = to + (0, self.at, self.size)[whence]
        return self.at

    def readinto(self, buffer) -> int:
        n = min(len(buffer), self.size - self.at)
        if n <= 0:
            return 0
        r = requests.get(self.url, headers={"Range": f"bytes={self.at}-{self.at + n - 1}"}, timeout=300)
        r.raise_for_status()
        if r.status_code != 206 or len(r.content) != n:
            raise OSError(f"HTTP {r.status_code}, {len(r.content)} bytes of {n}")
        buffer[:n] = r.content
        self.at += n
        return n


def _given(cand: dict, workdir: Path) -> dict | None:
    """A video you gave yourself. "file": its name in the branch GIVEN of this repository, or
    "archive.zip!name": inside a ZIP you put in a release (a draft: nobody else sees it)."""
    global LAST_ERROR
    path, token = workdir / f"{cand['key'].replace(':', '_')}.mp4", os.environ.get("GITHUB_TOKEN")
    api, h = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}", {"Authorization": f"Bearer {token}"} if token else {}
    try:
        archive, _, name = cand["file"].partition("!")
        if name:
            r = requests.get(f"{api}/releases", params={"per_page": 100}, headers=h, timeout=60)
            r.raise_for_status()
            asset = next((a for rel in r.json() for a in rel["assets"] if a["name"] == archive), None)
            if not asset:
                raise FileNotFoundError("this ZIP is in no release")
            with zipfile.ZipFile(io.BufferedReader(_Remote(asset["url"], h | {"Accept": "application/octet-stream"}), 4 << 20)) as z:
                path.write_bytes(z.read(name))              # (its checksum is verified)
        else:
            r = requests.get(f"{api}/contents/{archive}", params={"ref": GIVEN}, timeout=300,
                             headers=h | {"Accept": "application/vnd.github.raw+json"})
            r.raise_for_status()
            path.write_bytes(r.content)
    except Exception as e:
        LAST_ERROR = f"file {cand['file']}: {e}"
        print(f"[download] {LAST_ERROR[:200]}")
        return None
    return cand | {"path": str(path), "creator_tags": creator_tags(cand["title"], cand.get("description") or "")}


def download(cand: dict, workdir: Path) -> dict | None:
    """Download one clip as mp4. Returns full metadata, or None on failure."""
    global LAST_ERROR
    workdir.mkdir(parents=True, exist_ok=True)
    if cand.get("file"):
        return _given(cand, workdir)
    if cand["key"] in youtube.FILES:                        # your computer has it
        try:
            path, info = youtube.fetch(cand, workdir)
        except Exception as e:
            LAST_ERROR = f"file of your computer: {e}"
            print(f"[download] {cand['url']}: {LAST_ERROR[:200]}")
            return None
        return _told(cand, path, info)
    safe = cand["key"].replace(":", "_")
    opts = _base_opts() | {
        "format": "bv*[height<=1920][ext=mp4]+ba[ext=m4a]/bv*[height<=1920]+ba/b",
        "merge_output_format": "mp4",
        "outtmpl": str(workdir / f"{safe}.%(ext)s"),
        "ignoreerrors": False,
    }
    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(cand["url"], download=True)
    except Exception as e:
        LAST_ERROR = str(e)
        print(f"[download] {cand['url']}: {str(e)[:200]}")
        return None
    path = workdir / f"{safe}.mp4"
    if not path.exists():
        matches = list(workdir.glob(f"{safe}.*"))
        if not matches:
            return None
        path = matches[0]
    return _told(cand, path, info)


def _told(cand: dict, path: Path, info: dict) -> dict:
    """The clip with its file, and what its page says about it."""
    cand = dict(cand)
    cand["path"] = str(path)
    cand["title"] = info.get("title") or cand["title"]
    # read before the description is shortened: the tags, and everybody it names
    said = info.get("description") or cand["description"] or ""
    cand["creator_tags"] = creator_tags(cand["title"], said)
    cand["names"] = sorted({*re.findall(r"@([\w.]+)", f"{cand['title']} {said}"), *CREDITED.findall(said)})
    cand["description"] = said[:500]
    cand["uploader"] = info.get("uploader") or info.get("channel") or cand["uploader"]
    cand["uploader_handle"] = info.get("uploader_id") or cand["uploader_handle"]
    cand["duration"] = info.get("duration") or cand["duration"]
    return cand
