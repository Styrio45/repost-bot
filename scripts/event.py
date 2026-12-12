"""Event mode: repost a big release (e.g. Astartes II) as soon as it is out,
in full, split into parts if it's too long for one Reel.

Runs every 10 minutes during the event window ("Event watch" workflow), or
on demand with a URL (YouTube link, Google Drive share link or direct .mp4 link).
"""
import math
import os
import re
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from yt_dlp import YoutubeDL

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from bot import dedupe, media  # noqa: E402
from bot.sources import _base_opts  # noqa: E402
from bot.state import load_config, load_history, save_history  # noqa: E402

WORK = ROOT / "work" / "event"


def log(m):
    print(f"{datetime.now():%H:%M:%S} {m}", flush=True)


def flat(url, limit=15):
    opts = _base_opts() | {"extract_flat": "in_playlist", "playlistend": limit}
    try:
        with YoutubeDL(opts) as y:
            info = y.extract_info(url, download=False) or {}
    except Exception as e:
        log(f"search failed {url}: {e}")
        return []
    return [e for e in (info.get("entries") or []) if e]


def find_release(ev):
    """Return (video_id, title, channel) of the release, or None if it's not out yet.

    Only an upload from the same channel as the trailer counts (never a re-upload).
    """
    title_re = re.compile(ev["title_regex"], re.I)
    excl = re.compile(ev.get("exclude_regex") or r"$^", re.I)
    found, channel_id, channel = [], ev.get("channel_id"), ev.get("channel_name")
    for q in ev.get("search", []):
        for e in flat(q):
            if e.get("id") == ev.get("trailer_id") and not channel_id:
                channel_id, channel = e.get("channel_id"), e.get("channel") or e.get("uploader")
                log(f"trailer found on channel {channel} ({channel_id})")
            found.append(e)
    if not channel_id:
        log("could not find the trailer's channel yet")
        return None
    found += flat(f"https://www.youtube.com/channel/{channel_id}/videos", 10)
    for e in found:
        t, d = e.get("title") or "", e.get("duration") or 0
        if e.get("id") == ev.get("trailer_id") or not title_re.search(t) or excl.search(t):
            continue
        if d and d < ev.get("min_duration_sec", 300):
            continue
        if e.get("channel_id") and e["channel_id"] != channel_id:
            continue
        return e["id"], t, e.get("channel") or channel or ""
    return None


def tiktok_clip(ev, out: Path):
    """Release-day fallback: the most viewed English TikTok clip of the release
    (YouTube often blocks downloads from GitHub). Returns (path, uploader, url) or None."""
    from bot.sources import _list_one
    from bot import language
    from bot.state import load_config
    cfg = load_config()
    title_re = re.compile(ev["title_regex"], re.I)
    excl = re.compile(ev.get("exclude_regex") or r"$^", re.I)
    seen = []
    for tag in ev.get("tiktok_tags", []):
        seen += _list_one("tiktok", f"https://www.tiktok.com/tag/{tag}", 30)
    since = ev.get("release_date")
    cands = []
    for c in seen:
        text = f"{c.get('title', '')} {c.get('description', '')}"
        if not title_re.search(text) or excl.search(text) or language.check(cfg, c):
            continue
        if since and c.get("timestamp") and datetime.fromtimestamp(c["timestamp"]).date().isoformat() < since:
            continue                    # older than the release: trailer / teaser clips
        cands.append(c)
    cands.sort(key=lambda c: -(c.get("views") or 0))
    log(f"TikTok fallback: {len(cands)} matching clip(s)")
    for c in cands[:5]:
        try:
            p = download(c["url"], out)
        except Exception as e:
            log(f"  {c['url']}: {str(e)[:120]}")
            continue
        if media.probe(str(p))["duration"] >= ev.get("min_tiktok_clip_sec", 20):
            return p, c.get("uploader", ""), c["url"]
    return None


