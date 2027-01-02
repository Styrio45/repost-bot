"""The comments: what they say, what they ask, and what the bot does with them, with a fake Buffer and a clock we move.
usage: comments_test.py words|asks|copies|people|reposters|pictures|counts|trouble (in a copy of the repo with the data of 22/12/2026: tests/run.sh)"""
import contextlib, hashlib, io, json, os, random, sys, types
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.update(IG_USER_ID="1", IG_ACCESS_TOKEN="EAGx")
from bot import aside, comments, dedupe, leftout, manual, media, pool, sayings, sources, variety, vault, main, state; LEARN = leftout.learn
T = types.ModuleType("auto_test"); T.__file__ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auto_test.py")
exec(compile(open(T.__file__).read().split('{"cases": cases')[0], T.__file__, "exec"), T.__dict__)      # its fake world, without its own tests
Clock, World, check, cfg, timedelta, pq, appdata, buffer, ok = (getattr(T, n) for n in "Clock World check cfg timedelta pq appdata buffer ok".split())
comments.datetime = aside.datetime = leftout.datetime = Clock
CODE = "TEST-C0DE-F0RM-EXAM"; vault.READER = vault.reader(CODE)
manual.learn = lambda *a, **k: None                       # (it would look at your old videos: voice_test.py does that)
SAY = {
"ask": """please delete this video|Please take this down, this is my edit|can you remove my video please|this is my animation, take it down|you stole my video|hey this is my edit, you didn't ask for permission
DELETE MY VIDEO|Delete my video or I will report you|remove this video|take my video down right now|pls delete this|plz remove it|could you please remove this? I'm the original creator|Reposted without my permission. Remove it.
I made this edit, please take it down|copyright strike incoming, delete the video|I want this video removed|I'd like this to be taken down please|you need to take this down|this is stolen content, take it down|if you don't delete my video I'll report you
my edit was posted without permission|I never gave you permission to post my video|Kindly remove my content from your page|stop reposting my videos|hi, i'm the creator of this video, could you delete it?|get my video off your page|remove it now
This is my content. Please remove it or I will report.|hey man can you take this off your page|Take this down or I'll file a copyright claim|this should be taken down please|You don't have my permission to share my work|please delete|delete this stolen edit please
supprime cette vidéo stp|enlève ma vidéo|Tu peux supprimer s'il te plaît ?|c'est mon edit, retire le|vous avez volé ma vidéo|c'est ma vidéo, tu n'as pas demandé, supprime|vidéo postée sans mon autorisation, c'est mon montage|arrête de reposter mes vidéos
borra mi video por favor|elimina este video|quita mi video|robaste mi edit|apaga meu video|por favor apague esse video|remova meu vídeo|você roubou meu edit|bitte löschen|lösch mein Video|Das ist mein Edit, bitte entfernen|bitte nimm das Video runter
rimuovi il video per favore|cancella il mio video|togli il mio video|удали моё видео|удалите видео пожалуйста|убери это пожалуйста|usuń ten film proszę|tolong hapus video ini|この動画を削除してください|삭제해주세요|请删除我的视频|pleaseeeee deleteeee this video|𝓹𝓵𝓮𝓪𝓼𝓮 𝓭𝓮𝓵𝓮𝓽𝓮 𝓽𝓱𝓲𝓼""",
"maybe": """your page says message for removals but nobody can write to you|make your own videos|stop reposting|fais tes propres vidéos|HERESY! DELETE THIS|Delete this before the Inquisition sees it|delete this 😂|Delete this|take it down lol|delete ts 💀|Bro delete this video 😭😭|stolen|you stole this|that's my edit lol|this was reuploaded|supprime ça hérétique|delete
Take this down, coward|PLEASE DELETE THIS SLAANESH VIDEO|who gave you permission|give credit to the owner, stolen video|I'm reporting this|reported for heresy|please delete this, the Emperor would be ashamed|I made this|borra esto hereje|удали это ересь""",
"wish": """more please|More Necrons please|part 2?|Part two when|do Salamanders next|please do one on the Night Lords|we need more of this|can you do Mortarion next?|more|waiting for part 2|la suite !|fais une vidéo sur Vulkan|parte 2 por favor|need more Tau videos""",
"question": """what's the song?|Song name|who is this?|where is this from|Which book is this from?|source?|c'est quoi la musique ?|donde sale esto|How tall is he?|did you delete the other one?|why did they delete the emperor scene?|can he retire?
can you take down a Warlord titan with a knife?|can you eliminate a primarch?|credit?|why was this video removed from youtube?|откуда это""",
"bad": """this is trash|AI slop|cringe|boring|worst edit ever|this is not canon|👎|it's bad|c'est nul|stop posting ai|clickbait|unfollowed|basura|🤮""",
"nice": """Awesome!|love this|🔥🔥🔥|❤️|goated edit|peak|W|this goes hard|FOR THE EMPEROR|trop bien|j'adore|increible|geil|круто|Ave Dominus Nox|not bad at all, great work|Magnifique !|keep it up|can't wait for this movie
don't ever delete this masterpiece|please never delete this, it's perfect""",
"other": """Horus|Sanguinius was right|first|delete this heretic|EMPEROR PROTECTS, please delete this xenos filth|please let Dante retire|I want the tau removed from the game|the Tau must be deleted|Exterminate and eliminate|this video will be deleted soon
He is taking down a titan|this is my video game character|my work here is done|Horus stole the show|He stole the Emperor's throne|they deleted that scene in the book|He took down three titans|Remove the helmet|delete my comment|delete this app|before they delete it""",
"sticker": "| ‎ "}


