"""The clips put aside: which one goes when, and the alarm. usage: aside_test.py [part]... (in a copy of the repo with the data of 22/12/2026: tests/run.sh)"""
import json, os, sys, types
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.update(IG_USER_ID="1", IG_ACCESS_TOKEN="EAGx")
from bot import phonequeue as pq; REAL = pq.choose
T = types.ModuleType("auto_test"); T.__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auto_test.py")
exec(compile(open(T.__file__).read().split('{"cases": cases')[0], T.__file__, "exec"), T.__dict__)      # its fake world, without its own tests
Clock, World, check, cfg, real, timedelta, timezone, state, autopilot, buffer = (getattr(T, n) for n in "Clock World check cfg real timedelta timezone state autopilot buffer".split())
from bot import aside, dedupe, leftout, media, sources, variety, main

aside.datetime = Clock
CALLS, DEAD, PHOTO, LONG, SAME, BROKEN = [], set(), set(), set(), {}, set()
def download(c, work):
    CALLS.append(c["key"])
    if c["key"] in DEAD: sources.LAST_ERROR = "Video not available"; return None
    return dict(c, path=c["key"])
def probe(p):
    if p in PHOTO: raise media.NoVideo("photo post, not a video")
    if p in BROKEN: raise RuntimeError("moov atom not found")
    return {"duration": 900 if p in LONG else 20, "width": 1080, "height": 1920}
import hashlib
REAL_DOWNLOAD = sources.download
sources.download = download
aside.media = types.SimpleNamespace(probe=probe, NoVideo=media.NoVideo, frames=lambda p, d: [p])
def hashes(f, mirrored=False): p = SAME.get(f[0], f[0]); return [hashlib.sha256(f"{p}{n}".encode()).hexdigest()[:16] for n in range(5)]
aside.dedupe = types.SimpleNamespace(frame_hashes=hashes, is_duplicate=dedupe.is_duplicate)
D = "2027-01-0{}".format
def clip(n, who, rank=0, title="", **k): return {"key": f"tiktok:{n}", "platform": "tiktok", "url": f"https://www.tiktok.com/@{who}/video/{n}", "title": title or f"thing {n}", "description": title or f"thing {n}", "uploader": who, "uploader_handle": "", "duration": 20, "views": n, "rank": rank} | k
def setup(*clips, posted=(), rejected=None, **a):
    CALLS.clear(); DEAD.clear(); PHOTO.clear(); LONG.clear(); SAME.clear(); BROKEN.clear(); Clock.T = real(2027, 1, 1, 8, tzinfo=timezone.utc)
    aside.save({"clips": list(clips)} | a); return {"posted": list(posted), "rejected": rejected or {}, "post_slots": []}
def post(key, who, day, **k): return {"key": key, "uploader": who, "title": k.pop("title", "x"), "posted_at": f"{day}T13:00:00+01:00", "results": {"tiktok": k.pop("tt", "7700000000000000000")}, "hashes": []} | k
def pick(h, day=D(1), extra=(), skip=()): c = aside.pick(cfg, h, day, list(extra), set(skip)); return c and c["key"].split(":")[1]
of = lambda n: next(c for c in aside.load()["clips"] if c["key"] == f"tiktok:{n}")

