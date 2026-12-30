"""Scenes with voices: which clips count, when they go out, and the videos you publish by hand.
usage: voice_test.py [part]... (in a copy of the repo with the data of 26/12/2026: tests/run.sh)"""
import hashlib, json, os, sys, types
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
F = types.ModuleType("four_test"); F.__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "four_test.py")
exec(compile(open(F.__file__).read().split('{"now": now')[0], F.__file__, "exec"), F.__dict__)        # its fake Buffer and TikTok, four posts a day
T, begin, live, result, START = F.T, F.begin, F.live, F.result, F.START
Clock, check, cfg, real, timedelta, timezone, pq = (getattr(T, n) for n in "Clock check cfg real timedelta timezone pq".split())
from bot import aside, dedupe, main, manual, media, pool, sources, variety
cfg["variety"]["voice_every_days"] = 2

LENGTH, PICTURES, DEAD, ASKED, CHECKED = {}, {}, set(), [], [True]          # seconds of a video, whose pictures it shows
def download(c, work):
    ASKED.append(c["key"])
    if c["key"] in DEAD: sources.LAST_ERROR = "Video not available"; return None
    return dict(c, path=c["key"])
def hashes(frames, mirrored=False): return [hashlib.sha256(f"{PICTURES.get(frames[0], frames[0])}{n}{mirrored}".encode()).hexdigest()[:16] for n in range(5)]
def ready():
    if not CHECKED[0]: raise main.footage.Unavailable("no model")
eyes = types.SimpleNamespace(probe=lambda p: {"duration": LENGTH.get(p, 60), "width": 1080, "height": 1920}, NoVideo=media.NoVideo, frames=lambda p, d: [p])
prints = types.SimpleNamespace(frame_hashes=hashes, is_duplicate=dedupe.is_duplicate)
sources.download = download
main.media = aside.media = eyes; main.dedupe = aside.dedupe = prints; media.frames, dedupe.frame_hashes = eyes.frames, hashes
main.footage = types.SimpleNamespace(ready=ready, check=lambda c, p, clip=None: "film, animation or game footage (80%)" if "official pictures" in PICTURES.get(p, "") else None, Unavailable=main.footage.Unavailable)
main.language = types.SimpleNamespace(check=lambda *a: None); aside.datetime = Clock
real_add, BROKEN = pq.add, [0]
def add(cfg, q, rel, clip, slot):
    """The clip of the simulation, or a scene: a small fake file, with the real title and caption."""
    if "n" in clip: return real_add(cfg, q, rel, clip, slot)
    if BROKEN[0]: BROKEN[0] -= 1; raise RuntimeError("GitHub does not answer")
    title, caption = main.build_caption(cfg, clip, "tiktok"); n = int(clip["key"].split(":")[1]) % 10**7 + 5 * 10**7
    i = real_add(cfg, q, rel, clip | {"n": n, "title": title}, slot); i.update(caption=caption, tags=clip.get("description", "")[:200]); return i
pq.add = add

WHO = "Abaddon Lorgar Vulkan Perturabo Trazyn Yvraine Celestine Mortarion Corax Dorn Magnus Sigismund Ahriman Lucius Typhus Eisenhorn".split()
WHAT = ["speaks with his father", "mourns a fallen brother", "refuses the last order", "remembers the crusade", "meets an old enemy at dusk", "tells what he saw", "asks for mercy", "burns the letters"]
def scene(n, who="va1", **k):
    t = k.pop("title", f"{WHO[n % 16]} {WHAT[n * 5 % 8]} #warhammer40k #voiceover")
    return {"key": f"tiktok:8{n:06d}", "platform": "tiktok", "url": f"https://www.tiktok.com/@{who}/video/8{n:06d}", "title": t, "description": t, "uploader": who,
            "uploader_handle": "", "duration": 60, "views": 50_000, "source": "", "status": "waiting"} | k
def world(*reserve, mine=(), at=START):
    for x in (LENGTH, PICTURES, DEAD, ASKED): x.clear()
    CHECKED[0], BROKEN[0] = True, 0; pool.load = lambda: {"items": {c["key"]: c for c in reserve}}
    aside.save({"clips": list(mine)}); manual.MANUAL.write_text('{"items": []}'); w, hist, had = begin(at); return w, hist
def queue(): return json.loads(pq.QUEUE.read_text())
def every(q=None): q = q or queue(); return sorted((i for i in q["items"] + q["auto"] if i["state"] == "ready"), key=lambda i: i["ts"])
is_scene = lambda i: i["key"].startswith("tiktok:8")

