"""The mix of the feed: stories told by a voice, scenes, small animations, edits, and a meme from time to time.
usage: mix_test.py [part]... (in a copy of the repo with the data of 30/12/2026, and the kinds of the list: tests/run.sh)"""
import collections, json, os, random, sys, types
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bot import state, phonequeue as pq, pool; REAL_CHOOSE, REAL_CANDIDATES, RULES = pq.choose, pool.candidates, state.load_config()["variety"]
F = types.ModuleType("voice_test"); F.__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voice_test.py")
exec(compile(open(F.__file__).read().split('if __name__ == "__main__"')[0], F.__file__, "exec"), F.__dict__)      # its fake Buffer, TikTok, downloads and pictures
G = F.F; T = F.T; Clock, check, cfg, real, timedelta, timezone = (getattr(T, n) for n in "Clock check cfg real timedelta timezone".split())
from bot import aside, footage, leftout, main, sources, variety
cfg["variety"] = RULES                                      # the real ones, all of them
def no_search(*a): raise AssertionError("the tests never search on TikTok")
sources.list_candidates = no_search; cfg["pool"] = dict(cfg["pool"], min_waiting=0)
START = G.START = real(2026, 12, 30, 18, 30, tzinfo=timezone.utc)
KIND = lambda **k: variety.kind(cfg, k); c = lambda t, who="someone", **k: {"title": t, "description": t, "uploader": who} | k

def words():
    """What a clip is: seen in it, else its creator, else its words, and its hashtags last."""
    tags = " #warhammer40k #warhammer40kmemes #40kmemes #spacemarine"
    check("a story keeps its kind, whatever the hashtags", KIND(**c("Loyalist Emperor's Children?!" + tags, "deadliftsforthedarkgods")) == "lore" and KIND(**c("The story of Angron explained" + tags)) == "lore")
    check("an animation too", KIND(**c("Angrin vs Guilliman" + tags, "king_amonggodz")) == "animation" and KIND(**c("My little animation of a dreadnought" + tags)) == "animation")
    check("hashtags count when nothing else is said", [KIND(**c(t)) for t in ("Moth Mortarion #40kmemes", "For the Emperor #blenderanimation", "Curze #edits", "Curze")] == ["meme", "animation", "edit", "other"])
    check("the words of a joke", [KIND(**c(t)) for t in ("When you finally try it", "Tech priest be like", "A meme dub")] == ["meme"] * 3)
    check("what was seen counts more than all the rest", KIND(**c("A meme" + tags, "dreadanon", kind="lore")) == "lore" and not variety.acted(cfg, c("Dante meets Guilliman #voiceover", kind="edit")) and variety.acted(cfg, c("Dante", kind="voice-over")))
    check("the makers of jokes make jokes, with voices too", KIND(**c("An important call #voiceover", "dreadanon")) == "meme")
    see = lambda t, who="someone", seconds=60, **k: variety.watched(cfg, c(t, who) | k, seconds)
    check("watched: the pictures of a meme", see("Imposter check", joke=0.6) == "meme" and see("Imposter check", joke=0.2) != "meme")
    check("watched: somebody talks from the beginning to the end", see("Astropaths" + tags, speech=58, joke=0.1) == "lore" and see("Astropaths", seconds=40, speech=20) != "lore" and see("Astropaths", seconds=20, speech=19) == "lore")
    check("watched: an edit with a speech stays an edit, a scene stays a scene", see("Sanguinius edit", speech=59) == "edit" and see("Dante meets Guilliman #voiceover", speech=59, joke=0.1) == "voice-over")
    check("watched: its creator is known", see("This is so funny", "holyterrawh", joke=0.9) == "lore" and see("The fall of Cadia", "dreadanon", speech=60) == "meme")
    check("watched: a funny animation counts as a meme, a serious one does not", see("Spooky Squad", "animkeht", joke=0.8) == "meme" == see("A dancing marine #animation", joke=0.5) and see("Angrin vs Guilliman", "king_amonggodz", joke=0.1) == "animation")
    check("watched: a hashtag alone does not make a meme", see("Curze #40kmemes #edit", joke=0.1) == "edit" and see("Curze #40kmemes", joke=0.1) == "other" and see("Curze #40kmemes #animation", joke=0.1) == "animation")
    game = " #dawnofwar #dow #warhammer40k"
    check("the names of the games under every video: allowed to storytellers and animators only", not variety.off_topic(cfg, c("The Lamenters explained" + game, "astartesanonymous")) and not variety.off_topic(cfg, c("Boom" + game, "king_amonggodz")) and variety.off_topic(cfg, c("The Lamenters" + game)))
    check("the topic is what it speaks about, not its hashtags", variety.subject(cfg, c("Angron remembers #sanguinius #blood")) == variety.topic(cfg, "angron") != variety.topic(cfg, "sanguinius"))
    from bot.captions import clean, fallback
    name = lambda text: clean({"platform": "tiktok", "title": text, "description": text})
    check("a title does not speak in the creator's place, nor carries an advert", [name(x) for x in ("Perturabo. I'm slowly continuing to post old animatics #animatic", "Not great at animation but had to give this a shot! #warhammer40k", "Space Hulk in a Nutshell. Check out my affiliate link with Some Shop!", "WE HAVE COME FOR YOU Vocals and Lyrics by Someone", "Salamanders turn!  Give suggestions of what to do next!", "The order of Our Martyred Lady")] == ["Perturabo", "", "Space Hulk in a Nutshell", "WE HAVE COME FOR YOU", "Salamanders turn!", "The order of Our Martyred Lady"])
    check("a story without a title is not called an edit", fallback(c("#guilliman #warhammer40k", kind="lore")).lower().endswith("lore"), fallback(c("#guilliman #warhammer40k", kind="lore")))

