"""Real numbers for the management app: docs/data/tiktok.json and docs/data/bot.json.

    python -m bot.appdata        # GitHub runs it every 30 minutes (stats-refresh.yml)

tiktok.json: your TikTok account and its videos, read like the other creators (bot/sources.py).
bot.json: the posts waiting and done (docs/data/queue.json, data/history.json) and the reserve.
Another module can share one run: profile = read_profile(cfg), then write(cfg, hist, profile, queue).
A failed or partial read never erases earlier values: readings are merged into the existing
files, nothing is written when nothing was read, and a file is only rewritten when something
other than its "updated" time changes.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests

from . import aside, sources, variety
from .state import HISTORY, ROOT, load_config

TIKTOK = ROOT / "docs" / "data" / "tiktok.json"
BOT = ROOT / "docs" / "data" / "bot.json"
QUEUE = ROOT / "docs" / "data" / "queue.json"      # the clips that wait (bot/phonequeue.py)
POOL = ROOT / "data" / "pool.json"
MAX_VIDEOS = 1000        # 4 posts a day for 190 days is under 800
FINE = timedelta(days=10)                         # how long the hour of each reading is kept: the last week of the growth curve
RECENT = 30
COUNTERS = ("followers", "following", "likes", "videos")
MISSED = "pas encore publié"
CREDIT = re.compile(r"all\s+credits?\s+to\s*:?\s*@([\w.]+)", re.I)
# the same browser name as sources._tiktok_secuid
AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
         "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def warn(text: str) -> None:
    print(f"::warning::{text}")          # shown on the run's page on GitHub


def when(text) -> datetime:
    t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def iso(t: datetime, tz) -> str:
    return t.astimezone(tz).isoformat(timespec="seconds")


def line(text) -> str:
    """First line of a caption, for a list in the app."""
    first = next((x.strip() for x in str(text or "").splitlines() if x.strip()), "")
    return first if len(first) <= 150 else first[:149].rstrip() + "…"


def load(path) -> dict:
    """A JSON file, {} if there is none. A damaged one raises: it is never overwritten."""
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save(path, data: dict, now: str) -> bool:
    if {k: v for k, v in load(path).items() if k != "updated"} == data:
        print(f"{path.name}: nothing new")
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"updated": now, **data}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    print(f"{path.name}: updated")
    return True


# ---------- your TikTok account ----------

def read_page(account: str) -> dict:
    """followers / following / likes / videos from the public profile page ({} if unreadable)."""
    try:
        html = requests.get(f"https://www.tiktok.com/@{account}", timeout=20, headers={"User-Agent": AGENT}).text
        found = re.search(r'<script[^>]+id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', html, re.S)
        info = json.loads(found.group(1))["__DEFAULT_SCOPE__"]["webapp.user-detail"]["userInfo"]
        if info["user"]["uniqueId"].lower() != account.lower():
            raise ValueError("page of another account")
    except Exception as e:
        warn(f"TikTok profile page not read ({type(e).__name__}): followers kept as they were")
        return {}
    out = {}
    for key, names in (("followers", ["followerCount"]), ("following", ["followingCount"]),
                       ("likes", ["heartCount", "heart"]), ("videos", ["videoCount"])):
        seen = [int(s[n]) for s in (info.get("statsV2"), info.get("stats")) if s for n in names
                if str(s.get(n)).isdigit()]      # (a huge total can overflow to negative in "stats")
        if seen:
            out[key] = max(seen)
    return out


def read_videos(account: str) -> list[dict]:
    """The account's videos as yt-dlp lists them. A read that stops half-way gives the first
    videos only; a failed one gives []."""
    opts = sources._base_opts() | {"extract_flat": "in_playlist", "playlistend": MAX_VIDEOS, "socket_timeout": 20}
    try:
        info = sources._extract(f"https://www.tiktok.com/@{account}", opts)
        entries = list((info or {}).get("entries") or [])
    except Exception as e:
        warn(f"TikTok videos not read: {str(e)[:150]}")
        return []
    out = [e for e in entries
           if e and str(e.get("id") or "").isdigit()
           and str(e.get("uploader") or account).lower() == account.lower()]     # never another account's numbers
    if out and None in entries:
        warn(f"TikTok stopped half-way: {len(out)} videos read, the others are kept as they were")
    return out


def video(e: dict, account: str, tz) -> dict:
    vid = str(e["id"])
    made = e.get("timestamp") or int(vid) >> 32          # a TikTok id starts with its creation time
    return {"id": vid, "t": iso(datetime.fromtimestamp(made, timezone.utc), tz),
            "title": (e.get("description") or e.get("title") or "").strip(),
            "views": int(e.get("view_count") or 0), "likes": int(e.get("like_count") or 0),
            "comments": int(e.get("comment_count") or 0), "shares": int(e.get("repost_count") or 0),
            "saves": None if e.get("save_count") is None else int(e["save_count"]),
            "duration": None if e.get("duration") is None else int(e["duration"]),
            "link": f"https://www.tiktok.com/@{account}/video/{vid}"}


def read_profile(cfg: dict) -> dict | None:
    """Your TikTok account now, {"account": {...}, "videos": [...]}, or None if the read failed.
    Writes nothing. A video's "title" is its whole caption, credit line included (write() keeps
    only the first line). A figure TikTok did not give is None (followers..., saves, duration)
    or 0 (views, likes, comments, shares)."""
    account = cfg["targets"]["tiktok"]["account"].lstrip("@")
    tz = ZoneInfo(cfg["timezone"])
    try:
        disk = load(TIKTOK)
        if disk.get("account", {}).get("username", "").lower() != account.lower():
            disk = {}
    except Exception:
        disk = {}                                  # damaged: write() refuses to overwrite it
    page = read_page(account)
    videos = [video(e, account, tz) for e in read_videos(account)]
    if not videos and (disk.get("videos") or not page):
        warn("TikTok read failed: the data already saved is kept")
        return None
    if not videos and page.get("videos"):
        warn(f"TikTok shows {page['videos']} videos but listed none")
    return {"account": {"username": account, **{k: page.get(k) for k in COUNTERS}}, "videos": videos}


def merge_videos(old: list, read: list) -> list[dict]:
    """Saved videos updated with what was read now; none is ever removed. Newest first."""
    by_id = {v["id"]: dict(v) for v in old}
    for new in read:
        v = by_id.get(new["id"])
        if v is None:
            v = by_id[new["id"]] = {**new, "creator": None, "bot": False}
        else:                                      # a missing or zero figure never wipes a real one
            v.update({k: x for k, x in new.items() if x not in (None, "") and (x or not v.get(k))})
        credit = CREDIT.search(v["title"])
        if credit:
            v["creator"] = credit.group(1).rstrip(".") or v["creator"]
        v["title"] = line(v["title"])
    return sorted(by_id.values(), key=lambda v: (when(v["t"]), v["id"]), reverse=True)


# ---------- what the bot queued and posted ----------

def words(text) -> str:
    """A caption's words only (no hashtags, mentions, links or credit), to compare two captions."""
    t = re.sub(r"https?://\S+|#\S+|@\S+|all credits? to.*", " ", str(text or "").lower())
    return " ".join(re.sub(r"[\W_]+", " ", t).split())