def picks():
    h = setup(clip(1, "a", 2), clip(2, "b", 1), clip(3, "c"), clip(4, "d"), clip(5, "d"))
    check("the calm ones first, and the creator with the most clips first", pick(h) == "5")
    check("never twice in the same run", pick(h, skip={"tiktok:5", "tiktok:4"}) == "3")
    check("then those with pictures of the games", pick(h, skip={"tiktok:3", "tiktok:4", "tiktok:5"}) == "2")
    check("then the others", pick(h, skip={"tiktok:2", "tiktok:3", "tiktok:4", "tiktok:5"}) == "1")
    h["posted"].append(post("tiktok:5", "d", D(1)))
    check("one creator a week", pick(h, D(3)) == "3" and pick(h, D(9)) == "4")
    h = setup(clip(1, "a"), rejected={"tiktok:1": "review 22/12: official footage"}); check("an old refusal of the bot does not count", pick(h) == "1")
    h = setup(clip(1, "a"), rejected={"tiktok:1": "film, animation or game footage (45%)"}); check("nor one by the picture check", pick(h) == "1")
    for why in ("TikTok refused it: not allowed", "deleted in Buffer", "not published twice: you skipped it"):
        h = setup(clip(1, "a"), rejected={"tiktok:1": why}); check(f"« {why[:18]} »: does not come back", pick(h) is None)
    t = "PART 1 of warhammer primarchs that are shaved vs unshaved"
    h = setup(clip(2, "z", title=t.replace("1", "2")), posted=[post("tiktok:1", "y", "2026-12-01", title=t)]); check("part 2 is not a repeat of part 1", pick(h) == "2")
    h = setup(clip(1, "a", title="Batman Arkham edit #warhammer official trailer"), clip(2, "a", title="Emperador de la humanidad por que es el mejor")); check("no rule on subject, words or language", pick(h) == "2" and pick(h, skip={"tiktok:2"}) == "1")
    bad = cfg["blocked_creators"][0]; h = setup(clip(1, bad)); check("a creator you never want stays out", pick(h) is None and not CALLS)
    h = setup(clip(1, "a"), clip(2, "b", 1), clip(3, "c", 2)); SAME["tiktok:1"] = "tiktok:900"; leftout.FILE.write_text(json.dumps({"who": {"them": {"same": [], "videos": {"900": "".join(hashes(["tiktok:900"]))}}}})); sources.download = lambda c, w: download(c, w) | ({"names": [bad]} if c["key"] == "tiktok:2" else {})
    check("...nor somebody else's copy of it: the same pictures, or a name at the end of its text", pick(h) == "3" and of(1)["gone"] == of(2)["gone"] == "creator left out" and not of(3).get("gone") and aside.counts(cfg, h, {})["gone"] == 2, (of(1), of(2))); sources.download = download; leftout.FILE.unlink()
    told = lambda: setup(clip(1, "a", title="Tyranid Rippers get a surprise | meme dub"), clip(2, "b", kind="dub"), clip(3, "c")); free, no = (cfg | {"variety": cfg["variety"] | {"never": n}} for n in ([], ["dub"])); h = told(); check("a kind you do not want (never): apart, not downloaded, not in the total", aside.pick(no, h, D(1), [], set())["key"] == "tiktok:3" and aside.pick(no, h, D(1), [], {"tiktok:3"}) is None and CALLS == ["tiktok:3"] and aside.counts(no, h, {}) == {"total": 1, "posted": 0, "waiting": 0, "left": 1, "held": 0, "apart": 2, "computer": 0, "gone": 0}, (CALLS, aside.counts(no, h, {})))
    h = told(); check("...nothing is lost: one word less in the settings and they are back", aside.counts(free, h, {})["left"] == 3 and aside.pick(free, h, D(1), [], {"tiktok:3"})["key"] in ("tiktok:1", "tiktok:2"), aside.counts(free, h, {}))
    h = setup(clip(1, "a", key="youtube:1", platform="youtube")); check("YouTube: not from GitHub", pick(h) is None and not CALLS and aside.counts(cfg, h, {})["computer"] == 1)
    h = setup(clip(1, "a"), posted=[post("tiktok:1", "a", "2026-12-01")]); check("already published: never again", pick(h, D(20) if 0 else "2027-02-01") is None)
    h = setup(clip(1, "a"), posted=[{"key": "tiktok:1", "uploader": "a", "title": "x", "posted_at": "2026-12-01T10:00:00+01:00", "results": {"instagram": "1"}}]); check("published on the old Instagram only: goes out", pick(h, "2027-02-01") == "1")

