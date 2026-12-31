"""YouTube first: the list for your computer, the files it gives, and their place among the others.
usage: youtube_test.py [part]... (in a copy of the repo with the data of 31/12/2026, sorted by ear: tests/run.sh)"""
import collections, io, json, os, re, subprocess, sys, types, zipfile
from pathlib import Path
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bot import sources; REAL_DOWNLOAD = sources.download
M = types.ModuleType("mix_test"); M.__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mix_test.py")
exec(compile(open(M.__file__).read().split('\nif __name__ == "__main__"')[0], M.__file__, "exec"), M.__dict__)           # its life in fast motion
F, G, T = M.F, M.G, M.T; Clock, check, cfg, real, timedelta, timezone, START = (getattr(M, n) for n in "Clock check cfg real timedelta timezone START".split())
from bot import aside, main, phonequeue as pq, pool, sources, state, trends, variety, youtube as yt
TRY = lambda hist: [c["key"][-1] for c in M.REAL_CANDIDATES(cfg, hist)]; ON = {"GITHUB_TOKEN": "key", "GITHUB_REPOSITORY": "me/bot"}
def vid(n): return f"{n:011d}"
def tube(n, who="reader", title=None, **k):
    t = title or f"{F.WHO[n % 16]} {F.WHAT[n * 5 % 8]} - A 40k Dramatic Reading"
    return {"key": "youtube:" + vid(n), "platform": "youtube", "url": f"https://www.youtube.com/watch?v={vid(n)}", "title": t, "description": t + " #warhammer40k", "uploader": who, "uploader_handle": "@" + who, "duration": 90, "views": 50_000, "source": "", "found": pool.now_iso()} | k

class Hub:
    """GitHub: the releases, in memory."""
    def __init__(h, *files, box=True, **more): h.box, h.files, h.asked, h.down = {"id": 7, "draft": True, "tag_name": "youtube"} if box else None, {f"{f}.zip": b"zip" for f in files} | more, [], False
    def answer(h, method, url, k):
        h.asked.append((method, url.split("me/bot")[-1])); assert k["headers"]["Authorization"] == "Bearer key"
        if h.down: raise OSError("GitHub does not answer")
        path, r = url.split("me/bot")[-1], types.SimpleNamespace(raise_for_status=lambda: None, content=b"")
        page = lambda l: l[100 * (k.get("params", {}).get("page", 1) - 1):][:100]
        if path == "/releases" and method == "get": r.json = lambda: [{"id": 1, "draft": False, "tag_name": "youtube"}, {"id": 2, "draft": True, "tag_name": "other"}] + [h.box] * bool(h.box)
        elif path == "/releases": h.box = {"id": 9} | k["json"]; r.json = lambda: h.box
        elif path.endswith("/assets"): r.json = lambda: page([{"name": n, "url": "https://api.github.com/repos/me/bot/a/" + n, "state": "uploaded"} for n in h.files] + [{"name": vid(99) + ".zip", "url": "x", "state": "starter"}])
        elif method == "delete": h.files.pop(path[3:])
        else: assert k["headers"]["Accept"] == "application/octet-stream"; r.content = h.files[path[3:]]
        return r
    def __enter__(h):
        h.old = yt.requests; yt.requests = types.SimpleNamespace(**{m: (lambda url, m=m, **k: h.answer(m, url, k)) for m in ("get", "post", "delete")}); os.environ.update(ON); return h
    def __exit__(h, *a): yt.requests = h.old; [os.environ.pop(k) for k in ON]; yt.FILES.clear(); yt.BOX.clear()