def kinds():
    c = lambda t, who="someone", **k: {"title": t, "description": t, "uploader": who} | k
    yes = [c("Dante Meets Roboute Guilliman| Warhammer Voice Over | Warhammer 40k part 1", "Hanvoiceover"), c("Papa Nurgle on the beauty of life - A 40k Dramatic Reading #nurgle", "rufusjuice"),
           c("Sanguinius Meets His Sons | A Warhammer 40k Comic Dub"), c("Rise… my night lords ——— Voice actor: @Art_VA"), c("WHO LEFT DA GUNZ? Voiced by me :) #orks #comicdub #40kmemes"), c("The oath", "chrisnaturallyrp")]
    no = [c("Warhammer 40k Meme Dub: Tyranid Rippers Get A Surprise #comicdub", "idioticsynergy"), c("An important call", "dreadanon"), c("Warhammer 40K Meme Dub #voiceover"), c("HENRY CAVILL Voice Actor in Space Marine 2?"), c("Fulgrim edit #40k"), c("dubstep edit")]
    check("a scene with voices is recognised", all(variety.acted(cfg, x) for x in yes), [x["title"] for x in yes if not variety.acted(cfg, x)])
    check("jokes with voices and the rest are not", not any(variety.acted(cfg, x) for x in no), [x["title"] for x in no if variety.acted(cfg, x)])
    check("it is a style of its own: two on one day never", [variety.kind(cfg, x) for x in (yes[0], no[0], no[4])] == ["voice-over", "meme", "edit"] and "voice-over" in str(variety.check(cfg, yes[1], [], [yes[0]])))
    good = lambda **k: variety.good_voice(cfg, scene(1, **k)); check("chosen by itself: seen enough, whole, and for everybody", good() and good(title="Fulgrim falls #slaanesh #voiceover") and not any((good(views=4_999), good(duration=14), *(good(title=f"{t} #voiceover") for t in ("Dante and Guilliman part 2", "Dante PT. 1 voice over", "You're too sweet P2", "Flayed Necron GF", "Slaanesh Outfit")))))
    order = sorted([scene(1, title="Papa Nurgle on life #voiceover", views=5_600), scene(2, title="PLAN B #voiceover #meme", views=90_000), scene(3, title="Dante has a vision of Sanguinius #voiceover", views=90_000), scene(4, title="The Traitor Primarchs argue #voiceover", views=600_000), scene(5, title="Heretical Book #voiceover", views=90_000)], key=lambda x: -variety.voice_rank(x))
    check("the great scenes first, the funny ones and the little seen last", [x["key"][-1] for x in order] == list("43521"), [x["title"] for x in order])
    check("a scene may last four minutes, an edit three", (variety.longest(cfg, yes[0]), variety.longest(cfg, no[4])) == (240, 180))
    bad = [c("Fulgrim edit", "LichkeanVO"), c("Fulgrim edit #warhammer Voiced by: @LichkeanVO"), c("Curze speaks, voice: lichkean vo"), c("x", credit="Lichkean"), c("x", url="https://www.tiktok.com/@lichkeanvo/video/1")]
    check("never LichkeanVO, nor a video with their voice", all(variety.unwanted(cfg, x) and variety.blocked(cfg, x) for x in bad) and not any(variety.unwanted(cfg, x) for x in yes + no), [x["title"] for x in bad if not variety.unwanted(cfg, x)])
    t = lambda x: main.build_caption(cfg, dict(x, url="https://www.tiktok.com/@a/video/1", platform="tiktok"), "tiktok")
    check("titles: without the label, the credit or \"voiced by\"", [t(x)[0] for x in yes] == ["Dante Meets Roboute Guilliman", "Papa Nurgle on the beauty of life", "Sanguinius Meets His Sons", "Rise… my night lords", "WHO LEFT DA GUNZ?", "The oath"], [t(x)[0] for x in yes])
    check("a scene without a title is named after its subject", t(c("Voiced by me #guilliman #warhammer40k"))[0] == "Guilliman voice over", t(c("Voiced by me #guilliman #warhammer40k"))[0])
    from bot import footage
    import numpy as np
    known = np.load(footage.WEIGHTS); noise = np.random.default_rng(1).integers(0, 255, (16, 224, 224, 3), np.uint8); real_pictures, footage.pictures = footage.pictures, lambda p: noise
    def seen(n): footage._eyes = types.SimpleNamespace(run=lambda *a: [np.repeat(known["words"][n][None], 16, 0)], get_inputs=lambda: [types.SimpleNamespace(name="x")]), known; return footage.rate("x")[2]
    check("drawings that are not for everybody are recognised, the others are not", min(map(seen, range(7))) > 0.35 and max(map(seen, range(7, 29))) < 0.35, [round(seen(n), 2) for n in range(29)]); footage._eyes, footage.pictures = None, real_pictures
    for text, title in (("“The emperor returns” art by @someone on insta! BUT I VOICED IT! #voiceacting", "“The emperor returns”"), ("“A perfect father” art by @someone and voiced by me. #sanguinius", "“A perfect father”"), ("Chuck that servo skull inside a warp storm Voice acted by yours truly Comic credits - unknown sadly", "Chuck that servo skull inside a warp storm"),
                        ("NightLords comic by @someone on instagram. Voiced by me. #nightlords40k", "Night Lords voice over"), ("Found this super cool nightlords short comic on insta. Voiced by me", "Night Lords voice over"), ('"Based on What?" Warhammer 40K Meme Dub', '"Based on What?"')):
        check(f"title: {title}", t(c(text))[0] == title, t(c(text))[0])
    check("credit and five hashtags at most", all(t(x)[1].split("\n")[1].startswith("All credits to @") and t(x)[1].count("#") <= 5 for x in yes), t(yes[4])[1])
    check("a title you used with something added is the same video", variety.same_title("dante meets roboute guilliman", "dante meets roboute guilliman part 2") and not variety.same_title("angron edit", "angron edit with music"))

    p = lambda day, title: {"key": "p", "title": title, "posted_at": f"2026-12-{day:02d}T20:00:00+01:00"}; same = lambda title, *posts, day="2026-12-30": "same scene" in str(variety.check(cfg, scene(9, "zz", title=title), list(posts), [], day=day))
    check("the same scene by another voice waits two weeks", same("Devastation of Baal: Dante meets Gulliman #40k", p(27, "Dante Meets Roboute Guilliman| Warhammer Voice Over")) and not same("Devastation of Baal: Dante meets Gulliman", p(12, "Dante Meets Roboute Guilliman")))
    check("...one of the two with somebody else, a list of names, or names in hashtags: not the same scene", not any(same(a, p(27, b)) for a, b in (("Dante has a vision of Sanguinius", "Dante meets Guilliman"), ("Angron Fulgrim Magnus Lorgar edit", "Angron and Fulgrim talk"), ("A quiet day #dante #guilliman", "Dante meets Guilliman"))))

