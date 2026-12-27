"""The factory of Snapchat videos, offline. Run from a copy of the repo (quiz/node_modules linked). Parts: make | real | days N"""
import copy, hashlib, json, os, random, re, shutil, subprocess, sys, tempfile, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, os.getcwd())
from bot import snap, snapstock, quiz, sources, media, storage
UTC = timezone.utc; NOW = [datetime(2027, 1, 4, 6, 0, tzinfo=UTC)]
class Clock(datetime):
    @classmethod
    def now(cls, tz=None): return NOW[0].astimezone(tz) if tz else NOW[0]
snap.datetime = snapstock.datetime = Clock
T = Path(tempfile.mkdtemp(dir=os.getcwd())); snap.FILE, snap.STOCK, quiz.MEMORY, snapstock.WORK, snap.WORK = T / "snap.json", T / "snapstock.json", T / "quiz.json", T / "work", T / "w2"
good = bad = 0
def ok(what, cond, more=""):
    global good, bad
    good, bad = good + bool(cond), bad + (not cond); print("ok" if cond else "FAIL", what, "" if cond else str(more)[:600])
CFG = {"timezone": "Europe/Paris", "snapchat": {"ahead_hours": 24, "locale": "en_US", "times": ["13:00", "16:00", "22:00"], "stock": 6, "accounts": [{"id": "anime", "title": "Animé", "icon": "star"}, {"id": "foot", "title": "Football", "icon": "ball"}]}}
class Store:
    """The release: files by name."""
    def __init__(s): s.files, s.n, s.down = {}, 0, 0
    def assets(s): return {k: k for k in s.files}
    def delete(s, k): del s.files[k]
    def upload(s, path, name, kind):
        if s.down: s.down -= 1; raise RuntimeError("video not stored on GitHub: HTTP 502")
        s.n += 1; s.files[name] = Path(path).read_bytes(); return "https://github.com/x/" + name
    clean = storage.Release.clean
R = Store(); drawn = []; fail = []
def draw(v):
    drawn.append(v["id"])
    if fail and fail.pop(0): raise subprocess.CalledProcessError(1, ["node"], stderr="boom")
    p = snapstock.WORK / f"{v['id']}.mp4"; p.write_bytes(json.dumps(v["show"]).encode()); q = p.with_suffix(".jpg"); q.write_bytes(b"jpg" + v["id"].encode()); return str(p), str(q)
real_draw, real_probe = snapstock.draw, media.probe
def fast(): snapstock.draw = draw; media.probe = lambda p: {"width": 1080, "height": 1920, "duration": 30.0} if "quiz" in p else real_probe(p)
state = lambda: json.loads(snap.FILE.read_text()); stock = lambda: snap.stock(); memory = lambda: json.loads(quiz.MEMORY.read_text())
def account(who, **more): d = snap.load(CFG); a = next(a for a in d["accounts"] if a["id"] == who); a.update(more); snap.save(d); return a
def use(who, k, st="live", **more):
    d = snap.load(CFG); a = next(a for a in d["accounts"] if a["id"] == who); used = {i["id"] for i in a["items"]}
    for i in [i for i in stock()[who] if i["id"] not in used][:k]: a["items"].append({**i, "state": st, "at": NOW[0].isoformat(), **more})
    snap.save(d)
def need(): import io, contextlib; b = io.StringIO(); snapstock.load_config = lambda: CFG; contextlib.redirect_stdout(b).__enter__(); snapstock.main("need"); sys.stdout = sys.__stdout__; return b.getvalue().strip()
make = lambda: snapstock.make(CFG, lambda: R)
files = lambda ext="mp4": sorted(k[:-4] for k in R.files if k.endswith(ext))

