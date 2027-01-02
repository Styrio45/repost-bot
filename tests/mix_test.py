"""The mix of the feed: scenes of the novels, stories told by a voice, small animations, edits, a meme from time to time, never
a meme told by voices; and how it follows the statistics.
usage: mix_test.py [part]... (in a copy of the repo with the data of 31/12/2026, sorted by ear: tests/run.sh)"""
import collections, json, os, random, sys, types
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bot import state, phonequeue as pq, pool; REAL_CHOOSE, REAL_CANDIDATES, RULES = pq.choose, pool.candidates, state.load_config()["variety"]
F = types.ModuleType("voice_test"); F.__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "voice_test.py")
exec(compile(open(F.__file__).read().split('if __name__ == "__main__"')[0], F.__file__, "exec"), F.__dict__)      # its fake Buffer, TikTok, downloads and pictures
G = F.F; T = F.T; Clock, check, cfg, real, timedelta, timezone = (getattr(T, n) for n in "Clock check cfg real timedelta timezone".split())
from bot import aside, footage, leftout, main, sources, trends, variety
cfg["variety"] = RULES                                      # the real ones, all of them
def no_search(*a): raise AssertionError("the tests never search on TikTok")
sources.list_candidates = no_search; cfg["pool"] = dict(cfg["pool"], min_waiting=0)
START = G.START = real(2026, 12, 31, 6, 50, tzinfo=timezone.utc)
KIND = lambda **k: variety.kind(cfg, k); c = lambda t, who="someone", **k: {"title": t, "description": t, "uploader": who} | k