def times():
    now = real(2027, 1, 1, 6, tzinfo=timezone.utc); at = lambda d, h: real(2027, 1, d, h, tzinfo=timezone.utc)
    def item(d, h, voice=False, **k): x = at(d, h); return {"key": f"tiktok:{d}{h}", "source": "", "title": "A voice over" if voice else "x", "creator": "", "state": "ready", "at": x.isoformat(), "ts": int(x.timestamp())} | k
    def ask(voices=(), posted=(), every=2, **k):
        cfg["variety"]["voice_every_days"] = every; q = {"items": [item(d, h, (d, h) in voices, **({"auto": True} if d <= 3 else {}) | k) for d in range(1, 11) for h in (12, 15, 19, 21)]}
        got = pq.voice_times(cfg, {"posted": [{"key": "v", "title": "A voice over", "uploader": "", "posted_at": at(*p).isoformat()} for p in posted]}, q, [], now); cfg["variety"]["voice_every_days"] = 2; return [(t.day, t.hour) for t in got]
    got = ask(); check("nothing known: every second day, only clips that are not in Buffer yet", [d for d, h in got] == [4, 6, 8, 10], got); check("each time at another hour", len({h for d, h in got}) == 4, got)
    check("the scenes already there count", [d for d, h in ask(voices={(5, 12), (8, 21)})] == [4, 7, 10] and [d for d, h in ask(voices={(3, 12), (5, 12), (7, 15), (9, 19)})] == [], [ask(voices={(5, 12), (8, 21)}), ask(voices={(3, 12), (5, 12), (7, 15), (9, 19)})])
    check("one published yesterday counts too", [d for d, h in ask(voices={(3, 21)})] == [5, 7, 9]); check("every day, or no rule at all", len(ask(every=1)) == 7 and ask(every=0) == [])
    check("a time that you planned is never taken", ask(label="planned") == [])