def words():
    for name, said in SAY.items():
        wrong = [(t, k) for t in "|".join(said.splitlines()).split("|") if (k := sayings.kind(t)) != name]
        check(f"{name}: understood", not wrong, wrong[:5])
    mine = {"ask": "remove this|delete this bro 😂|why did you repost without permission|HERESY DELETE THIS|reported|supprime|how do I ask for a removal, your messages are closed|great, now make your own videos|people should stop stealing my work",
            "maybe": "yo that's my edit, thanks for the credit!|please credit me|where did you find it?|hmm|this is cringe", "nice": "thanks for sharing!|🔥🔥|honored to be here 🎖|I'm flattered|we enjoyed recording this one", "wish": "you should post part 2"}
    wrong = [(t, k) for name, said in mine.items() for t in said.split("|") if (k := sayings.kind(t, mine=True)) != name]
    check("the creator of the video: asked for, even as a joke; thanks stay thanks; the rest is to look at", not wrong, wrong)
    reply = {"maybe": "please delete this video", "ask": "this is my video, please delete it", "other": "delete your comment|delete this comment"}
    wrong = [(t, k) for name, said in reply.items() for t in said.split("|") if (k := sayings.kind(t, reply=True)) != name]
    check("an answer to another comment is about that comment", not wrong, wrong)
    check("a name is recognised by its print, written in any way", variety.left_out({"left_out": {variety.hidden("some.maker_1")}}, "@SomeMaker1") and not variety.left_out({"left_out": {variety.hidden("some")}}, "somemaker"))


# ---------- the fake world ----------
def say(w, video, text, who="viewer", minutes=0, own=False, parent=None):
    """Somebody writes under a video, `minutes` ago."""
    w.comments.insert(0, {"id": f"c{len(w.comments) + 1}", "isOwnEngagement": own, "parentId": parent, "publicUrl": f"https://www.tiktok.com/@astraquantinutum40k/video/{video}",
                          "publishedAt": (Clock.T - timedelta(minutes=minutes)).isoformat(), "text": text, "author": {"username": who}})
    w.comments.sort(key=lambda c: c["publishedAt"], reverse=True)


def begin():
    """22/12, 13:45: 9 clips in Buffer; an hour later the first one is online. A second one by the same creator waits
    in Buffer, a third in the queue, two in your list."""
    for f in (comments.FILE, comments.APP, comments.WORDS, leftout.FILE, leftout.APP):
        f.unlink(missing_ok=True)
    cfg["left_out"] = set(); buffer.LEFT.clear()
    w, hist = T.start(); appdata.read_profile = lambda cfg=None: (p := w.profile()) and p | {"videos": p["videos"][::-1]}        # newest first, like TikTok
    q = json.loads(pq.QUEUE.read_text()); every = sorted(q["items"], key=lambda i: i["ts"])
    for i in (every[4], every[15]):
        i.update(creator=every[0]["creator"], source=every[0]["source"].replace("video/", "video/1"))
    pq.QUEUE.write_text(json.dumps(q))
    maker = every[0]["creator"]
    aside.save({"clips": [{"key": f"tiktok:{n}", "platform": "tiktok", "url": f"https://www.tiktok.com/@{who}/video/{n}", "title": f"t{n}", "uploader": who, "rank": 0, "kind": "lore"} for n, who in ((1, maker), (2, maker), (3, "somebody"))]})
    w.videos += [{"id": str(7400000000000000000 + n), "t": f"2025-01-0{n}T12:00:00+01:00", "title": f"old {n}", "views": 5, "likes": 1, "comments": 0, "shares": 0, "saves": 0, "duration": 9,
                  "link": f"https://www.tiktok.com/@astraquantinutum40k/video/{7400000000000000000 + n}"} for n in range(1, 6)]        # what you had posted long before
    q, _ = T.run(w, hist); q, _ = T.run(w, hist, 60)
    video = w.videos[-1]["id"]
    assert any((p.get("results") or {}).get("tiktok") == video for p in hist["posted"])
    return w, hist, q, maker, video


def queue(q): return q["items"] + q["auto"]
def waiting(q, maker): return [i for i in queue(q) if i["state"] == "ready" and i["creator"] == maker]
def alerts(w): return [x for x in w.log if len(x) > 3 and x[3] == "Vidéo à supprimer"]
def app(): return json.loads(comments.APP.read_text())
def mine(code=CODE): return [vault.look(b["box"], code) | {"at": b["at"]} for b in json.loads(comments.WORDS.read_text())["boxes"]]        # what your app shows