def words():
    """What a clip is: seen in it, else its creator, else its words, and its hashtags last."""
    tags = " #warhammer40k #warhammer40kmemes #40kmemes #spacemarine"
    check("a story keeps its kind, whatever the hashtags", KIND(**c("Loyalist Emperor's Children?!" + tags, "deadliftsforthedarkgods")) == "lore" and KIND(**c("The story of Angron explained" + tags)) == "lore")
    check("an animation too", KIND(**c("Angrin vs Guilliman" + tags, "king_amonggodz")) == "animation" and KIND(**c("My little animation of a dreadnought" + tags)) == "animation")
    check("hashtags count when nothing else is said", [KIND(**c(t)) for t in ("Moth Mortarion #40kmemes", "For the Emperor #blenderanimation", "Curze #edits", "Curze")] == ["meme", "animation", "edit", "other"])
    check("the words of a joke", [KIND(**c(t)) for t in ("When you finally try it", "Tech priest be like")] == ["meme"] * 2)
    told = [c("A meme dub"), c("Sanguinius Meets His Sons | A Warhammer 40k Comic Dub"), c("An important call #voiceover", "dreadanon"), c("Night Lords comic. Voiced by me"), c("Tech priest be like #voiceover"), c("The oath #40kcomicdub"), c("Heretical Book - (Warhammer 40k: Webcomic Dub)", "cptcutlass")]
    read = [c("Papa Nurgle on life - A 40k Dramatic Reading #comicdub", "rufusjuice"), c("Dante Meets Guilliman | Warhammer Voice Over"), c('Angron and Lorgar, from "Betrayer" #voiceacting'), c("Erebus recounts his youth #meme", "rufusjuice"), c("Gaius' Fury: Monologue. Voice acting by me", "cptcutlass")]
    check("a meme or a comic told by voices is a kind of its own, a text of the novels is not", [KIND(**x) for x in told + read] == ["dub"] * len(told) + ["voice-over"] * len(read), [KIND(**x) for x in told + read])
    check("...it never goes out, whatever the day", all(variety.refused(cfg, x) and "never" in variety.check(cfg, x, [], []) and "never" in variety.check(variety.loose(cfg), x, [], []) for x in told) and not any(variety.refused(cfg, x) for x in read) and not any(variety.check(cfg, x, [], []) for x in read))
    free = cfg | {"variety": RULES | {"never": []}}; check("...unless you change your mind (never: [])", not any(variety.refused(free, x) or variety.check(free, x, [], []) for x in told))
    check("what was seen counts more than all the rest", KIND(**c("A meme" + tags, "dreadanon", kind="lore")) == "lore" and not variety.acted(cfg, c("Dante meets Guilliman #voiceover", kind="edit")) and variety.acted(cfg, c("Dante", kind="voice-over")))
    check("the makers of jokes make jokes", KIND(**c("Blue = Heresy", "lordbepismaximus")) == "meme")
    see = lambda t, who="someone", seconds=60, **k: variety.watched(cfg, c(t, who) | k, seconds)
    check("watched: the pictures of a meme; somebody speaks in it: told by a voice", see("Imposter check", joke=0.6) == "meme" and see("Imposter check", joke=0.2) != "meme" and see("Imposter check", joke=0.6, speech=30) == "dub" == see("Imposter check #voiceover", joke=0.6) and see("Imposter check", joke=0.6, speech=20) == "meme")
    check("watched: ...but not a text of the novels, nor a storyteller", see('Erebus recounts his youth from "Child of Chaos" #voiceover', joke=0.4, speech=59, scene=0.8) == "voice-over" and see("This is so funny", "holyterrawh", joke=0.9, speech=59) == "lore")
    check("watched: somebody talks from the beginning to the end", see("Astropaths" + tags, speech=58, joke=0.1) == "lore" and see("Astropaths", seconds=40, speech=20) != "lore" and see("Astropaths", seconds=20, speech=19) == "lore")
    check("watched: ...and reads a scene of the novels, or explains", see("Astropaths", speech=58, scene=0.5) == "voice-over" and see("Astropaths", speech=58, scene=0.3) == "lore" and see("Astropaths", speech=30, scene=0.9) != "voice-over" and see("Fulgrim VS Ferrus", "deadliftsforthedarkgods", speech=59, scene=0.6) == "voice-over" and see("Fulgrim VS Ferrus", "deadliftsforthedarkgods", speech=59, scene=0.2) == "lore")
    check("watched: an edit with a speech stays an edit, a scene stays a scene", see("Sanguinius edit", speech=59) == "edit" == see("Sanguinius edit", speech=59, scene=0.5) and see("Sanguinius edit", speech=59, scene=0.7) == "voice-over" and see("Dante meets Guilliman #voiceover", speech=59, joke=0.1) == "voice-over")
    check("watched: its creator is known", see("This is so funny", "holyterrawh", joke=0.9) == "lore" and see("The fall of Cadia", "dreadanon", speech=60) == "dub")
    check("watched: a funny animation counts as a meme, a serious one does not", see("Spooky Squad", "animkeht", joke=0.8) == "meme" == see("A dancing marine #animation", joke=0.5) and see("Angrin vs Guilliman", "king_amonggodz", joke=0.1) == "animation")
    check("watched: a hashtag alone does not make a meme", see("Curze #40kmemes #edit", joke=0.1) == "edit" and see("Curze #40kmemes", joke=0.1) == "other" and see("Curze #40kmemes #animation", joke=0.1) == "animation")
    game = " #dawnofwar #dow #warhammer40k"
    check("the names of the games under every video: allowed to storytellers and animators only", not variety.off_topic(cfg, c("The Lamenters explained" + game, "astartesanonymous")) and not variety.off_topic(cfg, c("Boom" + game, "king_amonggodz")) and variety.off_topic(cfg, c("The Lamenters" + game)))
    check("the topic is what it speaks about, not its hashtags", variety.subject(cfg, c("Angron remembers #sanguinius #blood")) == variety.topic(cfg, "angron") != variety.topic(cfg, "sanguinius"))
    from bot.captions import clean, fallback
    name = lambda text: clean({"platform": "tiktok", "title": text, "description": text})
    check("a title does not speak in the creator's place, nor carries an advert", [name(x) for x in ("Perturabo. I'm slowly continuing to post old animatics #animatic", "Not great at animation but had to give this a shot! #warhammer40k", "Space Hulk in a Nutshell. Check out my affiliate link with Some Shop!", "WE HAVE COME FOR YOU Vocals and Lyrics by Someone", "Salamanders turn!  Give suggestions of what to do next!", "The order of Our Martyred Lady")] == ["Perturabo", "", "Space Hulk in a Nutshell", "WE HAVE COME FOR YOU", "Salamanders turn!", "The order of Our Martyred Lady"])
    check("a story without a title is not called an edit", fallback(c("#guilliman #warhammer40k", kind="lore")).lower().endswith("lore"), fallback(c("#guilliman #warhammer40k", kind="lore")))

