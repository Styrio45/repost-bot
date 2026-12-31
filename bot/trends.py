"""The mix follows your statistics: which kinds of videos please the people who see them?

    python -m bot.trends        # says what your numbers give today

Each run reads the numbers of your own TikTok (docs/data/tiktok.json): your videos of the last six weeks that
are at least a day old, and what each one is (data/history.json, data/manual.json). Each is compared with the
usual video of the days around it, half for its views, half for its reactions (likes, comments, shares,
saves). The newer it is the more it counts: half as much after a week. The result is the attraction of each
kind: 2 = twice the usual video.

The posts of the week (config: variety.per_week) are then shared again: a kind with an attraction of 2 asks
for twice its usual number, between its least and its most. Few videos prove little, and one that explodes is
not a rule: each kind starts with three ordinary videos, and none counts for more than eight times the usual.
When the scenes of the novels bring less than usual, the memes get that much more.
"""
import json
import math
import re
from datetime import datetime, timedelta, timezone
from statistics import median

from . import manual, variety
from .state import ROOT, load_config, load_history

NUMBERS = ROOT / "docs" / "data" / "tiktok.json"        # written by bot/appdata.py
MIX = ROOT / "docs" / "data" / "mix.json"               # for the app; written here only
DAYS = 42           # the videos that count
YOUNG = 24          # hours before the numbers of a video say something
HALF = 7            # days: a video this much older counts half as much
AROUND = 10         # days before and after a video: the usual video is that of these days...
NEAREST = 8         # ...or of this many videos, the nearest
ORDINARY = 3        # videos like the others that each kind starts with
MOST = 3            # log2: eight times the usual at most
NARRATION, FUN = "voice-over", "meme"       # when the first falls, the second gets that much more
MOVES = 0.4         # log2: a third more or less than the weeks before is a change


def _when(text) -> datetime:
    t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _kinds(cfg: dict, hist: dict) -> dict:
    """{number of your video: what it is}"""
    out = {p["key"].split(":", 1)[1]: variety.kind(cfg, p) for p in manual.as_history_entries() if p["key"].startswith("tiktok:")}
    for p in hist["posted"]:
        vid = str((p.get("results") or {}).get("tiktok") or "")
        at = re.search(r"/video/(\d+)", str(p.get("link") or ""))
        for n in {vid, at and at[1]}:
            if n and n.isdigit():
                out[n] = variety.kind(cfg, p)
    return out


def videos(cfg: dict, hist: dict, now: datetime) -> list[dict]:
    """Your videos whose numbers count, each with its score: 0 = like the usual video of its days, 1 = twice, -1 = half."""
    kinds, out, never = _kinds(cfg, hist), [], cfg["variety"].get("never") or []
    for v in json.loads(NUMBERS.read_text(encoding="utf-8"))["videos"]:
        t, st = _when(v["t"]), kinds.get(str(v["id"]))
        if st and timedelta(hours=YOUNG) <= now - t <= timedelta(days=DAYS):
            out.append({"id": str(v["id"]), "t": t, "kind": st if st in never else variety.in_week(cfg, st), "views": int(v.get("views") or 0),
                        "reactions": sum(int(v.get(k) or 0) for k in ("likes", "comments", "shares", "saves")),
                        "title": v.get("title") or "", "link": v.get("link") or ""})
    for v in out:
        by = sorted(out, key=lambda o: abs(o["t"] - v["t"]))
        near = [o for o in by if abs(o["t"] - v["t"]) <= timedelta(days=AROUND)]
        near = near if len(near) >= NEAREST else by[:NEAREST]
        score = (math.log2((v["views"] + 10) / (median(o["views"] for o in near) + 10))
                 + math.log2((v["reactions"] + 1) / (median(o["reactions"] for o in near) + 1))) / 2
        v["score"] = max(-MOST, min(MOST, score))
    return out


def _mean(some: list[dict], now: datetime, ordinary: float) -> float:
    w = [0.5 ** ((now - v["t"]) / timedelta(days=HALF)) for v in some]
    return sum(x * v["score"] for x, v in zip(w, some)) / (sum(w) + ordinary) if some else 0.0


def share(per_week: dict, scores: dict, total: float) -> dict:
    """{kind: posts a week}: the usual numbers, moved by the scores, between their bounds; "total" posts in all."""
    ask = {k: n[0] * 2 ** scores.get(k, 0) for k, n in per_week.items()}
    bound = lambda f: {k: min(max(ask[k] * f, n[1]), n[2]) for k, n in per_week.items()}
    low, high = 0.0, 1000.0
    for _ in range(60):                                     # the one factor with which they add up
        mid = (low + high) / 2
        low, high = (mid, high) if sum(bound(mid).values()) < total else (low, mid)
    return bound(high)