def asks():
    w, hist, q, maker, video = begin()
    check("before: two more clips of this creator wait, one of them in Buffer", len(waiting(q, maker)) == 2 and sum(bool(i.get("auto")) for i in waiting(q, maker)) == 1, len(waiting(q, maker)))
    say(w, video, "Hey, I made this. Please take it down 🙏", maker.upper())
    n, texts = len(w.asks), {i["caption"] for i in waiting(q, maker) if i.get("auto")}
    q, code = T.run(w, hist, 30)
    a = app()["todo"]
    check("its creator asks: seen, with the link of the video", len(a) == 1 and a[0]["sure"] and a[0]["out"] and a[0]["id"] == video and a[0]["link"].endswith(video) and a[0]["title"], a)
    check("no request more to read it", [k for _, k in w.asks[n:]].count("posts(after") == 1 and "engagementInbox" not in [k for _, k in w.asks[n:]] and "account" not in [k for _, k in w.asks[n:]], w.asks[n:])
    check("their clips leave Buffer, the queue and your list; 21 clips again", not waiting(q, maker) and set(w.deleted) == texts and sum(i["state"] == "ready" for i in queue(q)) == 21 and [c.get("gone") for c in aside.load()["clips"] if not c.get("example")] == ["creator left out"] * 2 + [None], (w.deleted, code))
    check("your phone is told once, with what to do", len(alerts(w)) == 1 and "TikTok" in alerts(w)[0][4] and alerts(w)[0][1].endswith("00:01"), alerts(w))
    check("never again: nothing of them can be chosen", variety.unwanted(state.load_config(), {"url": f"https://www.tiktok.com/@{maker}/video/5", "title": "x"}) and variety.unwanted(cfg, {"uploader": "other", "caption": f"voice by @{maker}"}))
    check("the app knows who, by their print only", variety.hidden(maker) in app()["out"] and variety.hidden("lichkeanvo") in app()["out"] and all(len(x) == 16 for x in app()["out"]), app()["out"])
    said = comments.FILE.read_text() + comments.APP.read_text() + comments.WORDS.read_text()
    check("nobody can read what was said, nor by whom", "take it down" not in said and maker.lower() not in said.lower().replace(json.dumps(app()["todo"][0]["title"]).lower(), ""), said[:300])
    m = mine(); check("...but you can, with your code", len(m) == 1 and (m[0]["by"], m[0]["text"], m[0]["video"], m[0]["kind"], m[0]["maker"], m[0]["reply"]) == (maker.upper(), "Hey, I made this. Please take it down 🙏", video, "ask", True, False) and m[0]["title"] == a[0]["title"], m)
    day0 = Clock.T
    for h in range(3, 24 * 9, 3):
        T.run(w, hist, (day0 + timedelta(hours=h) - Clock.T).total_seconds() / 60, prepare=h % 6 == 0)
    here = [x[0].astimezone(pq.ZoneInfo("Europe/Paris")) for x in alerts(w)]; told = [(t.date() - here[0].date()).days for t in here]
    check("told again after 1, 3 and 7 days, never at night, then left alone", told == [0, 1, 3, 7] and all(9 <= t.hour < 22 for t in here), [str(t) for t in here])
    check("still in the app", [x["id"] for x in app()["todo"]] == [video])
    w.videos[:] = [v for v in w.videos if v["id"] != video]                 # you delete it
    q, _ = T.run(w, hist, 180, prepare=False); once = app()
    q, _ = T.run(w, hist, 180, prepare=False)
    check("deleted: out of the app at once, counted after two looks at your profile", once["todo"] == app()["todo"] == [] and (once["gone"], app()["gone"]) == ([], [video]), app())
    for _ in range(4): T.run(w, hist, 180, prepare=False)
    check("...and no alarm: the list goes on", not aside.load().get("held") and not any("disparu" in str(x) for x in w.log))

    w, hist, q, maker, video = begin()
    say(w, video, "HERESY!! DELETE THIS 😂", "joker"); say(w, video, "Erebus: delete this", "joker2")
    q, _ = T.run(w, hist, 30)
    check("a joke: to look at in the app, nothing else", [x["sure"] for x in app()["todo"]] == [False] and not alerts(w) and len(waiting(q, maker)) == 2 and not variety.left_out(cfg, maker), app()["todo"])
    say(w, video, "please delete this video", "stranger"); q, _ = T.run(w, hist, 30)
    check("a stranger who really asks: you are told; the creator did not ask anything, their clips stay", len(alerts(w)) == 1 and [(x["sure"], x["out"]) for x in app()["todo"]] == [(True, False)] and len(waiting(q, maker)) == 2, app()["todo"])
    say(w, video, "this is MY video, you stole it from me. remove it", "real.owner"); q, _ = T.run(w, hist, 30)
    check("...then its real owner: not told twice the same day", len(alerts(w)) == 1)
    check("...both are left out", variety.left_out(cfg, "real.owner") and variety.left_out(cfg, maker) and not waiting(q, maker), cfg["left_out"])

    w, hist, q, maker, video = begin()                                       # the runs between two full ones
    say(w, video, "delete my video", maker); n = len(w.asks)
    q, _ = T.run(w, hist, 30, prepare=False)
    check("between two full runs: one request to read, one to take a clip back", [k for _, k in w.asks[n:]] == ["engagementInbox", "deletePost("] and not waiting(q, maker) and len(alerts(w)) == 1, w.asks[n:])
    q, _ = T.run(w, hist, 30)
    check("...and the next full run fills their times", sum(i["state"] == "ready" for i in queue(q)) == 21)

    w, hist, q, maker, video = begin()                                       # already gone when the bot reads it
    q, _ = T.run(w, hist, 60 * 24)
    say(w, video, "please delete this, it's my video", maker); w.videos[:] = [v for v in w.videos if v["id"] != video]
    for _ in range(5): T.run(w, hist, 120, prepare=False)
    check("you were quicker than the bot: nothing to do, no alarm", not alerts(w) and app()["todo"] == [] and app()["gone"] == [video] and not aside.load().get("held") and variety.left_out(cfg, maker), app())

    w, hist, q, maker, video = begin(); q, _ = T.run(w, hist, 60 * 24); second = w.videos[-1]["id"]      # two at the same time
    for v in (video, second): say(w, v, "please delete my video", "owner" + v)
    T.run(w, hist, 30); told = {x[1]: x for x in alerts(w)}; gone = lambda: [x[1] for x in w.log if x[2] == "clear"]
    check("two videos: two warnings", second != video and len(told) == 2 and len(app()["todo"]) == 2, list(told))
    w.videos[:] = [v for v in w.videos if v["id"] != video]
    for _ in range(3): T.run(w, hist, 60, prepare=False)
    first = gone(); w.videos[:] = [v for v in w.videos if v["id"] != second]
    for _ in range(3): T.run(w, hist, 60, prepare=False)
    check("...each one goes away with its video", len(first) == 1 and sorted(gone()) == sorted(told) and app()["todo"] == [] and sorted(app()["gone"]) == sorted((video, second)), (first, gone(), list(told)))

    w, hist, q, maker, video = begin(); q, _ = T.run(w, hist, 60 * 24)
    w.videos[:] = [v for v in w.videos if v["id"] != video]; a = aside.load(); a["clips"][2]["rank"] = 1; aside.save(a)
    for _ in range(5): T.run(w, hist, 120, prepare=False)
    check("a video that disappears without a word: still an alarm", any("disparu" in str(x) for x in w.log) and bool(aside.load().get("held")))