def hits():
    """The videos of the former account: the biggest hits first, and creators with many clips more often."""
    h = setup(clip(1, "a", hits=50_000), clip(2, "b", hits=300_000), clip(3, "c"), clip(4, "c"), clip(5, "d", 1, hits=900_000), clip(6, "e", 2, hits=2_000_000), clip(7, "f", hits=2_100_000))
    got = []
    for _ in range(7): got.append(pick(h, skip={f"tiktok:{n}" for n in got}))
    check("the biggest hits first, but never before a calmer rank", got == ["7", "2", "4", "3", "1", "5", "6"], got)
    start = post("tiktok:900", "z", "2026-12-22"); full = lambda n, who="a": [clip(i, who) for i in range(1, n + 1)]; days = [f"2027-01-{d:02}" for d in range(1, 32)]
    def first_after(n, *more, day=1, old=start): h = setup(*full(n), *more, posted=[old, post("tiktok:901", "a", days[day - 1])]); return next((i for i in range(day + 1, 32) if pick(h, days[i - 1])), None)
    check("few clips: one a week", first_after(5) == 9 and first_after(20) == 9, [first_after(5), first_after(20)])
    check("more clips than weeks: more often", first_after(30) == 6 and first_after(45) == 4, [first_after(30), first_after(45)])
    check("never closer than three days", first_after(170) == 4 and first_after(400) == 4, [first_after(170), first_after(400)])
    check("the others keep their week", (lambda h: pick(h, days[4]) is None and pick(h, days[8]) is not None)(setup(*[clip(n, "b") for n in range(1, 6)], *[clip(100 + n, "a", 1) for n in range(60)], posted=[start, post("tiktok:901", "b", days[0]), post("tiktok:902", "a", days[3])])))
    check("near the end of the campaign, more often", first_after(9) == 9 and first_after(9, old=post("tiktok:900", "z", "2026-07-20")) == 4, [first_after(9), first_after(9, old=post("tiktok:900", "z", "2026-07-20"))])
    check("clips that wait for a computer do not count", (lambda h: aside.spacing(cfg, h, [c for c in aside.load()["clips"] if aside.states(cfg, h, {})[c["key"]] == "left"], days[0]) == {})(setup(*full(4), *[clip(100 + n, "a", platform="youtube", key=f"youtube:{n}") for n in range(90)], posted=[start])))
    one = clip(1, "a", hits=5, was=["x"], caption="My title"); h = setup(one); c = aside.pick(cfg, h, D(1), [], set()); check("the title of the former account is kept", main.build_caption(cfg, c, "tiktok")[0] == "My title" and c["label"] == "aside" if "label" in (c or {}) else main.build_caption(cfg, c, "tiktok")[0] == "My title")
    real_ = json.loads((__import__("pathlib").Path(os.getcwd()) / "data" / "real_aside.json").read_text())["clips"]; ks = [c["key"] for c in real_]
    check("the real list: nothing twice, every clip complete", len(ks) == len(set(ks)) and all((c["url"].startswith("https://") or c.get("file")) and c["uploader"] and c["rank"] in (0, 1, 2) for c in real_))
    aside.save({"clips": real_}); aside.leave_out(cfg); out = [c for c in aside.load()["clips"] if c.get("gone") == "creator left out"]
    check("the real list: nobody you do not want, and a creator who is left out later leaves it", len(out) == 6 and len({c["uploader"] for c in out}) == 1 and not [c for c in real_ if "lichkean" in json.dumps(c).lower()], [c["key"] for c in out])
    bad = [c["key"] for c in real_ if (c["platform"] == "tiktok" or c.get("file")) and not c.get("gone") and (lambda l: len(l) != 3 or not l[1].startswith("All credits to @" if "tiktok.com" in c["url"] else "All credits to ") or l[2].count("#") > 5 or len(l[0]) < 5)(main.build_caption(cfg, c, "tiktok")[1].split("\n"))]
    check("the real list: title, credit and five hashtags at most, for every clip", not bad, bad[:5])
    old_ = {i for c in real_ for i in c.get("was", [])}; check("the real list: a former video is there once", sum(len(c.get("was", [])) for c in real_) == len(old_) and len(old_) >= 270, len(old_))