def ears():
    """What a voice says: a scene, a lesson, or nothing. (Sentences made up for this test.)"""
    from bot import ears, language
    scene_ = '"You have come to die here, brother," said the captain. He did not move. His eyes were cold, and his hand was on the sword. "I have come to hold this wall," I said. "My father would have done the same!" The last of our men were dead. Nothing was left but the two of us, and the night. "Then stand," he said.'
    lesson = "So in Warhammer 40k space marines are genetically modified super soldiers, and most of them also belong to a chapter. During the crusade the legions were much bigger. This is because the emperor began to understand that a single person could have too much power, so they were split into chapters after the heresy."
    a, b = ears.scene(scene_), ears.scene(lesson); check("a dialogue is a scene, an explanation is not", a > 0.6 and b < 0.2, (round(a, 2), round(b, 2))); check("nothing said, or almost: no scene", ears.scene("") == ears.scene("For the Emperor!") == 0.0); check("the same words, the same answer", ears.scene(scene_.replace("'", "’").upper()) == a)
    old, language.audio_language = language.audio_language, lambda p: ("en", 0.99, 55.4, scene_); x = c("A dark night in the hive #warhammer40k"); why = language.check(cfg, x, "x.mp4"); check("what is heard is noted with the seconds of speech", not why and x["speech"] == 55 and x["scene"] == round(a, 2), x)
    language.audio_language = lambda p: ("fr", 0.99, 55.4, scene_); x = c("A dark night in the hive #warhammer40k"); why = language.check(cfg, x, "x.mp4"); check("another language: refused as before", "fr" in str(why) and x["scene"] == 0, (why, x)); language.audio_language = lambda p: (None, 0.0, 1.0, ""); x = c("Edit"); check("music only: fine, no scene", language.check(cfg, x, "x.mp4") is None and x["scene"] == 0 and x["speech"] == 1); language.audio_language = old