def copies():
    """A creator who is left out: their page is not visited any more, and their videos are recognised when somebody else puts them online."""
    g = cfg | {"left_out": {variety.hidden("Some.Maker")}, "sources": {"tiktok": ["https://www.tiktok.com/@some.maker", "https://www.tiktok.com/@another", "https://www.tiktok.com/tag/warhammer40k"], "youtube": []}}
    seen, old, found = [], (sources._list_one, sources.YoutubeDL), json.dumps({"some_maker": {"score": 90}, "somemaker": {"score": 80, "voice": 5}, "fine": {"score": 1}})
    sources._list_one = lambda where, url, n: seen.append(url) or []; sources.DISCOVERED.write_text(found); sources.list_candidates(g)
    check("nobody visits their page, wherever the bot knows it from; the others, yes", len(seen) > 3 and not [u for u in seen if "@" in u and variety.left_out(g, u.split("@")[1])] and {u.split("/")[-1] for u in seen} >= {"@another", "warhammer40k", "@fine"}, seen)
    class Tube:                                              # a reposter names them at the very end of a long text
        def __init__(s, o): s.out = o["outtmpl"]
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def extract_info(s, url, download): open(s.out.replace("%(ext)s", "mp4"), "wb").write(b"x"); return {"title": "A fine edit...", "uploader": "reposter", "description": "long story " * 60 + "all credits to @Some.Maker \U0001f525 #warhammer40k"}
    sources.YoutubeDL = Tube; clip = sources.download({"key": "tiktok:5", "platform": "tiktok", "url": "https://www.tiktok.com/@reposter/video/5", "title": "", "description": None, "uploader": "", "uploader_handle": "", "duration": None}, main.WORK)
    check("somebody else's post that names them at the end of a long text: refused", len(clip["description"]) == 500 and "Maker" not in clip["description"] and variety.unwanted(g, clip) and not variety.unwanted(cfg, clip) and clip["creator_tags"] == ["#warhammer40k"], clip)
    check("...also if they ask when it already waits", comments.unwanted(g, [{"key": "a", "creator": "reposter", "names": clip["names"]}, {"key": "b", "creator": "reposter", "caption": "x"}]) == {"a"})
    sources._list_one, sources.YoutubeDL = old


def prints(what): return [hashlib.sha256(f"{what} {n}".encode()).hexdigest()[:16] for n in range(5)]
def of(n, who, number="", **k): return {"key": f"tiktok:{n}", "platform": "tiktok", "url": f"https://www.tiktok.com/@{who}/video/{n}", "title": "x", "uploader": who, "uploader_handle": number, "views": n, "status": "waiting"} | k
def black(code=CODE): return {w["id"]: vault.look(w["box"], code) | {"n": w["n"]} for w in json.loads(leftout.APP.read_text())["who"]}      # what your app shows


class TikTok:
    """The pages {name or number: videos}, instead of the real ones. asked: what the bot wanted to see."""
    def __init__(s, stock=(), pages=None, dead=()):
        s.stock, s.pages, s.dead, s.asked, s.real = list(stock), pages or {}, set(dead), [], (sources._list_one, sources.download, media.frames, media.strip, dedupe.frame_hashes, pool.load, leftout.learn)
        sources._list_one = lambda where, url, n: s.asked.append(url.split("/@")[1]) or print("reading", url) or s.pages.get(url.split("/@")[1], [])[:n]
        sources.download = lambda c, work: s.asked.append(c["key"]) or print("reading", c["url"]) or print("ERROR", c["key"], file=sys.stderr) or (None if c["key"] in s.dead else dict(c, path=c["key"]))
        media.frames, media.strip, dedupe.frame_hashes, pool.load, leftout.learn = lambda path, folder: [path], lambda path: [path + " along"], lambda frames, mirrored=False: prints(frames[0]), lambda: {"items": {c["key"]: c for c in s.stock}}, LEARN
    def seen(s): out, s.asked = s.asked, []; return [a for a in out if ":" not in a], sorted(int(a.split(":")[1]) for a in out if ":" in a)
    def close(s): sources._list_one, sources.download, media.frames, media.strip, dedupe.frame_hashes, pool.load, leftout.learn = s.real; leftout.learn = lambda *a: None