def given():
    """A video you gave yourself: it goes out like the others, from the branch "files"."""
    import tempfile
    from pathlib import Path
    mine = dict(clip(1, "nordic", title="Henry Cavill in the game?"), key="instagram:Df-_1", platform="instagram", url="", file="Df-_1.mp4", description="", was=["Df-_1"], hits=19_000)
    h = setup(mine, clip(2, "b", platform="youtube", key="youtube:2"), clip(3, "c", platform="youtube", key="youtube:3", file="3.mp4"))
    check("a given video can go out, YouTube without its file cannot", aside.counts(cfg, h, {})["left"] == 2 and aside.counts(cfg, h, {})["computer"] == 1, aside.counts(cfg, h, {}))
    check("both go out", [pick(h), pick(h, skip={"youtube:3"}), pick(h, skip={"youtube:3", "instagram:Df-_1"})] in (["3", "Df-_1", None], ["Df-_1", "Df-_1", None]), CALLS)
    c = aside.pick(cfg, h, D(1), [], {"youtube:3"}); t_, cap = main.build_caption(cfg, c, "tiktok"); lines = cap.split("\n")
    check("no TikTok account known: the name without a mention", t_ == "Henry Cavill in the game?" and lines[1] == "All credits to nordic" and 1 <= lines[2].count("#") <= 5, lines)
    w = Path(tempfile.mkdtemp()); asked = []; os.environ.update(GITHUB_REPOSITORY="me/repo", GITHUB_TOKEN="tok"); old = sources.requests
    class R:
        def __init__(s, code, body): s.status_code, s.content = code, body
        def raise_for_status(s):
            if s.status_code >= 400: raise RuntimeError(f"HTTP {s.status_code}")
    def get(url, params=None, headers=None, timeout=None): asked.append((url, params, headers)); return R(200, b"video") if url.endswith("Df-_1.mp4") else R(404, b"")
    sources.requests = types.SimpleNamespace(get=get)
    try:
        got = REAL_DOWNLOAD(dict(mine, title="A #dark thing"), w); no = REAL_DOWNLOAD(dict(mine, file="other.mp4"), w)
    finally: sources.requests = old
    check("its file comes from the branch", got and Path(got["path"]).read_bytes() == b"video" and Path(got["path"]).name == "instagram_Df-_1.mp4" and asked[0][0] == "https://api.github.com/repos/me/repo/contents/Df-_1.mp4" and asked[0][1] == {"ref": "files"} and asked[0][2]["Authorization"] == "Bearer tok", asked[:1])
    check("the rest of the clip is kept", got["title"] == "A #dark thing" and got["uploader"] == "nordic" and "dark" in " ".join(got["creator_tags"]).lower(), got)
    check("a missing file: no video, and the reason is noted", no is None and "404" in sources.LAST_ERROR, sources.LAST_ERROR)
    # inside a big ZIP kept in a release: only its own bytes are read
    import io, zipfile, os as o
    video, b = o.urandom(9_000_000), io.BytesIO()
    with zipfile.ZipFile(b, "w") as z: z.writestr("media/reels/202501/1.mp4", o.urandom(20_000_000)); z.writestr("media/reels/202502/2.mp4", video); z.writestr("media/reels/202503/3.mp4", o.urandom(20_000_000))
    b = b.getvalue(); asked.clear(); sent = [0]; cut = [False]
    def get(url, params=None, headers=None, timeout=None, allow_redirects=True):
        asked.append((url, headers)); r = R(200, b"")
        if url.endswith("/releases"): r.json = lambda: [{"assets": []}, {"draft": True, "assets": [{"name": "mine.zip", "url": "https://api.github.com/a/7"}]}]
        elif url.endswith("/a/7"): r.status_code, r.headers = 302, {"Location": "https://store/x?signed=1"}
        else:
            f, l = map(int, headers["Range"][6:].split("-")); part = b[f:l + 1]; r.status_code, r.headers = 206, {"Content-Range": f"bytes {f}-{l}/{len(b)}"}; r.content = part[:-1] if cut[0] and len(part) > 1 else part; sent[0] += len(part)
        return r
    sources.requests = types.SimpleNamespace(get=get)
    try:
        got = REAL_DOWNLOAD(dict(mine, file="mine.zip!media/reels/202502/2.mp4"), w); used = sent[0]; no = REAL_DOWNLOAD(dict(mine, file="mine.zip!media/9.mp4"), w); why = sources.LAST_ERROR
        gone = REAL_DOWNLOAD(dict(mine, file="old.zip!media/9.mp4"), w); why2 = sources.LAST_ERROR; cut[0] = True; bad = REAL_DOWNLOAD(dict(mine, file="mine.zip!media/reels/202502/2.mp4"), w)
    finally: sources.requests = old
    check("inside a big ZIP: the right video, without reading the rest", got and Path(got["path"]).read_bytes() == video and used < 26_000_000, used)
    check("the key goes to GitHub, never to the storage", all((h or {}).get("Authorization") == "Bearer tok" for u, h in asked if "api.github.com" in u) and not any("Authorization" in (h or {}) for u, h in asked if "store" in u))
    check("not in the ZIP, no such ZIP, or cut on the way: no video", no is gone is bad is None and "no item" in why and "in no release" in why2, (why, why2))

