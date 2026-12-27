"""What you publish yourself, in data/manual.json: the bot never publishes the same video again.

The videos you put on your TikTok by hand: learn() adds them when it sees them on your profile
("source": "your TikTok").

The links you sent from your PC (scripts/clipboard_poster.py):
- status "posted": already published from your PC (e.g. Astartes II)
- status "queued": uploaded to Instagram but NOT published; the daily run publishes
  it at the next 12:00 / 12:01 slot instead of a searched clip.
Instagram deletes unpublished uploads after 24 h, so a queued item must be used
within that time (the PC only queues for the next day's 2 slots).
"""
import json
import re
from datetime import datetime, timedelta, timezone

from .state import ROOT

MANUAL = ROOT / "data" / "manual.json"
MAX_AGE = timedelta(hours=23, minutes=30)
YOURS = "your TikTok"
TRIES = 3           # runs that try to look at the pictures of a video you published
CREDIT = re.compile(r"all\s+credits?\s+(?:go(?:es)?\s+)?to\s*:?\s*@?([\w.]+)", re.I)


def load() -> list[dict]:
    if MANUAL.exists():
        return json.loads(MANUAL.read_text()).get("items", [])
    return []


def ready_queue(hist: dict, now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    items = load()
    done = {p["key"] for p in hist["posted"]} | {i["key"] for i in items if i.get("status") == "posted"}
    out = []
    for it in items:
        if it.get("status") != "queued" or it["key"] in done:
            continue
        up = datetime.fromisoformat(it["uploaded_at"])
        if now - up > MAX_AGE:
            continue
        out.append(it)
    return sorted(out, key=lambda it: it["uploaded_at"])


def as_history_entries() -> list[dict]:
    """Everything sent from the PC counts for duplicate and variety checks."""
    return [{"key": it["key"], "url": it.get("url", ""), "title": it.get("title", ""),
             "uploader": it.get("uploader", ""), "hashes": it.get("hashes", []),
             "posted_at": it.get("posted_at") or it.get("uploaded_at")} for it in load()]


def again(cfg: dict, waiting: list[dict]) -> set:
    """The clips that wait although you have just published the same video by hand."""
    from . import dedupe
    d, yours = cfg["dedupe"], [i for i in load() if i.get("source") == YOURS and i.get("hashes")]
    out = {i["key"]: same["title"] for i in waiting
           if (same := dedupe.is_duplicate(i.get("hashes") or [], yours, d["frame_distance"], d["matching_frames"]))}
    for key, title in out.items():
        print(f"you published it yourself, it leaves the queue: {key} ({title[:60]})")
    return set(out)


def echoes(cfg: dict, waiting: list[dict], now: datetime) -> set:
    """The clips that tell a scene you have just published by hand: they can wait for some days."""
    from . import variety
    yours = [{"key": i["key"], "title": i["title"], "posted_at": i["posted_at"]} for i in load() if i.get("source") == YOURS]
    return {i["key"] for i in waiting if (at := datetime.fromisoformat(i["at"])) > now + timedelta(hours=1)
            and i.get("label") != "planned" and variety.same_scene(cfg, i, yours, at)}


def learn(hist: dict, queue: dict, profile: dict | None, now: datetime) -> int:
    """Notes the videos of your TikTok that the bot did not publish: their title, the creator you
    credit, and a print of their pictures. Returns how many are new."""
    from . import dedupe, media, sources
    from .main import WORK
    items, new = load(), 0
    noted = {i["key"]: i for i in items}
    ours = {str((p.get("results") or {}).get("tiktok", "")) for p in hist["posted"]}
    # one of the bot's may not be recognised yet: its time is the same as that of a clip that waits
    soon = [datetime.fromisoformat(i["at"]) for i in queue["items"] if i["state"] != "published"]
    changed = False
    for v in (profile or {}).get("videos", []):
        key, at = f"tiktok:{v['id']}", datetime.fromisoformat(v["t"])
        it = noted.get(key)
        if str(v["id"]) in ours or it and (it["hashes"] or it.get("tries", 0) >= TRIES):
            continue
        if not it and (now - at < timedelta(hours=1) or any(abs(at - s) < timedelta(minutes=45) for s in soon)):
            continue
        if not it:
            credit = CREDIT.search(v["title"])
            it = {"key": key, "url": v["link"], "title": CREDIT.split(v["title"])[0].strip()[:200],
                  "uploader": credit.group(1).rstrip(".") if credit else "", "hashes": [], "status": "posted",
                  "source": YOURS, "posted_at": v["t"]}
            items.append(it)
            new += 1
        it["tries"], changed = it.get("tries", 0) + 1, True
        try:
            clip = sources.download({"key": key, "platform": "tiktok", "url": v["link"], "title": it["title"], "description": "",
                                     "uploader": "", "uploader_handle": "", "duration": v.get("duration")}, WORK)
            if clip:
                it["hashes"] = dedupe.frame_hashes(media.frames(clip["path"], WORK / "frames"))
        except Exception as e:                      # its title is enough for now, another try at the next run
            print(f"your video {key}: pictures not read ({str(e)[:120]})")
        print(f"you published this one: {it['title'][:70]} ({len(it['hashes'])} pictures noted)")
    if changed:
        MANUAL.write_text(json.dumps({"items": items}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return new