if sys.argv[1] == "make":
    fast()
    ok("nothing there: something to make", need() == "make=yes", need()); ok("all made", make() is True); s = stock()
    ok("6 quizzes each", [len(s["anime"]), len(s["foot"])] == [6, 6] and [i["id"] for i in s["foot"]] == [f"foot-quiz-{k:04d}" for k in range(1, 7)], s)
    ok("complete items", all(i["creator"] == "" and i["title"] and i["caption"] and i["duration"] == 30 and i["video"].endswith(i["id"] + ".mp4") and i["thumb"].endswith(i["id"] + ".jpg") and i["sha256"] == hashlib.sha256(R.files[i["id"] + ".mp4"]).hexdigest() for l in s.values() for i in l))
    ok("nothing more to make", need() == "make=no", need()); before = snap.STOCK.read_text(), quiz.MEMORY.read_text(); n = len(drawn); make(); ok("a second run changes nothing", (snap.STOCK.read_text(), quiz.MEMORY.read_text()) == before and len(drawn) == n)
    use("foot", 3); ok("three went out: three to make", need() == "make=yes"); make(); s = stock(); ok("three new ones, the used ones are gone", [i["id"][-1] for i in s["foot"]] == list("456789") and len(s["anime"]) == 6, [i["id"] for i in s["foot"]])
    ok("their videos are deleted, not their pictures", "foot-quiz-0001" not in files() and "foot-quiz-0001" in files("jpg") and len(files()) == 12, files())
    use("foot", 1, "ready"); make(); ok("a video on its way keeps its file", "foot-quiz-0004" in files() and "foot-quiz-0004" not in [i["id"] for i in stock()["foot"]] and len(stock()["foot"]) == 6)
    # posted from your phone: the file stays as long as the phone may ask for it
    CFG["snapchat"]["by_hand"] = True; account("foot", linked=False, name="foot.zone"); run = lambda: (d := snap.load(CFG), snap.publish(CFG, d, NOW[0]), snap.save(d), make()); NOW[0] += timedelta(days=1); run()
    yours = [i["id"] for i in state()["accounts"][1]["items"] if i["state"] == "hand"]; ok("the phone's videos keep their files, and others are made", len(yours) == 3 and all(i in files() and i not in [x["id"] for x in stock()["foot"]] for i in yours) and len(stock()["foot"]) == 6, (yours, files()))
    CFG["snapchat"]["by_hand"] = False; NOW[0] += timedelta(days=4); run(); ok("then they leave", not any(i in files() for i in yours) and not any(i["state"] == "hand" for i in state()["accounts"][1]["items"]) and len(stock()["foot"]) == 6, files()); NOW[0] -= timedelta(days=5); CFG["snapchat"].pop("by_hand"); account("foot", linked=True)
    use("anime", 1); fail[:] = [1]; m = memory()["anime"]; ok("one quiz cannot be drawn: another one takes its place", make() is True and stock()["anime"][-1]["id"] == "anime-quiz-0008" and "anime-quiz-0007" not in str(stock()), [i["id"] for i in stock()["anime"]]); ok("and its questions are not asked again", "anime-quiz-0007" in [v["id"] for v in memory()["anime"]["videos"]])
    use("anime", 1); before = quiz.MEMORY.read_text(); fail[:] = [1, 1, 1]; ok("nothing can be drawn: says so", make() is False and len(stock()["anime"]) == 5); ok("and forgets nothing", memory()["anime"] == json.loads(before)["anime"]); ok("next time it works", make() is True and stock()["anime"][-1]["id"] == "anime-quiz-0009")
    use("anime", 2); keepit = snapstock.keep; count = [0]
    def cut(*a):
        count[0] += 1
        if count[0] == 2: raise KeyboardInterrupt
        return keepit(*a)
    snapstock.keep = cut
    try: make()
    except KeyboardInterrupt: pass
    snapstock.keep = keepit; ok("cut in the middle: what was stored is kept", len(stock()["anime"]) == 5); make(); ids = [i["id"] for i in stock()["anime"]]; ok("the rest is made after", len(ids) == 6 == len(set(ids)) and len({v["id"] for v in memory()["anime"]["videos"]}) == len(memory()["anime"]["videos"]), ids)
    use("foot", 1); R.down = 9
    try: make(); ok("storage closed: stops", False)
    except RuntimeError: ok("storage closed: stops", True)
    R.down = 0; make(); ok("then goes on", len(stock()["foot"]) == 6)
    # what is watched comes back sooner
    d = snap.load(CFG); a = d["accounts"][1]; vids = memory()["foot"]["videos"]; a["items"] = [{"id": v["id"], "state": "live", "at": (NOW[0] - timedelta(days=4)).isoformat(), "views": 9000 if v["kind"] == "clues" else 1000, "creator": ""} for v in vids]; k = quiz.load()["foot"]
    k["videos"] = [dict(v, kind=x) for v, x in zip(vids, ["clues", "path", "clues", "path", "both", "both", "path", "wc", "wc"])]
    for i, v in zip(a["items"], k["videos"]): i["views"] = 9000 if v["kind"] == "clues" else 1000
    likes = snapstock.learn(k, a); ok("the numbers of each kind", likes["clues"] == 2 and likes["path"] == 1 and "views" in k["videos"][0], likes); ok("no numbers yet: nothing", snapstock.learn({"videos": []}, {"items": []}) == {})
    sims = {}
    for name, w in (("plain", {}), ("liked", {"score": 2})):
        mem = {t: {"used": {}, "videos": []} for t in quiz.KINDS}
        for _ in range(300): quiz.video(mem, "foot", w)
        sims[name] = sum(v["kind"] == "score" for v in mem["foot"]["videos"])
    ok("a kind that is watched twice as much comes back more often", sims["liked"] > sims["plain"] * 1.4, sims)