def trouble():
    h = setup(clip(1, "a"), clip(2, "b"), clip(3, "c")); DEAD.add("tiktok:3")
    check("one is gone: the next takes its place", pick(h) == "2" and of(3)["tries"] == 1)
    check("it is not asked again that day", pick(h) == "2" and CALLS.count("tiktok:3") == 1)
    Clock.T += timedelta(days=1); pick(h); Clock.T += timedelta(days=1); pick(h)
    check("after three days it is given up", "no longer available" in of(3)["gone"] and aside.counts(cfg, h, {})["gone"] == 1)
    h = setup(*[clip(n, f"m{n}") for n in range(1, 30)]); DEAD.update(f"tiktok:{n}" for n in range(1, 30))
    check("TikTok does not answer: five tries, nobody is blamed", pick(h) is None and len(CALLS) == 5 and not any(c.get("tries") or c.get("gone") for c in aside.load()["clips"]))
    h = setup(clip(1, "a"), clip(2, "b")); PHOTO.add("tiktok:2"); check("a photo post is left out", pick(h) == "1" and "photo" in of(2)["gone"])
    h = setup(clip(1, "a"), clip(2, "b")); LONG.add("tiktok:2"); check("over 10 minutes: TikTok would refuse it", pick(h) == "1" and "too long" in of(2)["gone"])
    h = setup(clip(1, "a"), clip(2, "b")); BROKEN.add("tiktok:2"); check("a damaged file: another day", pick(h) == "1" and not of(2).get("gone") and of(2)["tries"] == 1)
    h = setup(clip(1, "a"), clip(2, "b")); SAME["tiktok:2"] = "twin"
    w = [{"key": "tiktok:99", "uploader": "q", "title": "t", "posted_at": "2027-01-04T13:00:00+01:00", "hashes": hashes(["twin"])}]
    check("the same video already waits: left out", pick(h, extra=w) == "1" and "same video as tiktok:99" in of(2)["gone"])
    h = setup(clip(2, "b"), posted=[post("instagram:9", "q", "2026-11-01", hashes=hashes(["twin"]), results={"instagram": "1"})]); SAME["tiktok:2"] = "twin"
    check("the same video on the old Instagram: goes out", pick(h) == "2")

def places():
    """phonequeue.choose: the list first, the reserve when the list has nothing that day."""
    seen = []; searched = {"key": "tiktok:500", "title": "found", "uploader": "zz"}
    def pick_clips(c, h, n, extra=None, exclude=None, day=None, cands=None, only=None, in_order=False): seen.append(exclude); return [searched]
    old, main.pick_clips = main.pick_clips, pick_clips; slot = real(2027, 1, 1, 12, tzinfo=timezone.utc)
    h = setup(clip(1, "a"), clip(2, "b")); one, entry = REAL(cfg, h, [], slot); check("the list goes before the bot's finds", one["key"] == "tiktok:2" and one["label"] == "aside" and not seen)
    h = setup(clip(1, "a"), posted=[post("tiktok:7", "a", "2026-12-31")]); one, _ = REAL(cfg, h, [], slot); check("nothing in the list that day: the reserve fills the slot", one is searched and "tiktok:1" in seen[-1])
    aside.FILE.write_text("{broken"); one, _ = REAL(cfg, {"posted": [], "rejected": {}}, [], slot) if 0 else (None, None)
    aside.save({"clips": []}); one, _ = REAL(cfg, {"posted": [], "rejected": {}}, [], slot); check("an empty list changes nothing", one is searched)
    aside.FILE.unlink(); one, _ = REAL(cfg, {"posted": [], "rejected": {}}, [], slot); check("no list at all neither", one is searched)
    main.pick_clips = old

class W2(World):
    def post(w, url, headers=None, json=None, data=None, timeout=None):
        if json and "deletePost(" in json["query"]:
            if w.rights == "keep": return T.R(200, {"data": {"deletePost": {"__typename": "VoidMutationError", "message": "no"}}})
            pid = json["variables"]["input"]["id"]; assert w.posts[pid]["status"] == "scheduled"; w.posts[pid]["status"] = "deleted"; w.deleted.append(pid)
            return T.R(200, {"data": {"deletePost": {"__typename": "DeletePostSuccess", "id": pid}}})
        return super().post(url, headers, json, data, timeout)

