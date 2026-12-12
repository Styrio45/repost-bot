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
        if re.fullmatch(r"[a-z0-9._]{3,24}", h) and h not in have and h not in ("warhammer", "og", "creator"):
            urls.append(f"https://www.tiktok.com/@{h}")
    return urls[: cfg["sources"].get("max_profile_creators", 40)]


def list_candidates(cfg: dict) -> list[dict]:
    src = cfg["sources"]
    limit = src.get("per_source_limit", 15)
    out = []
    extra = profile_creator_urls(cfg)
    for platform in ("youtube", "tiktok"):
        for url in (src.get(platform) or []) + (extra if platform == "tiktok" else []):
            opts = _base_opts() | {"extract_flat": "in_playlist", "playlistend": limit}
            try:
                info = _extract(url, opts)
            except Exception as e:  # one broken source shouldn't stop the run
                print(f"[sources] {url}: {e}")
                continue
            if not info:
                print(f"[sources] {url}: nothing returned")
                continue
            entries = list(info.get("entries") or [info])
            before = len(out)
            for e in entries[:limit]:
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
                })
            print(f"[sources] {url}: {len(out) - before} videos")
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