if sys.argv[1] == "real":
    # creators said yes: real small videos, the real overlay
    fast(); SRC = T / "src"; SRC.mkdir()
    def film(name, size, sec, src): p = SRC / f"{name}.mp4"; subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", src.format(s=size), "-f", "lavfi", "-i", "sine=f=330", "-t", str(sec), "-r", "24", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p)], check=True); return p
    CLIPS = {"ooomin": [("11", "720x1280", 6, "testsrc2=s={s}", 900, "Goku vs Freezer 🔥 #dragonball #stopmotion", 6), ("12", "720x720", 6, "smptebars=s={s}", 5000, "square one", 6), ("13", "720x1280", 7, "mandelbrot=s={s}:start_scale=0.4", 3000, "Vegeta wakes up #dbz @friend", 7), ("14", "720x1280", 6, "testsrc2=s={s}", 100, "same as the first", 6), ("15", "", 0, "", 99999, "a long one", 190), ("16", "", 0, "", 88888, "photos", 0), ("17", "720x1280", 6, "life=s=90x160:seed=5:mold=10:ratio=0.3,scale={s}:flags=neighbor", 50, "last one", 6)],
             "fyemaj": [("21", "1080x1920", 8, "gradients=s={s}:n=6:seed=4:c0=red:c1=blue:c2=yellow", 10, "애니메이션 고조 대 스쿠나 #jjk", 8), ("22", "broken", 0, "", 5, "broken file", 9), ("23", "never", 0, "", 4, "does not come", 9)]}
    listed = []
    def list_one(platform, url, limit):
        who = url.split("@")[1]; listed.append(who)
        return [{"key": f"tiktok:{i}", "platform": "tiktok", "url": f"https://www.tiktok.com/@{who}/video/{i}", "title": t, "uploader": who, "uploader_handle": who, "duration": d, "description": t, "views": v} for i, size, sec, src, v, t, d in CLIPS.get(who, [])]
    def download(c, folder):
        i, size, sec, src, *_ = next(x for l in CLIPS.values() for x in l if x[0] == c["key"].split(":")[1]); folder.mkdir(exist_ok=True)
        if size == "never": return None
        p = folder / f"tiktok_{i}.mp4"
        if size == "broken": p.write_bytes(b"not a video")
        else: shutil.copy(film(i, size, sec, src), p)
        return {**c, "path": str(p), "creator_tags": sources.creator_tags(c["title"], c["description"])}
    sources._list_one, sources.download = list_one, download
    account("anime", creators=[{"name": "ooomin", "about": "Goku et Freezer en figurines, image par image", "state": "new"}, {"name": "fyemaj", "about": "Gojo contre Sukuna, animation de fan", "state": "new"}])
    make(); ok("nobody said yes: no profile is read", not listed and all(not i["creator"] for i in stock()["anime"]))
    d = snap.load(CFG); [c.update(state="yes") for c in d["accounts"][0]["creators"]]; snap.save(d); ok("a yes: something to make", need() == "make=yes")
    t0 = time.time(); fine = make(); s = stock()["anime"]; r = [i for i in s if i["creator"]]; print("  ", len(r), "reposts in", round(time.time() - t0), "s"); [print("  ", i["id"], "|", i["title"], "|", i["caption"]) for i in r]
    ok("four reposts, the quizzes stay", len(r) == 4 and len(s) == 10 and fine, [i["id"] for i in s]); ok("the most watched first, one creator after the other", [i["id"] for i in r] == ["anime-21", "anime-13", "anime-11", "anime-17"], [i["id"] for i in r])
    c = memory()["anime"]["clips"]; ok("why the others were left out", {k: v.get("why") for k, v in c.items() if "why" in v} == {"tiktok:12": "not full screen", "tiktok:22": "unreadable", "tiktok:14": "already used"}, c)
    ok("described like on TikTok", all(f"(via @{i['creator']})" in i["caption"] and len(i["caption"]) <= 160 and "#anime" in i["caption"] for i in r) and r[1]["caption"].startswith("Vegeta wakes up (via @ooomin) #dbz"), [i["caption"] for i in r]); ok("a title in another alphabet: our own line instead", r[0]["title"] == c["tiktok:21"]["note"].capitalize(), r[0])
    for i in r:
        p = T / "x.mp4"; p.write_bytes(R.files[i["id"] + ".mp4"]); x = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate,pix_fmt:format=duration", "-of", "json", str(p)], capture_output=True, text=True).stdout); v = x["streams"][0]
        ok(i["id"] + ": full screen, 30 images a second, with sound", (v["width"], v["height"], v["r_frame_rate"], v["pix_fmt"], x["streams"][1]["codec_name"]) == (1080, 1920, "30/1", "yuv420p", "aac") and abs(float(x["format"]["duration"]) - i["duration"]) < 1, x)
    shutil.copy(p, T / "last.mp4"); (T / "first.mp4").write_bytes(R.files["anime-13.mp4"]); print("   look at", T)
    ok("nothing left: does not insist", make() is True and need() == "make=no", need())
    use("anime", 0); d = snap.load(CFG); a = d["accounts"][0]; a["items"] = [{**i, "state": "live", "at": NOW[0].isoformat()} for i in s if i["creator"]][:2]; snap.save(d); make(); ok("used ones never come back", all(i["id"] not in ("anime-13", "anime-21") for i in stock()["anime"]) and sum(bool(i["creator"]) for i in stock()["anime"]) == 2, [i["id"] for i in stock()["anime"]])
    CLIPS["ooomin"].append(("18", "720x1280", 5, "cellauto=s={s}:rule=110:seed=9", 70, "A new one arrives today", 5)); make(); ok("a new video of the creator is found by itself", "anime-18" in [i["id"] for i in stock()["anime"]])
    d = snap.load(CFG); d["accounts"][0]["creators"][0]["state"] = "no"; snap.save(d); make(); ok("they changed their mind: theirs leave the list, and the storage", all(i["creator"] != "ooomin" for i in stock()["anime"]) and "anime-11" not in files() and "anime-18" not in files(), files())