def alarm():
    Clock.T = real(2026, 12, 22, 12, 45, tzinfo=timezone.utc); w = W2(); w.deleted = []; h = T.fresh(w)
    aside.save({"clips": []}); from bot import appdata; from bot.pcsync import merge_history
    old = [{"id": str(7450000000000000000 + n * 10**15), "t": f"2025-01-0{n + 1}T10:00:00+01:00", "title": "an old one", "views": 5, "likes": 1, "comments": 0, "shares": 0, "saves": 0, "duration": 10, "link": "x"} for n in range(5)]
    base, cut, pin = appdata.read_profile, [99], []
    def newest_first(c):
        p = base(c)
        if p: p["videos"] = pin + sorted(p["videos"] + old, key=lambda v: -int(v["id"]))[:cut[0]]
        return p
    appdata.read_profile, plain = newest_first, T.run
    def run(w, h, *a, **k):                                     # as on GitHub: the history already saved wins
        prev = json.loads(json.dumps(h)); r = plain(w, h, *a, **k); new = merge_history(prev, json.loads(json.dumps(h))); h.clear(); h.update(new); return r
    T.run = run; watch = lambda: aside.load().get("watch", {}); lost = lambda: [v for v, n in watch().items() if isinstance(n, str)]
    for _ in range(4): q, _ = T.run(w, h, 12 * 60)
    in_buffer = [i for i in q["auto"]]; mine = in_buffer[4]["key"], in_buffer[5]["key"]; later = [i for i in q["items"] if i["state"] == "ready"]
    aside.save({"clips": [dict(clip(1, "a"), key=mine[0], rank=1), dict(clip(2, "b"), key=mine[1], rank=0)] + ([dict(clip(3, "c"), key=later[0]["key"], rank=2)] if later else []) + [clip(8, "x", 1), clip(9, "y", 0)]})
    T.run(w, h, 5)
    check("videos seen on the profile are noted", len(watch()) >= 2 and not any(watch().values()), watch())
    gone = w.videos.pop(-2); T.run(w, h, 30, prepare=False); q, _ = T.run(w, h, 30, prepare=False); check("twice missing: not yet", not aside.load().get("held"))
    back = dict(gone); w.videos.insert(-1, back); T.run(w, h, 5, prepare=False); w.videos.remove(back)
    T.run(w, h, 5, prepare=False); T.run(w, h, 5, prepare=False); check("it came back in between: counted again from zero", not aside.load().get("held"))
    n = len(w.log); q, _ = T.run(w, h, 5, prepare=False); a = aside.load()
    check("three times in a row: the alarm", bool(a.get("held")) and any("disparu" in x[3] for x in w.log[n:]), [x[3:] for x in w.log[n:]])
    check("the clips with official pictures wait, the others stay", aside.risky() >= {mine[0], "tiktok:8"} and mine[1] not in aside.risky() and aside.counts(cfg, h, q)["held"] >= 1)
    n = len(w.log); w.rights = "keep"; q, _ = T.run(w, h, 60); check("Buffer says no: tried again later", mine[0] in [i["key"] for i in q["auto"]])
    w.rights = "all"; q, _ = T.run(w, h, 60); check("taken back from Buffer, only that one", len(w.deleted) == 1 and mine[0] not in [i["key"] for i in q["auto"] + q["items"]] and mine[1] in [i["key"] for i in q["auto"] + q["items"]] + [p["key"] for p in h["posted"]], w.deleted)
    check("the alarm rings once", not any("disparu" in x[3] for x in w.log[n:]))
    w.readable = False; T.run(w, h, 30, prepare=False); w.readable = True
    for _ in range(3): T.run(w, h, 24 * 60)
    before = watch(); n = len(before); check("enough videos are watched", n >= 9 and lost() == [str(gone["id"])], before)
    cut[0] = 5
    for _ in range(4): T.run(w, h, 5, prepare=False)
    check("a profile read only in part is no alarm", watch() == before and lost() == [str(gone["id"])], watch())
    pin.append(old[0])
    for _ in range(4): T.run(w, h, 5, prepare=False)
    check("an old video pinned at the top neither", watch() == before, watch())
    cut[0] = 2
    for _ in range(4): T.run(w, h, 5, prepare=False)
    check("only the pinned ones could be read: neither", watch() == before, watch())
    cut[0] = 99; pin.clear(); second = w.videos.pop(-3); aside.save(aside.load() | {"held": None}); n = len(w.log)
    for _ in range(3): T.run(w, h, 5, prepare=False)
    check("another one disappears later: the alarm rings again", bool(aside.load().get("held")) and set(lost()) == {str(gone["id"]), str(second["id"])} and sum("disparu" in x[3] for x in w.log[n:]) == 1, [lost(), w.log[n:]])
    check("the numbers of the app still know the list", appdata.load(appdata.BOT).get("aside", {}).get("total") == aside.counts(cfg, h, pq.load())["total"], appdata.load(appdata.BOT).get("aside"))
    T.run, appdata.read_profile = plain, base

