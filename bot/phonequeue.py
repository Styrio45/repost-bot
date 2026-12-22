"""Your own Buffer: a week of clips ready to publish from your phone or your computer.

docs/data/queue.json is the queue, one clip per posting time. The videos wait in the GitHub
release "queue"; the Android app downloads them in advance, reminds you at the exact time and
opens TikTok with the video and the caption. Each run here:
  1. looks at your TikTok profile to see what was really published;
  2. gives a later slot to clips that were not;
  3. prepares new clips until every slot of the coming week has one.

    python -m bot.phonequeue --check    # 1 and 2 only
"""
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from . import campaign, incidents, manual, media, planned, status, variety
from .state import ROOT, load_config, load_history, save_history

QUEUE = ROOT / "docs" / "data" / "queue.json"
API = "https://api.github.com"
TAG = "queue"
MISSED_AFTER = timedelta(hours=12)      # a clip can be published late, until this long after its slot
KEEP_DONE = timedelta(days=2)           # published clips stay visible in the app this long


def _when(text) -> datetime:
    t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def load() -> dict:
    if QUEUE.exists():
        return json.loads(QUEUE.read_text(encoding="utf-8"))
    return {"items": []}


def save(cfg: dict, hist: dict, q: dict) -> None:
    q["items"].sort(key=lambda i: i["ts"])
    if q["items"]:
        hist.setdefault("queue_start", q["items"][0]["at"][:10])
    start = hist.get("queue_start")
    done = sum(1 for p in hist["posted"] if str((p.get("results") or {}).get("tiktok", "")).isdigit()
               and str(p.get("posted_at"))[:10] >= (start or "9"))
    out = {"updated": datetime.now(ZoneInfo(cfg["timezone"])).isoformat(timespec="seconds"),
           "account": cfg["targets"]["tiktok"].get("account", ""), "times": cfg["post_times"],
           "goal": {"start": start, "days": cfg["targets"]["tiktok"].get("goal_days", 190),
                    "per_day": len(cfg["post_times"]), "done": done},
           "items": q["items"]}
    old = load()
    if {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in out.items() if k != "updated"}:
        return                                              # nothing new: no useless commit
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    QUEUE.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def waiting(q: dict) -> list[dict]:
    return [i for i in q["items"] if i["state"] != "published"]


def as_history_entries(q: dict) -> list[dict]:
    """Queued clips count for the duplicate and variety rules as if they were already posted."""
    return [{"key": i["key"], "url": i["source"], "title": i["title"], "uploader": i["creator"],
             "description": i.get("tags", ""), "hashes": i.get("hashes", []), "posted_at": i["at"]}
            for i in waiting(q)]


# ---------- videos: assets of one GitHub release ----------

class Release:
    def __init__(self, tag: str = TAG):
        self.repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
        self.h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                  "X-GitHub-Api-Version": "2022-11-28"}
        r = requests.get(f"{API}/repos/{self.repo}/releases/tags/{tag}", headers=self.h, timeout=60)
        if r.status_code == 404:
            r = requests.post(f"{API}/repos/{self.repo}/releases", headers=self.h, timeout=60, json={
                "tag_name": tag, "name": "File d'attente TikTok", "prerelease": True, "make_latest": "false",
                "body": "Vidéos en attente pour l'application Astra posts. Supprimées après publication."})
        r.raise_for_status()
        self.id = r.json()["id"]

    def assets(self) -> dict[str, int]:
        out, page = {}, 1
        while True:
            r = requests.get(f"{API}/repos/{self.repo}/releases/{self.id}/assets", headers=self.h, timeout=60,
                             params={"per_page": 100, "page": page})
            r.raise_for_status()
            out.update({a["name"]: a["id"] for a in r.json()})
            if len(r.json()) < 100:
                return out
            page += 1

    def delete(self, asset_id: int) -> None:
        requests.delete(f"{API}/repos/{self.repo}/releases/assets/{asset_id}", headers=self.h, timeout=60)

    def upload(self, path: str, name: str, kind: str) -> str:
        """Returns the public download address."""
        for attempt in range(3):
            with open(path, "rb") as f:
                r = requests.post(f"https://uploads.github.com/repos/{self.repo}/releases/{self.id}/assets",
                                  headers=self.h | {"Content-Type": kind}, params={"name": name}, data=f, timeout=600)
            if r.status_code == 201:
                return r.json()["browser_download_url"]
            old = self.assets().get(name)                   # same name: left by an interrupted run
            if old:
                self.delete(old)
        raise RuntimeError(f"video not stored on GitHub: HTTP {r.status_code} {r.text[:150]}")

    def clean(self, q: dict) -> None:
        """Deletes the videos of clips that no longer wait."""
        keep = {f"{i['id']}.{ext}" for i in waiting(q) for ext in ("mp4", "jpg")} | \
               {f"{i['id']}.jpg" for i in q["items"]}
        for name, asset in self.assets().items():
            if name not in keep:
                self.delete(asset)


