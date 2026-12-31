"""Your own list (data/aside.json): each clip goes out once, before anything the bot finds.
It holds the clips you put aside and the videos of your former account ("was": its id there,
"hits": its views there). "file": a video you gave yourself, kept in the branch "files", or in a ZIP
in a release ("archive.zip!name").

You chose them as a whole, so the rules that sort the bot's own finds (style, pictures, length,
language) do not apply to them. What stays true for them too: never a creator you do not want
(blocked_creators), never the same video twice on your TikTok, never a kind that you do not want any more
(config: variety.never; they stay here, "apart"), and a varied feed (kinds and topics mixed; a creator once
a week, more often only if they have more clips than there are weeks).

kind: what each clip is, sorted by eye on 30 December 2026 and by ear the day after: voice-over (voices read or
play a scene of the novels), lore (a voice tells a story), animation, edit, game (a moment of a game), meme,
dub (a meme or a comic told by voices).
rank: 0 goes first, then 1, then 2 (not about Warhammer). In a rank, the scenes, the stories and the
animations go first (config: variety.first), then your biggest hits.
If one of your videos disappears from your TikTok, ranks 1 and 2 wait until you decide ("held").
"""
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from . import dedupe, leftout, media, sources, variety, youtube
from .state import ROOT

FILE = ROOT / "data" / "aside.json"
LONGEST = 600       # seconds: TikTok takes 10 minutes at most
TRIES = 3           # days a clip could not be downloaded, before it is given up
SILENT = 5          # failed downloads in a row: TikTok does not answer, the clips are not to blame
GONE = 3            # checks in a row without one of your videos, before the alarm
WATCHED = 90        # days a video stays watched
PINNED = 3          # videos you can pin at the top of your profile, whatever their age
HIT = 100_000       # views on your former account: these go first
CLOSEST = 3         # a creator with very many clips: one every 3 days at most
OUT = "creator left out"
# said by TikTok, Buffer or you about a clip of the queue; older reasons came from the bot's own rules
FINAL = re.compile(r"TikTok refused it|deleted in Buffer|not published twice")
ONLINE = re.compile(r"\d+|published|unverified")


def load() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {"clips": []}


