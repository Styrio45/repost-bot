"""Your queue: ten days of clips ready to go out, one per posting time (docs/data/queue.json).

The videos wait in the GitHub release "queue". With the secret BUFFER_API_KEY they go out by
themselves (bot/autopilot.py). Without it, or for a clip Buffer does not take, the Android app
downloads the video in advance, reminds you at the exact time and opens TikTok with the video and
the caption. Each run here:
  1. looks at your TikTok profile, and at Buffer, to see what was really published;
  2. gives a later slot to clips that were not;
  3. prepares new clips until every slot of these days has one: each kind of video has its number of posts a
     week, which follows your statistics (bot/trends.py); first those of YouTube that your computer has given
     (bot/youtube.py), then the ones you put aside (bot/aside.py), then the best of the reserve;
  4. gives Buffer the next ones.

    python -m bot.phonequeue --check    # 1 and 2 only, without asking Buffer
"""
import hashlib
import json
import re
import shutil
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

from . import aside, campaign, comments, dedupe, incidents, leftout, manual, media, planned, status, trends, variety, youtube
from .posters import buffer
from .state import ROOT, load_config, load_history, save_history
from .storage import Release

QUEUE = ROOT / "docs" / "data" / "queue.json"
MISSED_AFTER = timedelta(hours=12)      # a clip can be published late, until this long after its slot
KEEP_DONE = timedelta(days=2)           # published clips stay visible in the app this long
SWAP = 2                                # a kind takes the time of another when it is missing by that much more (variety.balance)


def when(text) -> datetime:
    t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _read() -> dict:
    return json.loads(QUEUE.read_text(encoding="utf-8")) if QUEUE.exists() else {"items": []}


def load() -> dict:
    """The file keeps the clips that go out by themselves in a list of their own ("auto"), so that
    an app that does not know them never reminds you about them. Here: all together."""
    q = _read()
    q["items"] = sorted(q["items"] + q.pop("auto", []), key=lambda i: i["ts"])
    return q


def save(cfg: dict, hist: dict, q: dict) -> None:
    q["items"].sort(key=lambda i: i["ts"])
    if q["items"]:
        hist.setdefault("queue_start", q["items"][0]["at"][:10])
    start = hist.get("queue_start")
    done = sum(1 for p in hist["posted"] if re.fullmatch(r"\d+|published", str((p.get("results") or {}).get("tiktok", "")))
               and str(p.get("posted_at"))[:10] >= (start or "9"))
    alone = [i for i in q["items"] if i.get("auto") and i["state"] != "published"]
    before = cfg["targets"]["tiktok"].get("goal_before")
    out = {"updated": datetime.now(ZoneInfo(cfg["timezone"])).isoformat(timespec="seconds"),
           "account": cfg["targets"]["tiktok"].get("account", ""), "times": cfg["post_times"],
           "mode": q.get("mode", "phone"),
           "goal": {"start": start, "days": cfg["targets"]["tiktok"].get("goal_days", 190),
                    "per_day": len(cfg["post_times"]), "done": done, **({"before": before} if before else {})},
           "items": [i for i in q["items"] if i not in alone], "auto": alone}
    out.update({k: q[k] for k in ("setup", "stopped", "silent") if q.get(k)})      # your steps; Buffer's problem
    old = _read()
    if {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in out.items() if k != "updated"}:
        return                                              # nothing new: no useless commit
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    QUEUE.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def waiting(q: dict) -> list[dict]:
    return [i for i in q["items"] if i["state"] != "published"]


def files(q: dict) -> set[str]:
    """What the app still needs: the videos of the clips that wait, and the picture of every clip it shows."""
    return {f"{i['id']}.{ext}" for i in waiting(q) for ext in ("mp4", "jpg")} | {f"{i['id']}.jpg" for i in q["items"]}


def as_history_entries(q: dict) -> list[dict]:
    """Queued clips count for the duplicate and variety rules as if they were already posted."""
    return [{"key": i["key"], "url": i["source"], "title": i["title"], "uploader": i["creator"],
             "description": i.get("tags", ""), "hashes": i.get("hashes", []), "posted_at": i["at"], "kind": i.get("kind"), "duration": i.get("duration")}
            for i in waiting(q)]