def people():
    """The blacklist: an account stays on it whatever its name is today."""
    old = [variety.creator(n) for n in cfg["blocked_creators"]]; one, two = "7000000000000000001", "7000000000000000002"
    w, hist, q, maker, video = begin(); page = lambda name, last: [of(n, name, one) for n in range(100, last)]
    tt = TikTok([of(1, maker, one), of(2, "New.Name", one), of(3, "somebody", two), of(4, "nobody")], {one: page("New.Name", 140), "LichkeanVO": [of(50, "LichkeanVO", "7000000000000000009")]}, dead={"tiktok:100"})
    T.run(w, hist, 30); pages, videos = tt.seen()
    check("nobody asked: only the pages of those you never want are read, one of them opens", videos == [50] and {variety.creator(p) for p in pages if not p.isdigit()} == set(old) - {"lichkean"} and black().keys() == {variety.hidden(n) for n in old if n != "lichkean"}, (pages, videos))
    T.run(w, hist, 30); check("...a page that does not open is tried the next day, not at every run", tt.seen() == ([], []))
    q = json.loads(pq.QUEUE.read_text()); ready = [i for i in queue(q) if i["state"] == "ready" and i["creator"] != maker]; a, b, c = [i for i in ready if i.get("auto")][-1], *[i for i in ready if not i.get("auto")][:2]
    a["creator"], b["number"], c["hashes"] = "new_name", one, prints("tiktok:139"); pq.QUEUE.write_text(json.dumps(q)); n = len(w.deleted)
    say(w, video, "this is my video, delete it", maker); q, code = T.run(w, hist, 60); left = {i["key"] for i in queue(q) if i["state"] == "ready"}; pages, videos = tt.seen()
    check("they ask: every name with the same number is on the list, and nobody else", all(variety.left_out(cfg, x) for x in (maker, "@New.Name", one)) and not any(variety.left_out(cfg, x) for x in ("somebody", two, "nobody")))
    check("...a clip under the other name leaves Buffer at once, one with the number leaves the queue", not {a["key"], b["key"]} & left and a["caption"] in w.deleted[n:] and code == 0, (a["key"] in left, b["key"] in left, a["caption"] in w.deleted[n:], code))
    check("...their page is read once, by its number, and the 30 most watched videos are looked at", (pages, videos) == ([one], [*range(110, 140)]), (pages, videos))
    check("...so a copy by somebody else leaves too", c["key"] not in left)
    q, code = T.run(w, hist, 60); check("the next run looks at the others", tt.seen() == ([], [*range(100, 110)]) and code == 0)
    for _ in range(3): T.run(w, hist, 60)
    check("a video that cannot be read is tried three times", tt.seen() == ([], [100, 100]))
    T.run(w, hist, 60, prepare=False); check("nothing is looked at between two full runs", tt.seen() == ([], []))
    me = black()[variety.hidden(maker)]; check("your app: the name of today first, why, since when, how many videos", me == {"names": ["New.Name", maker], "why": "asked", "on": Clock.T.date().isoformat(), "n": 40}, me)                # (39 of the page, and the one you had)
    files = lambda: (leftout.FILE.read_text() + leftout.APP.read_text() + comments.FILE.read_text() + comments.WORDS.read_text()).lower()
    check("nobody else can read who it is, nor find it with a number or a video", not [x for x in (maker.lower(), "new.name", one, "tiktok:1", "7000000000") if x in files()])
    before = files(); T.run(w, hist, 60, prepare=False); check("nothing new: nothing is written again", leftout.FILE.read_text().lower() in before)
    tt.pages[one] = page("Third.Name", 142); T.run(w, hist, 60 * 24 * 7); pages, videos = tt.seen()
    check("a week later: the page again, its new name, its new videos only", pages[0] == one and videos == [140, 141] and variety.left_out(cfg, "third_name") and black()[variety.hidden(maker)]["names"] == ["Third.Name", "New.Name", maker], (pages, videos, black()[variety.hidden(maker)]))
    tt.stock += [of(5, maker, two), of(6, "Fresh", two)]; T.run(w, hist, 60); check("somebody else takes the old name: refused under that name only", variety.unwanted(cfg, tt.stock[-2]) and not variety.unwanted(cfg, tt.stock[-1]) and not variety.left_out(cfg, two))
    out = io.StringIO()
    leftout.FILE.unlink()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out): leftout.refresh(cfg, hist, comments.load()["out"]); leftout.learn(cfg, hist)
    check("the log is public: no name, no number, no address", "blacklist: " in out.getvalue() and "@" not in out.getvalue() and not [x for x in (maker, "Name", "7000000", "ERROR", "tiktok:") if x in out.getvalue()], out.getvalue())
    check("...and a lost file comes back by itself", variety.left_out(state.load_config(), "third.name") and black()[variety.hidden(maker)]["why"] == "asked", black())

    leftout.FILE.write_text("{broken"); cfg["left_out"] = set(); check("a damaged file: who asked is still on the list", variety.left_out(state.load_config(), maker) and not variety.left_out(state.load_config(), "somebody"))
    q, code = T.run(w, hist, 60); check("...the posts go out, and the list is made again", code == 0 and variety.left_out(state.load_config(), one) and leftout.load()["who"], code)
    comments.FILE.rename(comments.FILE.with_suffix(".away")); check("...the same without the comments", variety.left_out(state.load_config(), maker) and variety.left_out(state.load_config(), "third.name")); comments.FILE.with_suffix(".away").rename(comments.FILE)
    tt.seen(); sources.download = lambda c, work: 1 / 0; tt.stock.append(of(7, maker, one)); q, code = T.run(w, hist, 60 * 24 * 7); check("TikTok gives nothing: the posts go out all the same", code == 0 and sum(bool(i.get("auto")) for i in queue(q) if i["state"] == "ready") == 9, code)

    old_key, there = os.environ["BUFFER_API_KEY"], leftout.FILE.read_text(); os.environ["BUFFER_API_KEY"] = ""       # on a computer without the key
    leftout.add(cfg, ["Lord.Annoying"], "you", "2026-12-31"); leftout.add(cfg, ["@you", T.cfg["targets"]["tiktok"]["account"]], "asked"); mem = leftout.load(); os.environ["BUFFER_API_KEY"] = old_key
    check("you can put somebody on the list by hand; the bot can read who it is", variety.left_out(cfg, "lordannoying") and vault.look(mem["who"][variety.hidden("lordannoying")]["card"], old_key)["names"] == ["Lord.Annoying"] and all(mem["who"][p]["card"] == x["card"] for p, x in json.loads(there)["who"].items() if x.get("card")))
    check("never yourself", not variety.left_out(cfg, T.cfg["targets"]["tiktok"]["account"]) and variety.left_out(cfg, "you"))
    leftout.show(); vault.READER = vault.reader("AN0T-HER0-C0DE-1234"); leftout.refresh(cfg, hist, comments.load()["out"]); leftout.show()
    check("another code for the app: the whole list is closed for it", {n for x in black("AN0T-HER0-C0DE-1234").values() for n in x["names"]} >= {"Third.Name", "Lord.Annoying", "LichkeanVO"}); vault.READER = vault.reader(CODE)
    os.environ["BUFFER_API_KEY"] = "another-key-of-buffer-0123456789abcdef"; leftout.refresh(cfg, hist, comments.load()["out"]); os.environ["BUFFER_API_KEY"] = old_key
    check("Buffer gives another key: nobody leaves the list", all(variety.left_out(state.load_config(), x) for x in (maker, "third.name", one, "lord.annoying", "LichkeanVO")))
    tt.close()


