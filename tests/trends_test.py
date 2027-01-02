"""What your statistics say, and the number of posts of each kind that comes out of it. usage: trends_test.py (in a copy of the repo: tests/run.sh)"""
import json, os, random, sys
sys.path.insert(0, os.getcwd()); os.environ.update(IG_USER_ID="1", IG_ACCESS_TOKEN="EAGx")
from datetime import datetime, timedelta, timezone
from bot import manual, state, trends, variety
cfg, ok, NOW = state.load_config(), [0, 0], datetime(2027, 3, 1, 12, tzinfo=timezone.utc)
manual.as_history_entries = lambda: BY_HAND
START = {k: n[0] for k, n in cfg["variety"]["per_week"].items()}; LEAST = {k: n[1] for k, n in cfg["variety"]["per_week"].items()}; MOST = {k: n[2] for k, n in cfg["variety"]["per_week"].items()}
def check(what, good, detail=""):
    ok[not good] += 1; print(("PASS  " if good else "FAIL  ") + what + (f"  [{detail}]" if not good and detail != "" else ""))

KINDS = [k for k, n in START.items() for _ in range(n)]     # a week with the usual numbers
def world(days=35, gain=lambda kind, age: 1.0, grow=lambda age: 1.0, noise=0.6, seed=1, extra=(), week=KINDS):
    """Four videos a day; gain(kind, age in days): how much more of them people see than of the others."""
    global BY_HAND
    BY_HAND, rng, videos, posts = [], random.Random(seed), [], []; kinds = []
    for n in range(days * 4):
        if not kinds: kinds = list(week); rng.shuffle(kinds)
        at, kind = NOW - timedelta(days=days) + timedelta(hours=6 * n + 1), kinds.pop(); age = (NOW - at) / timedelta(days=1); x = 270 * gain(kind, age) * grow(age) * 2 ** rng.gauss(0, noise)
        videos.append({"id": str(7_000_000 + n), "t": at.isoformat(), "title": f"{kind} {n}", "views": round(x), "likes": round(x / 20), "comments": 0, "shares": 0, "saves": round(x / 100), "link": f"https://www.tiktok.com/@a/video/{7_000_000 + n}"})
        posts.append({"key": f"tiktok:{n}", "title": f"{kind} {n}", "uploader": f"u{n % 30}", "kind": kind, "posted_at": at.isoformat(), "results": {"tiktok": str(7_000_000 + n)}})
    for v, kind in extra:
        if kind: posts.append({"key": "tiktok:x" + v["id"], "title": "x", "uploader": "x", "kind": kind, "posted_at": v["t"], "results": {"tiktok": v["id"]}})
        videos.append({"title": "x", "likes": 0, "comments": 0, "shares": 0, "saves": 0, "link": ""} | v)
    trends.NUMBERS.write_text(json.dumps({"videos": videos})); return {"posted": posts}
def week(hist, now=NOW): return variety.week(trends.apply(cfg, hist, now))
def fine(w): return abs(sum(w.values()) - 28) < 0.01 and all(LEAST[k] - 0.01 <= n <= MOST[k] + 0.01 for k, n in w.items())
say = lambda w: {k: round(n, 1) for k, n in w.items()}

check("four posts a day: the usual numbers make a week", sum(START.values()) == 28 == 7 * len(cfg["post_times"]) and all(LEAST[k] <= START[k] <= MOST[k] for k in START), START)
h = {"posted": []}; trends.NUMBERS.write_text('{"videos": []}'); BY_HAND = []; w = week(h); check("no numbers yet: the usual ones", say(w) == {k: float(n) for k, n in START.items()}, say(w))
for text in ("{", '{"videos": [{"id": "1"}]}', "[]"):
    trends.NUMBERS.write_text(text); got = trends.apply(cfg, world_ if (world_ := {"posted": [{"key": "tiktok:1", "kind": "lore", "results": {"tiktok": "1"}}]}) else None, NOW); check(f"a damaged file ({text[:12]}): the usual numbers, nothing stops", got is cfg and variety.week(got) == START)
