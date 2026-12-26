"""When would each clip of the list go out with N posts a day? The real rules, without the network. usage: when.py 13,16,20,22 60 (hours, seconds at most; in a copy of the repo)"""
import collections, json, os, sys; sys.path.insert(0, os.getcwd()); os.environ.update(IG_USER_ID="1", IG_ACCESS_TOKEN="EAGx")
from datetime import datetime, timedelta, date, timezone
from bot import aside, sources, state, variety, phonequeue as pq
cfg, hist, q = state.load_config(), state.load_history(), pq.load()
hours = [int(h) for h in sys.argv[1].split(",")]; limit = float(sys.argv[2]); import time; t0 = time.time()
sources.download = lambda c, w: dict(c, path="x"); aside._unfit = lambda *a: ""
a = aside.load(); info = {c["key"]: c for c in a["clips"]}; print(hours, aside.counts(hist, q))
posts = pq.as_history_entries(q); taken = {p["posted_at"][:13] for p in posts}; FIRST = day = date.today() + timedelta(days=1); out, bot, empty_days = [], [], collections.Counter()
class D(datetime):
    @classmethod
    def now(cls, tz=None): return datetime(day.year, day.month, day.day, 6, tzinfo=timezone.utc)
aside.datetime = D; real_load = aside.load; aside.load = lambda: a
while day < date(2026, 12, 22) + timedelta(days=190) and time.time() - t0 < limit:
    for h in hours:
        if f"{day}T{h:02}" in taken: continue
        posts.sort(key=lambda p: p["posted_at"])
        c = aside.pick(cfg, hist, day.isoformat(), posts, {p["key"] for p in posts})
        if c: out.append((day, h, c))
        else: bot.append((day, h)); c = {"key": f"tiktok:bot{len(bot)}", "url": "", "title": f"found {len(bot)}", "uploader": f"new{len(bot) % 60}", "description": ""}
        posts.append({"key": c["key"], "url": c["url"], "title": c.get("caption") or c["title"], "uploader": c["uploader"], "description": (c.get("description") or "")[:200], "hashes": [], "posted_at": f"{day}T{h:02}:00:00+01:00"})
    day += timedelta(days=1)
left = [k for k, s in aside.states(hist, {"items": [{"key": p["key"], "state": "ready"} for p in posts]}).items() if s == "left"]
print("until", day, "|", len(out), "of the list go out,", len(bot), "times for the bot's finds,", len(left), "still in the list")
w, b = collections.Counter((x[0] - FIRST).days // 7 for x in out), collections.Counter((x[0] - FIRST).days // 7 for x in bot)
print("of the list, a week:", [w[i] for i in range(27)]); print("the bot's finds    :", [b[i] for i in range(27)]); print("first time without a clip of the list:", bot[:3])
print("first evening clips:", [(str(d), h, (c.get("caption") or c["title"])[:34], c["uploader"]) for d, h, c in out if h == 20][:9])
styles = collections.Counter(len([1 for x in posts if x["posted_at"][:10] == str(d)]) for d in {x[0] for x in out}); print("posts a day:", dict(styles))