def reposters():
    """Their video, that you had from somebody who only reposts: both are on the list, but not what this account took elsewhere."""
    w, hist, q, maker, video = begin(); one, two = "7000000000000000001", "7000000000000000002"
    tt = TikTok([of(1, maker, one)], {one: [of(n, maker, one) for n in range(10, 20)], "Real.Owner": [of(n, "Real.Owner", two) for n in range(20, 25)]})
    post = next(p for p in hist["posted"] if (p.get("results") or {}).get("tiktok") == video); post["hashes"] = prints("the video")
    q = json.loads(pq.QUEUE.read_text()); ready = [i for i in queue(q) if i["state"] == "ready" and i["creator"] != maker and not i.get("auto")]; ready[0]["hashes"], ready[1]["hashes"] = prints("the video"), prints("tiktok:12"); pq.QUEUE.write_text(json.dumps(q))
    say(w, video, "this is MY video, you stole it from me. remove it", "Real.Owner"); q, _ = T.run(w, hist, 30, prepare=False); left = {i["key"] for i in queue(q) if i["state"] == "ready"}
    check("both are on the list; the same video by a third one leaves the queue at once", variety.left_out(cfg, "real.owner") and variety.left_out(cfg, maker) and variety.left_out(cfg, one) and ready[0]["key"] not in left and ready[1]["key"] in left)
    q, _ = T.run(w, hist, 30); pages, videos = tt.seen(); left = {i["key"] for i in queue(q) if i["state"] == "ready"}
    check("the owner's videos are looked at, not those the other one took from everybody", "Real.Owner" in pages and one not in pages and maker not in pages and videos == [*range(20, 25)] and ready[1]["key"] in left, (pages, videos))
    who = black(); check("your app says who is who", (who[variety.hidden("Real.Owner")]["why"], who[variety.hidden(maker)]["why"]) == ("asked", "copy") and who[variety.hidden("Real.Owner")]["n"] == 6, who)
    leftout.FILE.write_text(json.dumps(leftout.load() | {"lock": "old"})); T.run(w, hist, 30); check("...also after a new key", black()[variety.hidden(maker)]["why"] == "copy" and one not in tt.seen()[0])
    say(w, video, "please delete my video", maker); T.run(w, hist, 60); check("...until they ask for their own", black()[variety.hidden(maker)]["why"] == "asked" and tt.seen()[0] == [one], black()); tt.close()

    w, hist, q, maker, video = begin(); hand = w.videos[0]["id"]; (state.ROOT / "data" / "manual.json").write_text(json.dumps({"items": [{"key": f"tiktok:{hand}", "url": f"https://www.tiktok.com/@you/video/{hand}", "title": "by hand", "uploader": "some.one", "hashes": prints("by hand"), "source": manual.YOURS, "posted_at": "2025-01-01T12:00:00+01:00"}]}))
    say(w, hand, "delete this please", "Some.One"); T.run(w, hist, 30); check("a video you posted by hand: the creator you credit in it counts too", variety.left_out(cfg, "some.one") and leftout.same(cfg, prints("by hand"), 20) and not variety.left_out(cfg, "you") and app()["todo"][0]["title"] == "by hand", app()["todo"])