def name(who, url: str = "") -> str | None:
    who = str(who or "").strip().lstrip("@")
    if not who or who.isdigit() or who.startswith("MS4w"):          # an account id is not a name
        found = re.search(r"tiktok\.com/@([\w.]+)/", url or "")
        who = found.group(1) if found and found.group(1) != "_" else ""
    return who or None


def a_post(title, creator, at: datetime, state, link=None, error=None, early=86400, late=7 * 86400,
           slot=None, queued=False, video_id="") -> dict:
    """One post of the bot. early / late: seconds around "at" in which its video can appear."""
    found = re.search(r"/(?:video|photo)/(\d+)", link or "")
    return {"at": at, "slot": slot or at, "title": line(title), "words": words(title), "creator": creator,
            "state": state, "link": link, "error": error, "video_id": found.group(1) if found else video_id,
            "window": (early, late), "queued": queued}


def history_posts(hist: dict) -> list[dict]:
    """The bot's TikTok posts in data/history.json. state None: waiting for the phone."""
    out = []
    for p in hist.get("posted", []):
        sent = str((p.get("results") or {}).get("tiktok") or "")
        if not sent:
            continue
        try:
            at = when(p["posted_at"])
        except (KeyError, ValueError):
            continue
        extra = {}
        if sent.startswith("v_"):                 # inbox draft: never published by the bot
            state, extra = "draft", {"early": 3600, "late": 30 * 86400}
        elif sent.isdigit():
            state, extra = "published", {"video_id": sent}
        elif sent.startswith(("http", "published")):
            state, extra = "published", {"link": sent if sent.startswith("http") else None}
        else:
            state = None
        out.append(a_post(p.get("title"), name(p.get("uploader"), p.get("url")), at, state, **extra))
    return out