def fortnight():
    """Two weeks of life: enough new scenes, by five creators."""
    new = [scene(n, f"va{n % 5}", status="later" if n % 3 else "waiting") for n in range(60)]; w, hist = world(*new)
    before = {i["key"] for i in every() if pq.when(i["at"]) > START}; T.run(w, hist, 3); q = queue(); got = [i for i in every(q) if is_scene(i)]
    check("first run: every second day has its scene, never one that Buffer has", len(got) >= 3 and not any(is_scene(i) for i in q["auto"]), [i["at"][5:16] for i in got]); check("the clips that had these times go out later, none is lost", before <= {i["key"] for i in every(q)} and len(every(q)) == 40 + len(got), len(every(q)))
    worst = live(w, hist, 16); result("16 days with scenes", w, hist, worst); keys = {p["key"]: p for p in hist["posted"]}
    out = sorted((p["posted_at"], p["key"], p["uploader"]) for k, p in keys.items() if k.startswith("tiktok:8")); days = [real.fromisoformat(a).date() for a, _, _ in out]
    check(f"{len(out)} scenes went out, two days apart at most", len(out) >= 6 and days[0] <= real(2026, 12, 31).date() and max((b - a).days for a, b in zip(days, days[1:])) == 2, [str(d) for d in days])
    check("at all the hours of the day", {a[11:13] for a, _, _ in out} == {"13", "16", "20", "22"}, [a[11:16] for a, _, _ in out])
    check("a creator once a week", all(abs((a - b).days) >= 7 for i, (a, x) in enumerate(zip(days, out)) for b, y in list(zip(days, out))[:i] if x[2] == y[2])); check("no clip of the first day was dropped", all(k in keys or k in {i["key"] for i in every()} or k in hist["rejected"] for k in before), [k for k in before if k not in keys][:3])

def shortage():
    """Few new scenes, or none that will do."""
    old = lambda n, who, **k: scene(n, who, rank=0) | k
    w, hist = world(scene(1, "va1", duration=300), scene(2, "va2"), scene(3, "va3"), scene(4, "LichkeanVO"), scene(5, "va5", views=100), scene(6, "va6", title="Sanguinius edit #warhammer40k"))
    LENGTH["tiktok:8000002"] = 400; PICTURES["tiktok:8000003"] = "official pictures"; _, code = T.run(w, hist, 3); got = [i["key"] for i in every() if is_scene(i)]
    check("too long, official pictures, unwanted creator, hardly seen, not a scene: none of them", got == [] and len(every()) == 40 and code == 0, (got, len(every()), code))
    kept = T.state.load_history()["rejected"]; check("the reasons are saved: not downloaded again", all(f"tiktok:800000{n}" in kept for n in (1, 2, 3)), {k: v for k, v in kept.items() if k.startswith("tiktok:8")})
    aside.save({"clips": [old(21, "of the list"), {**old(22, "joker"), "title": "A meme dub", "description": "A meme dub"}]}); n = len(ASKED); _, code = T.run(w, hist, 60); got = [i["key"] for i in every() if is_scene(i)]
    check("so one of your list goes out, the scene and not the joke", got == ["tiktok:8000021"] and code == 0, (got, code)); check("this run does not try the others again", ASKED[n:] == ["tiktok:8000021"], ASKED[n:]); result("nothing left to choose", w, hist, live(w, hist, 6))
    w, hist = world(scene(1, "va1"), mine=[old(21, "a"), old(22, "b")]); CHECKED[0] = False; _, code = T.run(w, hist, 3); got = {i["key"] for i in every() if is_scene(i)}
    check("the pictures cannot be checked: nothing new goes out unseen, your list does", got == {"tiktok:8000021", "tiktok:8000022"} and code == 0, (got, code))
    w, hist = world(*[scene(n, f"va{n}") for n in range(8)]); before = {i["key"]: i["at"] for i in every()}; BROKEN[0] = 99; _, code = T.run(w, hist, 3); q = queue()
    check("GitHub does not take the video: every time keeps its clip, the run goes on", not any(is_scene(i) for i in every(q)) and all(i["at"] == before[i["key"]] for i in every(q) if i["key"] in before) and len(every(q)) == 40 and len(q["auto"]) >= 9 and code == 0, (len(every(q)), code))
    BROKEN[0] = 0; T.run(w, hist, 60); check("...and the next run does it", sum(is_scene(i) for i in every()) >= 3)

