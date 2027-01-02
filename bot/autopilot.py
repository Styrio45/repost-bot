"""Automatic publishing: the clips of the queue (docs/data/queue.json) go out without you.

TikTok only lets an app it has audited post publicly. Buffer is one: it publishes each clip by
itself at its time. Its free plan keeps 10 waiting posts at most, so every run gives it the next
clips, about 3 days ahead: a late or missed run changes nothing. It also allows about 33 requests
a day: a run makes 2, plus one per clip. The comments come with them (bot/comments.py).

A clip in Buffer's hands has "auto": true and "buffer", its number there. A clip that Buffer does
not take stays with the phone, which reminds you at its time.
"""
import os
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import comments, incidents, status
from . import phonequeue as pq
from .posters import buffer
from .state import save_history
from .storage import fetch

FULL = 10                               # waiting posts in Buffer's free plan
APART = timedelta(minutes=45)           # between two posts, when one gets a new time
REPLACED = 3                            # new tries a day at most
TRIES = 3                               # refusals before a clip is dropped
LINK = re.compile(r"connect|token|permission|authori[sz]|expired|log ?in|account", re.I)        # not the clip's fault
VIDEO = re.compile(r"duration|too (long|short|large|big)|format|file size|resolution|aspect|codec|frame ?rate|"
                   r"unsupported|not supported|copyright|guideline|violat", re.I)               # will never work
LENGTH = re.compile(r"^(?!.*(?:caption|character|hashtag|title|\btext\b)).*(?:duration|too long|\blength\b)", re.I | re.S)
STEPS = (300, 180)                      # seconds: what TikTok allows, below its 10 minutes. Up to 3 minutes: always fine


def _text(caption) -> str:
    return " ".join(str(caption or "").split())


def _midnight(cfg: dict, now: datetime) -> datetime:
    """The bot's own warnings are dated midnight: the app shows them as a banner for that day."""
    return now.astimezone(ZoneInfo(cfg["timezone"])).replace(hour=0, minute=0, second=0, microsecond=0)


def _late(i: dict) -> int:
    return i["ts"]


def stop(cfg: dict, q: dict, now: datetime, why: str, title: str = "Publication automatique arrêtée",
         step: str = "") -> None:
    """Tells you, in the app, what to repair. Until then the phone reminds you."""
    q["stopped"] = why[:200]
    if step:                                                # this one of your steps is to do again
        q["setup"] = {**q.get("setup", {}), "given": bool(os.environ.get("GITHUB_ACTIONS")),
                      **({"account": True, "key": True} if step == "tiktok" else {}), step: False, "problem": step}
    status.update(_midnight(cfg, now), "failed", title, detail=q["stopped"], head="⚠️ " + title)


def connect(cfg: dict, q: dict, now: datetime) -> dict | None:
    """Buffer's channel and its posts of these days, or None when it does not answer.
    q["stopped"] tells the app what you have to repair."""
    q["mode"] = "auto"
    try:
        ch = buffer.tiktok_channel(cfg["targets"]["tiktok"].get("account", ""), comments.known().get("org", ""))
        found, said = buffer.look(ch["organizationId"], ch["id"], now - timedelta(days=3), comments.since(now))
    except Exception as e:
        print(f"::warning::Buffer does not publish: {str(e)[:300]}")
        q["silent"] = q.get("silent", 0) + 1
        if isinstance(e, buffer.Stopped) or q["silent"] >= 3:      # (once or twice: only the network)
            stop(cfg, q, now, str(e), step=getattr(e, "step", ""))
        return None
    print(f"Buffer connected to TikTok @{buffer.short(ch.get('name'))}: {len(found)} posts these days")
    q.pop("silent", None)
    # your steps, ticked in the app (the last one only counts when it is GitHub that has the key)
    q["setup"] = {"account": True, "tiktok": True, "key": True, "given": bool(os.environ.get("GITHUB_ACTIONS"))}
    if ch.get("isQueuePaused"):
        stop(cfg, q, now, "la file est en pause dans Buffer : appuie sur « Reprendre » là-bas",
             "Publication automatique en pause")
    elif q.pop("stopped", None):
        status.clear(_midnight(cfg, now))
    return {"org": ch["organizationId"], "channel": ch["id"], "posts": {x["id"]: x for x in found}, "comments": said, "full": False}