def box():
    """The box where the computer puts the videos."""
    with Hub(box=False) as h:
        yt.look(); check("no box yet: nothing, and none is made for a simple check", not yt.FILES and not yt.BOX and h.box is None)
        yt.look(create=True); check("the bot opens it: a draft, that only you can see", h.box["draft"] is True and h.box["tag_name"] == "youtube" and yt.BOX["id"] == 9)
    with Hub(*[vid(n) for n in range(130)], **{"pc.json": b'\xef\xbb\xbf{"seen": "2026-12-31T10:00:00+00:00", "given": 130, "say": "ok", "version": 1, "no": {}}', "notes.txt": b"", "short.zip": b""}) as h:
        yt.look(); check("what is in it: every page, the videos that are whole, and what the computer says", len(yt.FILES) == 130 and yt.BOX["pc"]["given"] == 130 and "youtube:" + vid(129) in yt.FILES and "youtube:short" not in yt.FILES, len(yt.FILES))
        h.down = True; yt.look(create=True); check("GitHub does not answer: no video of YouTube this time, nothing breaks", not yt.FILES and not yt.BOX)
    yt.look(create=True); check("without the key of GitHub: the same", not yt.FILES)
    # a real video, its pictures and its sound apart, as the computer gives them
    w = Path("work_yt"); w.mkdir(exist_ok=True); make = lambda *a: subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)
    make("-f", "lavfi", "-i", "testsrc=size=270x480:rate=25:duration=6", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(w / "v.mp4")); make("-f", "lavfi", "-i", "sine=duration=6", "-c:a", "aac", str(w / "a.m4a")); make("-i", str(w / "v.mp4"), "-i", str(w / "a.m4a"), "-c", "copy", str(w / "both.mp4"))
    info = {"id": vid(1), "title": "Khârn speaks from \"Betrayer\"", "description": "Voices: @one.voice and @another\n" + "x" * 600 + " #40k", "uploader": "The Reader", "uploader_id": "@reader", "duration": 6}
    def zipped(**f):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z: [z.writestr(n.replace("__", "."), d) for n, d in f.items()]
        return b.getvalue()
    text = ("\ufeff" + json.dumps(info, ensure_ascii=False)).encode()
    with Hub(**{vid(1) + ".zip": zipped(video__mp4=(w / "v.mp4").read_bytes(), sound__m4a=(w / "a.m4a").read_bytes(), info__json=text), vid(2) + ".zip": zipped(video__mp4=(w / "both.mp4").read_bytes()), vid(3) + ".zip": b"broken"}) as h:
        yt.look(); from bot import media
        got = [REAL_DOWNLOAD(tube(n, title="Khârn sp..."), w / "out") for n in (1, 2, 3)]; what = media.probe(got[0]["path"]); streams = lambda p: subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", p], capture_output=True, text=True).stdout.split()
        check("pictures and sound are put together again", streams(got[0]["path"]) == ["video", "audio"] == streams(got[1]["path"]) and abs(what["duration"] - 6) < 0.3 and what["width"] == 270, (streams(got[0]["path"]), what))
        check("with the whole text of its page: title, creator, everybody it names", got[0]["title"] == info["title"] and got[0]["uploader"] == "The Reader" and got[0]["uploader_handle"] == "@reader" and {"one.voice", "another"} <= set(got[0]["names"]) and len(got[0]["description"]) == 500, got[0])
        check("a damaged file: that one is left, the reason is known", got[2] is None and "your computer" in sources.LAST_ERROR, sources.LAST_ERROR)