def save(a: dict) -> None:
    FILE.write_text(json.dumps(a, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def keys(a: dict | None = None) -> set:
    return {c["key"] for c in (a or load())["clips"]}


def on_tiktok(hist: dict) -> list[dict]:
    """What is on your TikTok (older posts were for Instagram)."""
    return [p for p in hist["posted"] if ONLINE.fullmatch(str((p.get("results") or {}).get("tiktok", "")))]


def _state(cfg: dict, c: dict, a: dict, posted: set, waiting: set, refused: dict) -> str:
    k = c["key"]
    if k in posted:
        return "posted"
    if k in waiting:
        return "waiting"
    if c.get("gone") or FINAL.match(str(refused.get(k, ""))):
        return "gone"
    if variety.refused(cfg, c):
        return "apart"
    if c["platform"] != "tiktok" and not c.get("file") and k not in youtube.FILES:
        return "computer"                           # YouTube refuses GitHub's servers: your computer has to give its file
    return "held" if a.get("held") and c.get("rank") else "left"


def states(cfg: dict, hist: dict, queue: dict, a: dict | None = None) -> dict:
    """{key: posted, waiting (in the queue), left, held, apart (a kind you do not want), computer or gone}"""
    a = a or load()
    items = (queue.get("items") or []) + (queue.get("auto") or [])
    posted = {p["key"] for p in on_tiktok(hist)} | {i["key"] for i in items if i["state"] == "published"}
    waiting = {i["key"] for i in items if i["state"] != "published"}
    return {c["key"]: _state(cfg, c, a, posted, waiting, hist["rejected"]) for c in a["clips"]}


def counts(cfg: dict, hist: dict, queue: dict) -> dict:
    """For the app: how far the list is."""
    s = Counter(states(cfg, hist, queue).values())
    can = ("posted", "waiting", "left", "held")                     # (YouTube refuses GitHub's servers)
    return {"total": sum(s[k] for k in can), **{k: s[k] for k in can + ("apart", "computer", "gone")}}


def in_order(clips: list[dict], cfg: dict) -> list[dict]:
    """Your examples (config: youtube.examples), then rank by rank. In a rank: the kinds you want most, then the
    videos that did best on your former account, then the creators with the most clips: they need the most weeks
    (but the memes most seen first: there are more of them than days for them)."""
    n = Counter(variety.creator(c.get("uploader")) for c in clips)
    first = (cfg.get("variety") or {}).get("first") or []

    def place(c: dict) -> tuple:
        hits, st = c.get("hits") or 0, variety.kind(cfg, c)
        many = 0 if st == "meme" else n[variety.creator(c.get("uploader"))]
        return (not c.get("example"), c.get("rank", 0), st not in first, -hits if hits >= HIT else 0, -many, -(c.get("views") or 0))
    return sorted(clips, key=place)


def spacing(cfg: dict, hist: dict, clips: list[dict], day: str) -> dict:
    """{creator: full days between two of their clips}, only for those with more clips than there
    are weeks before the end of the campaign (targets.tiktok.goal_days): one a week would not do."""
    week = (cfg.get("variety") or {}).get("creator_cooldown_days", 7)
    start = min((str(p["posted_at"])[:10] for p in on_tiktok(hist)), default=day)
    end = date.fromisoformat(start) + timedelta(days=cfg["targets"].get("tiktok", {}).get("goal_days", 190))
    rest = max((end - date.fromisoformat(day)).days, 30)
    n = Counter(variety.creator(c.get("uploader")) for c in clips)
    every = {who: max(CLOSEST, rest // k) - 1 for who, k in n.items() if who}
    return {who: days for who, days in every.items() if days < week}


def _unfit(cfg: dict, clip: dict, online: list[dict], work) -> str:
    """The only reasons not to publish a clip you put aside."""
    try:
        seconds = media.probe(clip["path"])["duration"]
    except media.NoVideo as e:
        return str(e)
    if seconds > LONGEST:
        return f"too long for TikTok ({seconds / 60:.0f} min)"
    frames, d = media.frames(clip["path"], work / "frames"), cfg["dedupe"]
    clip["hashes"], mirrored = dedupe.frame_hashes(frames), dedupe.frame_hashes(frames, mirrored=True)
    if variety.unwanted(cfg, clip) or leftout.same(cfg, clip["hashes"], seconds):           # somebody else's copy
        return OUT
    same = dedupe.is_duplicate(clip["hashes"], online, d["frame_distance"], d["matching_frames"], mirror_hashes=mirrored)
    return f"same video as {same['key']}" if same else ""


def pick(cfg: dict, hist: dict, day: str, extra: list[dict], skip: set, only=None) -> dict | None:
    """The next clip of the list that fits that day, downloaded, or None. extra: the clips that wait,
    as history entries; skip: their keys, and those that failed in this run; only: says which clips will do."""
    from .main import WORK
    a, before, today = load(), variety.nearest_last(hist["posted"] + extra, day), datetime.now(timezone.utc).date().isoformat()
    state = states(cfg, hist, {}, a)
    todo = in_order([c for c in a["clips"] if state[c["key"]] == "left" and c["key"] not in skip
                     and c.get("tried") != today and not variety.unwanted(cfg, c) and (not only or only(c))], cfg)
    same_day = [p for p in before if str(p.get("posted_at", ""))[:10] == day]
    often = spacing(cfg, hist, [c for c in a["clips"] if state[c["key"]] == "left"], day)
    missed, changed, found = [], False, None
    for c in todo:
        days = often.get(variety.creator(c.get("uploader")))
        rules = cfg | {"variety": (cfg.get("variety") or {}) | {"creator_cooldown_days": days}} if days else cfg
        if variety.check(rules, c, before, same_day, day=day, titles=False):
            continue                                # fits another day
        clip = sources.download(c, WORK)
        if not clip:
            missed.append((c, sources.LAST_ERROR or "download failed"))
            if len(missed) >= SILENT:
                print(f"your list: {SILENT} downloads failed in a row, nothing noted")
                missed = []
                break
            continue
        try:
            why = _unfit(cfg, clip, on_tiktok(hist) + extra, WORK)
        except Exception as e:                      # a damaged file: tried again another day
            missed.append((c, f"unreadable file: {e}"))
            continue
        if why:
            print(f"your list: {c['key']} cannot go out: {why}")
            c["gone"], changed = why, True
            continue
        found = clip | {"label": "aside", "fit_score": None}
        break
    if found:                                       # TikTok answers: the clips it did not give are really missing
        for c, why in missed:
            c["tried"], c["tries"], changed = today, c.get("tries", 0) + 1, True
            print(f"your list: {c['key']} not downloaded ({c['tries']}/{TRIES}): {why[:150]}")
            if c["tries"] >= TRIES:
                c["gone"] = f"no longer available: {why[:150]}"
    if changed:
        save(a)
    return found


# ---------- the alarm: one of your videos is no longer on your TikTok ----------

def lost_videos(hist: dict, profile: dict | None, now: datetime, expected: set = frozenset()) -> list[dict]:
    """Your videos that were on your profile, are not any more, while older ones still are (so the
    profile was read far enough). Returned once, after GONE checks in a row without them.
    expected: those somebody asked you to take down (bot/comments.py): never an alarm.
    "watch" in the file: {video: checks in a row without it, or the time it was declared lost}"""
    ids = [str(v["id"]) for v in (profile or {}).get("videos", [])]
    if len(ids) <= PINNED:
        return []
    a, out = load(), []
    watch, oldest = dict(a.get("watch") or {}), int(ids[-1])        # the list goes back in time, and so do the ids
    since = (now - timedelta(days=WATCHED)).date().isoformat()
    mine = {str(p["results"]["tiktok"]): p for p in on_tiktok(hist) if str(p["posted_at"])[:10] >= since}
    for vid, p in mine.items():
        n = watch.get(vid)
        if not vid.isdigit() or isinstance(n, str):
            continue
        if vid in ids:
            watch[vid] = 0
        elif n is not None and int(vid) > oldest:
            watch[vid] = n + 1
            if n + 1 >= GONE:
                watch[vid] = now.isoformat(timespec="seconds")
                if vid not in expected:
                    out.append(p)
    watch = {v: n for v, n in watch.items() if v in mine}
    if watch != (a.get("watch") or {}):
        save(a | {"watch": watch})
    return out


def leave_out(cfg: dict) -> None:
    """The clips of a creator who is left out do not go out any more."""
    a, n = load(), 0
    for c in a["clips"]:
        if not c.get("gone") and variety.unwanted(cfg, c):
            c["gone"] = OUT
            n += 1
    if n:
        save(a)
        print(f"your list: {n} clips left out with their creator")


def hold(title: str, now: datetime) -> bool:
    """Ranks 1 and 2 stop going out. True if they were going out until now."""
    a = load()
    if a.get("held") or not a["clips"]:
        return False
    a["held"] = {"since": now.isoformat(timespec="seconds"), "why": title}
    save(a)
    return True


def risky(a: dict | None = None) -> set:
    """The clips that must not go out for now."""
    a = a or load()
    return {c["key"] for c in a["clips"] if c.get("rank")} if a.get("held") else set()