def queue_posts(queue: dict) -> list[dict]:
    """The clips of docs/data/queue.json: ready, published or missed."""
    out = []
    for i in (queue.get("items") or []) + (queue.get("auto") or []):
        state = {"ready": "ready", "published": "published", "missed": "failed"}.get(i.get("state"))
        try:
            slot = when(i["at"])
            done = when(i["published_at"]) if state == "published" and i.get("published_at") else None
        except (KeyError, ValueError):
            continue
        if state:
            out.append(a_post(i.get("title"), name(i.get("creator")), done or slot, state, link=i.get("link") or None,
                              error=MISSED if state == "failed" else None, early=3600 if done else 86400,
                              late=86400 if done else 7 * 86400, slot=slot, queued=True))
    return out


def same_post(h: dict, q: dict) -> bool:
    """Is this history entry the queue item q? (never counted twice)"""
    if h["video_id"] and h["video_id"] == q["video_id"] or h["at"] in (q["at"], q["slot"]):
        return True
    return (bool(h["words"]) and h["words"] == q["words"] and abs(h["at"] - q["slot"]) <= timedelta(days=7)
            and variety.creator(h["creator"]) == variety.creator(q["creator"]))


def known_posts(hist: dict, queue: dict) -> list[dict]:
    phone = queue_posts(queue)
    return phone + [h for h in history_posts(hist) if not any(same_post(h, q) for q in phone)]


def match(videos: list, posts: list) -> dict:
    """Which video of the account is which post of the bot: {video id: index in posts}.
    A link names the video. Without one: same caption, or same credited creator at that time."""
    who = [variety.creator(p["creator"]) for p in posts]
    pairs = []
    for v in videos:
        t, mine, by = when(v["t"]), words(v["title"]), variety.creator(v["creator"])
        for i, p in enumerate(posts):
            if p["video_id"]:
                if p["video_id"] == v["id"]:
                    pairs.append((4, 0, v["id"], i))
                continue
            gap = (t - p["at"]).total_seconds()
            early, late = p["window"]
            if not -early <= gap <= late:
                continue
            theirs = p["words"]
            same = bool(theirs) and (mine == theirs or min(len(mine), len(theirs)) >= 20
                                     and (mine.startswith(theirs) or theirs.startswith(mine)))
            credit = bool(by) and by == who[i]
            near = abs(gap) <= 3 * 3600
            if same and (credit or not by):
                rank = 3 if credit else 2
            elif (credit and (near or not theirs)) or (same and near):
                rank = 1
            else:
                continue
            pairs.append((rank, -abs(gap), v["id"], i))
    found, used = {}, set()
    for _, _, vid, i in sorted(pairs, reverse=True):
        if vid not in found and i not in used:
            found[vid] = i
            used.add(i)
    return found


# ---------- the two files ----------

def write_tiktok(cfg: dict, profile: dict, posts: list, now: datetime) -> bool:
    tz = ZoneInfo(cfg["timezone"])
    new = profile["account"]
    old = load(TIKTOK)
    if old and old["account"]["username"].lower() != new["username"].lower():
        old = {}                                  # another account in config.yaml: never mix their numbers
    known = old.get("account", {})
    # like the videos: a missing or zero figure never wipes a real one
    got = {k: new[k] for k in COUNTERS if new.get(k) or new.get(k) == 0 and not known.get(k)}
    totals = {k: got.get(k, known.get(k)) for k in COUNTERS}
    videos = merge_videos(old.get("videos", []), profile["videos"])
    found = match(videos, posts)
    for v in videos:
        if v["id"] in found:
            v["bot"] = True
            v["creator"] = posts[found[v["id"]]]["creator"] or v["creator"]
    rows = {r["d"]: r for r in old.get("history", [])}
    if videos or not totals["videos"]:            # no row of zeros while its videos were never listed
        today = now.astimezone(tz).date().isoformat()
        last = rows.get(today, {})                # an earlier reading of today
        moved = got.get("followers", 0) - known["followers"] if got.get("followers") and known.get("followers") else 0
        rows[today] = {"d": today,
                       **{k: got.get(k, last.get(k)) for k in ("followers", "likes")},
                       "views": sum(v["views"] for v in videos), "videos": len(videos),
                       # followers won and lost, from one reading to the next: TikTok only gives the total
                       "up": last.get("up", 0) + max(0, moved), "down": last.get("down", 0) + max(0, -moved)}
    readings = [r for r in old.get("readings", []) if when(r["t"]) > now - FINE]
    if got.get("followers"):
        if [r["followers"] for r in readings[-2:]] == [got["followers"]] * 2:
            readings.pop()                        # nothing moved: the two ends of a flat stretch are enough
        readings.append({"t": iso(now, tz), "followers": got["followers"]})
    return save(TIKTOK, {"account": {"username": new["username"], **totals}, "history": [rows[d] for d in sorted(rows)],
                         "readings": readings, "videos": videos}, iso(now, tz))