trends.NUMBERS.unlink(); check("no file at all: the same", trends.apply(cfg, {"posted": []}, NOW) is cfg); none = cfg | {"variety": {}}; check("no numbers a week in the settings: nothing changes", trends.apply(none, {"posted": []}, NOW) is none)

same = [week(world(seed=s)) for s in range(12)]
check("every kind like the others: the mix hardly moves", all(fine(w) for w in same) and all(abs(sum(w[k] for w in same) / 12 - START[k]) < 1 for k in START) and all(abs(w["voice-over"] - START["voice-over"]) <= 4 for w in same), [say(w) for w in same][:3])
up = [week(world(seed=s, gain=lambda k, age: 3 if k == "voice-over" else 1)) for s in range(12)]
check("the scenes of the novels bring three times more: more of them, up to two or three a day", all(fine(w) and w["voice-over"] >= 16 for w in up), [say(w) for w in up][:3])
check("...and the others keep a place", all(w[k] >= LEAST[k] for w in up for k in START))
down = [week(world(seed=s, gain=lambda k, age: 0.3 if k == "voice-over" else 1)) for s in range(12)]
check("they bring three times less: a third fewer of them at least, and twice the memes", all(fine(w) and w["voice-over"] <= 9.5 and w["meme"] >= 3 for w in down) and sum(w["meme"] for w in down) / 12 >= 3.7, [say(w) for w in down])
falls = lambda since: [week(world(seed=s, gain=lambda k, age: (0.3 if age < since else 2.5) if k == "voice-over" else 1)) for s in range(12)]
mean = lambda ws, k: sum(w[k] for w in ws) / len(ws); path = {d: (round(mean(falls(d), "voice-over"), 1), round(mean(falls(d), "meme"), 1)) for d in (0, 3, 7, 10, 14, 21)}
check("they were the best and they fall: fewer of them within days, a quarter less after a week, a third less and twice the memes after two", path[0][0] > 16 and path[3][0] < path[0][0] - 1 and path[7][0] < 14 and path[7][1] > path[0][1] and path[14][0] < 11.5 and path[14][1] > 1.8 * path[0][1], path); print("    days since the fall: (scenes, memes) a week", path)
jokes = [week(world(seed=s, gain=lambda k, age: 3 if k == "meme" else 1)) for s in range(12)]; check("the memes bring three times more: more memes, one a day at most", all(fine(w) and 2.5 <= w["meme"] <= 7 for w in jokes) and sum(w["meme"] for w in jokes) / 12 > 3.2, [say(w) for w in jokes])
at = lambda days: (NOW - timedelta(days=days)).isoformat(); v = lambda n, days, views, **k: {"id": str(n), "t": at(days), "views": views, "likes": views // 6, "saves": views // 90} | k
one = [(week(world(seed=s, extra=[(v(1, 5, 90_000), "edit")])), week(world(seed=s))) for s in range(12)]; check("one video explodes: its kind gets a little more, no more than that", all(a["edit"] >= b["edit"] - 0.3 and a["edit"] - b["edit"] < 4 for a, b in one), [(round(a["edit"], 1), round(b["edit"], 1)) for a, b in one])
h = world(days=4, gain=lambda k, age: 4 if k == "lore" else 1); check("a few days of life: small steps only", all(abs(week(h)[k] - START[k]) <= 4 for k in START) and fine(week(h)), say(week(h)))
growing = [trends.read(cfg, world(seed=s, grow=lambda age: 2 ** ((35 - age) / 7)), NOW) for s in range(12)]
check("a channel that doubles every week: no kind is favoured for being newer", all(fine(g["week"]) for g in growing) and all(0.7 < sum(g["kinds"][k]["attraction"] for g in growing) / 12 < 1.35 for k in START if k != "other"), {k: round(sum(g["kinds"][k]["attraction"] for g in growing) / 12, 2) for k in START})

base = trends.read(cfg, world(), NOW); count = lambda g: sum(r["videos"] for r in g["kinds"].values())
check("neither the videos of today, nor those of two months ago, nor your own that have no kind", count(trends.read(cfg, world(extra=[(v(1, 0.5, 9000), "lore"), (v(2, 50, 9000), "lore"), (v(3, 5, 16_000), "")]), NOW)) == count(base) == 35 * 4 - 4, (count(base)))
g = trends.read(cfg, world(extra=[(v(n, 5 + n, 20 if n else 16_300), "dub") for n in range(5)]), NOW); check("a kind you do not want: its numbers are shown, it gets no post, and it does not count for another", g["kinds"]["dub"]["videos"] == 5 and "dub" not in g["week"] and g["kinds"]["other"] == trends.read(cfg, world(), NOW)["kinds"]["other"] | {"attraction": g["kinds"]["other"]["attraction"]} and fine(g["week"]), g["kinds"]["dub"])
h = world(); vid = h["posted"].pop(100)["results"]["tiktok"]; check("a video that the history does not know: left out", count(trends.read(cfg, h, NOW)) == count(base) - 1)
BY_HAND = [{"key": f"tiktok:{vid}", "title": "Dante Meets Roboute Guilliman| Voice Over", "uploader": "Hanvoiceover", "posted_at": at(9)}]; check("...unless you published it by hand: it counts, by its words", count(trends.read(cfg, h, NOW)) == count(base) and next(x for x in trends.read(cfg, h, NOW)["seen"] if x["id"] == vid)["kind"] == "voice-over")
h = world(gain=lambda k, age: (3 if age < 7 else 1) if k == "voice-over" else (0.3 if age < 7 else 1) if k == "edit" else 1); t = trends.read(cfg, h, NOW)["kinds"]; check("what goes up and what goes down, against the three weeks before", t["voice-over"]["trend"] == "up" and t["edit"]["trend"] == "down", {k: r["trend"] for k, r in t.items()})

# the file of the app
h = world(gain=lambda k, age: 3 if k == "voice-over" else 1); trends.MIX.unlink(missing_ok=True); trends.show(cfg, h, {"voice-over": 12, "edit": 4}, 96, NOW); m = json.loads(trends.MIX.read_text()); rows = {r["kind"]: r for r in m["kinds"]}
check("the app: whole numbers that make a week, next to the usual ones", sum(r["week"] for r in rows.values()) == 28 == sum(r["usual"] for r in rows.values()) and rows["voice-over"]["week"] >= 16 and rows["voice-over"]["usual"] == START["voice-over"] and rows["dub"]["week"] == 0, [(k, r["week"]) for k, r in rows.items()])
check("...what is ready, what was put aside, the best video of each kind", rows["voice-over"]["ready"] == 12 and rows["meme"]["ready"] == 0 and m["aside"] == 96 and rows["edit"]["best"]["title"].startswith("edit") and rows["edit"]["best"]["link"].startswith("https://"), rows["edit"])
text = trends.MIX.read_text(); trends.show(cfg, h, {"voice-over": 12, "edit": 4}, 96, NOW + timedelta(minutes=1)); check("nothing new: the file is left alone", trends.MIX.read_text() == text)
for d in range(1, 142): trends.show(cfg, h, {}, 96, NOW + timedelta(days=d / 2))
log = json.loads(trends.MIX.read_text())["log"]; check("one line a day is kept, the last sixty", len(log) == 60 and [r["d"] for r in log] == sorted({r["d"] for r in log}) and all(sum(r["week"].values()) == 28 for r in log) and log[-1]["d"] == "2027-05-11", (len(log), log[-1]["d"]))
trends.MIX.write_text("{"); trends.show(cfg, h, {}, 0, NOW); check("a damaged file is written again", len(json.loads(trends.MIX.read_text())["log"]) == 1)
print("%d passed, %d failed" % tuple(ok)); sys.exit(bool(ok[1]))