def pace():
    """The rules, one by one."""
    p = lambda day, kind, who="x", title="t", **k: {"key": f"{day}{kind}{who}", "title": title, "uploader": who, "kind": kind, "posted_at": f"2027-01-{day:02d}T20:00:00+01:00"} | k
    why = lambda kind, posts, day=10, who="new", rules=cfg, title="something else": variety.check(rules, c(title, who, kind=kind), variety.nearest_last(list(posts), f"2027-01-{day:02d}"), [q for q in posts if q["posted_at"][8:10] == f"{day:02d}"], day=f"2027-01-{day:02d}")
    check("one meme every three days, before and after", [d for d in range(4, 17) if not why("meme", [p(10, "meme")], d)] == [4, 5, 6, 7, 13, 14, 15, 16], [d for d in range(4, 17) if not why("meme", [p(10, "meme")], d)])
    check("the other styles are not concerned", not any(why(k, [p(10, "meme")], 11) for k in ("lore", "animation", "edit", "voice-over", "other")))
    check("two stories a day, not three; one scene; no limit for the unknown", not why("lore", [p(10, "lore", "a")]) and "style 'lore'" in why("lore", [p(10, "lore", "a"), p(10, "lore", "b")]) and "style 'voice-over'" in why("voice-over", [p(10, "voice-over", "a")]) and not why("other", [p(10, "other", "a"), p(10, "other", "b")]))
    check("a storyteller may come back after three days, the others after a week", [bool(why(k, [p(d, k, "same")], 10, "same")) for k, d in (("lore", 6), ("lore", 8), ("edit", 6), ("edit", 2))] == [False, True, True, False], [bool(why(k, [p(d, k, "same")], 10, "same")) for k, d in (("lore", 6), ("lore", 8), ("edit", 6), ("edit", 2))])
    easy = variety.loose(cfg); two = [p(10, "edit", "a"), p(10, "edit", "b")]
    check("a day that nothing fits: one more of a style, a creator sooner", why("edit", two) and not why("edit", two, rules=easy) and not why("edit", [p(5, "edit", "same")], who="same", rules=easy) and why("edit", [p(10, "edit", "same")], who="same", rules=easy))
    check("...but never one more meme", why("meme", [p(9, "meme")], rules=easy) and why("meme", [p(10, "meme")], rules=easy)); check("the rules themselves do not change", not cfg["variety"].get("loose") and cfg["variety"]["creator_cooldown_days"] == 7)
    check("what is missing: a story every day, an animation every two days", [variety.missing(cfg, "2027-01-10", x) for x in ([], [p(10, "lore")], [p(10, "lore"), p(11, "animation")], [p(9, "lore"), p(12, "animation")])] == [["lore", "animation"], ["animation"], [], ["lore", "animation"]])
    # memes that already wait
    now = real(2027, 1, 10, 9, tzinfo=timezone.utc); it = lambda d, h=20, kind="meme", **k: {"key": f"{d}-{h}", "title": "t", "creator": "x", "source": "", "state": "ready", "at": f"2027-01-{d:02d}T{h}:00:00+01:00", "ts": int(real(2027, 1, d, h - 1, tzinfo=timezone.utc).timestamp()), "kind": kind} | k
    many = lambda items, posted=(): sorted(pq.too_many_memes(cfg, {"posted": list(posted)}, {"items": items}, now))
    check("too many memes wait: one every three days stays", many([it(11), it(11, 13), it(12), it(13, 22), it(14, 13), it(15), it(17), it(12, 13, "lore")]) == ["11-20", "12-20", "13-22", "15-20"], many([it(11), it(11, 13), it(12), it(13, 22), it(14, 13), it(15), it(17), it(12, 13, "lore")]))
    check("the one that went out yesterday counts", many([it(11), it(12), it(15)], [p(9, "meme")]) == ["11-20"], many([it(11), it(12), it(15)], [p(9, "meme")]))
    check("one that you planned stays, and one that goes out in two hours", many([it(12, label="planned"), it(11), it(13)]) == ["11-20", "13-20"] and many([it(10, 11), it(12)]) == ["12-20"], (many([it(12, label="planned"), it(11), it(13)]), many([it(10, 11), it(12)])))
    off = dict(cfg, variety=RULES | {"meme_every_days": 0}); check("no rule, nothing leaves", not pq.too_many_memes(off, {"posted": []}, {"items": [it(11), it(11, 13)]}, now) and not variety.check(off, c("z", kind="meme"), [p(9, "meme")], [], day="2027-01-10"))