def note_kinds(cfg: dict, hist: dict, q: dict) -> None:
    """What is known about the clips that wait or that went out these days (narration, meme...): in the
    reserve, in your list."""
    from . import pool
    known = (pool.load().get("kinds") or {}) | {c["key"]: c["kind"] for c in aside.load()["clips"] if c.get("kind")}
    for x in q["items"] + hist["posted"][-60:]:
        if known.get(x["key"]):
            x["kind"] = known[x["key"]]
    for i, entry in zip(waiting(q), as_history_entries(q)):
        i.setdefault("kind", variety.kind(cfg, entry))


# ---------- what was really published ----------

def _norm(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def likeness(item: dict, video: dict) -> float:
    """How much a video of your profile looks like this clip (0 = another video). The hashtags
    don't count: every caption has almost the same ones."""
    if when(video["t"]) < when(item["added"]) - timedelta(minutes=10):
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
    same_length, late = gap <= 1.5, (when(video["t"]) - when(item["at"])).total_seconds() / 3600
    if not (credit and (same_length or same_title >= 0.75) or same_title >= 0.75 and same_length
            or same_title >= 0.9 and len(title) >= 8 or not text and same_length and -1 <= late <= 12):
        return 0.0
    return (2 * credit + 2 * same_title * (same_title >= 0.75) + (1.5 - gap / 3) * same_length
            + 0.5 / (1 + abs(late) / 6))                    # twins: the one planned at that time


def published(cfg: dict, hist: dict, i: dict, at: datetime, link: str | None, video_id: str) -> None:
    """This clip is online: queue, history (never posted again) and live status."""
    tz = ZoneInfo(cfg["timezone"])
    i.update(state="published", link=link, published_at=at.astimezone(tz).isoformat(timespec="seconds"))
    hist["posted"].append({
        "key": i["key"], "url": i["source"], "title": i["title"], "uploader": i["creator"],
        "label": i.get("label"), "fit_score": i.get("fit_score"), "hashes": i.get("hashes", []),
        "posted_at": i["published_at"], "results": {"tiktok": video_id}, "errors": {}, "link": link,
        **{k: i[k] for k in ("buffer", "kind", "number", "duration") if i.get(k)}})
    hist.setdefault("post_slots", []).append(i["at"])
    status.update(when(i["at"]).astimezone(tz), "posted", i["title"], i["creator"],
                  detail="publié sur TikTok", link=link or "")
    print(f"published: {i['key']} {link or ''}")


def confirm(cfg: dict, hist: dict, q: dict, profile: dict | None, now: datetime) -> int:
    """Marks the clips seen on the profile as published (history, live status). Returns how many."""
    if not profile:
        return 0
    free = [v for v in profile["videos"] if str(v["id"]) not in
            {str((p.get("results") or {}).get("tiktok", "")) for p in hist["posted"]}]
    # Buffer never publishes before the time: such a video is one of yours (manual.learn looks at its pictures)
    pairs = sorted(((likeness(i, v), n, i, v) for i in waiting(q) for n, v in enumerate(free)
                    if not i.get("auto") or when(v["t"]) > when(i["at"]) - timedelta(minutes=10)),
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
            seen_after = when(i["at"]) + timedelta(minutes=30)
            if now >= seen_after and when(i.get("checked") or i["added"]) < seen_after:
                i["checked"] = now.isoformat(timespec="seconds")   # the profile was read after its slot: not there
            continue
        published(cfg, hist, i, when(v["t"]), v["link"], str(v["id"]))
        n += 1
    return n


def move_missed(cfg: dict, hist: dict, q: dict, now: datetime, without_buffer: bool = True) -> None:
    """Clips that are not on the profile long after their slot get a new one; after two misses
    they leave the queue. When the profile cannot be read they are counted as published, so
    that nothing is ever posted twice. without_buffer: Buffer has stopped, its clips are missed too."""
    tz = ZoneInfo(cfg["timezone"])
    for i in sorted(waiting(q), key=lambda i: i["ts"]):
        slot = when(i["at"])
        if now < slot + MISSED_AFTER or i.get("auto") and not without_buffer:
            continue
        if when(i.get("checked") or i["added"]) < slot + timedelta(minutes=30):
            if now > slot + timedelta(days=2):
                print(f"profile unreadable for 2 days: {i['key']} counted as published")
                q["items"].remove(i)
                hist["posted"].append({"key": i["key"], "url": i["source"], "title": i["title"],
                                       "uploader": i["creator"], "hashes": i.get("hashes", []), "posted_at": i["at"],
                                       "results": {"tiktok": "unverified"}, "errors": {}})
            continue
        i.pop("auto", None), i.pop("buffer", None)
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
    taken = [when(i["at"]) for i in q["items"]] + [when(x) for x in hist.get("post_slots", [])]
    today = now.astimezone(ZoneInfo(cfg["timezone"])).date()
    return [s for d in range(days) for s in campaign.slot_times(cfg, today + timedelta(days=d))
            if s > now + timedelta(minutes=10) and
            not any(abs((s - t).total_seconds()) < 45 * 60 for t in taken)]


def in_the_way(q: dict, plan: list, now: datetime) -> set:
    """The clips whose time is for one you planned."""
    times = [planned.at(e).timestamp() for e in plan if not e.get("done") and now + timedelta(hours=1) < planned.at(e) < now + timedelta(days=8)]
    return {i["key"] for i in waiting(q) if i.get("label") != "planned" and any(abs(i["ts"] - t) < 60 for t in times)}


def another_time(cfg: dict, hist: dict, q: dict, plan: list, item: dict, now: datetime) -> datetime | None:
    """A free slot for this clip, on a day where the feed stays varied when there is one."""
    free, tz = free_slots(cfg, hist, q, now, days=60), ZoneInfo(cfg["timezone"])
    me = as_history_entries({"items": [item]})[0]
    others = hist["posted"] + manual.as_history_entries() + planned.history_entries(plan) + as_history_entries(
        {"items": [x for x in q["items"] if x is not item]})
    for t in free:
        day = t.astimezone(tz).date().isoformat()
        around = variety.nearest_last(others, day)
        if not variety.check(cfg, me, around, [p for p in others if str(p.get("posted_at", ""))[:10] == day], day=day, titles=False):
            return t
    return free[0] if free else None


def make_room(cfg: dict, hist: dict, q: dict, plan: list, now: datetime) -> None:
    """A clip you planned yourself keeps its time: the bot's clip that has it goes to a later slot."""
    for e in plan:
        if e.get("done") or not now < planned.at(e) < now + timedelta(days=8):
            continue
        for i in waiting(q):
            if abs(i["ts"] - planned.at(e).timestamp()) < 60 and i.get("label") != "planned" and not i.get("auto"):
                new = another_time(cfg, hist, q, plan, i, now)
                if new:
                    i.update(at=new.isoformat(timespec="seconds"), ts=int(new.timestamp()))
                    print(f"moved to {new:%d/%m %H:%M}, its time is for your planned clip: {i['key']}")


def move(cfg: dict, hist: dict, q: dict, plan: list, now: datetime, keys: set, why: str) -> None:
    """These clips go out another day (those that Buffer still has don't move)."""
    for i in [i for i in waiting(q) if i["key"] in keys and not i.get("auto")]:
        new = another_time(cfg, hist, q, plan, i, now)
        if new:
            i.update(at=new.isoformat(timespec="seconds"), ts=int(new.timestamp()))
            print(f"moved to {new:%d/%m %H:%M} UTC, {why}: {i['key']}")


def choose(cfg: dict, hist: dict, plan: list, slot: datetime, planned_ok: bool = True,
           extra: list | None = None, exclude: set | None = None, cands: list | None = None, kinds: list | None = None,
           tube: bool = False):
    """The clip for one slot: the one you planned, else one of the kinds that are missing around that day, from
    YouTube, from your list or from the reserve, else any that fits. kinds: one of these, or nothing; tube: from
    YouTube, or nothing.
    Returns (clip, planned entry or None), or (None, None)."""
    from . import pool
    from .main import WORK, pick_clips
    extra = extra or []
    entry = planned.due(plan, slot) if planned_ok else None
    clip = None
    if entry:
        try:
            clip = planned.prepare(entry, WORK)
        except Exception as e:
            print(f"planned clip failed ({str(e)[:200]}): a searched clip takes the slot")
            entry = None
    if clip:                        # even planned: never official, never LichkeanVO, never a repeat
        d = cfg["dedupe"]
        why = "official or blocked creator" if variety.blocked(dict(cfg, off_topic={}), clip) or leftout.same(cfg, clip["hashes"], clip.get("duration")) else \
            "already posted" if dedupe.is_duplicate(clip["hashes"], hist["posted"] + extra, d["frame_distance"],
                                                    d["matching_frames"]) else ""
        if not why:
            return clip, entry
        print(f"planned clip skipped ({why}): a searched clip takes the slot")
        entry.update(done=True, result="skipped", skipped=why)
        planned.save(plan)
        entry = None
    day, exclude = slot.astimezone(ZoneInfo(cfg["timezone"])).date().isoformat(), exclude or set()
    extra = manual.as_history_entries() + planned.history_entries(plan) + extra

    is_a = lambda st, yt=False: lambda c: (not st or variety.in_week(cfg, variety.kind(cfg, c)) == st) and (not yt or youtube.is_one(c))

    def yours(rules: dict, st: str = "", yt: bool = False, last: bool = False, example: bool = False) -> dict | None:
        try:
            return aside.pick(rules, hist, day, extra, exclude, only=lambda c: c.get("example") if example else (last or c.get("rank") != 2) and is_a(st, yt)(c))
        except Exception as e:                              # never an empty slot because of the list
            print(f"::warning::your list was not read: {str(e)[:200]}")
            incidents.record("queue", f"liste mise de côté : {str(e)[:150]}", "unresolved")
            return None

    def found(rules: dict, st: str = "", yt: bool = False) -> dict | None:
        nonlocal cands, problem
        if problem:
            return None
        try:
            cands = pool.candidates(cfg, hist) if cands is None else cands
            some, best_first = cands, st == "voice-over"
            if best_first:                                  # the great scenes first, among those that many people saw
                some = sorted((c for c in cands if variety.good_voice(cfg, c)), key=lambda c: -variety.voice_rank(c))
            picked = pick_clips(rules, hist, 1, day=day, extra=extra, exclude=exclude | aside.keys(), cands=some, only=is_a(st, yt), in_order=best_first)
        except Exception as e:                              # e.g. the pictures cannot be checked: your list can still go out
            problem, picked = e, []
        save_history(hist)
        return picked[0] if picked else None

    # what is missing around that day, the most missing first: from YouTube, then from anywhere (the scenes of the
    # novels: new ones, then those of your list; the others: your list first); then whatever fits; at the end the
    # clips of your list that are not about Warhammer 40k (rank 2)
    problem, near = None, hist["posted"][-60:] + extra
    if clip := yours(variety.loose(cfg), example=True):     # a video that you gave as an example: the first time that it fits
        return clip, None
    places = [True] * bool(youtube.FILES and not youtube.enough(cfg, day, near)) + [False] * (not tube)
    for st in kinds or variety.wanted(cfg, day, near):
        first, then = (found, yours) if st == "voice-over" else (yours, found)
        for yt in places:
            if clip := first(cfg, st, yt) or then(cfg, st, yt):
                return clip, None
    if kinds:
        return None, None
    for rules in (cfg, variety.loose(cfg)):
        if clip := yours(rules) or found(rules):
            return clip, None
    clip = yours(variety.loose(cfg), last=True)
    if not clip and problem:
        raise problem
    return clip, None


def surplus(cfg: dict, hist: dict, q: dict, plan: list, now: datetime) -> tuple:
    """The clip that stands most in the way of the mix of the week (variety.week): around its day its kind is there
    too often, while others are missing. (clip, the kinds that its time needs), or (None, []) when the mix is
    right. Only a clear gain counts (SWAP): no clip comes and goes. Those that Buffer has, or that you planned,
    stay; for a day, also those that nothing could replace and those that have just come ("stay")."""
    tz = ZoneInfo(cfg["timezone"])
    known = hist["posted"][-60:] + manual.as_history_entries() + planned.history_entries(plan) + as_history_entries(q)
    days, cases = {}, []
    for i in sorted(waiting(q), key=lambda i: i["ts"]):
        if i.get("auto") or i.get("label") == "planned" or i.get("stay") == f"{now:%Y-%m-%d}" or i["ts"] < (now + timedelta(hours=2)).timestamp():
            continue
        day = when(i["at"]).astimezone(tz).date().isoformat()
        need = days.setdefault(day, None) or days.update({day: variety.balance(cfg, day, known)}) or days[day]
        mine = need.get(variety.in_week(cfg, i.get("kind")), 0)
        if lack := sorted((st for st in need if need[st] - mine >= SWAP), key=lambda st: -need[st]):
            cases.append((need[lack[0]] - mine, i, lack))
    best = max((gain for gain, _, _ in cases), default=0)
    return next(((i, lack) for gain, i, lack in cases if gain >= 0.75 * best), (None, []))       # the next one that goes out


def from_tiktok(cfg: dict, hist: dict, q: dict, plan: list, now: datetime) -> tuple:
    """A clip of TikTok, on a day that can have one more of YouTube: (clip, [its kind]), or (None, []). The bot's own
    finds first, then those of your list; the same clips as above stay."""
    if not youtube.FILES:
        return None, []
    tz = ZoneInfo(cfg["timezone"])
    known = hist["posted"][-60:] + manual.as_history_entries() + planned.history_entries(plan) + as_history_entries(q)
    of = lambda i: when(i["at"]).astimezone(tz).date().isoformat()
    for i in sorted(waiting(q), key=lambda i: (of(i), i.get("label") == "aside", i["ts"])):
        if not (i.get("auto") or i.get("label") == "planned" or i.get("stay") == f"{now:%Y-%m-%d}" or i["ts"] < (now + timedelta(hours=2)).timestamp()
                or youtube.is_one(i) or youtube.enough(cfg, of(i), known)):
            return i, [variety.in_week(cfg, i.get("kind"))]
    return None, []


def rebalance(cfg: dict, hist: dict, q: dict, plan: list, rel: "Release", now: datetime, cands: list, bad: set, most: int = 6, tube: bool = False) -> None:
    """Gives the times of those clips to the kinds that are missing (tube: to those of YouTube), a few at each run.
    The clip that leaves goes back to your list or to the reserve; it stays when nothing else fits, or when
    something fails."""
    tz, done, failures = ZoneInfo(cfg["timezone"]), 0, 0
    for _ in range(2 * most):
        had, lack = (from_tiktok if tube else surplus)(cfg, hist, q, plan, now)
        if not had or done >= most:
            break
        had["stay"] = f"{now:%Y-%m-%d}"
        slot, clip = when(had["at"]), None
        try:
            clip, _ = choose(cfg, hist, plan, slot, planned_ok=False, cands=cands, kinds=lack, tube=tube, exclude=bad | {i["key"] for i in q["items"]},
                             extra=as_history_entries({"items": [i for i in q["items"] if i is not had]}))
            if not clip:
                print(f"no {' or '.join(lack)}{' of YouTube' if tube else ''} for {slot.astimezone(tz):%d/%m %H:%M}: the clip of that time stays")
                continue
            item = add(cfg, q, rel, clip, slot)
        except Exception as e:
            print(f"::warning::not queued {clip['key'] if clip else 'for this slot'}: {str(e)[:300]}")
            incidents.record("queue", str(e)[:200], "unresolved")
            bad.update({clip["key"]} if clip else ())
            failures += 1
            if failures >= 2:
                break
            continue
        q["items"].remove(had)
        item["stay"] = had["stay"]
        done += 1
        save(cfg, hist, q)
        save_history(hist)
        status.update(slot.astimezone(tz), "pending", item["title"], item["creator"],
                      detail="prêt : partira tout seul" if q.get("mode") == "auto" else "prêt : à publier depuis ton application")
        print(f"{slot.astimezone(tz):%d/%m %H:%M}: {had.get('kind')} {had['key']} leaves its time to {item.get('kind')} {item['key']}")
    save(cfg, hist, q)
    save_history(hist)                                      # the refused ones are not looked at again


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
        "key": clip["key"], "tags": (clip.get("description") or "")[:200], "names": clip.get("names") or [], "hashes": clip["hashes"], "kind": variety.kind(cfg, clip),
        "label": clip.get("label"), "fit_score": clip.get("fit_score"), "number": str(clip.get("uploader_handle") or ""),
        "added": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    q["items"].append(item)
    return item


def fill(cfg: dict, hist: dict, q: dict, now: datetime, now_count: int = 0) -> int:
    """Gives every coming slot a clip. now_count: clips to publish right now. Returns the failures."""
    from . import pool
    from .main import WORK
    tz = ZoneInfo(cfg["timezone"])
    plan = planned.load()
    if now_count:
        slots = [now + timedelta(minutes=1 + k) for k in range(min(now_count, 5))]
    else:
        size = cfg["targets"]["tiktok"].get("queue_size", 21)
        room = max(size - len(waiting(q)), 0)
        days = size // len(cfg["post_times"])
        free = free_slots(cfg, hist, q, now, days=days + 1)
        slots = free[:max(room, sum(t < now + timedelta(days=days / 2) for t in free))]     # (a clip that moved left its time)
    if not now_count:                                       # posts you planned at other times
        make_room(cfg, hist, q, plan, now)
        taken = slots + [when(i["at"]) for i in q["items"]]
        slots = sorted(slots + [t for t in (planned.at(e) for e in plan if not e.get("done"))
                                if now < t < now + timedelta(days=8)
                                and not any(abs((t - x).total_seconds()) < 60 for x in taken)])
    print(f"queue: {len(waiting(q))} clips waiting, {len(slots)} to prepare")
    if not slots and (now_count or not surplus(cfg, hist, q, plan, now)[0] and not from_tiktok(cfg, hist, q, plan, now)[0]):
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
                      detail="prêt : partira tout seul" if q.get("mode") == "auto" else "prêt : à publier depuis ton application")
        print(f"ready for {slot.astimezone(tz):%d/%m %H:%M}: {item['key']}\n{item['caption']}")
    if not now_count and failures < 3:
        rebalance(cfg, hist, q, plan, rel, now, cands, bad)
        rebalance(cfg, hist, q, plan, rel, now, cands, bad, tube=True)
    shutil.rmtree(WORK, ignore_errors=True)
    return failures


def hear(cfg: dict, hist: dict, q: dict, link: dict | None, prepare: bool, now: datetime) -> set:
    """Reads the new comments under your videos, and keeps the blacklist. Returns the clips that must not go out
    because of it."""
    def read():
        if link:
            comments.take(cfg, hist, link["comments"], now, link)
        elif not prepare and buffer.enabled():
            comments.take(cfg, hist, comments.ask(now), now)
    out = set()
    for part in (read, lambda: leftout.refresh(cfg, hist, comments.known().get("out", {})), lambda: aside.leave_out(cfg),
                 lambda: prepare and leftout.learn(cfg, hist), lambda: out.update(comments.unwanted(cfg, waiting(q)))):
        try:                                                # one that fails does not stop the others, nor the posts
            part()
        except Exception as e:
            print(f"::warning::comments and blacklist: {type(e).__name__} {str(e)[:200]}")
    return out


def alarm(cfg: dict, q: dict, lost: list[dict], now: datetime) -> None:
    """One of your videos is no longer on your TikTok: you are told, and a part of your list stops
    going out until you decide (bot/aside.py)."""
    title = lost[0]["title"]
    print(f"::warning::no longer on your TikTok: {', '.join(str(p.get('link')) for p in lost)}")
    held = aside.hold(title, now)
    risky = aside.risky()
    q["items"] = [i for i in q["items"] if i["state"] == "published" or i.get("auto") or i["key"] not in risky]
    status.update(now.astimezone(ZoneInfo(cfg["timezone"])).replace(hour=0, minute=0, second=0, microsecond=0), "failed",
                  "Une vidéo a disparu de ton TikTok", lost[0].get("uploader") or "",
                  detail=f"« {title} » n'est plus en ligne." + (" Par prudence, une partie de ta liste attend ton accord." if held else ""),
                  link=lost[0].get("link") or "", head="⚠️ Une vidéo a disparu de ton TikTok")


def run(cfg: dict, hist: dict, now_count: int = 0, prepare: bool = True) -> None:
    from . import appdata, autopilot
    now = datetime.now(timezone.utc).replace(microsecond=0)
    q = load()
    profile = appdata.read_profile(cfg)
    print(f"TikTok profile: {len(profile['videos'])} videos" if profile else "TikTok profile not readable this time")
    confirm(cfg, hist, q, profile, now)
    note_kinds(cfg, hist, q)
    youtube.look(create=prepare)
    youtube.note(cfg, hist)
    try:
        youtube.taste(cfg, listen=prepare)
    except Exception as e:
        print(f"::warning::your examples were not read: {str(e)[:200]}")
    cfg = trends.apply(cfg, hist, now)                      # the posts of the week follow your statistics
    never = {i["key"] for i in waiting(q) if i.get("kind") in ((cfg.get("variety") or {}).get("never") or [])
             and i.get("label") != "planned" and when(i["at"]) > now + timedelta(minutes=30)} if prepare else set()
    yours, echo = set(), set()
    link, failures = autopilot.connect(cfg, q, now) if prepare and buffer.enabled() else None, 0
    left = hear(cfg, hist, q, link, prepare, now)
    q["items"] = [i for i in q["items"] if i.get("auto") or i["key"] not in never | left]
    try:
        if prepare:                                         # what you published yourself never comes back
            manual.learn(hist, q, profile, now)
            yours = manual.again(cfg, waiting(q))
            q["items"] = [i for i in q["items"] if i.get("auto") or i["key"] not in yours]
            echo = manual.echoes(cfg, waiting(q), now)
    except Exception as e:
        print(f"::warning::your own videos were not noted: {str(e)[:200]}")
    try:
        lost = aside.lost_videos(hist, profile, now, comments.expected())
        if lost:
            alarm(cfg, q, lost, now)
    except Exception as e:                                  # the clips go out all the same
        print(f"::warning::your videos were not watched this time: {str(e)[:200]}")
    if link:
        autopilot.check(cfg, hist, q, now, link, bool(profile))
        cfg = variety.learned(cfg, hist)                    # (TikTok has just refused one for its length: those that are as long leave too)
        long = {i["key"] for i in waiting(q) if (i.get("duration") or 0) > (cfg.get("longest") or variety.LONGEST) + 2}
        q["items"] = [i for i in q["items"] if i.get("auto") or i["key"] not in long]
        autopilot.take_back(q, link, aside.risky() | yours | never | left | long)
        autopilot.take_back(q, link, echo, keep=True)
        plan = planned.load()                               # a clip you planned takes its time
        if autopilot.take_back(q, link, in_the_way(q, plan, now), keep=True):
            make_room(cfg, hist, q, plan, now)
        autopilot.bring_forward(cfg, hist, q, now, now_count, most=99)          # "now": clips that are ready
        now_count = 0
    elif buffer.enabled():
        if left and not prepare:                            # (their times are filled at the next full run)
            autopilot.take_back(q, {"posts": {}}, left & {i["key"] for i in waiting(q) if when(i["at"]) > now + timedelta(minutes=5)})
    elif prepare:
        q["mode"] = "phone"                                 # (clips given to Buffer from elsewhere still go out)
        q.pop("stopped", None), q.pop("silent", None)
        q["setup"] = {k: v for k, v in q.get("setup", {}).items() if k != "problem"} | {"given": False}
    move(cfg, hist, q, planned.load(), now, echo, "you have just published that scene")
    move_missed(cfg, hist, q, now, without_buffer=prepare and not link and (q["mode"] == "phone" or bool(q.get("stopped"))))
    q["items"] = [i for i in q["items"] if i["state"] != "published" or when(i["published_at"]) > now - KEEP_DONE]
    save(cfg, hist, q)
    save_history(hist)
    if link and not never:                                  # the next clips first: they are ready
        failures = autopilot.hand_over(cfg, hist, q, now, link)
    if prepare:
        failures += fill(cfg, hist, q, now, now_count)
    if link and (never or not failures):                    # (the times of the clips that left come first)
        failures += autopilot.hand_over(cfg, hist, q, now, link)
    if prepare and len(waiting(q)) < 2 * len(cfg["post_times"]):      # less than two days ahead
        print(f"::warning::only {len(waiting(q))} clips left in the queue")
        status.update(now.astimezone(ZoneInfo(cfg["timezone"])).replace(hour=0, minute=0, second=0), "failed",
                      "La file se vide", detail=f"{len(waiting(q))} clips prêts seulement", head="⚠️ La file se vide")
        failures += 1
    try:
        if prepare:
            Release().clean(files(q))
    except Exception as e:                                  # only housekeeping
        print(f"old videos not deleted: {str(e)[:150]}")
    for part in (lambda: prepare and youtube.clean(hist, load()), lambda: youtube.show(cfg, hist, load(), now), lambda: comments.follow(cfg, profile, now), lambda: comments.show(cfg, now), leftout.show, lambda: appdata.write(cfg, hist, profile, load()),
                 lambda: trends.show(cfg, hist, Counter(variety.in_week(cfg, i.get("kind")) for i in waiting(load())), aside.counts(cfg, hist, load())["apart"], now)):
        try:
            part()
        except Exception as e:                              # the app keeps its last numbers
            print(f"::warning::app data not refreshed: {str(e)[:200]}")
    if failures:
        sys.exit(1)                                         # red run on GitHub so it is noticed


if __name__ == "__main__":
    run(load_config(), load_history(), prepare="--check" not in sys.argv)