def reserve():
    """What GitHub finds on YouTube waits for the computer, and is tried when it is there."""
    os.environ["GITHUB_ACTIONS"] = "true"; hist, asked = {"posted": [], "rejected": {}}, []
    found = [tube(1), tube(2, duration=300), tube(3, duration=None), tube(4, "maker", "Angron edit #shorts #warhammer40k"), tube(5, "dreadanon", "An important call"), tube(6, "maker", "Fulgrim edit #shorts #warhammer40k"), tube(7, "vlog", "My holidays in Spain", description="Sun and sea #travel")]
    old = sources.list_candidates, sources.learn_creators; sources.learn_creators = lambda *a: 0
    def listed(g, pages=None): asked.append(pages or []); return [dict(c) for c in found] if pages else []
    sources.list_candidates = listed; pool.save({"items": {}, "updated": None}); got = pool.refresh(cfg, hist)["items"]; st = {k[-1]: i["status"] for k, i in got.items()}
    check("YouTube is searched from GitHub; what fits is asked for, the rest is refused before any download", st == {"1": "wanted", "2": "rejected", "3": "rejected", "4": "wanted", "5": "rejected", "6": "wanted", "7": "rejected"} and "durée" in got["youtube:" + vid(2)]["why"], {k: (i["status"], i["why"]) for k, i in got.items()})
    check("...with the searches of the settings", asked[0] == cfg["sources"]["youtube"]); check("a video that is only wanted is never tried", TRY(hist) == [] and len(asked) == 1, (TRY(hist), len(asked)))
    p = pool.load(); p["searched"] = "2020-01-01T00:00:00+00:00"; pool.save(p); pool.refresh(cfg, hist); check("once a day, not at each search of TikTok", asked[-1] == [], asked[-1])
    p = pool.load(); p["youtube"] = "2020-01-01T00:00:00+00:00"; pool.save(p); pool.refresh(cfg, hist); check("the day after: also the pages of those who gave several good videos", set(asked[-1]) - set(cfg["sources"]["youtube"]) == {"https://www.youtube.com/@maker/videos"}, asked[-1][-3:])
    found[2]["duration"] = 60; p = pool.load(); p["youtube"] = "2020-01-01T00:00:00+00:00"; pool.save(p); got = pool.refresh(cfg, hist)["items"]; check("a video whose length was not known: found again with it, it is asked for", got["youtube:" + vid(3)]["status"] == "wanted" and got["youtube:" + vid(1)]["duration"] == 90, got["youtube:" + vid(3)])
    check("the pages of the month are in the settings, no search that YouTube has given up", sum("&sp=" in s for s in cfg["sources"]["youtube"]) == 4 and not any("ytsearchdate" in s for s in cfg["sources"]["youtube"]))
    yt.FILES["youtube:" + vid(1)] = {"url": "x"}; pool.refresh(cfg, hist, search=False); got = pool.load()["items"]; check("its file is there: it can be tried, the others still wait", [k[-1] for k, i in got.items() if i["status"] in ("waiting", "later")] == ["1"] and TRY(hist) == ["1"], ({k: i["status"] for k, i in got.items()}, TRY(hist)))
    crowd = [tube(n, f"r{n}") for n in range(100, 400)]; pool.save({"items": {i["key"]: i for i in crowd}, "updated": pool.now_iso()}); yt.FILES.clear(); yt.FILES.update({c["key"]: {} for c in crowd[:5]}); got = collections.Counter(i["status"] for i in pool.refresh(cfg, hist, search=False)["items"].values())
    check("the reserve stays small, and keeps all that your computer has given", got["wanted"] == 150 and got["waiting"] + got["later"] == 5, got); sources.list_candidates, sources.learn_creators = old; yt.FILES.clear(); del os.environ["GITHUB_ACTIONS"]

def heard():
    """A video of the computer is listened to: whose voice reads the novel?"""
    old = main.footage, main.language, sources.download, F.download, main.WORK; F.download, sources.download = None, lambda x, w: dict(x, path=x["key"]); os.environ["GITHUB_ACTIONS"] = "true"
    main.footage = types.SimpleNamespace(ready=lambda: None, check=lambda g, path, clip=None: clip.update(joke=0.05) or "", Unavailable=old[0].Unavailable); main.language = types.SimpleNamespace(check=lambda g, clip, path=None: clip.update(speech=40, scene=0.9) if path else None)
    new = [tube(1, "unknown", "Lorgar before Armatura"), tube(2, "reader", "Lorgar before Armatura", description="Voice acting by me #warhammer40k"), tube(3, "voicesof40k", "Angron before Armatura"), tube(4, "unknown", "Lorgar before Armatura") | {"key": "tiktok:71", "platform": "tiktok"}]
    F.LENGTH.update({i["key"]: 40 for i in new}); yt.FILES.update({i["key"]: {} for i in new}); got = {}
    for i in new:
        pool.save({"items": {i["key"]: dict(i)}, "updated": pool.now_iso()}); hist = {"posted": [], "rejected": {}}; out = main.pick_clips(cfg, hist, 1, day="2027-01-10", cands=[dict(i)], in_order=True); got[i["key"]] = (bool(out), hist["rejected"].get(i["key"], ""))
    check("a novel read aloud, and nothing says by whom: maybe the official audiobook, refused for good", not got["youtube:" + vid(1)][0] and "by whom" in got["youtube:" + vid(1)][1], got)
    check("...a fan who says it is their voice, or a known one: it goes", got["youtube:" + vid(2)] == got["youtube:" + vid(3)] == (True, ""), got); check("...on TikTok nothing changes", got["tiktok:71"] == (True, ""), got)
    main.footage, main.language, sources.download, F.download, main.WORK = old; yt.FILES.clear(); del os.environ["GITHUB_ACTIONS"]