def memory():
    """What the bot saw in a clip is kept; creators who only show official pictures are left alone."""
    clip = lambda n, who, **k: {"key": f"tiktok:6{n}", "platform": "tiktok", "url": f"https://www.tiktok.com/@{who}/video/6{n}", "title": f"Clip {n} of the 40k universe #warhammer40k", "description": f"Clip {n} of the 40k universe #warhammer40k", "uploader": who, "uploader_handle": who, "duration": 40, "views": 50_000, "source": "", "found": pool.now_iso(), "status": "waiting", "why": ""} | k
    hist = {"posted": [], "rejected": {f"tiktok:6{n}": "film, animation or game footage (80%)" for n in [*range(5), *range(20, 25), *range(40, 44)]}}
    items = [clip(n, "filmmaker") for n in range(8)] + [clip(n, "both") for n in range(20, 27)] + [clip(27, "both", kind="edit")] + [clip(n, "few") for n in range(40, 47)]
    pool.save({"items": {i["key"]: i for i in items}, "updated": pool.now_iso()}); pool.refresh(cfg, hist, search=False); got = pool.load()["items"]; open_ = collections.Counter(i["uploader"] for i in got.values() if i["status"] in ("waiting", "later"))
    check("five clips refused for their pictures, none kept: the others are not downloaded", open_["filmmaker"] == 0 and "images officielles" in got["tiktok:67"]["why"], open_); check("...unless one was good, or for four of them", open_["both"] == 3 and open_["few"] == 3, open_)
    pool.learn("tiktok:625", "lore"); pool.learn("tiktok:699", "meme"); check("what was seen is noted in the reserve, and stays", pool.load()["items"]["tiktok:625"]["kind"] == "lore" and pool.refresh(cfg, hist, search=False)["items"]["tiktok:625"]["kind"] == "lore" and len(pool.load()["items"]) == len(items))
    old, sources.list_candidates, learn_, sources.learn_creators = sources.list_candidates, lambda g: [clip(99, "again"), clip(98, "again")], sources.learn_creators, lambda *a: 0; got = pool.refresh(cfg, hist)["items"]; sources.list_candidates, sources.learn_creators = old, learn_
    check("a clip that left the reserve and is found again is still known", got["tiktok:699"].get("kind") == "meme" and "kind" not in got["tiktok:698"], (got["tiktok:699"], got["tiktok:698"]))
    crowd = [clip(1000 + n, f"teller{n % 8}", kind="lore") for n in range(80)] + [clip(2000 + n, f"voice{n % 9}", title=f"The story of number {n} explained 40k", description="") for n in range(180)] + [clip(3000 + n, f"cutter{n % 30}", title=f"Warhammer 40k edit {n}", description="") for n in range(90)] + [clip(4000 + n, "one", title=f"Warhammer 40k number {n}", description="") for n in range(30)]
    pool.save({"items": {i["key"]: i for i in crowd}, "updated": pool.now_iso()}); g = dict(cfg, pool=dict(cfg["pool"], size=90)); got = [i for i in pool.refresh(g, {"posted": [], "rejected": {"tiktok:61000": "film, animation or game footage (80%)"}}, search=False)["items"].values()]; open_ = [i for i in got if i["status"] in ("waiting", "later")]
    check("a reserve that is too big: those already watched stay, the others keep a mix of styles and creators", collections.Counter("seen" if i.get("kind") else KIND(**i) for i in open_) == {"seen": 79, "lore": 30, "edit": 30, "other": 10}, collections.Counter("seen" if i.get("kind") else KIND(**i) for i in open_)); check("...and what was refused after a look is remembered", [i["key"] for i in got if i["status"] == "rejected"] == ["tiktok:61000"])
    check("the reserve proposes also what does not fit today: the times to fill are days ahead", {i["key"] for i in REAL_CANDIDATES(cfg, hist)} == {k for k, i in pool.load()["items"].items() if i["status"] in ("waiting", "later")})
    score = lambda kind: main.preference_score(cfg, clip(90, "z", kind=kind), random.Random(1)); order = sorted(("meme", "edit", "lore", "voice-over", "animation", "game"), key=score, reverse=True)
    check("in the reserve: stories and animations first, memes last", set(order[:2]) == {"lore", "animation"} and order[2:4] == ["voice-over", "edit"] and order[-1] == "meme", order)
    ranks = [main.preference_score(cfg, clip(90, "z", kind="animation", joke=j), random.Random(1)) for j in (0, 0.1, 0.3)] + [main.preference_score(cfg, clip(90, "z", title="My animation of the 40k universe"), random.Random(1))]
    check("among animations: the serious ones first, already watched before unknown", ranks[0] > ranks[1] > ranks[3] > ranks[2], ranks)
    mine = [c(f"t{n}", f"w{n}", key=f"tiktok:{n}", kind=k, rank=r, views=v, hits=h) for n, (k, r, v, h) in enumerate([("meme", 0, 9e6, 2e6), ("edit", 0, 5e6, 3e5), ("lore", 0, 100, 0), ("animation", 1, 9e6, 0), ("voice-over", 0, 900, 0), ("edit", 0, 9e5, 0)])]
    check("in your list: rank by rank, stories and scenes first, then your biggest hits", [x["title"] for x in aside.in_order(mine, cfg)] == ["t4", "t2", "t0", "t1", "t5", "t3"], [x["title"] for x in aside.in_order(mine, cfg)])
    # a clip watched for the first time
    seen = {"tiktok:690": (0.9, 5), "tiktok:691": (0.05, 40), "tiktok:692": (0.05, 3)}; F.download, sources.download = None, lambda x, w: dict(x, path=x["key"])
    old = main.footage, main.language, main.WORK; main.footage = types.SimpleNamespace(ready=lambda: None, check=lambda g, path, clip=None: clip.update(joke=seen[path][0]) or "", Unavailable=footage.Unavailable); main.language = types.SimpleNamespace(check=lambda g, clip, path=None: clip.update(speech=seen[path][1]) if path else None)
    F.LENGTH.update({k: 40 for k in seen}); new = [clip(90, "n1"), clip(91, "n2"), clip(92, "n3")]; pool.save({"items": {i["key"]: i for i in new}, "updated": pool.now_iso()}); empty = {"posted": [], "rejected": {}}
    got = main.pick_clips(cfg, empty, 1, day="2027-01-10", cands=new, only=lambda x: variety.kind(cfg, x) in ("lore", "other"), in_order=True); kinds = {k: i.get("kind") for k, i in pool.load()["items"].items()}
    check("a story is asked for: the clip that turns out to be a meme waits, the story goes", [g["key"] for g in got] == ["tiktok:691"] and got[0]["kind"] == "lore" and kinds == {"tiktok:690": "meme", "tiktok:691": "lore", "tiktok:692": None} and not empty["rejected"], ([g["key"] for g in got], kinds, empty["rejected"]))
    # somebody else's copy of a video whose creator is left out: known by its pictures, or by a name at the end of its text
    seen.update({f"tiktok:{n}": (0.05, 40) for n in (693, 694, 695)}); F.LENGTH.update({k: 40 for k in seen}); F.PICTURES["tiktok:693"] = "one of theirs"; leftout.FILE.write_text(json.dumps({"who": {"them": {"same": [], "videos": {"1": "".join(F.hashes(["one of theirs"])), "2": 3}}}}))
    sources.download = lambda x, w: dict(x, path=x["key"], names=["another.one", "Lichkean_VO"] if x["key"] == "tiktok:694" else ["another.one"]); new = [clip(n, f"n{n}") for n in (93, 94, 95)]; pool.save({"items": {i["key"]: i for i in new}, "updated": pool.now_iso()})
    got = main.pick_clips(cfg, empty, 1, day="2027-01-10", cands=new, in_order=True); check("a copy by somebody else is refused, for good; the next one goes", [g["key"] for g in got] == ["tiktok:695"] and empty["rejected"] == {"tiktok:693": "creator left out", "tiktok:694": "creator left out"}, ([g["key"] for g in got], empty["rejected"]))
    main.footage, main.language, main.WORK = old; sources.download = REAL_DOWNLOAD; leftout.FILE.unlink()