def pace():
    """The rules, one by one."""
    p = lambda day, kind, who="x", title="t", **k: {"key": f"{day}{kind}{who}", "title": title, "uploader": who, "kind": kind, "posted_at": f"2027-01-{day:02d}T20:00:00+01:00"} | k
    why = lambda kind, posts, day=10, who="new", rules=cfg, title="something else": variety.check(rules, c(title, who, kind=kind), variety.nearest_last(list(posts), f"2027-01-{day:02d}"), [q for q in posts if q["posted_at"][8:10] == f"{day:02d}"], day=f"2027-01-{day:02d}")
    check("one meme every three days, before and after", [d for d in range(4, 17) if not why("meme", [p(10, "meme")], d)] == [4, 5, 6, 7, 13, 14, 15, 16], [d for d in range(4, 17) if not why("meme", [p(10, "meme")], d)])
    check("the other styles are not concerned", not any(why(k, [p(10, "meme")], 11) for k in ("lore", "animation", "edit", "voice-over", "other")))
    check("two stories or two edits a day, not three; no limit for the unknown", all(not why(k, [p(10, k, "a")]) and f"style '{k}'" in why(k, [p(10, k, "a"), p(10, k, "b")]) for k in ("lore", "animation", "edit")) and not why("other", [p(10, "other", "a"), p(10, "other", "b")]))
    three = [p(10, "voice-over", x) for x in "abc"]; check("three scenes of the novels a day at most: a day is never made of them alone", not why("voice-over", three[:2]) and "style 'voice-over'" in why("voice-over", three))
    check("a storyteller may come back after three days, the others after a week", [bool(why(k, [p(d, k, "same")], 10, "same")) for k, d in (("lore", 6), ("voice-over", 6), ("lore", 8), ("voice-over", 8), ("edit", 6), ("edit", 2))] == [False, False, True, True, True, False])
    easy = variety.loose(cfg); two = [p(10, "edit", "a"), p(10, "edit", "b")]
    check("a day that nothing fits: one more of a style, a creator sooner", why("edit", two) and not why("edit", two, rules=easy) and not why("edit", [p(5, "edit", "same")], who="same", rules=easy) and why("edit", [p(10, "edit", "same")], who="same", rules=easy))
    check("...but never one more meme", why("meme", [p(9, "meme")], rules=easy) and why("meme", [p(10, "meme")], rules=easy)); check("the rules themselves do not change", not cfg["variety"].get("loose") and cfg["variety"]["creator_cooldown_days"] == 7)
    # long videos
    long_ = lambda sec, posts, day=10: variety.check(cfg, c("a long one", "new", kind="voice-over", duration=sec), list(posts), [q for q in posts if q["posted_at"][8:10] == f"{day:02d}"], day=f"2027-01-{day:02d}"); there = [p(10, "voice-over", "a", duration=413)]
    check("one long video a day, like the example; the short ones and the day after: no limit", "long video" in long_(300, there) and not long_(240, there) and not long_(300, there, 11) and not long_(300, [p(10, "voice-over", "a", duration=200), p(10, "lore", "b")]), (long_(300, there), long_(240, there)))
    sec = lambda kind, rules=cfg: variety.longest(rules, c("t", kind=kind)); check("a scene may last ten minutes, the others three", sec("voice-over") == 595 and sec("edit") == sec("lore") == 180 and cfg["max_duration_sec"] == 180, (sec("voice-over"), sec("edit")))
    less = variety.learned(cfg, {"longest": 300}); check("TikTok has refused a long one: what it said counts from then on", sec("voice-over", less) == 300 and sec("edit", less) == 180 and variety.learned(cfg, {}) is cfg and "longest" not in cfg, sec("voice-over", less))
    # the numbers of the week: 14 scenes, 3 stories, 4 animations, 4 edits, 2 memes, 1 other
    week = {"voice-over": 14, "lore": 3, "animation": 4, "edit": 4, "meme": 2, "other": 1}; check("the usual numbers of the week", variety.week(cfg) == week, variety.week(cfg)); full = [p(7 + n % 7, k, f"w{n}") for n, k in enumerate(k for k, n in week.items() for _ in range(n))]
    lacks = lambda posts, rules=cfg: variety.wanted(rules, "2027-01-10", posts); check("nothing yet: the scenes first, then the others", lacks([])[0] == "voice-over" and set(lacks([])) == set(week), lacks([]))
    check("a week as it should be: nothing is missing, except for the next one", all(abs(n) < 0.01 for n in variety.needs(cfg, "2027-01-10", full).values()), variety.needs(cfg, "2027-01-10", full))
    without = lambda kind, n: [x for x in full if x["kind"] != kind] + [x for x in full if x["kind"] == kind][n:]; check("what is most missing comes first", [lacks(without(k, 2))[0] for k in ("lore", "animation", "edit", "voice-over", "meme")] == ["lore", "animation", "edit", "voice-over", "meme"], [lacks(without(k, 2)) for k in ("lore", "animation", "edit", "voice-over", "meme")])
    check("only the days around count, and a game is an other", lacks([p(20, "voice-over", f"x{n}") for n in range(9)]) == lacks([]) and "other" not in lacks([p(10, "game", "g")]), lacks([p(10, "game", "g")]))
    few = cfg | {"variety": RULES | {"week": {"voice-over": 9, "lore": 6, "animation": 4, "edit": 6, "meme": 2, "other": 1}}}; much = cfg | {"variety": RULES | {"week": {"voice-over": 18, "lore": 2, "animation": 2, "edit": 4, "meme": 1, "other": 1}}}; jokes = cfg | {"variety": RULES | {"week": {"voice-over": 4, "lore": 6, "animation": 4, "edit": 6, "meme": 7, "other": 1}}}
    check("your statistics want more scenes: still three a day at most; fewer: two; more memes: up to one a day", variety.per_day(much, "voice-over") == variety.per_day(cfg, "voice-over") == 3 and variety.per_day(few, "voice-over") == 2 and variety.per_day(jokes, "meme") == 2 and variety.meme_days(jokes) == 1 and variety.meme_days(cfg) == 3 and not why("meme", [p(9, "meme")], rules=jokes) and why("meme", [p(10, "meme")] * 2, rules=jokes), (variety.per_day(jokes, "meme"), variety.meme_days(jokes)))
    # clips that already wait, and that are too many of their kind
    now = real(2027, 1, 6, 9, tzinfo=timezone.utc); it = lambda n, kind, day=None, **k: (lambda t: {"key": f"{t.day}-{t.hour}", "title": f"t{n}", "creator": f"m{n}", "source": "", "state": "ready", "at": t.isoformat(), "ts": int(t.timestamp()), "kind": kind} | k)(real(2027, 1, day or 7 + n // 4, (12, 15, 19, 21)[n % 4], tzinfo=timezone.utc))
    def out(kinds, rules=cfg, at=now, **k):                 # one exchange after the other, until the mix is right
        q, got = [it(n, x, **k) for n, x in enumerate(kinds)], []
        while len(got) < 60 and (one := pq.surplus(rules, {"posted": []}, {"items": q}, [], at))[0]: got.append((one[0]["kind"], one[1][0], one[0]["key"])); one[0].update(kind=one[1][0])
        return got
    mixed = [k for _, k in sorted(((n + 0.5) / week[k], k) for k in week for n in range(week[k]))]
    check("the mix that waits is right: nothing moves", out(mixed) == [], out(mixed))
    lots = ["lore" if k in ("voice-over", "animation") else k for k in mixed]; got = out(lots); check("too many stories, no scene: they leave their times to what is missing, one by one, then it is over", 14 <= len(got) <= 20 and sum(a != "lore" for a, _, _ in got) <= 1 and {b for _, b, _ in got} == {"voice-over", "animation"} and got[0][1] == "voice-over", got)
    check("the next ones that go out leave first", int(got[0][2].split("-")[0]) <= 9, got[0]); check("two weeks of the usual mix, then all of one kind: it ends as well", all(len(out(x)) <= 40 for x in (mixed + mixed, ["meme"] * 28, ["edit"] * 40)), [len(out(x)) for x in (mixed + mixed, ["meme"] * 28, ["edit"] * 40)])
    check("Buffer has it, you planned it, or it goes out within two hours: it stays", out(lots, auto=True) == out(lots, label="planned") == [] and "7-12" not in [k for _, _, k in out(lots, at=real(2027, 1, 7, 11, tzinfo=timezone.utc))])
    off = dict(cfg, variety=RULES | {"per_week": {}}); check("no numbers, no rule: nothing leaves", out(lots, off) == [] and not variety.check(off, c("z", kind="meme"), [p(9, "meme")], [], day="2027-01-10") and variety.wanted(off, "2027-01-10", []) == [])

def memory():
    """What the bot saw in a clip is kept; creators who only show official pictures are left alone."""
    clip = lambda n, who, **k: {"key": f"tiktok:6{n}", "platform": "tiktok", "url": f"https://www.tiktok.com/@{who}/video/6{n}", "title": f"Clip {n} of the 40k universe #warhammer40k", "description": f"Clip {n} of the 40k universe #warhammer40k", "uploader": who, "uploader_handle": who, "duration": 40, "views": 50_000, "source": "", "found": pool.now_iso(), "status": "waiting", "why": ""} | k
    hist = {"posted": [], "rejected": {f"tiktok:6{n}": "film, animation or game footage (80%)" for n in [*range(5), *range(20, 25), *range(40, 44)]}}
    items = [clip(n, "filmmaker") for n in range(8)] + [clip(n, "both") for n in range(20, 27)] + [clip(27, "both", kind="edit")] + [clip(n, "few") for n in range(40, 47)]
    pool.save({"items": {i["key"]: i for i in items}, "updated": pool.now_iso()}); pool.refresh(cfg, hist, search=False); got = pool.load()["items"]; open_ = collections.Counter(i["uploader"] for i in got.values() if i["status"] in ("waiting", "later"))
    check("five clips refused for their pictures, none kept: the others are not downloaded", open_["filmmaker"] == 0 and "images officielles" in got["tiktok:67"]["why"], open_); check("...unless one was good, or for four of them", open_["both"] == 3 and open_["few"] == 3, open_)
    pool.learn("tiktok:625", "lore"); pool.learn("tiktok:699", "meme"); check("what was seen is noted in the reserve, and stays", pool.load()["items"]["tiktok:625"]["kind"] == "lore" and pool.refresh(cfg, hist, search=False)["items"]["tiktok:625"]["kind"] == "lore" and len(pool.load()["items"]) == len(items))
    old, sources.list_candidates, learn_, sources.learn_creators = sources.list_candidates, lambda *a: [clip(99, "again"), clip(98, "again")], sources.learn_creators, lambda *a: 0; got = pool.refresh(cfg, hist)["items"]; sources.list_candidates, sources.learn_creators = old, learn_
    check("a clip that left the reserve and is found again is still known", got["tiktok:699"].get("kind") == "meme" and "kind" not in got["tiktok:698"], (got["tiktok:699"], got["tiktok:698"]))
    crowd = [clip(1000 + n, f"teller{n % 8}", kind="lore") for n in range(80)] + [clip(2000 + n, f"voice{n % 9}", title=f"The story of number {n} explained 40k", description="") for n in range(180)] + [clip(3000 + n, f"cutter{n % 30}", title=f"Warhammer 40k edit {n}", description="") for n in range(90)] + [clip(4000 + n, "one", title=f"Warhammer 40k number {n}", description="") for n in range(30)]
    pool.save({"items": {i["key"]: i for i in crowd}, "updated": pool.now_iso()}); g = dict(cfg, pool=dict(cfg["pool"], size=90)); got = [i for i in pool.refresh(g, {"posted": [], "rejected": {"tiktok:61000": "film, animation or game footage (80%)"}}, search=False)["items"].values()]; open_ = [i for i in got if i["status"] in ("waiting", "later")]
    check("a reserve that is too big: those already watched stay, the others keep a mix of styles and creators", collections.Counter("seen" if i.get("kind") else KIND(**i) for i in open_) == {"seen": 79, "lore": 30, "edit": 30, "other": 10}, collections.Counter("seen" if i.get("kind") else KIND(**i) for i in open_)); check("...and what was refused after a look is remembered", [i["key"] for i in got if i["status"] == "rejected"] == ["tiktok:61000"])
    check("the reserve proposes also what does not fit today: the times to fill are days ahead", {i["key"] for i in REAL_CANDIDATES(cfg, hist)} == {k for k, i in pool.load()["items"].items() if i["status"] in ("waiting", "later")})
    score = lambda kind: main.preference_score(cfg, clip(90, "z", kind=kind), random.Random(1)); order = sorted(("meme", "edit", "lore", "voice-over", "animation", "game"), key=score, reverse=True)
    check("in the reserve: scenes and stories first, memes last", order[:4] == ["voice-over", "lore", "animation", "edit"] and order[-1] == "meme", order)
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
def life(days, gain=None, meanwhile=None):
    """The queue and Buffer of 31/12, your list and the reserve, with the real rules; only the videos are false.
    gain(kind, day): how much more of them people see than of the others."""
    F.LENGTH.clear(); F.PICTURES.clear(); F.DEAD.clear(); F.CHECKED[0], F.BROKEN[0] = True, 0; aside.FILE.write_text(LIST); w, hist, had = G.begin(START); w.gone = []; rng = random.Random(4); reserve, what = [dict(i) for i in RESERVE], {}
    def fake_add(g, q, rel, clip, slot):
        title, caption = main.build_caption(cfg, clip, "tiktok"); n = int("".join(filter(str.isdigit, clip["key"]))[-9:]) + 10**9
        i = F.real_add(g, q, rel, clip | {"n": n, "title": title}, slot); i.update(id="t" + clip["key"].split(":")[1], caption=f"{caption}\n{n}", kind=variety.kind(cfg, clip), hashes=clip["hashes"], label=clip.get("label"), tags=(clip.get("description") or "")[:200]); what[i["caption"]] = i["kind"]; return i
    def candidates(*a):                                     # each day the search brings a few new ones
        d = (Clock.T - START).days
        while len(BROUGHT) <= d:
            for k, st in enumerate(rng.choices(["lore", "edit", "animation", "voice-over", "meme", "other", "dub"], [3, 3, 2, 3, 2, 1, 3], k=rng.randrange(4, 9))):
                n = f"9{len(BROUGHT):03d}{k}"; reserve.append({"key": f"tiktok:{n}", "platform": "tiktok", "url": f"https://www.tiktok.com/@new{rng.randrange(60)}/video/{n}", "title": f"Found on day {len(BROUGHT)}, number {k}", "description": "#warhammer40k", "uploader": f"new{rng.randrange(60)}", "uploader_handle": "", "duration": 40, "views": rng.randrange(6000, 90_000), "kind": st, "score": 1})
            BROUGHT.append(d)
        return [dict(i) for i in reserve]
    profile = w.profile
    def numbers(*a):                                        # the views of each video, by its kind
        got = profile()
        for v in got["videos"]:
            t = real.fromisoformat(v["t"]); x = 300 * (gain(what[v["title"]], (t - START) / timedelta(days=1)) if gain and v["title"] in what else 1) * 2 ** random.Random(v["id"]).gauss(0, 0.5); v.update(views=round(x), likes=round(x / 20), saves=round(x / 90))
        return got
    T.appdata.read_profile = numbers
    BROUGHT = []; pq.choose, pq.add, pool.candidates, pool.learn, pool.load = REAL_CHOOSE, fake_add, candidates, (lambda *a: None), lambda: {"items": {i["key"]: dict(i, status="later") for i in reserve}, "kinds": KINDS}
    for i in every(json.loads(pq.QUEUE.read_text())): what[i["caption"]] = SORTED.get(i["key"]) or i.get("kind")
    T.run(w, hist, 3); first = json.loads(pq.QUEUE.read_text()); worst = 0
    if days: worst = G.live(w, hist, days)
    return w, hist, had, first, worst

every = lambda q: sorted((i for i in q["items"] + q["auto"] if i["state"] == "ready"), key=lambda i: i["ts"]); day = lambda x: x[:10]
def apart(dates): d = sorted(real.fromisoformat(x[:10]).date() for x in dates); return min(((b - a).days for a, b in zip(d, d[1:])), default=99)

def first():
    """The first run: the memes told by voices leave the queue and Buffer, their times get other clips; a few clips of a kind that is there too often leave theirs."""
    listed = {x["key"] for x in json.loads(LIST)["clips"]}; before = [dict(i, kind=SORTED.get(i["key"]) or i.get("kind")) for i in every(json.loads(T.QUEUE)) if i["ts"] > START.timestamp()]
    w, hist, had, q, _ = life(0); now = every(q); told = [i for i in before if i["kind"] == "dub"]; keys = {i["key"] for i in now}; gone = [i for i in before if i["key"] not in keys and i not in told]
    print(f"    {len(told)} told memes among {len(before)} clips that waited; Buffer gave {len(w.gone)} back; {len(gone)} others left for the mix")
    check("the memes told by voices all leave the queue", len(told) >= 6 and not {i["key"] for i in told} & keys and not any(i["kind"] == "dub" for i in now), [i["title"] for i in now if i["kind"] == "dub"])
    check("they leave Buffer too, and nothing else does", len(w.gone) == sum("buffer" in i for i in told) > 0 and {w.posts[g]["text"] for g in w.gone} == {i["caption"] for i in told if i.get("buffer")}, (w.gone, [i["title"] for i in told if i.get("buffer")]))
    st = aside.states(cfg, hist, q); check("none is lost: they stay in your list, apart", all(st[i["key"]] == "apart" for i in told if i["key"] in listed) and sum(s == "apart" for s in st.values()) == aside.counts(cfg, hist, q)["apart"] >= 230, aside.counts(cfg, hist, q))
    at = {i["at"][:16]: i for i in now}; check("their times have other clips, ten days are ready", all(i["at"][:16] in at for i in told if i["ts"] < START.timestamp() + 9 * 86400) and 36 <= len(now) <= 44 and len(keys) == len(now), len(now))
    check("Buffer has the next ones (one place stays free there)", len(q["auto"]) == 9 and [i["key"] for i in now[:9]] == [i["key"] for i in sorted(q["auto"], key=lambda i: i["ts"])], [i["at"][5:16] for i in q["auto"]])
    check("a few others leave for the mix, six at most; they go back to your list or to the reserve", 0 < len(gone) <= 6 and all(st[i["key"]] == "left" for i in gone if i["key"] in listed) and collections.Counter(i["kind"] for i in gone).most_common(1)[0][0] == "lore", [(i["kind"], i["title"]) for i in gone]); check("the rest keeps its time", all(at.get(i["at"][:16], {}).get("key") == i["key"] for i in before if i not in told + gone))
    m = json.loads(trends.MIX.read_text()); check("the app knows the week, and what was put aside", sum(r["week"] for r in m["kinds"]) == 28 and m["aside"] == aside.counts(cfg, hist, q)["apart"] and sum(r["ready"] for r in m["kinds"]) == len(now), (m["aside"], [(r["kind"], r["week"], r["ready"]) for r in m["kinds"]]))
    for i in now: print("   ", i["at"][5:16].replace("T", " "), f"{i['kind']:11}{i['creator'][:20]:21}{i['title'][:60]}")

def done(hist, since=0, until=99): return [p for p in hist["posted"] if since <= (real.fromisoformat(p["posted_at"]) - START) / timedelta(days=1) < until and p["posted_at"] > "2026-12-31T08"]
def tell(hist, *parts):
    for a, b in parts: x = done(hist, a, b); print(f"    days {a} to {b}: {len(x)} videos", dict(collections.Counter(p["kind"] for p in x).most_common()))
def weeks():
    """Twelve days of life, every kind like the others."""
    w, hist, had, q, worst = life(12); G.result("12 days", w, hist, worst, since=START); out = done(hist); tell(hist, (0, 99))
    days = collections.defaultdict(list); [days[day(p["posted_at"])].append(p) for p in out]; full = [d for d, l in days.items() if len(l) == 4]; count = collections.Counter(p["kind"] for p in out); part = 7 / len(full)
    check("never a meme told by voices", not count["dub"] and len(out) >= 46, count); memes = [p["posted_at"] for p in hist["posted"][-90:] if variety.kind(cfg, p) == "meme"]; check("memes: three days apart at least, and there are still some", apart(memes[-4:]) >= 3 and 2 <= count["meme"] <= 5, memes[-6:])
    check("half of the videos are scenes of the novels: two a day, or nearly", 12 <= count["voice-over"] * part <= 17, count); check("the others have their share of the week", 2 <= count["lore"] * part <= 6 and 2 <= count["animation"] * part <= 6 and 3 <= count["edit"] * part <= 7, {k: round(n * part, 1) for k, n in count.items()})
    check("a day is never made of one kind: three scenes at most, two of the others", all(n <= (3 if st == "voice-over" else 2) for d in full for st, n in collections.Counter(p["kind"] for p in days[d]).items() if st not in ("other", "game")), {d: [p["kind"] for p in l] for d, l in days.items()})
    who = collections.defaultdict(list); [who[variety.creator(p["uploader"])].append(p["posted_at"]) for p in hist["posted"][-90:] if p.get("uploader") and p["posted_at"] > "2026-12-31T08"]
    check("the same creator: three days apart at least", all(apart(x) >= 3 for x in who.values()), {k: x for k, x in who.items() if apart(x) < 3})

def liked():
    """The scenes of the novels bring three times more than the others: the bot posts more of them, by itself."""
    w, hist, had, q, worst = life(17, gain=lambda kind, d: 3 if kind == "voice-over" else 1); G.result("17 days", w, hist, worst, since=START); tell(hist, (0, 5), (5, 11), (11, 17))
    a, b = (collections.Counter(p["kind"] for p in done(hist, *x)) for x in ((0, 6), (11, 17))); check("more than two scenes of the novels a day, until the end", 13 <= b["voice-over"] <= 18, (a, b)); check("the other kinds are still there", all(b[k] for k in ("lore", "edit")) and b["animation"] + b["meme"], b)
    m = {r["kind"]: r for r in json.loads(trends.MIX.read_text())["kinds"]}; check("the app says it (the usual video is now half the time a scene)", m["voice-over"]["attraction"] > 1.25 and m["voice-over"]["week"] >= 16 and all(m[k]["attraction"] < 1 for k in ("lore", "edit")), m["voice-over"])

def fallen():
    """They bring four times less: fewer of them, and more memes instead."""
    w, hist, had, q, worst = life(17, gain=lambda kind, d: 0.25 if kind == "voice-over" else 1); G.result("17 days", w, hist, worst, since=START); tell(hist, (0, 5), (5, 11), (11, 17))
    a, b = (collections.Counter(p["kind"] for p in done(hist, *x)) for x in ((0, 6), (11, 17))); check("fewer scenes, more memes in the last days than in the first", b["voice-over"] < 0.75 * a["voice-over"] and b["voice-over"] <= 9 and b["meme"] > a["meme"] and b["meme"] >= 3, (a, b)); check("and never one that voices tell", not any(p["kind"] == "dub" for p in done(hist)))
    m = {r["kind"]: r for r in json.loads(trends.MIX.read_text())["kinds"]}; check("the app says it", m["voice-over"]["attraction"] < 0.7 and m["voice-over"]["week"] <= 9 and m["meme"]["week"] > 2, (m["voice-over"], m["meme"]))

SORTED = pool.load()["kinds"] | {x["key"]: x["kind"] for x in json.loads(aside.FILE.read_text())["clips"] if x.get("kind")}
LIST, RESERVE, KINDS = aside.FILE.read_text(), [i for i in pool.load()["items"].values() if i.get("status") in ("waiting", "later") and not variety.refused(cfg, i)], pool.load()["kinds"]
if __name__ == "__main__":
    for f in (words, ears, pace, first, weeks, liked, fallen, memory):
        if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]: f()
    print("%d passed, %d failed" % tuple(T.ok)); sys.exit(bool(T.ok[1]))