# ---------- what was really published ----------

def _norm(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def likeness(item: dict, video: dict) -> float:
    """How much a video of your profile looks like this clip (0 = another video). The hashtags
    don't count: every caption has almost the same ones."""
    if _when(video["t"]) < _when(item["added"]) - timedelta(minutes=10):
        return 0.0                                          # older than the clip's arrival in the queue
    raw, text = (video.get("title") or "").lower(), _norm(video.get("title"))
    if re.fullmatch(r"tiktok video \d+", text):             # what yt-dlp writes for an empty caption
        raw = text = ""
    title = _norm(item["title"])
    head = re.split(r"\ball credits? to\b", text)[0].strip()   # its own title line
    same_title = max([SequenceMatcher(None, x, y, autojunk=False).ratio() for x, y in
                      ((title, head), (title, text[:len(title)]))]
                     + [SequenceMatcher(None, title[:len(head)], head, autojunk=False).ratio()] * (len(head) >= 12)
                     ) if title and text else 0.0
    credit = bool(item["creator"]) and bool(re.search(rf"(?<![\w.]){re.escape(item['creator'].lower())}(?!\w)", raw))
    gap = abs(video["duration"] - item["duration"]) if video.get("duration") else 99
    same_length, late = gap <= 1.5, (_when(video["t"]) - _when(item["at"])).total_seconds() / 3600
    if not (credit and (same_length or same_title >= 0.75) or same_title >= 0.75 and same_length
            or same_title >= 0.9 and len(title) >= 8 or not text and same_length and -1 <= late <= 12):
        return 0.0
    return (2 * credit + 2 * same_title * (same_title >= 0.75) + (1.5 - gap / 3) * same_length
            + 0.5 / (1 + abs(late) / 6))                    # twins: the one planned at that time


def confirm(cfg: dict, hist: dict, q: dict, profile: dict | None, now: datetime) -> int:
    """Marks the clips seen on the profile as published (history, live status). Returns how many."""
    if not profile:
        return 0
    tz = ZoneInfo(cfg["timezone"])
    free = [v for v in profile["videos"] if str(v["id"]) not in
            {str((p.get("results") or {}).get("tiktok", "")) for p in hist["posted"]}]
    pairs = sorted(((likeness(i, v), n, i, v) for i in waiting(q) for n, v in enumerate(free)),
                   key=lambda x: (-x[0], x[2]["ts"], x[1]))
    found, used = {}, set()                                 # the surest pairs first, each video once
    for score, n, i, v in pairs:
        if score and i["id"] not in found and n not in used:
            found[i["id"]] = v
            used.add(n)
    n = 0
    for i in sorted(waiting(q), key=lambda i: i["ts"]):
        v = found.get(i["id"])
        if not v:
            seen_after = _when(i["at"]) + timedelta(minutes=30)
            if now >= seen_after and _when(i.get("checked") or i["added"]) < seen_after:
                i["checked"] = now.isoformat(timespec="seconds")   # the profile was read after its slot: not there
            continue
        i.update(state="published", link=v["link"], published_at=v["t"])
        hist["posted"].append({
            "key": i["key"], "url": i["source"], "title": i["title"], "uploader": i["creator"],
            "label": i.get("label"), "fit_score": i.get("fit_score"), "hashes": i.get("hashes", []),
            "posted_at": _when(v["t"]).astimezone(tz).isoformat(timespec="seconds"),
            "results": {"tiktok": str(v["id"])}, "errors": {}, "link": v["link"]})
        hist.setdefault("post_slots", []).append(i["at"])
        status.update(_when(i["at"]).astimezone(tz), "posted", i["title"], i["creator"],
                      detail="publié sur TikTok", link=v["link"])
        print(f"published: {i['key']} {v['link']}")
        n += 1
    return n


def move_missed(cfg: dict, hist: dict, q: dict, now: datetime) -> None:
    """Clips that are not on the profile long after their slot get a new one; after two misses
    they leave the queue. When the profile cannot be read they are counted as published, so
    that nothing is ever posted twice."""
    tz = ZoneInfo(cfg["timezone"])
    for i in sorted(waiting(q), key=lambda i: i["ts"]):
        slot = _when(i["at"])
        if now < slot + MISSED_AFTER:
            continue
        if _when(i.get("checked") or i["added"]) < slot + timedelta(minutes=30):
            if now > slot + timedelta(days=2):
                print(f"profile unreadable for 2 days: {i['key']} counted as published")
                q["items"].remove(i)
                hist["posted"].append({"key": i["key"], "url": i["source"], "title": i["title"],
                                       "uploader": i["creator"], "hashes": i.get("hashes", []), "posted_at": i["at"],
                                       "results": {"tiktok": "unverified"}, "errors": {}})
            continue
        i["missed"] = i.get("missed", 0) + 1
        if i["missed"] >= 2:
            q["items"].remove(i)
            hist["rejected"][i["key"]] = "not published twice: you skipped it"
            print(f"dropped after two misses: {i['key']}")
            continue
        new = next(iter(free_slots(cfg, hist, q, now, days=60)), None)
        if not new:
            continue
        status.update(slot.astimezone(tz), "failed", i["title"], i["creator"],
                      detail=f"pas publié : reporté au {new:%d/%m à %H:%M}")
        i.update(at=new.isoformat(timespec="seconds"), ts=int(new.timestamp()), state="ready")
        print(f"not published, moved to {new:%d/%m %H:%M}: {i['key']}")


# ---------- filling the queue ----------

def free_slots(cfg: dict, hist: dict, q: dict, now: datetime, days: int) -> list[datetime]:
    taken = [_when(i["at"]) for i in q["items"]] + [_when(x) for x in hist.get("post_slots", [])]
    today = now.astimezone(ZoneInfo(cfg["timezone"])).date()
    return [s for d in range(days) for s in campaign.slot_times(cfg, today + timedelta(days=d))
            if s > now + timedelta(minutes=10) and
            not any(abs((s - t).total_seconds()) < 45 * 60 for t in taken)]


def make_room(cfg: dict, hist: dict, q: dict, plan: list, now: datetime) -> None:
    """A clip you planned yourself keeps its time: the bot's clip that has it goes to a later slot."""
    for e in plan:
        if e.get("done") or not now < planned.at(e) < now + timedelta(days=8):
            continue
        for i in waiting(q):
            if abs(i["ts"] - planned.at(e).timestamp()) < 60 and i.get("label") != "planned":
                new = next(iter(free_slots(cfg, hist, q, now, days=60)), None)
                if new:
                    i.update(at=new.isoformat(timespec="seconds"), ts=int(new.timestamp()))
                    print(f"moved to {new:%d/%m %H:%M}, its time is for your planned clip: {i['key']}")


def retire(cfg: dict, hist: dict) -> None:
    """Buffer publishes from now on: the clips waiting here go back to the reserve, so that none
    is published twice."""
    q = load()
    if not waiting(q):
        return
    print(f"Buffer took over: {len(waiting(q))} clips leave the phone queue")
    q["items"] = [i for i in q["items"] if i["state"] == "published"]
    save(cfg, hist, q)
    try:
        Release().clean(q)
    except Exception as e:                                  # only housekeeping
        print(f"old videos not deleted: {str(e)[:150]}")


def add(cfg: dict, q: dict, rel: "Release", clip: dict, slot: datetime) -> dict:
    """Stores the clip's video and puts the clip in the queue."""
    from .main import build_caption
    platform, vid = clip["key"].split(":", 1)
    cid = platform[0] + re.sub(r"[^A-Za-z0-9_-]", "", vid)[-60:]
    video, thumb = media.for_tiktok(clip["path"]), media.thumbnail(clip["path"])
    data = Path(video).read_bytes()
    title, caption = build_caption(cfg, clip, "tiktok")
    local = slot.astimezone(ZoneInfo(cfg["timezone"]))
    item = {
        "id": cid, "at": local.isoformat(timespec="seconds"), "ts": int(slot.timestamp()), "state": "ready",
        "title": title, "creator": (clip.get("uploader") or "").lstrip("@"), "caption": caption,
        "video": rel.upload(video, f"{cid}.mp4", "video/mp4"),
        "thumb": rel.upload(thumb, f"{cid}.jpg", "image/jpeg") if thumb else None,
        "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        "duration": round(media.probe(video)["duration"], 1), "source": clip["url"], "link": None, "published_at": None,
        "key": clip["key"], "tags": (clip.get("description") or "")[:200], "hashes": clip["hashes"],
        "label": clip.get("label"), "fit_score": clip.get("fit_score"),
        "added": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    q["items"].append(item)
    return item


def fill(cfg: dict, hist: dict, q: dict, now: datetime, now_count: int = 0) -> int:
    """Gives every coming slot a clip. now_count: clips to publish right now. Returns the failures."""
    from . import pool
    from .main import WORK
    from .queueing import choose
    tz = ZoneInfo(cfg["timezone"])
    plan = planned.load()
    if now_count:
        slots = [now + timedelta(minutes=1 + k) for k in range(min(now_count, 5))]
    else:
        size = cfg["targets"]["tiktok"].get("queue_size", 21)
        room = max(size - len(waiting(q)), 0)
        slots = free_slots(cfg, hist, q, now, days=size // len(cfg["post_times"]) + 1)[:room]
    if not now_count:                                       # posts you planned at other times
        make_room(cfg, hist, q, plan, now)
        taken = slots + [_when(i["at"]) for i in q["items"]]
        slots = sorted(slots + [t for t in (planned.at(e) for e in plan if not e.get("done"))
                                if now < t < now + timedelta(days=8)
                                and not any(abs((t - x).total_seconds()) < 60 for x in taken)])
    print(f"queue: {len(waiting(q))} clips waiting, {len(slots)} to prepare")
    if not slots:
        return 0
    rel, failures, bad = Release(), 0, set()
    cands = pool.candidates(cfg, hist)
    for slot in slots:
        clip = None
        try:
            clip, entry = choose(cfg, hist, plan, slot, planned_ok=not now_count, cands=cands,
                                 extra=as_history_entries(q), exclude=bad | {i["key"] for i in q["items"]})
            if not clip:
                print("no clip available for this slot")
                break
            item = add(cfg, q, rel, clip, slot)
        except Exception as e:
            print(f"not queued {clip['key'] if clip else 'for this slot'}: {str(e)[:300]}")
            incidents.record("queue", str(e)[:200], "unresolved")
            if clip:
                bad.add(clip["key"])
            failures += 1
            if failures >= 3:
                break
            continue
        if entry:
            entry["done"], entry["result"] = True, "queued"
            planned.save(plan)
        save(cfg, hist, q)                                        # an interrupted run keeps what is ready
        save_history(hist)
        status.update(slot.astimezone(tz), "pending", item["title"], item["creator"],
                      detail="prêt : à publier depuis ton application")
        print(f"ready for {slot.astimezone(tz):%d/%m %H:%M}: {item['key']}\n{item['caption']}")
    shutil.rmtree(WORK, ignore_errors=True)
    return failures


def run(cfg: dict, hist: dict, now_count: int = 0, prepare: bool = True) -> None:
    from . import appdata
    now = datetime.now(timezone.utc).replace(microsecond=0)
    q = load()
    profile = appdata.read_profile(cfg)
    print(f"TikTok profile: {len(profile['videos'])} videos" if profile else "TikTok profile not readable this time")
    confirm(cfg, hist, q, profile, now)
    move_missed(cfg, hist, q, now)
    q["items"] = [i for i in q["items"] if i["state"] != "published" or _when(i["published_at"]) > now - KEEP_DONE]
    save(cfg, hist, q)
    save_history(hist)
    failures = fill(cfg, hist, q, now, now_count) if prepare else 0
    if prepare and len(waiting(q)) < 2 * len(cfg["post_times"]):      # less than two days ahead
        print(f"::warning::only {len(waiting(q))} clips left in the queue")
        status.update(now.astimezone(ZoneInfo(cfg["timezone"])).replace(hour=0, minute=0, second=0), "failed",
                      "La file se vide", detail=f"{len(waiting(q))} clips prêts seulement")
        failures += 1
    try:
        if prepare:
            Release().clean(q)
    except Exception as e:                                  # only housekeeping
        print(f"old videos not deleted: {str(e)[:150]}")
    try:
        appdata.write(cfg, hist, profile, load())
    except Exception as e:                                  # the app keeps its last numbers
        print(f"::warning::app data not refreshed: {str(e)[:200]}")
    if failures:
        sys.exit(1)                                         # red run on GitHub so it is noticed


if __name__ == "__main__":
    run(load_config(), load_history(), prepare="--check" not in sys.argv)
