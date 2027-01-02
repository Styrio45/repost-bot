"""The comments under your TikTok videos: read all day long, counted, understood (bot/sayings.py) and taken
into account.

Buffer, which publishes the videos, also gives their comments, even those that TikTok hides.
  A request to take a video down: its creator goes on the blacklist (bot/leftout.py); their clips leave the
  queue, Buffer and your list. You are told, with the link of the video, until it is no longer on your profile: TikTok lets no
  program delete a video that is online, so the last tap is yours.
  A wish ("more Necrons please"): clips about them go first for two weeks.
  A creator whose videos please gets a few points when the bot chooses; the others lose some.

This repository is public: never write the words of a comment, nor the name of who wrote it, where anybody can
read them. The names that are left out are kept as a print (variety.hidden). The comments themselves, for you to
read in the app, are closed one by one: only your code opens them (bot/vault.py).

data/comments.json: "org", "channel" (Buffer's numbers), "left" (its requests), "read" (last reading),
"seen" {comment: [day, kind]} of these days, "videos" {video: {kind: how many}}, "asked" {video: "on" which
day, "sure", "out": its creator is on the blacklist, "told" how many times and in which "slot", "done"}, "wishes" [[day, subject]], "out" {print: day}, "taste" {creator: points}.
docs/data/comments.json: the numbers that the app shows. docs/data/words.json: the last comments, closed: "for"
(whose code), "boxes" [{"id", "at", "box"}].
"""
import json
import re
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import leftout, manual, sayings, status, variety, vault
from .posters import buffer
from .state import COMMENTS as FILE, ROOT

APP, WORDS = (ROOT / "docs" / "data" / f"{name}.json" for name in ("comments", "words"))
RULES = 2               # +1 when the rules change: every comment is read and sorted again
AGAIN = 3               # days read again each time: a comment can reach Buffer late
KEPT = 10               # days a comment stays in "seen"
LAST = 500              # comments you can read in the app
SILENT = 6              # hours without asking, after Buffer refused to give the comments
PUBLISHING = 22         # requests a day kept for publishing: Buffer's free plan gives 1,000 in 30 days
MISSED = 2              # readings of your profile in a row without the video: you have deleted it
REMIND = (0, 1, 3, 7)   # days after the request on which your phone tells you
WISHES = 14             # days a wish counts
WISHED = 25             # points for a clip about it
# what people ask for more of
SUBJECT = re.compile(r"\b(salamander|raven guard|space wol[fv]|death guard|thousand sons|emperor'?s children|t'?au|dark angel|fallen|imperial fist|grey knight|"
                     r"deathwatch|sisters? of battle|sororitas|votann|genestealer|white scar|iron hand|iron warrior|night lord|word bearer|alpha legion|luna wol[fv]|"
                     r"blood angel|ultramarine|black templar|world eater|krieg|cadia|catachan|custodes|necron|tyranid|eldar|aeldari|drukhari|ork|mechanicus|knight|titan|"
                     r"dreadnought|terminator|commissar|inquisit|assassin|psyker|dante|mephiston|calgar|sigismund|kharn|abaddon|typhus|ahriman|lucius|fabius|bile|cypher|"
                     r"luther|valdor|malcador|erebus|loken|garro|cawl|trazyn|yarrick|cain|eisenhorn|ragnar|lemartes|titus|sanguinius|angron|curze|perturabo|fulgrim|"
                     r"guilliman|horus|lorgar|magnus|russ|lion el|dorn|vulkan|ferrus|corax|alpharius|omegon|jaghatai|mortarion|khorne|nurgle|tzeentch|slaanesh)")


def load() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}


def known() -> dict:
    """The same, for publishing: a damaged file never stops it."""
    try:
        return load()
    except ValueError as e:
        print(f"::warning::{FILE.name} is damaged: {str(e)[:100]}")
        return {}