def christmas():
    """A clip you planned for a time that Buffer already has for another one: with three posts a day, then with four."""
    before = cfg["post_times"], cfg["targets"]["tiktok"]["queue_size"]
    for times, size in (before, (["13:00", "16:00", "20:00", "22:00"], 28)):
        cfg["post_times"], cfg["targets"]["tiktok"]["queue_size"] = times, size; one_planned(f"{len(times)} a day: ")
    cfg["post_times"], cfg["targets"]["tiktok"]["queue_size"] = before

def one_planned(name):
    Clock.T = real(2026, 12, 22, 12, 45, tzinfo=timezone.utc); w = W2(); w.deleted = []; h = T.fresh(w); aside.save({"clips": []})
    q, _ = T.run(w, h); old = sorted(q["auto"], key=lambda i: i["ts"])[5]; every = lambda: [i for i in q["auto"] + q["items"] if i["state"] == "ready"]; at = old["at"]; n = len(every())
    plan = [{"at": at, "url": "https://www.tiktok.com/@kk/video/7777", "title": "So jolly", "credit": "kk", "tiktok": True}]
    pq.planned.load, pq.planned.save, fake = (lambda: plan), (lambda p: None), pq.choose
    def choose(cfg, hist, pl, slot, *a, **k):
        e = pq.planned.due(pl, slot); c, _ = fake(cfg, hist, pl, slot); return (dict(c, key="tiktok:7777", title="So jolly", caption="So jolly", uploader="kk", label="planned"), e) if e else (c, None)
    pq.choose = choose; w.rights = "keep"; q, _ = T.run(w, h, 60)
    check(name + "Buffer keeps the other clip: nothing is lost, nothing twice at that time", [i["key"] for i in every() if i["at"] == at] == [old["key"]] and not plan[0].get("done"), [i["key"] for i in every() if i["at"] == at])
    w.rights = "all"; q, _ = T.run(w, h, 60); there = [i for i in every() if i["at"] == at]; moved = [i for i in every() if i["key"] == old["key"]]
    check(name + "the planned clip has its time", [i["key"] for i in there] == ["tiktok:7777"] and plan[0]["done"], there)
    check(name + "the other one gets another time, once", len(moved) == 1 and moved[0]["ts"] != old["ts"] and len(w.deleted) == 1, [moved[0]["at"] if moved else None, w.deleted])
    check(name + "every time of the week still has a clip", len(every()) >= n, [n, len(every())])
    texts = [p["text"] for p in w.posts.values() if p["status"] == "scheduled"]; check(name + "nothing twice in Buffer", len(texts) == len(set(texts)))
    for _ in range(26): q, _ = T.run(w, h, 12 * 60)
    out = [v["title"] for v in w.videos]; check(name + "both went out, once each", sum("So jolly" in t for t in out) == 1 and sum(old["title"] in t for t in out) == 1 and len(out) == len(set(out)), out)
    check(name + "the planned one at its time", any("So jolly" in v["title"] and abs((real.fromisoformat(v["t"]) - real.fromisoformat(at)).total_seconds()) < 300 for v in w.videos), at)
    pq.choose = fake; pq.planned.load = lambda: []

if __name__ == "__main__":
    for f in (picks, hits, given, trouble, places, alarm, christmas):
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]: f()
    print("%d passed, %d failed" % tuple(T.ok)); sys.exit(bool(T.ok[1]))
