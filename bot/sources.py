"""List and download candidate clips from YouTube and TikTok with yt-dlp."""
import os
import re
from pathlib import Path

import requests

from yt_dlp import YoutubeDL


LAST_ERROR = ""


def _base_opts() -> dict:
    opts = {"quiet": True, "no_warnings": True, "ignoreerrors": True}
    cookies = os.environ.get("YTDLP_COOKIES_FILE")
    if cookies and Path(cookies).exists():
        opts["cookiefile"] = cookies
    return opts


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
            with YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"tiktokuser:{sec}", download=False)
            if info and not info.get("uploader"):
                info["uploader"] = url.rstrip("/").split("@")[-1]
    return info


def _blocked_handle(cfg: dict, h: str) -> bool:
    from .variety import creator
    return creator(h) in {creator(b) for b in cfg.get("blocked_creators") or []}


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
                and not _blocked_handle(cfg, h):
            urls.append(f"https://www.tiktok.com/@{h}")
    return urls[: cfg["sources"].get("max_profile_creators", 40)]


DISCOVERED = Path(__file__).resolve().parent.parent / "data" / "discovered_creators.json"


def discovered_creator_urls(cfg: dict) -> list[str]:
    """A different slice of the creators discovered on hashtags each day, best first."""
    import json
    import random
    from datetime import date
    if not DISCOVERED.exists():
        return []
    found = json.loads(DISCOVERED.read_text())
    ranked = sorted(found.items(), key=lambda kv: -kv[1].get("score", 0))
    n = cfg["sources"].get("discovered_per_day", 20)
    top, rest = ranked[: n // 2], ranked[n // 2:]
    random.Random(date.today().isoformat()).shuffle(rest)
    return [f"https://www.tiktok.com/@{h}" for h, _ in top + rest[: n - len(top)]]


def learn_creators(cfg: dict, candidates: list[dict]) -> int:
    """Remember new creators whose clips (seen on hashtags/searches) look like your content."""
    import json
    from . import language, variety
    from .judge import judge_free
    known = set()
    for u in cfg["sources"].get("tiktok") or []:
        if "@" in u:
            known.add(u.rstrip("/").split("@")[-1].lower())
    found = json.loads(DISCOVERED.read_text()) if DISCOVERED.exists() else {}
    added = 0
    for c in candidates:
        if c["platform"] != "tiktok" or "/tag/" not in c.get("source", "") and "search" not in c.get("source", ""):
            continue
        h = (c.get("uploader") or "").strip().lstrip("@").lower()
        if not re.fullmatch(r"[a-z0-9._]{3,24}", h) or h in known or _blocked_handle(cfg, h):
            continue
        if judge_free(cfg, c)["fit_score"] < cfg["style"]["min_fit_score"] or language.check(cfg, c):
            continue                                      # not 40k, excluded words, or not English
        row = found.setdefault(h, {"clips": 0, "views": 0, "score": 0, "first_seen": ""})
        if not row["first_seen"]:
            from datetime import date
            row["first_seen"] = date.today().isoformat()
            added += 1
        row["clips"] += 1
        row["views"] = max(row["views"], int(c.get("views") or 0))
        row["topics"] = sorted(set(row.get("topics", [])) | {variety.topic(cfg, c.get("title", "")) or "général"})[:8]
        # more matching clips and more views = better; log scale so one viral clip doesn't dominate
        import math
        row["score"] = round(row["clips"] * 5 + math.log10(max(row["views"], 1)) * 10, 1)
    if found:
        DISCOVERED.parent.mkdir(exist_ok=True)
        keep = dict(sorted(found.items(), key=lambda kv: -kv[1]["score"])[: cfg["sources"].get("discovered_max", 300)])
        DISCOVERED.write_text(json.dumps(keep, indent=1))
    return added


def _list_one(platform: str, url: str, limit: int) -> list[dict]:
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
            "uploader_handle": e.get("uploader_id") or e.get("channel_id") or "",
            "duration": e.get("duration"),
            "description": (e.get("description") or "")[:500],
            "source": url,
            "views": e.get("view_count") or 0,
            "timestamp": e.get("timestamp"),
        })
    print(f"[sources] {url}: {len(out)} videos")
    return out


def list_candidates(cfg: dict) -> list[dict]:
    """All sources are read in parallel (about 150 accounts/hashtags/searches)."""
    import time
    from concurrent.futures import ThreadPoolExecutor
    src = cfg["sources"]
    limit = src.get("per_source_limit", 15)
    extra = profile_creator_urls(cfg) + discovered_creator_urls(cfg)
    jobs = [("youtube", u) for u in src.get("youtube") or []]
    jobs += [("tiktok", u) for u in (src.get("tiktok") or []) + extra]
    t0 = time.time()
    with ThreadPoolExecutor(src.get("parallel_sources", 10)) as ex:
        results = list(ex.map(lambda j: _list_one(j[0], j[1], limit), jobs))
    out = [c for r in results for c in r]
    print(f"[sources] {len(jobs)} sources read in {time.time() - t0:.0f}s, {len(out)} videos")
    return out


def download(cand: dict, workdir: Path) -> dict | None:
    """Download one clip as mp4. Returns full metadata, or None on failure."""
    workdir.mkdir(parents=True, exist_ok=True)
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
        global LAST_ERROR
        LAST_ERROR = str(e)
        print(f"[download] {cand['url']}: {str(e)[:200]}")
        return None
    path = workdir / f"{safe}.mp4"
    if not path.exists():
        matches = list(workdir.glob(f"{safe}.*"))
        if not matches:
            return None
        path = matches[0]
    cand = dict(cand)
    cand["path"] = str(path)
    cand["title"] = info.get("title") or cand["title"]
    cand["description"] = (info.get("description") or cand["description"])[:500]
    cand["uploader"] = info.get("uploader") or info.get("channel") or cand["uploader"]
    cand["uploader_handle"] = info.get("uploader_id") or cand["uploader_handle"]
    cand["duration"] = info.get("duration") or cand["duration"]
    return cand