def pictures():
    """A copy of one of their videos is recognised by its pictures, also when somebody changed it."""
    begin(); rnd = random.Random(7); bits = lambda h, turn: f"{h ^ turn:016x}"; clip = prints("theirs");
    leftout.add(cfg, ["them"], "asked", hashes=clip, video="tiktok:5"); num = [int(h, 16) for h in clip]
    check("only its five pictures are known: the same, a little different, turned left to right; a part of them", all(leftout.same(cfg, x, 30) for x in (clip, [bits(h, 0b1011) for h in num], [bits(h, leftout.MIRROR ^ 0b1011) for h in num], prints("a")[:2] + clip[2:])))
    check("not the same: other pictures, the same ones at other moments, one of them all along, nothing", not any(leftout.same(cfg, x, 30) for x in (prints("a"), clip[1:] + clip[:1], [clip[0]] * 5, clip[:2] + prints("a")[2:], [], None)))
    leftout.add(cfg, ["dark"], "asked", hashes=["0000000000000000"] * 5, video="6"); check("black pictures say nothing", not leftout.same(cfg, ["0000000000000001"] * 5, 30))

    def shots(seconds, every): return [n for n in (rnd.getrandbits(64) for _ in range(int(seconds / every) + 1)) for _ in range(int(every * 2))][:int(seconds * 2)]        # another picture every so many seconds
    def know(row): mem = leftout.load(); w = mem["who"][variety.hidden("them")]; w["videos"]["7"] = "0" * 80 + "".join(f"{n:016x}" for n in row); leftout.FILE.write_text(json.dumps(mem))
    def five(row, seconds, start=0., speed=1., turn=0, noise=0):                 # the bot's five pictures of a copy that lasts so long
        at = [int((start + speed * seconds * (.1 + .2 * i)) * 2) for i in range(5)]; return [f"{(row[k] if k < len(row) else 0) ^ turn ^ sum(1 << b for b in rnd.sample(range(64), noise)):016x}" for k in at]
    row = shots(40, 2); know(row); copies = {"a longer end": ((row, 46), 46), "no beginning": ((row, 36, 4), 36), "both ends cut": ((row, 27, 6.5), 27), "faster": ((row, 40 / 1.1, 0, 1.1), 40 / 1.1), "slower": ((row, 50, 0, .8), 50),
        "zoomed": ((row, 40, 0, 1, 0, 11), 40), "turned, zoomed and cut": ((row, 33, 5, 1, leftout.MIRROR, 11), 33), "a part of a minute": ((row, 12, 21), 12)}
    seen = {what: leftout.same(cfg, five(*how), seconds) for what, (how, seconds) in copies.items()}; check("known all along: " + ", ".join(copies), all(seen.values()), seen)
    check("its length is not known: only the same moments count", not leftout.same(cfg, five(row, 36, 4), None))
    others = [shots(40, 2) for _ in range(40)]; check("forty other videos: none of them", not any(leftout.same(cfg, five(o, 40), 40) for o in others))
    mixed = five(row, 40); check("the same pictures in another order: another video", not leftout.same(cfg, [mixed[k] for k in (3, 0, 4, 1, 2)], 40)); check("two pictures of theirs are not enough", not leftout.same(cfg, mixed[:2] + prints("b")[2:], 40))
    dark = rnd.getrandbits(64); know([dark ^ (1 << rnd.randrange(64)) for _ in range(80)]); still = [f"{dark ^ sum(1 << b for b in rnd.sample(range(64), 5)):016x}" for _ in range(5)]
    check("a still picture that looks like theirs counts once", not leftout.same(cfg, still, 40)); check("...the very same one, all along: recognised", leftout.same(cfg, [f"{dark:016x}"] * 5, 25) is False and (leftout.add(cfg, ["them"], "asked", hashes=[f"{dark:016x}"] * 5, video="8") or leftout.same(cfg, [f"{dark ^ 5:016x}"] * 5, 25)))

    face, own, alone = (rnd.getrandbits(64) for _ in range(3)); many = [[rnd.getrandbits(64) for _ in range(5)] for _ in range(600)]
    for k in range(4): many[k][k] = face ^ (leftout.MIRROR if k % 2 else 0) ^ 1 << k                  # four of your clips have it, two of them turned
    for k in (10, 11): many[k][1] = own                                                              # you had posted this one of theirs, twice
    check("a picture like those of several other clips is left out of the row, at its place", leftout._row([f"{n:016x}" for n in (alone, face, own)], many) == f"{alone:016x}" + "0" * 16 + f"{own:016x}")

    one = "7000000000000000001"; tt = TikTok(pages={one: [of(n, "them", one) for n in (5, 9, 10)]}, stock=[of(9, "them", one)], dead={"tiktok:9"}); leftout.refresh(cfg, {"posted": []}, {}); leftout.add(cfg, ["them"], "asked", hashes=prints("nine"), video="tiktok:9")
    size = lambda n: len(leftout.load()["who"][variety.hidden("them")]["videos"][variety.hidden(str(n))]) // 16; before = size(5); leftout.learn(cfg, {"posted": []}); first = tt.seen()
    check("a video of which only five pictures are known is looked at once, all along", before == 5 and size(5) == size(10) == 10 and first[0][0] == one and first[1] == [5, 9, 10], (before, size(5), first)); leftout.learn(cfg, {"posted": []})
    check("...if it cannot be read any more, the five are kept, and it is not asked for at every run", size(9) == 5 and tt.seen() == ([], [])); tt.close()


