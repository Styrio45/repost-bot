"""What goes out in the coming weeks, with the real rules and without the network: the calendar of the first days, then the kinds
week by week. usage: when.py 60 (seconds at most; in a copy of the repo)"""
import collections, os, random, sys; sys.path.insert(0, os.getcwd()); os.environ.update(IG_USER_ID="1", IG_ACCESS_TOKEN="EAGx")
import contextlib, io, time
from datetime import datetime, timedelta, timezone
from bot import aside, footage, language, main, media, pool, sources, state, trends, variety, phonequeue as pq
cfg, hist, q = state.load_config(), state.load_history(), pq.load(); limit, t0 = float(sys.argv[1]), time.time()
sources.download = lambda c, w: dict(c, path="x"); aside._unfit = lambda *a: ""; main.save_history = pq.save_history = pool.learn = lambda *a: None
footage.ready = lambda: None; footage.check = lambda *a: ""; language.check = lambda *a: None
main.media = type("M", (), {"probe": lambda p: {"duration": 60}, "frames": lambda *a: [], "NoVideo": media.NoVideo, "best_segment": lambda p, s: p}); main.dedupe = type("D", (), {"frame_hashes": lambda *a, **k: [], "is_duplicate": lambda *a, **k: None})
now = datetime.now(timezone.utc).replace(microsecond=0); pq.note_kinds(cfg, hist, q); cfg = trends.apply(cfg, hist, now); out = {i["key"] for i in pq.waiting(q) if i["kind"] in cfg["variety"]["never"]}
print("told memes that leave the queue:", [(i["at"][5:16], i["title"][:28]) for i in sorted(pq.waiting(q), key=lambda i: i["ts"]) if i["key"] in out]); q["items"] = [i for i in q["items"] if i["key"] not in out]
class Clock(datetime):
    T = now
    @classmethod
    def now(cls, tz=None): return cls.T.astimezone(tz) if tz else cls.T
aside.datetime = Clock; data = aside.load(); aside.load, aside.save = lambda: data, lambda a: None; info = {c["key"]: c for c in data["clips"]}
cands = [dict(i) for i in pool.load()["items"].values() if i.get("status") in ("waiting", "later")]; rng = random.Random(1); say = io.StringIO()
def arrivals(n):            # what the search brings each day, about
    return [{"key": f"tiktok:9{n}{k}", "platform": "tiktok", "url": f"https://www.tiktok.com/@new{w}/video/9{n}{k}", "title": f"found {n} {k} warhammer 40k", "description": f"found {n} {k} warhammer 40k", "uploader": f"new{w}", "uploader_handle": "", "duration": 40, "views": rng.randrange(1000, 90000), "kind": st} for k, st in enumerate(["lore", "lore", "edit", "edit", "animation", "voice-over"][:rng.randrange(2, 7)]) for w in [rng.randrange(60)]]
def put(c, t):
    q["items"].append({"key": c["key"], "source": c["url"], "title": c.get("caption") or c["title"], "creator": c["uploader"], "tags": (c.get("description") or "")[:200], "hashes": [], "at": t.astimezone(pq.ZoneInfo(cfg["timezone"])).isoformat(), "ts": int(t.timestamp()), "state": "ready",
                       "kind": variety.kind(cfg, c), "from": "list" if c["key"] in info else "reserve"})
end, slot_no, wrote, last, swap = datetime(2026, 12, 22, tzinfo=timezone.utc) + timedelta(days=190), 0, [], None, True
for t in pq.free_slots(cfg, hist, q, now, days=185):
    if t > end or time.time() - t0 > limit: break
    if last != t.date(): last = t.date(); cands += arrivals(slot_no); slot_no += 1
    Clock.T = t - timedelta(days=9) if t - timedelta(days=9) > now else now
    with contextlib.redirect_stdout(say): c, _ = pq.choose(cfg, hist, [], t, cands=cands, extra=pq.as_history_entries(q), exclude={i["key"] for i in q["items"]})
    if not c: wrote.append((t, "NOTHING")); continue
    put(c, t)
    if swap and t > now + timedelta(days=10):               # once ten days are full, the kinds that are missing take the times of those that are too many
        swap = False
        while (one := pq.surplus(cfg, hist, q, [], now))[0]:
            i, lack = one; i["stay"] = f"{now:%Y-%m-%d}"
            with contextlib.redirect_stdout(say): c, _ = pq.choose(cfg, hist, [], pq.when(i["at"]), planned_ok=False, cands=cands, kinds=lack, extra=pq.as_history_entries({"items": [x for x in q["items"] if x is not i]}), exclude={x["key"] for x in q["items"]})
            print("too many:", i["at"][5:16], i["kind"], i["title"][:40], "->", c and (variety.kind(cfg, c), c["uploader"], c["title"][:40]) or f"no {lack}: it stays")
            if c: q["items"].remove(i); put(c, pq.when(i["at"]))
items = sorted(pq.waiting(q), key=lambda i: i["ts"]); print(f"{len(items)} clips until {items[-1]['at'][:10]}, {len(wrote)} empty, {time.time() - t0:.0f}s"); print("empty:", wrote[:5])
for i in items[:56]: print(i["at"][5:16].replace("T", " "), f"{i['kind']:10} {i.get('from', 'queue'):8} {i['creator'][:20]:21}{i['title'][:60]}")
week = collections.defaultdict(collections.Counter)
for i in items: week[(datetime.fromisoformat(i["at"]).date() - now.date()).days // 7][i["kind"]] += 1; week[(datetime.fromisoformat(i["at"]).date() - now.date()).days // 7]["(list)"] += i.get("from") == "list"
for w, c in sorted(week.items()): print("week", w + 1, dict(sorted(c.items())))
days = collections.defaultdict(list); [days[i["at"][:10]].append(i) for i in items]; memes = sorted(i["at"][:10] for i in items if i["kind"] == "meme")
print("memes:", len(memes), "closest:", min([(datetime.fromisoformat(b) - datetime.fromisoformat(a)).days for a, b in zip(memes, memes[1:])] or [0]), "days | days without a story:", sum(not any(i["kind"] == "lore" for i in d) for d in days.values()), "of", len(days), "| same creator twice a day:", sum(len({i["creator"] for i in d}) < len(d) for d in days.values()))
left = [k for k, s in aside.states(cfg, hist, q).items() if s == "left"]; print("still in the list:", collections.Counter(variety.kind(cfg, info[k]) for k in left))