REAL_DOWNLOAD = sources.download
def life(days, meanwhile=None):
    """The queue and Buffer of 30/12, your list and the reserve, with the real rules; only the videos are false."""
    F.LENGTH.clear(); F.PICTURES.clear(); F.DEAD.clear(); F.CHECKED[0], F.BROKEN[0] = True, 0; aside.FILE.write_text(LIST); w, hist, had = G.begin(START); w.gone = []; rng = random.Random(4); reserve = [dict(i) for i in RESERVE]
    def fake_add(g, q, rel, clip, slot):
        title, caption = main.build_caption(cfg, clip, "tiktok"); n = int("".join(filter(str.isdigit, clip["key"]))[-9:]) + 10**9
        i = F.real_add(g, q, rel, clip | {"n": n, "title": title}, slot); i.update(id="t" + clip["key"].split(":")[1], caption=f"{caption}\n{n}", kind=variety.kind(cfg, clip), hashes=clip["hashes"], label=clip.get("label"), tags=(clip.get("description") or "")[:200]); return i
    def candidates(*a):                                     # each day the search brings a few new ones
        d = (Clock.T - START).days
        while len(BROUGHT) <= d:
            for k, st in enumerate(rng.choices(["lore", "edit", "animation", "voice-over", "meme", "other"], [3, 3, 2, 1, 4, 1], k=rng.randrange(2, 7))):
                n = f"9{len(BROUGHT):03d}{k}"; reserve.append({"key": f"tiktok:{n}", "platform": "tiktok", "url": f"https://www.tiktok.com/@new{rng.randrange(60)}/video/{n}", "title": f"Found on day {len(BROUGHT)}, number {k}", "description": "#warhammer40k", "uploader": f"new{rng.randrange(60)}", "uploader_handle": "", "duration": 40, "views": rng.randrange(1000, 90_000), "kind": st, "score": 1})
            BROUGHT.append(d)
        return [dict(i) for i in reserve]
    BROUGHT = []; pq.choose, pq.add, pool.candidates, pool.learn, pool.load = REAL_CHOOSE, fake_add, candidates, (lambda *a: None), lambda: {"items": {i["key"]: dict(i, status="later") for i in reserve}}
    T.run(w, hist, 3); first = json.loads(pq.QUEUE.read_text()); worst = G.live(w, hist, days) if days else 0
    return w, hist, had, first, worst

