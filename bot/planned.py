"""Planned posts: a given clip, with a given caption, at a given time (data/planned.json).

Each entry: {"at": "2026-12-14T09:00:00+01:00", "url": "...", "title": "...", "credit": "...",
             "tiktok": true, "done": false}
A run whose slot matches an entry's time posts that clip instead of searching one.
"""
import json
import re
from datetime import datetime

from . import dedupe, media, sources
from .state import ROOT

PLAN = ROOT / "data" / "planned.json"


def load() -> list[dict]:
    return json.loads(PLAN.read_text(encoding="utf-8")) if PLAN.exists() else []


def save(plan: list[dict]) -> None:
    PLAN.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def at(entry) -> datetime:
    return datetime.fromisoformat(entry["at"])


def due(plan, slot: datetime):
    """The not-yet-done entry planned for this exact slot (to the minute)."""
    for e in plan:
        if not e.get("done") and abs((at(e) - slot).total_seconds()) < 60:
            return e
    return None


def next_due(plan, now: datetime, early_min: int = 60, late_min: int = 90):
    """The entry a run started now should post: within the next hour, or missed < 90 min ago."""
    for e in sorted(plan, key=at):
        delta = (at(e) - now).total_seconds() / 60
        if not e.get("done") and -late_min <= delta <= early_min:
            return e
    return None


def key(entry) -> str:
    m = re.search(r"(?:v=|youtu\.be/|shorts/|video/)([\w-]+)", entry["url"])
    platform = "tiktok" if "tiktok.com" in entry["url"] else "youtube"
    return f"{platform}:{m.group(1) if m else re.sub(r'\W', '', entry['url'])[-20:]}"


def credit_name(clip, url="") -> str:
    """The creator's @name, never a numeric account id (TikTok's uploader_id is a number)."""
    m = re.search(r"tiktok\.com/@([\w.]+)/", url or "")
    names = [m.group(1) if m and m.group(1) != "_" else "",
             clip.get("uploader_handle"), clip.get("uploader"), clip.get("channel")]
    for n in names:
        n = (n or "").strip().lstrip("@")
        if n and not n.isdigit() and not (n.startswith(("MS4w", "UC")) and len(n) > 20) and " " not in n:
            return n
    for n in names[1:]:                                   # a display name is better than a number
        n = (n or "").strip().lstrip("@")
        if n and not n.isdigit() and not (n.startswith(("MS4w", "UC")) and len(n) > 20):
            return n
    return ""


def prepare(entry, workdir) -> dict:
    """Download the planned clip; returns a clip ready for main.publish()."""
    k = key(entry)
    cand = {"key": k, "platform": k.split(":")[0], "url": entry["url"], "title": entry.get("title", ""),
            "uploader": entry.get("credit", ""), "uploader_handle": "", "duration": None,
            "description": "", "source": "planned"}
    clip = sources.download(cand, workdir)
    if not clip:
        raise RuntimeError(f"download failed: {sources.LAST_ERROR[:200]}")
    from .judge import clean_caption
    title = entry.get("title") or clean_caption(clip)               # a link alone is enough:
    credit = entry.get("credit") or credit_name(clip, entry["url"])
    clip.update(caption=title, title=title, uploader=credit,
                uploader_handle="", label="planned", fit_score=None, plan_at=entry["at"],
                skip_tiktok=not entry.get("tiktok", True))
    clip["hashes"] = dedupe.frame_hashes(media.frames(clip["path"], workdir / "frames"))
    return clip


def keys(plan) -> set:
    return {key(e) for e in plan if e.get("url")}


def history_entries(plan, skip=None) -> list[dict]:
    """Planned clips not posted yet count for the variety rules of searched clips
    (creator, style, topic), as if they were already posted on their day."""
    return [{"key": key(e), "url": e["url"], "title": e.get("title", ""), "uploader": e.get("credit", ""),
             "description": e.get("kind", ""), "hashes": [], "posted_at": e["at"]}
            for e in plan if e.get("url") and not e.get("done") and e is not skip]