def ask():
    """Which videos the computer is asked for."""
    items = [tube(n, f"r{n % 9}", views=10_000 * (n + 1), status="wanted") for n in range(60)] + [tube(100 + n, f"e{n % 20}", f"Curze edit number {n} #warhammer40k", status="wanted", score=n) for n in range(60)] + [tube(200 + n, f"l{n}", f"The story of number {n} explained 40k", status="wanted", score=n) for n in range(20)]
    items += [tube(300, "little", views=300, status="wanted"), tube(301, "x", status="rejected")]; pool.save({"items": {i["key"]: i for i in items}, "updated": pool.now_iso()})
    mine = [tube(400 + n, f"m{n}", f"Little animation {n}", kind="animation", rank=0) for n in range(9)] + [tube(420, "d", "Told meme", kind="dub", rank=0), tube(421, "z", "Not 40k", kind="edit", rank=2), tube(422, "g", "Gone", kind="edit", rank=0, gone="no longer available"), tube(423, "w", "Curze edit", kind="edit", rank=0)]
    aside.save({"clips": mine}); hist, q = {"posted": [], "rejected": {}}, {"items": []}; got = yt.wanted(cfg, hist, q); n = collections.Counter(variety.in_week(cfg, c["kind"]) for c in got); num = lambda c: int(c["key"].split(":")[1])
    check("forty ahead, each kind with its share of the week, scenes of the novels first", len(got) == 40 and n["voice-over"] == max(n.values()) and 12 <= n["voice-over"] <= 16 and n["edit"] >= 8 and n["animation"] >= 5 and n["lore"] >= 8 and got[0]["kind"] == "voice-over", (len(got), n))
    who = collections.Counter(c["uploader"] for c in got); check("four at most of the same creator", max(who.values()) <= 4, who.most_common(3)); check("your own list before the bot's finds", [num(c) for c in got if c["kind"] == "animation"] == sorted(range(400, 400 + n["animation"]), key=lambda x: x) and num(next(c for c in got if c["kind"] == "edit")) == 423, [num(c) for c in got if c["kind"] in ("animation", "edit")][:9])
    check("never: a meme told by voices, a clip that is not about 40k, one that is gone, one that nobody has seen", not {num(c) for c in got} & {420, 421, 422, 300, 301})
    scenes = [num(c) for c in got if c["kind"] == "voice-over"]; check("the most seen scenes first", scenes[0] in range(50, 60) and len(set(scenes)) == len(scenes), scenes)
    yt.FILES.update({c["key"]: {} for c in got[:25]}); less = yt.wanted(cfg, hist, q); check("what is there already counts: fifteen more", len(less) == 15 and not {c["key"] for c in less} & yt.FILES.keys(), len(less)); yt.FILES.clear()
    q = {"items": [{"key": got[0]["key"], "state": "ready", "at": "2027-01-04T13:00:00+01:00"}]}; check("one that waits in the queue is not asked for again", got[0]["key"] not in {c["key"] for c in yt.wanted(cfg, hist, q)})
    # what the computer says
    hist = {"posted": [{"key": "youtube:" + vid(5), "results": {"tiktok": "1"}}], "rejected": {"youtube:" + vid(6): "film, animation or game footage (80%)"}}
    with Hub(vid(5), vid(6), vid(7), vid(402), vid(999), **{"pc.json": json.dumps({"seen": "2026-12-31T10:00:00+00:00", "given": 5, "say": "ok", "version": 1, "no": {vid(8): "Private video", vid(403): "Video unavailable", "../x": "no"}}).encode()}) as h:
        yt.look(); yt.note(cfg, hist); st = aside.states(cfg, hist, {"items": []}); check("a video that YouTube no longer has: not asked for again", hist["rejected"].get("youtube:" + vid(8)) == "not available: Private video" and st["youtube:" + vid(403)] == "gone" and len(hist["rejected"]) == 2, (hist["rejected"], st["youtube:" + vid(403)]))
        check("a clip of your list whose file is there can go out", st["youtube:" + vid(402)] == "left" and st["youtube:" + vid(401)] == "computer")
        yt.show(cfg, hist, {"items": [{"key": "youtube:" + vid(7), "state": "ready"}]}, Clock.now(timezone.utc)); d = json.loads(yt.FILE.read_text()); check("the list for the computer, and the figures of the app", d["release"] == 7 and d["posted"] == 1 and d["waiting"] == 1 and d["ready"] == 4 and d["pc"] == {"seen": "2026-12-31T10:00:00+00:00", "given": 5, "say": "ok", "version": 1} and len(d["wanted"]) >= 35 and set(d["wanted"][0]) == {"id", "title", "by", "sec", "kind", "list"} and all(re.fullmatch(r"[\w-]{11}", x["id"]) for x in d["wanted"]), {k: v for k, v in d.items() if k != "wanted"})
        yt.clean(hist, {"items": [{"key": "youtube:" + vid(7)}]}); check("used, refused or unknown: the file goes; those that can still go out stay", set(h.files) == {vid(7) + ".zip", vid(402) + ".zip", "pc.json"}, list(h.files))
        h.down = True; yt.look(); yt.show(cfg, hist, {"items": []}, Clock.now(timezone.utc)); d = json.loads(yt.FILE.read_text()); check("GitHub does not answer: the computer still knows where to go", d["release"] == 7 and d["pc"]["given"] == 5)
    aside.FILE.write_text(M.LIST)