if sys.argv[1] == "days":
    # publisher and factory together, for months, with a creator who says yes on day 20 and changes their mind on day 60
    fast(); from bot.posters import snapchat
    given = []
    class Acc:
        def __init__(s, ident): s.id = ident
        def upload(s, path): return Path(path).read_bytes()
        def publish(s, media_, text, at, locale): given.append((s.id, at or NOW[0], text, media_)); return f"sp{len(given)}"
        def spotlight(s, i): return {"status": "LIVE"}
        def spotlights(s, pages=1): return []
        def numbers(s, pages=5): return {}
    snapchat.Account = Acc; snap.fetch = lambda i, w: (T / "f.mp4").write_bytes(R.files[i["id"] + ".mp4"]) and str(T / "f.mp4")
    made = [0]
    def repost(a, clip, clips): made[0] += 1; name = f"{a['id']}-{clip['key'][7:]}"; p = snapstock.WORK / f"{name}-quiz.mp4"; p.write_bytes(name.encode()); clips[clip["key"]] = {"who": clip["creator"], "note": "x", "hashes": []}; return {"id": name, "kind": "repost", "title": name, "creator": clip["creator"], "source": clip["url"], "caption": f"{name} (via @{clip['creator']})"}, str(p), None
    snapstock.repost = repost; rnd = random.Random(3); born = {}
    def list_one(platform, url, limit):
        who = url.split("@")[1]; k = 40 + (NOW[0] - datetime(2027, 1, 4, tzinfo=UTC)).days // 3       # a new video every three days
        return [{"key": f"tiktok:{who}{n}", "platform": "tiktok", "url": f"https://www.tiktok.com/@{who}/video/{n}", "title": f"{who} {n}", "duration": 20, "views": n * 7 % 50, "description": ""} for n in range(k)][-limit:]
    sources._list_one = list_one; days = int(sys.argv[2])
    account("anime", linked=True, name="anime.zone", creators=[{"name": "maker1", "state": "new"}, {"name": "maker2", "state": "new"}]); account("foot", linked=True, name="foot.zone", creators=[]); make()
    for step in range(days * 4):
        day = step // 4
        if step == 20 * 4: d = snap.load(CFG); [c.update(state="yes") for c in d["accounts"][0]["creators"]]; snap.save(d)
        if step == 60 * 4: d = snap.load(CFG); d["accounts"][0]["creators"][0]["state"] = "no"; snap.save(d)
        if rnd.random() > .12: d = snap.load(CFG); snap.publish(CFG, d, NOW[0]); snap.save(d)      # some runs never happen
        if step % 4 in (0, 2) and rnd.random() > .15 and not 100 <= day < 103: make()               # the factory is down for three days
        NOW[0] += timedelta(hours=6)
    for who in ("anime", "foot"):
        mine = [g for g in given if g[0] == who]; at = [g[1].astimezone(snap.ZoneInfo("Europe/Paris")) for g in mine]; per = {}
        for t in at: per[t.date()] = per.get(t.date(), 0) + 1
        ok(f"{who}: never the same video twice", len({g[3] for g in mine}) == len(mine), len(mine)); ok(f"{who}: three a day at most, at their hours", max(per.values()) == 3 and all(t.strftime("%H:%M") in ("13:00", "16:00", "22:00") for t in at), {t.strftime("%H:%M") for t in at})
        full = sum(v == 3 for v in per.values()); print(f"   {who}: {len(mine)} videos in {days} days, {full} days with three, {min(per.values())} on the emptiest"); ok(f"{who}: nearly every day has its three", full >= days * .93, sorted(per.items())[:12])
        kinds = "".join("R" if "(via @" in g[2] else "q" for g in sorted(mine, key=lambda g: g[1])); print("  ", kinds)
        if who == "foot": ok("foot: quizzes alone", "R" not in kinds)
        else: ok("anime: two reposts, one quiz", kinds[:55] == "q" * 55 and "RRqRRqRRqRRq" in kinds and "RRR" not in kinds and "qqq" not in kinds[66:150], kinds)
    ok("after a no, nothing of theirs goes out", not [g for g in given if "maker1" in g[2] and g[1] > datetime(2027, 1, 4, tzinfo=UTC) + timedelta(days=62)]); size = {k: len(v) for k, v in stock().items()}; print("   waiting:", size, "| files:", len(files()), "| kept in snap.json:", [len(a["items"]) for a in state()["accounts"]], "| memory", quiz.MEMORY.stat().st_size)
    ok("the storage stays small", len(files()) <= 26, len(files())); ok("the list for the app too", all(len(a["items"]) < 110 for a in state()["accounts"]))
print(f"{good} passed, {bad} failed"); sys.exit(bool(bad))