every = lambda q: sorted((i for i in q["items"] + q["auto"] if i["state"] == "ready"), key=lambda i: i["ts"]); day = lambda x: x[:10]
def apart(dates): d = sorted(real.fromisoformat(x[:10]).date() for x in dates); return min(((b - a).days for a, b in zip(d, d[1:])), default=99)

def first():
    """The first run: the memes that are too many leave the queue and Buffer, their times get other clips."""
    listed = {x["key"]: x.get("kind") for x in json.loads(LIST)["clips"]}; before = [dict(i, kind=listed.get(i["key"]) or variety.kind(cfg, {"title": i["title"], "description": i.get("tags", ""), "uploader": i["creator"]})) for i in every(json.loads(T.QUEUE)) if i["ts"] > START.timestamp()]
    w, hist, had, q, _ = life(0); now = every(q); memes = [i for i in before if i["kind"] == "meme"]; left = [i for i in memes if i["key"] not in {x["key"] for x in now}]; out = [p["posted_at"] for p in hist["posted"][-60:] if variety.kind(cfg, p) == "meme"]
    print(f"    {len(memes)} memes among {len(before)} clips that waited, {len(left)} left; Buffer gave {len(w.gone)} back")
    check("the memes left are three days apart, also from those that went out", apart([i["at"] for i in now if i["kind"] == "meme"] + [max(out)]) >= 3, [i["at"][5:16] for i in now if i["kind"] == "meme"] + [max(out)])
    check("those that left were many, and one still goes out within four days", len(left) >= 7 and any(i["ts"] < START.timestamp() + 4 * 86400 for i in now if i["kind"] == "meme"), (len(memes), len(left)))
    check("they leave Buffer too, and nothing else does", len(w.gone) == sum(bool(i.get("auto")) or "buffer" in i for i in left) > 0 and {w.posts[g]["text"] for g in w.gone} == {i["caption"] for i in left if i.get("buffer")}, (w.gone, [i["title"] for i in left if i.get("buffer")]))
    check("none is lost: they wait in your list", all(aside.states(hist, q)[i["key"]] == "left" for i in left if i["key"] in listed), [i["title"] for i in left if i["key"] not in listed])
    at = {i["at"][:16]: i for i in now}; check("their times have other clips, ten days are ready", all(day(i["at"]) and i["at"][:16] in at for i in left) and len(now) == 40 and len({i["key"] for i in now}) == 40, len(now))
    check("Buffer has the next ones (one place stays free there)", len(q["auto"]) == 9 and [i["key"] for i in now[:9]] == [i["key"] for i in sorted(q["auto"], key=lambda i: i["ts"])], [i["at"][5:16] for i in q["auto"]])
    check("the clips that stay keep their times", all(at.get(i["at"][:16], {}).get("key") == i["key"] for i in before if i["kind"] in ("lore", "animation") and i["key"] not in {x["key"] for x in left}), [i["title"] for i in before if i["kind"] in ("lore", "animation") and at.get(i["at"][:16], {}).get("key") != i["key"]])
    for i in now: print("   ", i["at"][5:16].replace("T", " "), f"{i['kind']:11}{i['creator'][:20]:21}{i['title'][:60]}")