THINGS = "bolter gauntlet cathedral hive reactor banner relic throne beacon engine crypt shrine forge harbor glacier desert jungle orbit tunnel bastion citadel furnace archive garden mirror lantern compass anvil chalice serpent raven tiger hammer ledger coffin gate tower bridge storm ember".split()
def life():
    """Days with the computer: its videos come first, three a day at most, your list goes on."""
    said = lambda n: f"{THINGS[n % 40]} {THINGS[(n * 7 + 3) % 40]} {THINGS[(n * 11 + 5) % 40]}"
    before = [i for i in M.every(json.loads(T.QUEUE)) if i["ts"] > START.timestamp()]
    for x in (1, 0):
        M.RESERVE[:] = [i for i in M.RESERVE if not yt.is_one(i)] + [tube(1000 + n, f"reader{n % 12}", f"{F.WHO[n % 16]}, the {said(n + 100)} - A 40k Dramatic Reading", kind="voice-over") for n in range(30)] + [tube(2000 + n, f"cut{n}", f"{said(n)} 40k edit", kind="edit") for n in range(16)] + [tube(3000 + n, f"anim{n}", f"{said(n + 50)} 40k animation", kind="animation") for n in range(10)]
        yt.FILES.clear(); yt.FILES.update({i["key"]: {} for i in M.RESERVE if yt.is_one(i)} if x else {}); yt.look = lambda create=False: None; yt.clean = lambda *a: None
        w, hist, had, q, worst = M.life(9 if x else 2); now = M.every(q); of = lambda l, at: collections.Counter(p[at][:10] for p in l if yt.is_one(p))
        if not x: check("without the computer: nothing of YouTube, and nothing is missing", not any(yt.is_one(i) for i in now) and len(now) >= 36 and not any(yt.is_one(p) for p in M.done(hist)), len(now)); break
        listed = {c["key"] for c in json.loads(M.LIST)["clips"]}; n = of(now, "at"); print("    first run:", dict(n)); check("from the first run: some of TikTok give their time, never those that Buffer has", 6 <= sum(n.values()) <= 20 and max(n.values()) <= 3 and not {i["key"] for i in before if i.get("buffer") and M.SORTED.get(i["key"]) != "dub"} - {i["key"] for i in now}, n)
        out = M.done(hist); late = [p for p in out if p["posted_at"][:10] >= "2027-01-05"]; days = of(late, "posted_at"); print("    then:", dict(days)); M.tell(hist, (0, 99))
        check("after a few days: two or three a day, never four", days and max(days.values()) <= 3 and sum(days.values()) / max(1, len({p["posted_at"][:10] for p in late})) >= 1.6, days); check("your own list still goes out", sum(p["key"] in listed for p in late) >= 3, [p["key"] for p in late])
        G.result("9 days", w, hist, worst, since=START); check("the mix stays right", collections.Counter(p["kind"] for p in late).most_common(1)[0][0] == "voice-over" and not any(p["kind"] == "dub" for p in out))
    yt.FILES.clear()

if __name__ == "__main__":
    for f in (box, reserve, heard, ask, life):
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]: f()
    print("%d passed, %d failed" % tuple(T.ok)); sys.exit(bool(T.ok[1]))
