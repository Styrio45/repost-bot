"""From three to four videos a day, starting from the queue and the Buffer posts of 26/12/2026 (tests/run.sh takes them).
usage: four_test.py now|late|refused|long (in a copy of the repo)"""
import json, os, sys, types
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.update(IG_USER_ID="1", IG_ACCESS_TOKEN="EAGx")
T = types.ModuleType("auto_test"); T.__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auto_test.py")
exec(compile(open(T.__file__).read().split('{"cases": cases')[0], T.__file__, "exec"), T.__dict__)
Clock, World, check, cfg, real, timedelta, timezone, pq, state, campaign, ok = (getattr(T, n) for n in "Clock World check cfg real timedelta timezone pq state campaign ok".split())
cfg["post_times"], cfg["targets"]["tiktok"]["queue_size"] = ["13:00", "16:00", "20:00", "22:00"], 40
START = real(2026, 12, 26, 23, 45, tzinfo=timezone.utc)

def begin(at=START):
    """What Buffer and the queue held that night, with small fake files."""
    Clock.T = at; w, q = World(), json.loads(T.QUEUE); auto = q["auto"]; w.channel = auto[0]["channel"]
    hist = T.fresh(w); q = json.loads(pq.QUEUE.read_text())
    for n, i in enumerate(q["auto"]):
        data, url, sha = T.fake_clip(20_000 + n); T.DUR[sha] = i["duration"]; i.update(video=url, bytes=len(data), sha256=sha)
        gone = pq.when(i["at"]) < at
        w.posts[i["buffer"]] = {"id": i["buffer"], "status": "scheduled", "text": i["caption"], "dueAt": pq.when(i["at"]).isoformat(), "error": None, "duration": i["duration"]}
    pq.QUEUE.write_text(json.dumps(q)); w.tick()
    return w, hist, [i["at"] for i in q["auto"]]

def live(w, hist, n, first=None, skip=()):
    """n days with the bot's usual runs; between them, the runs that only look."""
    worst, day0 = 0, START.date()
    runs = [(h, m, True) for h, m in ((7, 27), (11, 40), (12, 26), (14, 40), (15, 26), (20, 40), (21, 26))] + [(h, 13, False) for h in range(0, 24, 3)]
    if first is not None: T.run(w, hist, first)
    for d in range(n + 1):
        for h, m, prepare in sorted(runs):
            at = real(day0.year, day0.month, day0.day, h, m, tzinfo=timezone.utc) + timedelta(days=d)
            if at <= Clock.T or (d, h) in skip: continue
            T.run(w, hist, (at - Clock.T).total_seconds() / 60, prepare=prepare); worst = max(worst, sum(p["status"] == "scheduled" for p in w.posts.values()))
    return worst

def result(name, w, hist, worst, since=START, lost=0):
    slots = [s for d in range(-1, 40) for s in campaign.slot_times(cfg, START.date() + timedelta(days=d)) if since < s <= Clock.T - timedelta(hours=1)]
    got = sorted(real.fromisoformat(v["t"]) for v in w.videos); new = [g for g in got if g > since]
    miss = [s for s in slots if sum(abs((g - s).total_seconds()) < 300 for g in new) != 1]; texts = [v["title"] for v in w.videos]
    check(f"{name}: one video at each of the {len(slots)} times (13, 16, 20 and 22)", len(miss) <= lost, [str(x) for x in miss[:4]])
    check(f"{name}: nothing else, nothing twice", len(new) == len(slots) - len(miss) + sum(1 for g in new if not any(abs((g - s).total_seconds()) < 300 for s in slots)) and len(set(texts)) == len(texts), [len(new), len(slots)])
    check(f"{name}: 10 at most in Buffer", worst <= 10, worst); gaps = [(b - a).total_seconds() / 60 for a, b in zip(got, got[1:])]
    check(f"{name}: 45 minutes at least between two videos", min(gaps) >= 45, min(gaps))
    days = (Clock.T - START).total_seconds() / 86400; month = len(w.asks) / days * 30
    check(f"{name}: {month:.0f} requests to Buffer in 30 days (1000 allowed)", month < 900, month)
    return slots, new

def now():
    w, hist, had = begin(); T.run(w, hist, 3); q = json.loads(pq.QUEUE.read_text()); every = q["items"] + q["auto"]
    times = sorted(i["at"][:16] for i in every if i["state"] == "ready")
    check("first run: ten days ready, 40 videos", len(times) == 40, len(times)); check("the 20:00 of tomorrow has its video, already in Buffer", any(i["at"].startswith("2026-12-27T20:00") for i in q["auto"]), [i["at"][5:16] for i in q["auto"]])
    check("every day has its four times", all(sum(t.startswith(f"2026-12-{d}") for t in times) == 4 for d in range(27, 32)), times)
    check("the videos already in Buffer keep their times", all(t[:16] in times for t in had if pq.when(t) > START)); print("   ", times[0], "->", times[-1], "| Buffer:", len([p for p in w.posts.values() if p["status"] == "scheduled"]))
    g = q["goal"]; check("the goal: 4 a day, 3 before the 27th", g["per_day"] == 4 and g["before"] == {"until": "2026-12-27", "per_day": 3} and q["times"] == ["13:00", "16:00", "20:00", "22:00"], g)
    result("12 days", w, hist, live(w, hist, 12))