def save(c: dict) -> None:
    FILE.write_text(json.dumps(c, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def closed() -> dict | None:
    """{comment: its box}. None: no file yet, or a damaged one, or one for another code. Then Buffer gives them all again."""
    try:
        w = json.loads(WORDS.read_text(encoding="utf-8"))
        return {b["id"]: b for b in w["boxes"] if b["at"] and b["box"]} if w["for"] == vault.READER else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _fresh(c: dict) -> datetime | None:
    """The comments written before that day are counted. None: none of them, they are all sorted again."""
    if c.get("rules") == RULES and c.get("read"):
        return datetime.fromisoformat(c["read"]) - timedelta(days=AGAIN)


def since(now: datetime) -> datetime | None:
    """The day from which to ask Buffer for comments, None: not now, it has just refused."""
    c = known()
    if c.get("silent") and now - datetime.fromisoformat(c["silent"]) < timedelta(hours=SILENT):
        return None
    return closed() is not None and _fresh(c) or now - timedelta(days=360)      # (it keeps a year)


def ask(now: datetime) -> list[dict] | None:
    """The comments since the last reading, in one request, for the runs that do not publish. None: no answer,
    or nothing asked (Buffer's numbers are not known yet; too few requests left for publishing)."""
    c, start = load(), since(now)
    left = c.get("left") or {}
    days = (datetime.fromisoformat(left["until"]) - now).total_seconds() / 86400 if left else 0
    if days > 0 and left["n"] < days * PUBLISHING:
        print(f"comments not read: {left['n']} requests left for {days:.0f} days, kept for publishing")
    elif c.get("org") and start:
        try:
            return buffer.comments(c["org"], c["channel"], start)
        except Exception as e:
            print(f"::warning::comments not read: {str(e)[:200]}")
            save(c | {"silent": now.isoformat(timespec="seconds")})
    return None


def _makers(post: dict) -> list:
    """The names of a video's creator. For a video you posted by hand, the one you credit in its text."""
    found = re.search(r"tiktok\.com/@([\w.]+)", "" if post.get("source") else post.get("url") or "")
    return [x for x in dict.fromkeys((found and found.group(1), post.get("uploader"))) if variety.creator(x)]


def take(cfg: dict, hist: dict, new: list[dict] | None, now: datetime, link: dict | None = None) -> None:
    """Counts the comments that were not known yet, notes what they ask, and keeps them for you. link: what autopilot.connect found."""
    asked_buffer, c = since(now), load()
    if link:
        c.update(org=link["org"], channel=link["channel"])
        if new is None and asked_buffer:
            c["silent"] = now.isoformat(timespec="seconds")
    if buffer.LEFT:
        c["left"] = {"n": buffer.LEFT["n"], "until": (now + timedelta(seconds=buffer.LEFT["seconds"])).isoformat(timespec="seconds")}
    if new is None:
        return save(c) if c != load() else None
    boxes, fresh = closed() or {}, _fresh(c)
    if not fresh:                                           # all of them again
        boxes, c = {}, {k: v for k, v in c.items() if k in ("org", "channel", "left", "asked", "out")} | {"rules": RULES}
        c["asked"] = {v: a for v, a in c.get("asked", {}).items() if a["sure"]}     # (a doubt may be gone with the new rules)
    c.pop("silent", None)
    seen, videos, asked = c.setdefault("seen", {}), c.setdefault("videos", {}), c.setdefault("asked", {})
    posts = {i["key"].split(":")[-1]: i for i in manual.load()} | {str((p.get("results") or {}).get("tiktok")): p for p in hist["posted"]}
    today, said = now.date().isoformat(), Counter()
    for x in sorted(new, key=lambda x: str(x.get("publishedAt"))):
        video = re.search(r"/(?:video|photo)/(\d+)", x.get("publicUrl") or "")
        if x["id"] in seen and x["id"] in boxes or x.get("isOwnEngagement") or not video:
            continue
        name, at = str((x.get("author") or {}).get("username") or ""), str(x.get("publishedAt") or now.isoformat())
        video, text, by = video.group(1), sayings.plain(x.get("text")), variety.creator(name)
        post = posts.get(video) or {}
        makers = _makers(post)
        theirs = by in map(variety.creator, makers)
        k = sayings.kind(text, mine=theirs, reply=bool(x.get("parentId")))
        if x["id"] not in boxes:
            boxes[x["id"]] = {"id": x["id"], "at": at, "box": vault.close({
                "video": video, "title": post.get("title") or "", "by": name, "maker": theirs, "kind": k,
                "reply": bool(x.get("parentId")), "text": str(x.get("text") or "")[:1000]})}
        if x["id"] in seen or fresh and at[:19] < fresh.isoformat()[:19]:       # (counted before)
            continue
        day = at[:10]
        seen[x["id"]] = [day, k]
        videos.setdefault(video, {}).setdefault(k, 0)
        videos[video][k] += 1
        said[k] += 1
        if k == "wish":
            c["wishes"] = c.get("wishes", []) + [[day, w] for w in dict.fromkeys(SUBJECT.findall(text))]
        if k in ("ask", "maybe") and not asked.get(video, {}).get("sure"):
            asked[video] = {"on": day, "sure": k == "ask", "title": post.get("title") or "", "found": now.isoformat(timespec="seconds")}
        if k == "ask" and (theirs or sayings.OWN.search(text)):             # not only a stranger's opinion
            asked[video]["out"], shown = True, {"number": post.get("number"), "video": post.get("key", ""), "hashes": post.get("hashes")}
            if theirs:
                leftout.add(cfg, [name, *makers], "asked", today, **shown)
            else:                                           # it is theirs, you had it from somebody else: both
                leftout.add(cfg, [name], "asked", today, **shown | {"number": ""})
                leftout.add(cfg, makers, "copy", today, post.get("number"))
            for who in [name, *makers]:                     # (written twice: see state.load_config)
                c.setdefault("out", {}).setdefault(variety.hidden(who), today)
    first, wished = ((now - timedelta(days=d)).date().isoformat() for d in (KEPT, WISHES))
    c.update(read=now.isoformat(timespec="seconds"), seen={i: s for i, s in seen.items() if s[0] >= first},
             wishes=[w for w in c.get("wishes", []) if w[0] >= wished], taste=taste(videos, posts))
    print("comments: " + (", ".join(f"{n} {k}" for k, n in said.most_common()) or "nothing new"))
    save(c)
    if boxes != closed():
        WORDS.write_text(json.dumps({"for": vault.READER, "boxes": sorted(boxes.values(), key=lambda b: b["at"])[-LAST:]}, indent=1) + "\n", encoding="utf-8")
    cfg["left_out"] = set(cfg.get("left_out", ())) | set(c.get("out", {}))


def taste(videos: dict, posts: dict) -> dict:
    """{creator: points}: 5 for each comment that likes their videos, -10 for each one that does not, 20 at most."""
    out = Counter()
    for video, n in videos.items():
        who = variety.creator((posts.get(video) or {}).get("uploader"))
        if who:
            out[who] += 5 * n.get("nice", 0) - 10 * n.get("bad", 0)
    return {who: max(-20, min(20, p)) for who, p in sorted(out.items()) if p}


def points(clip: dict) -> int:
    """What the comments say about this creator and this subject, when the bot chooses a clip."""
    c = known()
    said = f"{clip.get('title', '')} {clip.get('description', '')}".lower()
    return c.get("taste", {}).get(variety.creator(clip.get("uploader")), 0) + WISHED * any(w in said for _, w in c.get("wishes", []))


def unwanted(cfg: dict, items: list[dict]) -> set:
    """The clips of the queue whose creator is left out, whoever put them online."""
    said = lambda i: {"uploader": i.get("creator"), "url": i.get("source"), "caption": i.get("caption"), "names": i.get("names"), "uploader_handle": i.get("number")}
    return {i["key"] for i in items if variety.unwanted(cfg, said(i)) or leftout.same(cfg, i.get("hashes") or [], i.get("duration"))}


def expected() -> set:
    """The videos that may leave your profile without an alarm: somebody asked for it."""
    return set(known().get("asked", {}))


def follow(cfg: dict, profile: dict | None, now: datetime) -> None:
    """The videos you were asked to take down: your phone tells you, until they are no longer on your profile."""
    c, here = load(), now.astimezone(ZoneInfo(cfg["timezone"]))
    midnight = here.replace(hour=0, minute=0, second=0, microsecond=0)
    online = {str(v["id"]): v for v in (profile or {}).get("videos", [])}
    before, minute = json.dumps(c), 0
    for video, a in sorted(c.get("asked", {}).items()):
        if not a["sure"] or a.get("done"):
            continue
        minute += 1
        if video in online:
            a["missed"] = 0
            a["title"] = a["title"] or online[video]["title"].split("\n")[0]
            days = (here.date() - datetime.fromisoformat(a["found"]).astimezone(here.tzinfo).date()).days
            told = sum(d <= days for d in REMIND)
            if told > a.get("told", 0) and (not a.get("told") or 9 <= here.hour < 22):      # (reminders: not at night)
                slot = midnight + timedelta(minutes=minute)                     # (nothing is ever published at that time)
                a.update(told=told, slot=slot.isoformat())
                status.update(slot, "failed", "Vidéo à supprimer", link=online[video]["link"], head="🗑️ Vidéo à supprimer",
                              detail=f"On te demande d'enlever « {a['title'][:80]} ». Touche ici : elle s'ouvre dans TikTok, puis ••• et Supprimer.")
        elif online and int(video) > int(list(online)[-1]):                 # (the list was read far enough)
            a["missed"] = a.get("missed", 0) + 1
            if a["missed"] >= MISSED:
                a["done"] = now.date().isoformat()
                print(f"taken down: {video}")
                if a.get("slot"):
                    status.clear(datetime.fromisoformat(a.pop("slot")))
    if json.dumps(c) != before:
        save(c)


def show(cfg: dict, now: datetime) -> None:
    """docs/data/comments.json, for the app: numbers, and the videos to look at."""
    c = load()
    if not c.get("read"):
        return
    kinds = Counter()
    for n in c.get("videos", {}).values():
        kinds.update(n)
    week, asked = (now - timedelta(days=7)).date().isoformat(), c.get("asked", {})
    links = f"https://www.tiktok.com/@{cfg['targets']['tiktok'].get('account', '')}/video/"
    todo = [{"id": v, "title": a["title"], "link": links + v, "on": a["on"], "sure": a["sure"], "out": bool(a.get("out"))} for v, a in sorted(asked.items(), reverse=True)
            if not a.get("done") and not a.get("missed") and (a["sure"] or a["on"] >= week)]
    out = {"updated": c["read"], "total": sum(kinds.values()), "week": sum(s[0] > week for s in c.get("seen", {}).values()),
           "kinds": {k: kinds[k] for k in sayings.KINDS if kinds[k]}, "wishes": dict(Counter(w for _, w in c.get("wishes", [])).most_common(5)),
           "videos": {v: n for v, n in c.get("videos", {}).items()}, "todo": todo, "gone": [v for v, a in asked.items() if a.get("done")],
           "out": sorted({variety.hidden(b) for b in cfg.get("blocked_creators") or []} | set(cfg.get("left_out", ())))}
    APP.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