def by_hand():
    """Videos that you publish yourself never come back."""
    vid = lambda at: str(int(at.timestamp()) << 32)
    def publish(w, title, minutes=0, like=None, seconds=61):
        at = Clock.T + timedelta(minutes=minutes); v = {"id": vid(at), "t": at.isoformat(), "title": title, "views": 1, "likes": 0, "comments": 0, "shares": 0, "saves": 0, "duration": seconds, "link": f"https://www.tiktok.com/@a/video/{vid(at)}"}
        w.videos.append(v); PICTURES["tiktok:" + v["id"]] = like or "mine" + v["id"]; return "tiktok:" + v["id"]
    noted = lambda: {i["key"]: i for i in manual.load()}
    w, hist = world(); T.run(w, hist, 3); w.videos.clear(); mine = publish(w, "Dante Meets Roboute Guilliman| Voice Over part 1 All credits to Hanvoiceover #warhammer40k")
    T.run(w, hist, 30); check("half an hour old: not yet", mine not in noted()); T.run(w, hist, 60); got = noted().get(mine, {})
    check("noted: its title, the creator you credit, its pictures", got.get("uploader") == "Hanvoiceover" and got.get("title") == "Dante Meets Roboute Guilliman| Voice Over part 1" and len(got.get("hashes", [])) == 5 and got["posted_at"] == w.videos[0]["t"], got)
    n = len(ASKED); T.run(w, hist, 60); check("once is enough", mine not in ASKED[n:]); extra = manual.as_history_entries()
    check("the same title is refused from now on, whoever publishes it", "same title" in str(variety.check(cfg, scene(1, "zz", title="Dante meets Roboute Guilliman #warhammer40k", description=""), extra, [])))
    # the same video as clips that wait
    w, hist = world(); T.run(w, hist, 3); q = queue(); a, b, c = q["auto"][4], q["items"][-3], q["auto"][5]; mine = []
    for i, words in ((a, "my own words"), (b, "again in my own words")):
        k = publish(w, words, -70 - 80 * (i is b), like=i["key"]); i["hashes"] = hashes([k]); mine.append(k)
    twin = publish(w, f"{c['title']} All credits to @{c['creator']}", -300, seconds=round(c["duration"])); mine.append(twin); pq.QUEUE.write_text(json.dumps(q))
    worst = live(w, hist, 6); told = [v["title"] for v in w.videos]; out = {p["key"] for p in hist["posted"]}
    check("one that Buffer had: taken back, never published twice", w.gone == [a["buffer"]] and a["caption"] not in told, w.gone); check("one that waited here: it leaves the queue", b["key"] not in {i["key"] for i in every()} | out and b["caption"] not in told)
    check("the same words with other pictures: another video, it goes out", c["key"] in out and c["caption"] in told and twin in noted()); w.videos = [v for v in w.videos if "tiktok:" + v["id"] not in mine]; result("their times have other clips", w, hist, worst)
    # another version of a scene that you have just published
    w, hist = world(); T.run(w, hist, 3); q = queue(); a = next(i for i in q["auto"] if i["title"] == "Devastation of Baal: Dante meets Gulliman"); at, n, w.gone = a["at"], len(every(q)), []
    k = publish(w, "Dante Meets Roboute Guilliman| Voice Over All credits to Hanvoiceover", -200); T.run(w, hist, 60); T.run(w, hist, 60); now = {i["key"]: i for i in every()}; there = [i["key"] for i in now.values() if i["at"] == at]
    check("the bot's version of your scene is taken back, it goes out two weeks later", w.gone == [a["buffer"]] and a["key"] in now and (pq.when(now[a["key"]]["at"]) - Clock.T).days >= 13, (w.gone, now.get(a["key"], {}).get("at")))
    check("its time has another clip", len(there) == 1 and there != [a["key"]] and len(now) == n + 1, (there, n, len(now))); worst = live(w, hist, 6); w.videos = [v for v in w.videos if "tiktok:" + v["id"] != k]; result("the days go on", w, hist, worst)
    # not to be read, and the bot's own
    w, hist = world(); T.run(w, hist, 3); w.videos.clear(); k = publish(w, "Another one", -200); DEAD.add(k); n = [T.run(w, hist, 60) and len(noted()[k]["hashes"]) for _ in range(5)]
    check("pictures that cannot be read: three tries, its title is known all the same", ASKED.count(k) == 3 and n == [0] * 5 and noted()[k]["title"] == "Another one", ASKED.count(k)); live(w, hist, 4); check("the bot's own videos are never taken for yours", set(noted()) == {k} and len(w.videos) > 10, len(w.videos))

W = T.World; post = W.post
def with_delete(w, url, headers=None, json=None, data=None, timeout=None):
    if json and "deletePost(" in json["query"]:
        pid = json["variables"]["input"]["id"]; assert w.posts[pid]["status"] == "scheduled"; w.posts[pid]["status"] = "deleted"; w.gone = getattr(w, "gone", []) + [pid]
        return T.R(200, {"data": {"deletePost": {"__typename": "DeletePostSuccess", "id": pid}}})
    return post(w, url, headers, json, data, timeout)
W.post, W.gone = with_delete, []

if __name__ == "__main__":
    for f in (kinds, times, fortnight, shortage, by_hand):
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]: f()
    print("%d passed, %d failed" % tuple(T.ok)); sys.exit(bool(T.ok[1]))