def soon(q: dict, now: datetime) -> datetime:
    """The next moment that is far enough from every other post."""
    t = now + timedelta(minutes=5)
    for x in sorted(pq.when(i["at"]) for i in q["items"]):
        if abs(x - t) < APART:
            t = x + APART
    return t


def set_time(cfg: dict, i: dict, at: datetime) -> None:
    i.update(at=at.astimezone(ZoneInfo(cfg["timezone"])).isoformat(timespec="seconds"), ts=int(at.timestamp()))


def back(i: dict) -> None:
    """This clip is no longer in Buffer's hands."""
    for k in ("auto", "buffer", "channel", "lost"):
        i.pop(k, None)


def too_long(hist: dict, i: dict, why: str) -> bool:
    """TikTok does not want it because of its length ("... for this account", it may add: LINK does not count here).
    It is remembered: no other one as long is tried (variety.learned)."""
    most = next((s for s in STEPS if s < (i.get("duration") or 0)), None)
    if not most or not LENGTH.search(why) or re.search(r"token|expired|connect", why, re.I):
        return False
    hist["longest"] = min(most, hist.get("longest") or most)
    print(f"videos of more than {hist['longest'] // 60} minutes are not tried any more")
    return True


def check(cfg: dict, hist: dict, q: dict, now: datetime, link: dict, profile_read: bool) -> None:
    """What Buffer did with the clips it has: published, refused by TikTok, still waiting, deleted by you."""
    tz = ZoneInfo(cfg["timezone"])
    for i in sorted((i for i in pq.waiting(q) if i.get("auto")), key=_late):
        x, slot = link["posts"].get(i["buffer"]), pq.when(i["at"])
        late, here = now - slot, slot.astimezone(tz)
        if x is None:
            if i.get("channel") != link["channel"]:         # you removed TikTok from Buffer and added it again
                back(i)
                continue
            i["lost"] = i.get("lost", 0) + 1                # (a new post may take a moment to be listed)
            if i["lost"] >= 2:
                print(f"deleted in Buffer, forgotten: {i['key']}")
                q["items"].remove(i)
                hist["rejected"][i["key"]] = "deleted in Buffer"
            continue
        i.pop("lost", None)
        if x["status"] == "sent":
            found = re.search(r"/(?:video|photo)/(\d+)", x.get("externalLink") or "")
            if not found and profile_read and late < timedelta(days=1):     # sent, but not on your profile yet
                status.update(here, "confirming", i["title"], i["creator"], detail="envoyé à TikTok, pas encore visible sur ton profil")
                continue
            pq.published(cfg, hist, i, pq.when(x.get("sentAt") or i["at"]), x.get("externalLink"),
                         found.group(1) if found else "published")
            if not found and profile_read:
                status.update(here, "failed", i["title"], i["creator"], detail="envoyé à TikTok, jamais apparu sur ton profil")
        elif x["status"] == "error":
            e = x.get("error") or {}
            why = str(e.get("message") or e.get("rawError") or "erreur inconnue")[:200]
            print(f"NOT published: {i['key']}: {why}")
            incidents.record("tiktok", why, "unresolved")
            back(i)
            long = too_long(hist, i, why)
            if not LINK.search(why):
                i["refused"] = i.get("refused", 0) + 1
            if long or i.get("refused", 0) >= TRIES or VIDEO.search(why) and not LINK.search(why):
                q["items"].remove(i)
                hist["rejected"][i["key"]] = f"TikTok refused it: {why}"
            else:
                set_time(cfg, i, now - timedelta(minutes=1))        # the first of the clips to publish now
            new = bring_forward(cfg, hist, q, now, 1)
            status.update(here, "failed", i["title"], i["creator"],
                          detail=why + (f" · remplacé à {new[0].astimezone(tz):%H:%M}" if new else ""))
        elif late > timedelta(minutes=45):
            print(f"late: {i['key']} was due {here:%d/%m %H:%M}")
            status.update(here, "failed" if late > timedelta(hours=3) else "retrying", i["title"], i["creator"],
                          detail="Buffer ne l'a pas encore publié")