def reserve(old: dict) -> dict:
    try:
        items = [i for i in json.loads(POOL.read_text(encoding="utf-8"))["items"].values()
                 if i.get("status") in ("waiting", "later")]
    except Exception as e:
        warn(f"reserve not read: {str(e)[:150]}")
        return old.get("reserve") or {"ready": 0, "later": 0, "creators": 0}
    creators = {variety.creator(i.get("uploader") or i.get("uploader_handle")) for i in items} - {""}
    return {"ready": sum(i["status"] == "waiting" for i in items),
            "later": sum(i["status"] == "later" for i in items), "creators": len(creators)}


def put_aside(cfg: dict, hist: dict, queue: dict, old: dict) -> dict:
    """How far your own list is (bot/aside.py)."""
    try:
        return aside.counts(cfg, hist, queue)
    except Exception as e:
        warn(f"your list not read: {str(e)[:150]}")
        return old.get("aside") or {}


def write_bot(cfg: dict, hist: dict, posts: list, queue: dict, now: datetime) -> bool:
    tz = ZoneInfo(cfg["timezone"])
    old = load(BOT)
    # with a queue, the history only adds what was really published
    shown = [p for p in posts if p["queued"] or p["state"] == "published" or p["state"] and not queue]

    def upcoming(p):
        return p["state"] == "ready" or p["state"] == "scheduled" and p["at"] > now

    def item(p):
        return {"at": iso(p["at"], tz), "title": p["title"], "creator": p["creator"]}

    waiting = [item(p) for p in sorted(shown, key=lambda p: p["at"]) if upcoming(p)]
    past = sorted((p for p in shown if not upcoming(p)), key=lambda p: p["at"], reverse=True)
    month = now - timedelta(days=30)
    failed = [p for p in past if p["state"] == "failed" and p["at"] >= month]
    if len(past) > RECENT:          # newer posts never push a failure of the month out of the list
        keep = failed[:RECENT]
        rest = [p for p in past if p not in keep][: RECENT - len(keep)]
        past = sorted(keep + rest, key=lambda p: p["at"], reverse=True)
    recent = [{**item(p), "state": p["state"], "link": p["link"], "error": p["error"]} for p in past]
    return save(BOT, {"mode": "buffer" if queue.get("mode") == "auto" else "phone",
                      "queue": waiting, "recent": recent, "reserve": reserve(old),
                      "aside": put_aside(cfg, hist, queue, old), "times": cfg["post_times"],
                      "totals": {"posted_30d": sum(p["state"] == "published" and p["at"] >= month for p in shown),
                                 "failed_30d": len(failed)}}, iso(now, tz))


def write(cfg: dict, hist: dict | None, profile: dict | None, queue: dict | None = None,
          now: datetime | None = None) -> bool:
    """Merge into docs/data/tiktok.json and bot.json; True if one of them was rewritten.
    profile None: the TikTok data on disk is kept. hist None: bot.json is kept.
    queue None: docs/data/queue.json is read if it is there.
    A damaged file is never overwritten: the other one is written, then the error is raised."""
    now = now or datetime.now(timezone.utc)
    problem, bad_queue, changed = None, False, False
    if queue is None:
        try:
            queue = load(QUEUE)
        except ValueError as e:
            warn(f"queue.json is damaged, bot.json left as it was: {str(e)[:150]}")
            problem, bad_queue = e, True
    posts = known_posts(hist or {}, queue or {})
    if profile:
        try:
            changed = write_tiktok(cfg, profile, posts, now)
        except Exception as e:
            warn(f"tiktok.json not written: {str(e)[:150]}")
            problem = e
    if hist is not None and not bad_queue:
        try:
            changed = write_bot(cfg, hist, posts, queue or {}, now) or changed
        except Exception as e:
            warn(f"bot.json not written: {str(e)[:150]}")
            problem = e
    if problem:
        raise problem
    return changed


def read_history() -> dict | None:
    try:
        hist = json.loads(HISTORY.read_text(encoding="utf-8"))
        hist["posted"]
        return hist
    except Exception as e:
        warn(f"post history not read, bot.json left as it was: {str(e)[:150]}")
        return None


def main(now: datetime | None = None) -> None:
    cfg = load_config()
    write(cfg, read_history(), read_profile(cfg), now=now)


if __name__ == "__main__":
    main()