def late():
    w, hist, _ = begin(); result("the bot first runs in the morning", w, hist, live(w, hist, 6))
    w, hist, _ = begin(); result("GitHub skips most of its runs for two days", w, hist, live(w, hist, 6, first=3, skip={(d, h) for d in (1, 2) for h in (7, 11, 12, 14, 15)}))

def refused():
    w, hist, _ = begin(); T.run(w, hist, 3); q = json.loads(pq.QUEUE.read_text()); one = next(i for i in q["auto"] if i["at"].startswith("2026-12-27T20:00"))
    w.refuse[one["caption"]] = "This video format is not supported"; worst = live(w, hist, 5); got = sorted(real.fromisoformat(v["t"]) for v in w.videos)
    slots, new = result("the 20:00 video is refused by TikTok", w, hist, worst, lost=1); check("another one takes its place the same evening", sum(real(2026, 12, 27, 19, tzinfo=timezone.utc) < g < real(2026, 12, 27, 23, 59, tzinfo=timezone.utc) for g in got) == 2, [str(g) for g in got[-24:-16]])
    w, hist, _ = begin(); T.run(w, hist, 3); q = json.loads(pq.QUEUE.read_text()); one = next(i for i in q["auto"] if i["at"].startswith("2026-12-28T16:00")); w.posts[one["buffer"]]["status"] = "deleted"
    worst = live(w, hist, 5); result("a video deleted in Buffer", w, hist, worst); check("it does not come back", one["caption"] not in [v["title"] for v in w.videos])

def long():
    """Long videos: nobody knows what TikTok allows this account. It is asked once, and the answer is remembered."""
    def lengths(w, hist, **sec):                            # clips that wait, with another length: in Buffer (a...) or only here (b...)
        q = json.loads(pq.QUEUE.read_text()); got = {}
        for name, s in sec.items(): i = [x for x in q["auto" if name[0] == "a" else "items"] if x["state"] == "ready"][int(name[1:])]; i["duration"] = s; got[name] = (i["key"], i["caption"], i.get("buffer"))
        pq.QUEUE.write_text(json.dumps(q)); return got
    left = lambda: {i["key"] for l in (json.loads(pq.QUEUE.read_text()),) for i in l["items"] + l["auto"] if i["state"] != "published"}
    w, hist, _ = begin(); T.run(w, hist, 3); clips = lengths(w, hist, a0=413, a4=380, a6=250, b2=520, b5=170)
    w.refuse[clips["a0"][1]] = "Video duration is too long for this account"; worst = live(w, hist, 1); keys = left()
    check("TikTok refuses a video of seven minutes: no other one of more than five is tried", hist["longest"] == 300 and not {clips[x][0] for x in ("a0", "a4", "b2")} & keys and {clips[x][0] for x in ("a6", "b5")} <= keys, (hist.get("longest"), {k: v[0] in keys for k, v in clips.items()}))
    check("...it leaves Buffer too; only the refused one is given up, the other ones may wait for a better day", clips["a4"][1] in w.deleted and clips["a0"][0] in hist["rejected"] and not {clips[x][0] for x in ("a4", "b2")} & hist["rejected"].keys(), w.deleted)
    w.refuse[clips["a6"][1]] = "The video is too long"; worst = max(worst, live(w, hist, 4)); result("two of them are refused", w, hist, worst, lost=2); check("...then none of more than three", hist["longest"] == 180 and clips["a6"][0] not in left(), hist["longest"])
    # Buffer itself says it, before TikTok
    w, hist, _ = begin(); T.run(w, hist, 3); clips = lengths(w, hist, b0=413, b1=90); real_schedule = T.buffer.schedule; asked = []
    def schedule(channel, asset, text, due):
        asked.append(text)
        if text == clips["b0"][1]: raise RuntimeError("Buffer refused the post (InvalidInputError): TikTok: video duration must be under 300 seconds")
        return real_schedule(channel, asset, text, due)
    T.buffer.schedule = schedule; worst = live(w, hist, 5); T.buffer.schedule = real_schedule
    check("Buffer does not take it: asked once, its time goes to another one", asked.count(clips["b0"][1]) == 1 and hist["longest"] == 300 and clips["b0"][0] in hist["rejected"] and clips["b1"][1] in [v["title"] for v in w.videos], (asked.count(clips["b0"][1]), hist.get("longest"))); result("Buffer refuses a length", w, hist, worst)
    why = T.autopilot.too_long; h = {}; check("a short video, a text that is too long, a key that has expired: nothing to learn", not why(h, {"duration": 90}, "Video duration is not supported") and not why(h, {"duration": 400}, "The caption is too long") and not why(h, {"duration": 400}, "token duration expired") and not why(h, {"duration": 400}, "Something went wrong") and not h, h)
    from bot.pcsync import merge_history; a = lambda **k: {"posted": [], "rejected": {}} | k; check("two runs at the same time: the shorter length counts", [merge_history(a(longest=300), a(longest=180))["longest"], merge_history(a(), a(longest=300))["longest"], merge_history(a(longest=180), a())["longest"]] == [180, 300, 180])

{"now": now, "late": late, "refused": refused, "long": long}[sys.argv[1]](); print(f"{ok[0]} passed, {ok[1]} failed")