def download(url: str, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    if "drive.google.com" in url:
        import gdown
        gdown.download(url, str(out), quiet=False, fuzzy=True)
    elif re.search(r"youtu\.?be", url):
        opts = _base_opts() | {"format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b",
                               "merge_output_format": "mp4", "outtmpl": str(out.with_suffix(".%(ext)s")),
                               "ignoreerrors": False}
        with YoutubeDL(opts) as y:
            y.extract_info(url, download=True)
        if not out.exists():
            out = next(out.parent.glob(out.stem + ".*"))
    else:
        with requests.get(url, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(out, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    return out


def split(path: Path, part_max: float) -> list[Path]:
    """Equal parts of at most part_max seconds; each cut moved to the nearest scene change."""
    dur = media.probe(str(path))["duration"]
    n = max(1, math.ceil(dur / part_max))
    if n == 1:
        return [path]
    cuts = media.scene_changes(str(path))
    bounds = [0.0]
    for k in range(1, n):
        target = k * dur / n
        near = [c for c in cuts if abs(c - target) <= 20 and c - bounds[-1] > 20
                and (c - bounds[-1]) <= part_max]
        bounds.append(min(near, key=lambda c: abs(c - target)) if near else target)
    bounds.append(dur)
    parts = []
    for i in range(n):
        out = path.with_name(f"{path.stem}_part{i + 1}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{bounds[i]:.2f}", "-i", str(path),
                        "-t", f"{bounds[i + 1] - bounds[i]:.2f}", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)],
                       check=True)
        parts.append(out)
    return parts


def main():
    cfg = load_config()
    ev = cfg.get("event") or {}
    manual_url = (os.environ.get("EVENT_URL") or "").strip()
    today = datetime.now(ZoneInfo(cfg["timezone"])).date()
    if not manual_url:
        if not ev.get("enabled"):
            log("event mode off"); return
        if not (date.fromisoformat(ev["watch_from"]) <= today <= date.fromisoformat(ev["watch_until"])):
            log(f"outside the watch window {ev['watch_from']} - {ev['watch_until']}"); return

    if not cfg.get("live", False):
        log("NOT LIVE: set 'live: true' in config.yaml to allow real posts. Nothing posted.")
        return
    hist = load_history()
    events = hist.setdefault("events", {})
    pending = [k for k, v in events.items() if v.get("parts_done", 0) < v.get("parts", 1)]

    if manual_url:
        m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", manual_url)
        vid = m.group(1) if m else re.sub(r"\W", "", manual_url)[-20:]
        title = ev.get("name", "Video")
        channel = ev.get("credit") or ev.get("channel_name") or ""
        url = manual_url
    elif pending:                                   # resume an interrupted event
        vid = pending[0]
        title, channel, url = events[vid]["title"], events[vid]["channel"], events[vid]["url"]
    else:
        if any(v.get("parts_done") == v.get("parts") for v in events.values()):
            log("already posted, nothing to do"); return
        from bot import manual
        title_re = re.compile(ev["title_regex"], re.I)
        if any(i.get("status") == "posted" and title_re.search(i.get("title", "") + " " + i.get("caption", ""))
               for i in manual.load()):
            log(f"{ev.get('name')} was already posted from your PC, nothing to do"); return
        rel = find_release(ev)
        if rel:
            vid, title, channel = rel
            url = f"https://www.youtube.com/watch?v={vid}"
            log(f"RELEASE FOUND: {title} by {channel} -> {url}")
        elif ev.get("release_date") and today.isoformat() >= ev["release_date"]:
            # not visible on YouTube from here: look for clips of it on TikTok
            vid, title, channel, url = "release-tiktok", ev.get("name", "Video"), ev.get("channel_name") or "", ""
            log("release not found on YouTube from GitHub; looking on TikTok")
        else:
            log(f"{ev.get('name')} is not out yet"); return

    rec = events.setdefault(vid, {"title": title, "channel": channel, "url": url, "parts_done": 0})
    save_history(hist)

    try:
        if not url:
            raise RuntimeError("no YouTube link")
        src = download(url, WORK / f"{vid}.mp4")
    except Exception as e:
        log(f"download failed ({str(e)[:150]}); trying a TikTok clip of the release")
        got = tiktok_clip(ev, WORK / f"{vid}_tiktok.mp4")
        if not got:
            log("no usable TikTok clip yet; next run (10 min) tries again")
            return
        src, tt_creator, tt_url = got
        rec["source_clip"] = tt_url
        if not channel and not ev.get("credit"):
            channel = tt_creator
        log(f"using TikTok clip {tt_url} (by {tt_creator}); credit stays with {channel or ev.get('credit')}")
    if ev.get("mode", "best") == "best":
        parts = [Path(media.best_segment(str(src), ev.get("best_part_sec", 90)))]
        log(f"kept the most action-packed {ev.get('best_part_sec', 90)} s")
    else:
        parts = split(src, ev.get("part_max_sec", 180))
    rec["parts"] = len(parts)
    save_history(hist)
    log(f"downloaded {media.probe(str(src))['duration']:.0f}s -> {len(parts)} part(s)")

    from bot.posters import instagram, tiktok
    credit = ev.get("credit") or channel
    tags = " ".join(ev.get("hashtags") or cfg["caption"]["hashtags"])
    name = ev.get("name") or title
    t = cfg["targets"]
    for i, part in enumerate(parts, 1):
        if i <= rec["parts_done"]:
            continue
        head = f"{name} — Part {i}/{len(parts)}" if len(parts) > 1 else name
        caption = "\n".join(x for x in [head, f"All credits to {credit}" if credit else "", tags] if x)
        vpath = media.make_vertical(str(part))
        results, errors = {}, {}
        if t.get("instagram", {}).get("enabled"):
            try:
                results["instagram"] = instagram.post(vpath, caption, t["instagram"])
                log(f"Instagram part {i}/{len(parts)} posted ({results['instagram']})")
                if t["instagram"].get("also_story"):
                    try:
                        results["instagram_story"] = instagram.post_story(vpath, t["instagram"])
                        log("Instagram Story posted")
                    except Exception as e:
                        log(f"Instagram Story FAILED: {e}")
            except Exception as e:
                errors["instagram"] = str(e)[:400]; log(f"Instagram part {i} FAILED: {e}")
        if t.get("tiktok", {}).get("enabled") and os.environ.get("TIKTOK_REFRESH_TOKEN"):
            try:
                results["tiktok"] = tiktok.post(vpath, caption, t["tiktok"])
                log(f"TikTok part {i}/{len(parts)} posted")
            except Exception as e:
                errors["tiktok"] = str(e)[:400]; log(f"TikTok part {i} FAILED: {e}")
        if not results:
            log("nothing could be posted; stopping so the next run retries this part")
            save_history(hist)
            sys.exit(1)
        frames = media.frames(str(part), WORK / "frames")
        hist["posted"].append({
            "key": f"event:{vid}:{i}", "url": url, "title": head, "uploader": credit, "label": "event",
            "fit_score": None, "hashes": dedupe.frame_hashes(frames),
            "posted_at": datetime.now(ZoneInfo(cfg["timezone"])).isoformat(timespec="seconds"),
            "results": results, "errors": errors})
        rec["parts_done"] = i
        save_history(hist)
        if i < len(parts):
            time.sleep(ev.get("gap_minutes", 3) * 60)
    # the normal bot must never pick this video again
    hist["rejected"][f"youtube:{vid}"] = f"event {name} already posted"
    save_history(hist)
    log("event done")


if __name__ == "__main__":
    main()
