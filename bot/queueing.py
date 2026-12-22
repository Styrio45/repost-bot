"""Keeps Buffer's queue filled with the next TikTok posts (3 a day, at your times).

Buffer publishes each one itself at the exact time, so a late or missed GitHub run changes
nothing: the next run just tops the queue up again (about 3 days ahead).
"""
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import campaign, dedupe, incidents, manual, media, phonequeue, planned, status, variety
from .posters import buffer
from .state import save_history


def _when(text: str) -> datetime:
    t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def free_slots(cfg: dict, hist: dict, queued: list[datetime], now: datetime, days: int = 4) -> list[datetime]:
    """The next posting times that nothing is queued or posted for yet."""
    taken = queued + [_when(x) for x in hist.get("post_slots", [])]
    today = now.astimezone(ZoneInfo(cfg["timezone"])).date()
    out = []
    for d in range(days):
        for slot in campaign.slot_times(cfg, today + timedelta(days=d)):
            if slot > now + timedelta(minutes=10) and \
                    not any(abs((slot - t).total_seconds()) < 45 * 60 for t in taken):
                out.append(slot)
    return out


def check_sent(hist: dict, org_id: str, channel_id: str) -> int:
    """What happened to the posts queued earlier: published (keep the link), failed, or still
    waiting after their time. Returns how many recent ones failed (to be replaced at once)."""
    open_ = [p for p in hist["posted"] if (p.get("buffer") or {}).get("status") == "scheduled"]
    if not open_:
        return 0
    now = datetime.now(timezone.utc)
    done = {x["id"]: x for x in buffer.posts(org_id, channel_id, ["sent", "error"])}
    failed = 0
    for p in open_:
        x = done.get(p["buffer"]["id"])
        slot = _when(p["posted_at"])
        if not x:
            late = (now - slot).total_seconds() / 60
            if late > 45:
                why = "Buffer ne l'a pas encore publié"
                print(f"late: {p['key']} was due {slot:%d/%m %H:%M}")
                status.update(slot, "failed" if late > 180 else "retrying", p.get("title", ""),
                              p.get("uploader", ""), detail=why)
            continue
        if x["status"] == "sent":
            p["buffer"].update(status="sent", link=x.get("externalLink") or "")
            status.update(slot, "posted", p.get("title", ""), p.get("uploader", ""),
                          link=p["buffer"]["link"], detail="publié sur TikTok")
            print(f"published: {p['key']} {p['buffer']['link']}")
            continue
        why = ((x.get("error") or {}).get("message") or "unknown error")[:200]
        print(f"NOT published: {p['key']}: {why}")
        incidents.record("tiktok", why, "unresolved")
        status.update(slot, "failed", p.get("title", ""), p.get("uploader", ""), detail=why)
        hist.setdefault("unpublished", []).append(p["buffer"]["id"])
        hist["posted"].remove(p)                       # not on the account: it may be offered again...
        if "video" in why.lower():                     # ...unless the video itself was the problem
            hist["rejected"][p["key"]] = f"TikTok refused it: {why}"
        failed += (now - slot).total_seconds() < 24 * 3600
    save_history(hist)
    return failed


def choose(cfg: dict, hist: dict, plan: list, slot: datetime, planned_ok: bool = True,
           extra: list | None = None, exclude: set | None = None, cands: list | None = None):
    """The clip for one slot: the one you planned, else the best of the reserve that fits that
    day. Returns (clip, planned entry or None), or (None, None)."""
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
        why = "official or blocked creator" if variety.blocked(dict(cfg, off_topic={}), clip) else \
            "already posted" if dedupe.is_duplicate(clip["hashes"], hist["posted"] + extra, d["frame_distance"],
                                                    d["matching_frames"]) else ""
        if not why:
            return clip, entry
        print(f"planned clip skipped ({why}): a searched clip takes the slot")
        entry.update(done=True, result="skipped", skipped=why)
        planned.save(plan)
        entry = None
    picked = pick_clips(cfg, hist, 1, day=slot.astimezone(ZoneInfo(cfg["timezone"])).date().isoformat(),
                        extra=manual.as_history_entries() + planned.history_entries(plan) + extra,
                        exclude=exclude, cands=cands)
    save_history(hist)
    return (picked[0], None) if picked else (None, None)