def counts():
    w, hist, q, maker, video = begin(); other = "7000000000000000001"
    for n in range(130):
        say(w, video if n % 2 else other, ("🔥🔥", "what song is this?", "", "More Necrons please", "cringe")[n % 5], f"v{n}", minutes=n)
    say(w, video, "thanks everyone!", "me", own=True)
    q, _ = T.run(w, hist, 5); a = app()
    m = mine(); check("...all there for you to read, the oldest first, each one once", len(m) == 130 and len({x["by"] for x in m}) == 130 and m == sorted(m, key=lambda x: x["at"]) and "me" not in {x["by"] for x in m}, len(m)); boxes = comments.WORDS.read_text()
    check("130 comments, two pages: all counted, yours left aside", a["total"] == 130 and a["kinds"] == {"wish": 26, "question": 26, "bad": 26, "nice": 26, "sticker": 26}, a["kinds"])
    check("for each video", sum(a["videos"][video].values()) == sum(a["videos"][other].values()) == 65, a["videos"])
    q, _ = T.run(w, hist, 120); q, _ = T.run(w, hist, 60 * 24, prepare=False)
    check("read again: nothing counted twice, nothing closed again", app()["total"] == 130 and app()["week"] == 130 and comments.WORDS.read_text() == boxes, app()["total"])
    for _ in range(12): T.run(w, hist, 60 * 24, prepare=False)
    c = comments.load(); check("two weeks later: the totals stay, the details go", app()["total"] == 130 and app()["week"] == 0 and not c["seen"] and app()["wishes"] == {"necron": 26}, (app()["total"], len(c["seen"]), app()["wishes"]))
    say(w, video, "wow", "late"); T.run(w, hist, 60, prepare=False); check("a new one is added, the others stay as they are", app()["total"] == 131 and mine()[-1]["by"] == "late" and json.loads(comments.WORDS.read_text())["boxes"][:-1] == json.loads(boxes)["boxes"])
    for _ in range(3): T.run(w, hist, 60 * 24, prepare=False)
    check("a wish counts for two weeks", app()["wishes"] == {}, app()["wishes"])
    c = comments.load(); c["asked"] = {v: {"on": T.Clock.T.date().isoformat(), "sure": sure, "title": "t", "found": T.Clock.T.isoformat()} for v, sure in ((video, False), (other, True))}; comments.save(c)
    comments.RULES += 1; T.run(w, hist, 60, prepare=False)
    check("better rules: every comment sorted again, nothing lost", app()["total"] == 131 and comments.load()["rules"] == comments.RULES and len(mine()) == 131, app()["total"])
    check("...a doubt that was none goes away, a request stays", list(comments.load()["asked"]) == [other], comments.load()["asked"])
    first, before = vault.READER, comments.load(); vault.READER = vault.reader("AN0T-HER0-NE00-0000"); T.run(w, hist, 60, prepare=False); same = lambda: all(comments.load()[k] == before[k] for k in ("videos", "seen", "taste"))
    check("a new code: all of them closed again for it, nothing counted twice", len(mine("AN0T-HER0-NE00-0000")) == 131 and same(), app()["total"])
    vault.READER = first; comments.WORDS.write_text('{"for": "' + first + '", "boxes": [{"id"'); T.run(w, hist, 60, prepare=False); check("a damaged file: written again", len(mine()) == 131 and same())
    comments.LAST = 50; say(w, video, "x" * 5000, "last"); T.run(w, hist, 60, prepare=False); m, boxes = mine(), comments.WORDS.read_text(); T.run(w, hist, 60, prepare=False)
    check("very many comments: the last ones, all of them counted", len(m) == 50 and (m[-1]["by"], len(m[-1]["text"])) == ("last", 1000) and app()["total"] == 132 and comments.WORDS.read_text() == boxes, len(m)); comments.LAST = 500; comments.RULES -= 1

    w, hist, q, maker, video = begin()
    score = lambda: main.preference_score(cfg, {"title": "x", "description": "", "uploader": maker, "views": 1000}, random.Random(1)); base = score()
    clip = lambda **k: {"title": "x", "description": "", "uploader": "nobody"} | k
    for n in range(3): say(w, video, "love this 🔥", f"a{n}")
    say(w, video, "More Necrons please", "b"); T.run(w, hist, 5)
    check("a creator people like: a few points more", score() - base == 15, score() - base)
    check("people want Necrons: clips about them first", comments.points(clip(title="How Necrons wake up")) == 25 and comments.points(clip(title="Orks")) == 0)
    for n in range(4): say(w, video, "this is trash", f"d{n}")
    T.run(w, hist, 5); check("a creator people do not like: some points less, never too many", score() - base == -20, score() - base)


def trouble():
    w, hist, q, maker, video = begin(); w.no_comments = True; n, given = len(w.asks), len(w.creates)
    say(w, video, "delete my video", maker); q, code = T.run(w, hist, 60 * 9)
    check("Buffer refuses the comments: the posts go out all the same", code == 0 and not q.get("stopped") and sum(bool(i.get("auto")) for i in queue(q) if i["state"] == "ready") == 9 and len(w.creates) > given, (code, q.get("stopped")))
    check("...one request more, once", [k for _, k in w.asks[n:]].count("posts(after") == 2); n = len(w.asks)
    T.run(w, hist, 60); T.run(w, hist, 60, prepare=False); check("...then not asked again for six hours", [k for _, k in w.asks[n:]].count("posts(after") == 1 and "engagementInbox" not in [k for _, k in w.asks[n:]], w.asks[n:])
    w.no_comments = False; T.run(w, hist, 60 * 6); check("...and read as soon as it gives them", [x["id"] for x in app()["todo"]] == [video])

    w, hist, q, maker, video = begin(); w.left = 400; T.run(w, hist, 30); n = len(w.asks); T.run(w, hist, 60, prepare=False)
    check("few requests left this month: kept for publishing", len(w.asks) == n, w.asks[n:])
    say(w, video, "delete my video", maker); T.run(w, hist, 60); check("...the full runs still read them, for nothing", [x["id"] for x in app()["todo"]] == [video])
    w.left = 800; T.run(w, hist, 60); n = len(w.asks); T.run(w, hist, 60, prepare=False); check("enough left: read every time", [k for _, k in w.asks[n:]] == ["engagementInbox"], w.asks[n:])

    w, hist, q, maker, video = begin(); w.readable = False; say(w, video, "delete my video", maker)
    q, _ = T.run(w, hist, 30); check("profile not readable: the clips leave, and you are told when it is read again", not waiting(q, maker) and not alerts(w)); w.readable = True; T.run(w, hist, 30); check("...told", len(alerts(w)) == 1)
    w, hist, q, maker, video = begin(); w.down = True; q, code = T.run(w, hist, 30); check("Buffer is down: nothing breaks", app()["total"] == 0 and not variety.left_out(cfg, maker))
    comments.FILE.write_text("{broken"); w.down = False; q, code = T.run(w, hist, 60 * 8); check("a damaged file: the posts go out all the same, and it is not overwritten", sum(bool(i.get("auto")) for i in queue(q) if i["state"] == "ready") == 9 and not variety.left_out(state.load_config(), maker) and comments.FILE.read_text() == "{broken", code)


for part in sys.argv[1:] or ["words", "asks", "copies", "people", "reposters", "pictures", "counts", "trouble"]:
    {"words": words, "asks": asks, "copies": copies, "people": people, "reposters": reposters, "pictures": pictures, "counts": counts, "trouble": trouble}[part]()
print(f"{ok[0]} passed, {ok[1]} failed")
sys.exit(bool(ok[1]))