def weeks():
    """Twelve days of life."""
    w, hist, had, q, worst = life(12); G.result("12 days", w, hist, worst, since=START); done = [p for p in hist["posted"] if real.fromisoformat(p["posted_at"]) > START]
    days = collections.defaultdict(list); [days[day(p["posted_at"])].append(p) for p in done]; full = [d for d, l in days.items() if len(l) == 4]; count = collections.Counter(p["kind"] for p in done); print("   ", len(done), "videos:", dict(count))
    memes = [p["posted_at"] for p in hist["posted"][-90:] if variety.kind(cfg, p) == "meme"]; check("memes: three days apart at least, and there are still some", apart(memes[-5:]) >= 3 and 3 <= count["meme"] <= 5, memes[-6:])
    check("a story almost every day", sum(any(p["kind"] == "lore" for p in days[d]) for d in full) >= len(full) - 1, [d for d in full if not any(p["kind"] == "lore" for p in days[d])])
    check("an animation every two or three days", count["animation"] >= len(full) // 3, count["animation"]); check("a scene with voices every two or three days", count["voice-over"] >= len(full) // 3, count["voice-over"])
    check("a day is never made of one style", all(n <= 2 for d in full for st, n in collections.Counter(p["kind"] for p in days[d]).items() if st != "other"), {d: [p["kind"] for p in l] for d, l in days.items()})
    who = collections.defaultdict(list); [who[variety.creator(p["uploader"])].append(p["posted_at"]) for p in hist["posted"][-90:] if p.get("uploader") and p["posted_at"] > "2026-12-27"]
    check("the same creator: three days apart at least", all(apart(x) >= 3 for x in who.values()), {k: x for k, x in who.items() if apart(x) < 3})

LIST, RESERVE = aside.FILE.read_text(), [i for i in pool.load()["items"].values() if i.get("status") in ("waiting", "later")]
if __name__ == "__main__":
    for f in (words, pace, first, weeks, memory):
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]: f()
    print("%d passed, %d failed" % tuple(T.ok)); sys.exit(bool(T.ok[1]))