def take_back(q: dict, link: dict, keys: set, keep: bool = False) -> int:
    """These clips must not go out for now: Buffer deletes them, they leave the queue.
    keep: they stay in the queue, for another time."""
    n = 0
    for i in [i for i in pq.waiting(q) if i.get("auto") and i["key"] in keys]:
        x = link["posts"].get(i["buffer"])
        if x and x["status"] != "scheduled":                # too late, it is on its way
            continue
        try:
            buffer.delete(i["buffer"])
        except Exception as e:                              # tried again at the next run
            print(f"::warning::still in Buffer: {i['key']}: {str(e)[:200]}")
            continue
        link["posts"].pop(i["buffer"], None)
        if keep:
            back(i)
        else:
            q["items"].remove(i)
        n += 1
        print(f"taken back from Buffer: {i['key']}")
    return n


def bring_forward(cfg: dict, hist: dict, q: dict, now: datetime, count: int, most: int = REPLACED) -> list[datetime]:
    """The first `count` clips that Buffer does not have go out as soon as possible. Returns their times."""
    today, times = now.date().isoformat(), []
    for i in sorted((i for i in pq.waiting(q) if not i.get("auto")), key=_late)[:count]:
        others = {"items": [x for x in q["items"] if x is not i]}
        at = soon(others, now)
        if sum(x.startswith(today) for x in hist.get("replacements", [])) >= most:      # enough for today
            at = next(iter(pq.free_slots(cfg, hist, others, now, days=60)), at)
        hist.setdefault("replacements", []).append(now.isoformat(timespec="seconds"))
        set_time(cfg, i, at)
        times.append(at)
        print(f"to publish at {at:%d/%m %H:%M} UTC: {i['key']}")
    return times


def hand_over(cfg: dict, hist: dict, q: dict, now: datetime, link: dict) -> int:
    """Gives Buffer the next clips. Returns how many it did not take."""
    from .main import WORK
    tz, failures = ZoneInfo(cfg["timezone"]), 0
    taken = {i.get("buffer") for i in q["items"]} | {p.get("buffer") for p in hist["posted"][-100:]}
    for i in sorted((i for i in pq.waiting(q) if not i.get("auto")), key=_late):
        # already there, but this queue did not know: a run that was cut before it could note it
        x = next((x for x in link["posts"].values() if x["id"] not in taken and x.get("dueAt")
                  and x["status"] in ("scheduled", "sending", "sent") and _text(x.get("text")) == _text(i["caption"])), None)
        at = pq.when(x["dueAt"] if x else i["at"])
        if not x:
            theirs = [j["ts"] for j in pq.waiting(q) if j.get("auto")]
            # one place stays free, for a clip that has to go out before the others
            if link["full"] or len(theirs) >= FULL - (not theirs or i["ts"] > max(theirs)):
                break
            if at < now:                                    # its time passed without you
                if pq.when(i.get("checked") or i["added"]) < at + timedelta(minutes=30) and not i.get("refused"):
                    continue                                # perhaps you are publishing it right now
                at = soon({"items": [j for j in q["items"] if j is not i]}, now)
            try:
                asset = buffer.upload(fetch(i, WORK), link["org"])
                at = max(at, datetime.now(timezone.utc).replace(microsecond=0) + timedelta(minutes=2), now)
                x = {"id": buffer.schedule(link["channel"], asset, i["caption"], at)}
            except buffer.Stopped as e:                     # for example a key that may only read
                print(f"::warning::Buffer does not publish: {e}")
                stop(cfg, q, now, str(e), step=e.step)
                pq.save(cfg, hist, q)
                return failures + 1
            except Exception as e:
                why = str(e)[:300]
                if "LimitReached" in why:                   # your own posts wait in Buffer too
                    print(f"Buffer is full: {why}")
                    link["full"] = True
                    break
                print(f"not given to Buffer: {i['key']}: {why}")
                incidents.record("tiktok", why, "unresolved")
                if too_long(hist, i, why):                  # Buffer says it before TikTok: its time goes to another one
                    q["items"].remove(i)
                    hist["rejected"][i["key"]] = f"TikTok refused it: {why}"
                    continue
                failures += 1
                if failures >= 2:
                    break
                continue
        i.update(auto=True, buffer=x["id"], channel=link["channel"])
        taken.add(x["id"])
        set_time(cfg, i, at)
        pq.save(cfg, hist, q)                               # an interrupted run keeps what Buffer has
        save_history(hist)
        print(f"goes out by itself {at.astimezone(tz):%d/%m %H:%M}: {i['key']}")
        status.update(at.astimezone(tz), "pending", i["title"], i["creator"], detail="programmé : part tout seul")
    return failures