def whole(week: dict, total: int) -> dict:
    """The same in whole videos: what is left goes to the biggest remainders."""
    out = {k: int(n) for k, n in week.items()}
    for k in sorted(week, key=lambda k: out[k] - week[k])[:max(total - sum(out.values()), 0)]:
        out[k] += 1
    return out


def read(cfg: dict, hist: dict, now: datetime | None = None) -> dict:
    """What your numbers say: {"week": {kind: posts a week}, "kinds": {kind: its numbers, also of those you do
    not want any more}, "seen": the videos}"""
    now = now or datetime.now(timezone.utc)
    per_week, seen = cfg["variety"]["per_week"], videos(cfg, hist, now)
    kinds, scores = {}, {}
    for k in [*per_week, *(cfg["variety"].get("never") or [])]:
        mine = [v for v in seen if v["kind"] == k]
        scores[k] = _mean(mine, now, ORDINARY)
        new = [v for v in mine if now - v["t"] <= timedelta(days=7)]
        old = [v for v in mine if timedelta(days=7) < now - v["t"] <= timedelta(days=28)]
        moved = sum(v["score"] for v in new) / len(new) - sum(v["score"] for v in old) / len(old) if min(len(new), len(old)) >= 2 else None
        kinds[k] = {"videos": len(mine), "attraction": round(2 ** scores[k], 2),
                    "trend": None if moved is None else "up" if moved >= MOVES else "down" if moved <= -MOVES else "same",
                    "views": round(median(v["views"] for v in mine)) if mine else None,
                    "reactions": round(median(v["reactions"] for v in mine)) if mine else None}
    if NARRATION in scores and FUN in scores:
        scores[FUN] += max(0.0, -scores[NARRATION])
    return {"week": share(per_week, scores, 7 * len(cfg["post_times"])), "kinds": kinds, "seen": seen}


def apply(cfg: dict, hist: dict, now: datetime | None = None) -> dict:
    """The settings, with the numbers of the week that your statistics ask for. Without them (a damaged file),
    the usual ones: the posts never wait for it."""
    if not (cfg.get("variety") or {}).get("per_week"):
        return cfg
    try:
        got = read(cfg, hist, now)
    except Exception as e:
        print(f"::warning::the mix keeps its usual numbers: {type(e).__name__} {str(e)[:150]}")
        return cfg
    print("the mix of the week: " + ", ".join(f"{k} {got['week'].get(k, 0):.1f} (x{row['attraction']}, {row['videos']} videos)" for k, row in got["kinds"].items()))
    return cfg | {"variety": cfg["variety"] | {"week": got["week"]}}


def show(cfg: dict, hist: dict, ready: dict, put_aside: int = 0, now: datetime | None = None) -> None:
    """For the app (docs/data/mix.json): what each kind brings, how many a week the bot posts (the days before: log).
    ready: {kind: clips that wait in the queue}; put_aside: the clips of your list whose kind never goes out."""
    now = now or datetime.now(timezone.utc)
    got, per_week, total = read(cfg, hist, now), cfg["variety"]["per_week"], 7 * len(cfg["post_times"])
    week, usual = whole(got["week"], total), whole(share(per_week, {}, total), total)
    try:
        old = json.loads(MIX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    today = now.date().isoformat()
    log = [r for r in old.get("log") or [] if r["d"] < today][-59:] + [{"d": today, "week": week}]
    best = {}
    for v in sorted(got["seen"], key=lambda v: v["score"]):
        best[v["kind"]] = {"title": v["title"][:200], "link": v["link"], "views": v["views"], "reactions": v["reactions"]}
    out = {"days": DAYS, "posts": total, "videos": len(got["seen"]), "aside": put_aside,
           "kinds": [{"kind": k, **row, "week": week.get(k, 0), "usual": usual.get(k, 0), "ready": ready.get(k, 0), "best": best.get(k)} for k, row in got["kinds"].items()],
           "log": log}
    if {k: v for k, v in old.items() if k != "updated"} != out:
        MIX.write_text(json.dumps({"updated": now.isoformat(timespec="seconds")} | out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cfg_, hist_ = load_config(), load_history()
    apply(cfg_, hist_)
    for one in sorted(read(cfg_, hist_)["seen"], key=lambda v: (v["kind"], -v["score"])):
        print(f"  {one['kind']:11}{one['t']:%d/%m %H:%M}  x{2 ** one['score']:<6.2f}{one['views']:>7} views{one['reactions']:>6} reactions  {one['title'][:60]}")