def fill(cfg: dict, hist: dict, now_count: int = 0) -> None:
    """Top up the queue. now_count > 0: publish that many clips right away, one minute apart."""
    from .main import WORK, build_caption
    tk = cfg["targets"]["tiktok"]
    try:
        ch = buffer.tiktok_channel(tk.get("account", ""))
    except Exception as e:                              # tell the phone, once a day
        today = datetime.now(ZoneInfo(cfg["timezone"])).replace(hour=0, minute=0, second=0, microsecond=0)
        status.update(today, "failed", "Connexion à Buffer", detail=str(e)[:200])
        raise
    org, cid = ch["organizationId"], ch["id"]
    print(f"Buffer connected to TikTok @{buffer.short(ch.get('name'))}"
          + (" (QUEUE PAUSED in Buffer!)" if ch.get("isQueuePaused") else ""))
    hist.setdefault("post_slots", [])
    phonequeue.retire(cfg, hist)
    failed = check_sent(hist, org, cid)

    now = datetime.now(timezone.utc).replace(microsecond=0)
    queued = [_when(x["dueAt"]) for x in buffer.posts(org, cid, ["scheduled", "sending"]) if x.get("dueAt")]
    if now_count:
        slots = [now + timedelta(minutes=2 + k) for k in range(min(now_count, 5))]
    else:
        room = max(min(tk.get("queue_size", 9), 9) - len(queued), 0)     # Buffer free: 10 at most
        slots = free_slots(cfg, hist, queued, now)[:room]
    plan = planned.load()
    if not now_count:                                           # posts you planned at other times
        for at in (_when(e["at"]) for e in plan if not e.get("done")):
            if now + timedelta(minutes=10) < at < now + timedelta(days=4) and \
                    not any(abs((at - t).total_seconds()) < 60 for t in slots + queued):
                slots = sorted(slots + [at])
    # a post that failed is replaced right away (3 replacements a day at most)
    today = now.date().isoformat()
    used = sum(x.startswith(today) for x in hist.get("replacements", []))
    asap = [] if now_count else [now + timedelta(minutes=5 + 2 * k) for k in range(min(failed, 3 - used))]
    slots = asap + slots
    print(f"{len(queued)} posts already queued, {len(slots)} to add ({len(asap)} replacing failed ones)")

    failures = 0
    for slot in slots:
        local = slot.astimezone(ZoneInfo(cfg["timezone"]))
        day = local.date().isoformat()
        clip, entry = choose(cfg, hist, plan, slot, planned_ok=not now_count and slot not in asap)
        if not clip:
            print("no clip available for this slot")
            break
        caption = build_caption(cfg, clip, "tiktok")[1]
        try:
            video = media.make_vertical(clip["path"])
            post_id = buffer.schedule(cid, buffer.upload(video, org), caption, slot)
        except Exception as e:
            why = str(e)[:300]
            print(f"not queued {clip['key']}: {why}")
            incidents.record("tiktok", why, "unresolved")
            failures += 1
            if failures >= 2 or "Buffer" in why and ("401" in why or "403" in why or "Unauthorized" in why):
                break
            continue
        print(f"queued for {local:%d/%m %H:%M}: {clip['key']}\n{caption}")
        hist["posted"].append({
            "key": clip["key"], "url": clip["url"], "title": clip.get("caption") or clip["title"],
            "uploader": clip["uploader"], "label": clip.get("label"), "fit_score": clip.get("fit_score"),
            "hashes": clip["hashes"], "posted_at": local.isoformat(timespec="seconds"),
            "results": {"tiktok": f"buffer:{post_id}"}, "errors": {},
            "buffer": {"id": post_id, "status": "scheduled"},
        })
        if slot in asap:
            hist.setdefault("replacements", []).append(slot.isoformat())
        elif not now_count:
            hist["post_slots"].append(slot.isoformat())
        if entry:
            entry["done"], entry["result"] = True, "queued"
            planned.save(plan)
        save_history(hist)
        status.update(local, "pending", clip.get("caption") or clip["title"], clip.get("uploader", ""),
                      detail="programmé : publication automatique par Buffer")
    save_history(hist)
    shutil.rmtree(WORK, ignore_errors=True)
    if failures:
        sys.exit(1)                                     # red run on GitHub so it is noticed
