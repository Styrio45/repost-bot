"""Automatic publishing, end to end, with a fake Buffer, a fake TikTok profile and a clock we move.
usage: auto_test.py [cases|days N]   (run in a copy of the repo with the data of 22/12/2026: tests/run.sh)"""
import base64, copy, hashlib, json, os, re, sys, time
from datetime import datetime as real, timedelta, timezone
sys.path.insert(0, os.getcwd())
KEY = "Kk0-_" * 8 + "abc"
os.environ.update(BUFFER_API_KEY=KEY, IG_USER_ID="1", IG_ACCESS_TOKEN="EAGx", GITHUB_ACTIONS="true",
                  GITHUB_REPOSITORY="x/y", GITHUB_TOKEN="t")
from bot import appdata, autopilot, campaign, leftout, phonequeue as pq, planned, pool, state, status, storage
from bot.posters import buffer
import bot.main as main


class Clock(real):
    T = real(2026, 12, 22, 12, 45, tzinfo=timezone.utc)

    @classmethod
    def now(cls, tz=None):
        t = cls.T
        d = cls(t.year, t.month, t.day, t.hour, t.minute, t.second, tzinfo=timezone.utc)
        return d.astimezone(tz) if tz else d


for m in (pq, autopilot, appdata):
    m.datetime = Clock


def iso(s):
    return real.fromisoformat(s.replace("Z", "+00:00"))


class R:
    def __init__(s, code, body=None, headers=None, content=b""):
        s.status_code, s._b, s.headers, s.content = code, body, headers or {}, content
        s.text = json.dumps(body)

    def json(s):
        if s._b is None:
            raise ValueError
        return s._b

    def raise_for_status(s):
        assert s.status_code < 400, s.status_code


FILES, DUR, N = {}, {}, [0]                                 # address -> bytes, sha256 -> seconds


class World:
    def __init__(w):
        w.posts, w.uploads, w.asks, w.creates, w.videos, w.log = {}, {}, [], [], [], []
        w.key, w.name, w.disconnected, w.paused, w.limit, w.readable, w.links = True, "astraquantinutum40k", False, False, 10, True, True
        w.refuse = {}                                       # caption -> error message
        w.channel, w.down, w.link = "c1", False, None
        w.rights = "all"                                    # what the key may do
        w.comments, w.no_comments, w.deleted, w.left = [], False, [], None      # newest first; Buffer refuses them; posts taken back; requests left

    def tick(w):
        """Buffer publishes what is due."""
        for p in w.posts.values():
            if p["status"] == "scheduled" and iso(p["dueAt"]) <= Clock.T and not w.paused:
                if p["text"] in w.refuse:
                    p.update(status="error", error={"message": w.refuse[p["text"]], "rawError": "x"})
                    continue
                at = iso(p["dueAt"]) + timedelta(seconds=70)
                vid = str(int(at.timestamp()) << 32)
                url = f"https://www.tiktok.com/@{w.name}/video/{vid}"
                p.update(status="sent", sentAt=at.isoformat(), externalLink=url if w.links else None)
                w.videos.append({"id": vid, "t": at.isoformat(), "title": p["text"], "views": 5, "likes": 1, "comments": 0,
                                 "shares": 0, "saves": 0, "duration": p["duration"], "link": url})

    def post(w, url, headers=None, json=None, data=None, timeout=None):
        assert headers["Authorization"] == f"Bearer {KEY}"
        if url == buffer.UPLOADS and w.rights == "no files":
            return R(403, {"error": "insufficient_scope"}, {"WWW-Authenticate": 'Bearer error="insufficient_scope", scope="assets:write"'})
        if url == buffer.UPLOADS:
            meta = dict(x.split(" ") for x in headers["Upload-Metadata"].split(","))
            assert base64.b64decode(meta["organizationId"]).decode() == "org1"
            aid = f"a{len(w.uploads) + 1}"
            w.uploads[aid] = [data, int(headers["Upload-Length"])]
            done = len(data) == w.uploads[aid][1]
            return R(201, {"id": aid} if done else None, {"Location": f"/uploads/{aid}", "Upload-Offset": str(len(data))})
        q, v = json["query"], json["variables"]
        kind = next(k for k in ("createPost(", "deletePost(", "posts(after", "engagementInbox", "channels(input", "account") if k in q)
        w.asks.append((Clock.T, kind))
        said = None
        if "engagementInbox" in q:
            if w.no_comments:
                return R(200, {"errors": [{"message": "Missing required scope engagements:read"}]})
            i, start = v["inbox"], int(v["next"] or 0)
            assert i["organizationId"] == "org1" and i["channelIds"] == [w.channel] and i["engagementType"] == "comment"
            found = [c for c in w.comments if iso(c["publishedAt"]) >= iso(i["filters"]["publishedAt"]["from"]) and iso(c["publishedAt"]) <= Clock.T]
            said = {"edges": [{"node": c} for c in found[start:start + 100]], "pageInfo": {"hasNextPage": start + 100 < len(found), "endCursor": str(start + 100)}}
        limits = {"RateLimit": f'"15m"; r=146; t=900, "24h"; r=568; t=70464, "30d"; r={w.left}; t=1886572'} if w.left is not None else {}
        if w.down:
            return R(503)
        if not w.key:
            return R(401, {"errors": [{"message": "Unauthorized"}]})
        if kind == "account":
            return R(200, {"data": {"account": {"organizations": [{"id": "org1"}]}}})
        if kind == "channels(input":
            return R(200, {"data": {"channels": [
                {"id": "c0", "name": "autre_compte_perso", "displayName": "x", "externalLink": None, "service": "tiktok", "isDisconnected": False, "isLocked": False, "isQueuePaused": False},
                {"id": w.channel, "name": w.name, "displayName": "Astra", "externalLink": w.link, "service": "tiktok", "isDisconnected": w.disconnected, "isLocked": False, "isQueuePaused": w.paused}]}})
        if kind == "posts(after":
            f = v["input"]["filter"]
            assert f["channelIds"] == [w.channel] and v["input"]["sort"] == [{"field": "dueAt", "direction": "desc"}]
            found = sorted((p for p in w.posts.values() if p["status"] in f["status"] and p["dueAt"] >= f["dueAt"]["start"]),
                           key=lambda p: p["dueAt"], reverse=True)
            start = int(v["after"] or 0)
            page = found[start:start + v["first"]]
            fields = ("id", "status", "text", "dueAt", "sentAt", "externalLink", "error")
            assert all(x in q for x in fields)
            posts = {"edges": [{"node": {k: p.get(k) for k in fields}} for p in page],
                     "pageInfo": {"hasNextPage": start + len(page) < len(found), "endCursor": str(start + len(page))}}
            return R(200, {"data": {"posts": posts} | ({"engagementInboxByChannelIds": said} if said else {})}, limits)
        if kind == "engagementInbox":
            return R(200, {"data": {"engagementInboxByChannelIds": said}}, limits)
        if kind == "deletePost(":
            w.deleted.append(w.posts.pop(v["input"]["id"])["text"])
            return R(200, {"data": {"deletePost": {"__typename": "DeletePostSuccess", "id": v["input"]["id"]}}})
        if w.rights == "no posts":
            return R(200, {"errors": [{"message": "Missing required scope posts:write", "extensions": {"code": "FORBIDDEN"}}]})
        if w.rights == "refused":
            return R(200, {"data": {"createPost": {"__typename": "UnauthorizedError", "message": "Not authorized"}}})
        i = v["input"]
        assert i["schedulingType"] == "automatic" and i["mode"] == "customScheduled" and i["channelId"] == w.channel
        assert iso(i["dueAt"]) > Clock.T, "in the past"
        if sum(p["status"] == "scheduled" for p in w.posts.values()) >= w.limit:
            return R(200, {"data": {"createPost": {"__typename": "LimitReachedError", "message": "10 posts"}}})
        pid = f"post{len(w.creates) + 1}"                     # (never the number of a deleted one)
        blob, size = w.uploads[i["assets"][0]["video"]["id"]]
        assert len(blob) == size
        sha = hashlib.sha256(blob).hexdigest()
        w.posts[pid] = {"id": pid, "status": "scheduled", "text": i["text"], "dueAt": i["dueAt"], "error": None, "duration": DUR.get(sha, 20)}
        w.creates.append((Clock.T, i["dueAt"], i["text"], sha))
        return R(200, {"data": {"createPost": {"__typename": "PostActionSuccess",
                                               "post": {"id": pid, "status": "scheduled", "dueAt": i["dueAt"]}}}})

    def patch(w, url, data=None, headers=None, timeout=None):
        aid = url.rsplit("/", 1)[1]
        assert int(headers["Upload-Offset"]) == len(w.uploads[aid][0])
        w.uploads[aid][0] += data
        got = len(w.uploads[aid][0])
        done = got == w.uploads[aid][1]
        return R(200 if done else 204, {"id": aid} if done else None, {"Upload-Offset": str(got)})

    def get(w, url, timeout=None):
        return R(200, content=FILES[url])

    def profile(w, cfg=None):
        if not w.readable:
            return None
        return {"account": {"username": w.name, "followers": 1, "following": 0, "likes": 1, "videos": len(w.videos)},
                "videos": copy.deepcopy(w.videos)}


def fake_clip(n):
    data = hashlib.sha256(str(n).encode()).digest() * 80
    url, sha = f"https://files/{n}.mp4", hashlib.sha256(data).hexdigest()
    FILES[url] = data
    DUR[sha] = 12 + n % 40
    return data, url, sha


def fresh(w):
    """The repo as it is now; the real queue with small fake files."""
    hist, q = json.loads(HIST), json.loads(QUEUE)
    for n, i in enumerate(q["items"]):
        data, url, sha = fake_clip(10_000 + n)
        i.update(video=url, bytes=len(data), sha256=sha)
        DUR[sha] = i["duration"]
    pq.QUEUE.write_text(json.dumps(q))
    state.save_history(hist)
    buffer.requests = type("rq", (), {"post": staticmethod(w.post), "patch": staticmethod(w.patch)})
    storage.requests = type("rq", (), {"get": staticmethod(w.get)})
    appdata.read_profile = w.profile
    status.update = lambda slot, st, title="", creator="", detail="", link="", upcoming=None, head="": \
        w.log.append((Clock.T, str(slot)[:16], st, title, detail))
    status.clear = lambda slot: w.log.append((Clock.T, str(slot)[:16], "clear", "", ""))
    return hist


class Rel:
    def clean(s, q):
        pass


def choose(cfg, hist, plan, slot, *a, **k):
    N[0] += 1
    n = N[0]
    title = f"Clip number {n} of the simulation"
    return {"key": f"tiktok:9{n:06d}", "url": f"https://www.tiktok.com/@maker{n % 37}/video/9{n:06d}", "title": title, "caption": title,
            "uploader": f"maker{n % 37}", "description": "", "label": "x", "fit_score": 90, "hashes": [f"{n:016x}"], "n": n}, None


def add(cfg, q, rel, clip, slot):
    data, url, sha = fake_clip(clip["n"])
    at = slot.astimezone(pq.ZoneInfo(cfg["timezone"]))
    item = {"id": f"t9{clip['n']:06d}", "at": at.isoformat(timespec="seconds"), "ts": int(slot.timestamp()), "state": "ready",
            "title": clip["title"], "creator": clip["uploader"],
            "caption": f"{clip['title']}\nAll credits to @{clip['uploader']}\n#warhammer40k", "video": url, "thumb": None,
            "bytes": len(data), "sha256": sha, "duration": DUR[sha], "source": clip["url"], "link": None, "published_at": None,
            "key": clip["key"], "tags": "", "hashes": clip["hashes"], "label": "x", "fit_score": 90,
            "added": Clock.T.isoformat(timespec="seconds")}
    q["items"].append(item)
    return item


pq.Release = Rel
buffer.CHUNK = 1000
buffer.time.sleep = lambda s: None
pq.choose, pq.add, pool.candidates = choose, add, lambda *a, **k: []
planned.load = lambda: []
leftout.learn = lambda cfg: None                            # (it would look at videos on TikTok: comments_test.py does that)
main.WORK = state.ROOT / "work_test"
cfg = state.load_config()
cfg["post_times"], cfg["targets"]["tiktok"]["queue_size"] = ["13:00", "16:00", "22:00"], 21      # the saved queue these cases start from: 21 clips, three a day
cfg["variety"].update(voice_every_days=0, meme_every_days=0, style_every_days={})      # voice-overs and the mix of styles have their own tests: voice_test.py, mix_test.py
HIST, QUEUE = state.HISTORY.read_text(), pq.QUEUE.read_text()


def run(w, hist, minutes=0, prepare=True, now_count=0):
    Clock.T += timedelta(minutes=minutes)
    w.tick()
    out, code = sys.stdout, 0
    sys.stdout = out if os.environ.get("SHOW") else open(os.devnull, "w")
    try:
        pq.run(cfg, hist, now_count=now_count, prepare=prepare)
    except SystemExit as e:
        code = e.code
    finally:
        sys.stdout = out
    return json.loads(pq.QUEUE.read_text()), code


ok = [0, 0]


def check(what, good, detail=""):
    ok[not good] += 1
    show = detail != "" and (not good or os.environ.get("ALL"))
    print(("PASS  " if good else "FAIL  ") + what + (f"  [{detail}]" if show else ""))


def start(at=(2026, 12, 22, 12, 45)):
    Clock.T = real(*at, tzinfo=timezone.utc)
    w = World()
    return w, fresh(w)


def ids(l):
    return [i["id"] for i in l]


def by_id(q, x):
    return next((i for i in q["auto"] + q["items"] if i["id"] == x), {})


MORNING = (2026, 12, 22, 10, 0)
os.environ["GITHUB_ACTIONS"] = "true"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def cases():
    before = json.loads(QUEUE)["items"]
    first = before[0]
    w, hist = start()
    q, code = run(w, hist)                                  # 13:45 Paris: the 13:00 clip was not published by hand
    check("switch: Buffer has 9 clips", len(q["auto"]) == 9 and len(w.creates) == 9 and code == 0, (len(q["auto"]), len(w.creates), code))
    check("switch: mode auto, 21 clips in all, the same ones", q["mode"] == "auto" and sorted(ids(q["items"] + q["auto"])) == sorted(ids(before)), q["mode"])
    check("steps: all ticked by the bot", q["setup"] == {"account": True, "tiktok": True, "key": True, "given": True}, q["setup"])
    late = by_id(q, first["id"])
    check("switch: the 13:00 clip that you did not publish goes out soon", bool(late.get("auto")) and 0 < late["ts"] - Clock.T.timestamp() < 3 * 3600, late["at"])
    check("switch: the others keep their time", all(by_id(q, i["id"])["at"] == i["at"] for i in before[1:]))
    check("switch: the exact caption, video and time reach Buffer", all(any(
        c[2] == i["caption"] and c[3] == i["sha256"] and pq.when(c[1]).timestamp() == i["ts"] for c in w.creates) for i in q["auto"]))
    check("switch: an app that does not know \"auto\" sees none of them", not set(ids(q["auto"])) & set(ids(q["items"])))
    gaps = sorted(i["ts"] for i in q["auto"] + q["items"])
    check("switch: 45 minutes at least between two posts", min(b - a for a, b in zip(gaps, gaps[1:])) >= 2700)
    n = len(w.asks)
    q, _ = run(w, hist, 2)
    check("next run: nothing given twice, 2 requests", len(w.creates) == 9 and len(w.asks) - n == 2, len(w.asks) - n)
    n = len(w.asks)
    q, _ = run(w, hist, 60, prepare=False)
    pub = [i for i in q["items"] if i["state"] == "published"]
    check("published: seen on the profile; Buffer is only asked for the comments", ids(pub) == [first["id"]] and "/video/" in pub[0]["link"] and [k for _, k in w.asks[n:]] == ["engagementInbox"], w.asks[n:])
    check("published: in the history, with its slot", any(p["key"] == first["key"] and p["results"]["tiktok"].isdigit() for p in hist["posted"]) and late["at"] in hist["post_slots"])
    check("check only: Buffer keeps its clips", len(q["auto"]) == 8 and q["mode"] == "auto", (len(q["auto"]), q["mode"]))
    q, _ = run(w, hist, 30)
    ready = [i for i in q["items"] if i["state"] == "ready"]
    check("next run: a new clip takes the free place", len(q["auto"]) == 9 and len(w.creates) == 10 and len(q["auto"]) + len(ready) == 21, (len(q["auto"]), len(ready)))
    bot = json.loads(appdata.BOT.read_text())
    check("bot.json: automatic mode, 21 clips waiting", bot["mode"] == "buffer" and len(bot["queue"]) == 21, (bot["mode"], len(bot["queue"])))
    check("goal: counted", q["goal"]["done"] == 1, q["goal"])

    for rights in ("no files", "no posts", "refused"):
        w, hist = start(MORNING)
        w.rights = rights
        q, code = run(w, hist)
        check(f"key without every right ({rights}): said at once, the phone keeps the clips", code == 1 and not q["auto"]
              and "toutes les permissions" in q.get("stopped", "") and sum(i["state"] == "ready" for i in q["items"]) == 21
              and any(x[2] == "failed" and "arrêtée" in x[3] for x in w.log if len(x) > 3), (code, q.get("stopped"), w.log[-3:]))
        w.rights = "all"
        q, code = run(w, hist, 5)
        check("...and a new key repairs it", code == 0 and len(q["auto"]) == 9 and not q.get("stopped") and all(q["setup"].values()), (code, q.get("stopped"), q["setup"]))

    w, hist = start(MORNING)
    w.disconnected = True
    q, code = run(w, hist)
    check("TikTok missing in Buffer: this step is not ticked, the others are", q["setup"] == {"account": True, "key": True, "tiktok": False, "given": True, "problem": "tiktok"}, q["setup"])
    w.disconnected, w.key = False, False
    q, code = run(w, hist, 5)
    check("refused key: this step is not ticked any more", q["setup"]["key"] is False and q["setup"]["problem"] == "key", q["setup"])
    w.key = True
    q, code = run(w, hist, 5)
    check("all repaired: all ticked", q["setup"] == {"account": True, "tiktok": True, "key": True, "given": True}, q["setup"])

    # what you pasted in the secret
    for name, pasted in (("the whole message", KEY + "\nVoici la clé donne le au bot toi même et aussi coche quand j'ai fais les étapes"),
                         ("text before it", "Voici la clé : " + KEY), ("with its name and quotes", f'BUFFER_API_KEY="{KEY}"'), ("with spaces", f"  {KEY} \r\n")):
        w, hist = start(MORNING)
        os.environ["BUFFER_API_KEY"] = pasted
        q, code = run(w, hist)
        check(f"secret: {name}, the key is found", code == 0 and len(q["auto"]) == 9 and all(q["setup"].values()), (code, q.get("stopped")))
    w, hist = start(MORNING)
    os.environ["BUFFER_API_KEY"] = "Voici la clé donne le au bot, https://publish.buffer.com/settings/api"
    q, code = run(w, hist)
    check("secret: without a key, this step is to do again and Buffer is not asked", q["setup"]["given"] is False and q["setup"]["problem"] == "given" and "BUFFER_API_KEY" in q["stopped"] and not w.asks, (q["setup"], q.get("stopped")))
    os.environ["BUFFER_API_KEY"] = KEY
    q, code = run(w, hist, 5)
    check("secret: repaired, all ticked", all(q["setup"].values()) and "problem" not in q["setup"] and len(q["auto"]) == 9, q["setup"])

    # the relay: the first clips are given from my session, GitHub has no key yet
    import bridge
    bridge.datetime = Clock                                       # the test's clock, not the real one
    w, hist = start((2026, 12, 22, 13, 30))
    q0 = json.loads(pq.QUEUE.read_text())
    q0["items"][0].update(state="published", link="x", published_at="2026-12-22T14:06:12+01:00")
    hist["posted"].append({"key": first["key"], "url": "x", "title": first["title"], "uploader": first["creator"], "hashes": first["hashes"], "posted_at": "2026-12-22T14:06:12+01:00", "results": {"tiktok": "7722113953396018471"}, "errors": {}, "link": "x"})
    pq.QUEUE.write_text(json.dumps(q0))
    out, sys.stdout = sys.stdout, open(os.devnull, "w")
    got, link, failures = bridge.bridge(cfg, hist, look_only=True)
    same = pq.QUEUE.read_text() == json.dumps(q0)
    got, link, failures = bridge.bridge(cfg, hist)
    sys.stdout = out
    q = json.loads(pq.QUEUE.read_text())
    check("relay: a look changes nothing", same)
    check("relay: 9 clips given, from 16:00 on, each at its own time", failures == 0 and ids(q["auto"]) == ids(before[1:10]) and [i["at"] for i in q["auto"]] == [i["at"] for i in before[1:10]], [i["at"] for i in q["auto"]])
    check("relay: the last step is still to do", q["setup"] == {"account": True, "tiktok": True, "key": True, "given": False} and q["mode"] == "phone", (q["setup"], q["mode"]))
    del os.environ["BUFFER_API_KEY"]
    w.refuse[before[2]["caption"]] = "Something went wrong"
    n, asks = len(w.creates), len(w.asks)
    q, code = run(w, hist, 10)                                    # 14:40 UTC: GitHub's own run, without a key
    check("relay: GitHub without the key leaves them to Buffer", code == 0 and len(q["auto"]) == 9 and q["mode"] == "phone" and q["setup"]["given"] is False and q["setup"]["tiktok"] is True, (len(q["auto"]), q["mode"], q["setup"]))
    q, _ = run(w, hist, 90)
    check("relay: the 16:00 one went out and is recognised", by_id(q, before[1]["id"]).get("state") == "published", by_id(q, before[1]["id"]).get("state"))
    for _ in range(12):
        q, _ = run(w, hist, 120)
    x = by_id(q, before[2]["id"])
    check("relay: one that TikTok refused comes back to the phone", x and not x.get("auto") and x["state"] == "ready" and x["missed"] == 1, {k: x.get(k) for k in ("at", "auto", "state", "missed")})
    check("relay: without a key nobody asks Buffer", len(w.creates) == n and len(w.asks) == asks)
    os.environ["BUFFER_API_KEY"] = KEY
    q, code = run(w, hist, 30)
    texts = [c[2] for c in w.creates]
    given_again = sorted({t for t in texts if texts.count(t) > 1})
    check("relay: with the key GitHub goes on; only the refused one is given again", code == 0 and q["mode"] == "auto" and len(q["auto"]) == 9 and all(q["setup"].values()) and set(given_again) <= {before[2]["caption"]}, (code, q["mode"], len(q["auto"]), given_again))
    titles = [v["title"] for v in w.videos]
    check("relay: nothing published twice", len(titles) == len(set(titles)), len(titles))

    w, hist = start((2026, 12, 22, 12, 10))
    q, _ = run(w, hist)
    soon = by_id(q, first["id"])
    check("switch at 13:10: the 13:00 clip is given too and goes out soon", bool(soon.get("auto")) and 0 < soon["ts"] - Clock.T.timestamp() < 3 * 3600 and len(q["auto"]) == 9, (soon.get("at"), len(q["auto"])))

    w, hist = start(MORNING)
    run(w, hist)
    w.readable = False
    q, _ = run(w, hist, 150)
    pub = [i for i in q["items"] if i["state"] == "published"]
    check("profile unreadable: Buffer's own answer is enough", ids(pub) == [first["id"]] and "/video/" in pub[0]["link"], ids(pub))

    w, hist = start(MORNING)
    w.refuse[first["caption"]] = "Video duration is not supported"
    run(w, hist)
    q, _ = run(w, hist, 160)
    check("TikTok refuses the video: the clip is gone for good", by_id(q, first["id"]) == {} and first["key"] in hist["rejected"])
    extra = sorted(pq.when(c[1]) for c in w.creates if c[0] == Clock.T)
    others = [pq.when(i["at"]) for i in q["auto"] if pq.when(i["at"]) != extra[0]]
    check("...another one takes its place the same day, 45 minutes away from the others",
          extra[0] - Clock.T < timedelta(hours=3) and min(abs((extra[0] - x).total_seconds()) for x in others) >= 2700, str(extra[0]))
    check("...the app is told why", any(x[2] == "failed" and "duration" in x[4] and "remplacé à" in x[4] for x in w.log), w.log[-3:])

    w, hist = start(MORNING)
    w.refuse[first["caption"]] = "Something went wrong"
    run(w, hist)
    q, _ = run(w, hist, 160)
    mine = by_id(q, first["id"])
    check("unclear refusal: the same clip is tried again soon", mine.get("auto") and mine["refused"] == 1 and 0 < mine["ts"] - Clock.T.timestamp() < 3 * 3600, mine.get("at"))
    q, _ = run(w, hist, 200)
    check("...and a third time", by_id(q, first["id"]).get("refused") == 2)
    q, _ = run(w, hist, 200)
    check("...and dropped after the third refusal", by_id(q, first["id"]) == {} and first["key"] in hist["rejected"])

    w, hist = start(MORNING)
    w.refuse[first["caption"]] = "Please reconnect your account"
    run(w, hist)
    q, _ = run(w, hist, 160)
    check("connection problem: it does not count against the clip", by_id(q, first["id"]).get("refused", 0) == 0 and by_id(q, first["id"]) != {})

    alert = []
    for what, change in (("key refused", {"key": False}), ("TikTok disconnected in Buffer", {"disconnected": True}), ("another account", {"name": "someoneelse123"})):
        w, hist = start(MORNING)
        vars(w).update(change)
        q, code = run(w, hist)
        alert = [x for x in w.log if x[2] == "failed"]
        check(f"{what}: nothing sent, the phone keeps its reminders", not w.creates and bool(q["stopped"]) and ids(q["items"]) == ids(before) and not q["auto"])
        check(f"{what}: the app says so in French", bool(alert) and alert[0][3] == "Publication automatique arrêtée" and bool(
            re.search("Buffer (refuse|est relié)|TikTok est déconnecté", alert[0][4])), alert[:1])
    check("another account: its name is not written in full", bool(alert) and "someoneelse123" not in str(alert), alert)

    w, hist = start(MORNING)
    run(w, hist)
    w.key = False
    q, _ = run(w, hist, 60 * 5)
    pub = [i for i in q["items"] if i["state"] == "published"]
    check("key lost later: what Buffer already has still goes out and is confirmed", first["id"] in ids(pub) and len(q["auto"]) >= 7, len(q["auto"]))
    check("key lost later: the other clips are for the phone", bool(q["stopped"]) and all(not i.get("auto") for i in q["items"] if i["state"] == "ready"))

    w, hist = start(MORNING)
    run(w, hist)
    hist = fresh(w)
    q, _ = run(w, hist, 5)
    check("a run whose result was lost: nothing is given to Buffer twice", len(w.creates) == 9 and len(q["auto"]) == 9 and len({i["buffer"] for i in q["auto"]}) == 9, (len(w.creates), len(q["auto"])))

    w, hist = start(MORNING)
    w.limit = 4
    q, code = run(w, hist)
    check("Buffer's limit reached early: no error, the rest waits", len(q["auto"]) == 4 and code == 0 and q["mode"] == "auto", (len(q["auto"]), code))

    w, hist = start(MORNING)
    run(w, hist)
    gone = next(p for p in w.posts.values() if p["text"] == before[2]["caption"])
    del w.posts[gone["id"]]
    q, _ = run(w, hist, 30)
    check("missing in Buffer once: still trusted", by_id(q, before[2]["id"]).get("auto") is True)
    q, _ = run(w, hist, 30)
    check("deleted in Buffer: forgotten, its time gets another clip", by_id(q, before[2]["id"]) == {} and before[2]["ts"] in [i["ts"] for i in q["auto"]] and before[2]["key"] in hist["rejected"])

    w, hist = start(MORNING)
    q, _ = run(w, hist)
    n = len(w.creates)
    third = sorted(q["items"], key=lambda i: i["ts"])[0]
    q, _ = run(w, hist, 5, now_count=1)
    mine = by_id(q, third["id"])
    check("mode \"now\": the next clip goes out at once", mine.get("auto") and mine["ts"] - Clock.T.timestamp() < 3 * 3600 and len(w.creates) == n + 1, (mine.get("at"), len(w.creates) - n))

    w, hist = start(MORNING)
    run(w, hist)
    w.links = False
    keep = w.profile
    appdata.read_profile = lambda cfg: {"account": keep()["account"], "videos": []}
    q, _ = run(w, hist, 200)
    check("sent but not on the profile: still being checked, not called published", first["id"] in ids(q["auto"]) and any(x[2] == "confirming" for x in w.log))
    q, _ = run(w, hist, 60 * 24)
    check("...after a day: the app is told, and it is never posted again", first["id"] not in ids(q["auto"]) and any(
        x[2] == "failed" and "jamais apparu" in x[4] for x in w.log) and any(p["key"] == first["key"] for p in hist["posted"]))

    w, hist = start(MORNING)
    w.paused = True
    q, _ = run(w, hist)
    check("queue paused in Buffer: the app is told", any("pause" in x[3] for x in w.log) and "pause" in q["stopped"])
    w.paused = False
    q, _ = run(w, hist, 5)
    check("queue on again: no more warning", "stopped" not in q and w.log[-1][2] == "clear", w.log[-1])

    w, hist = start(MORNING)
    run(w, hist)
    w.down = True
    q, _ = run(w, hist, 60)
    q, _ = run(w, hist, 60)
    check("Buffer does not answer twice: no alarm", "stopped" not in q and q["silent"] == 2 and len(q["auto"]) == 8 and not any(x[2] == "failed" for x in w.log), (q.get("silent"), len(q["auto"])))
    q, _ = run(w, hist, 60)
    check("three times: the app is told", bool(q["stopped"]) and any("arrêtée" in x[3] for x in w.log))
    w.down = False
    q, _ = run(w, hist, 5)
    check("Buffer answers again: everything goes on", "stopped" not in q and "silent" not in q and len(q["auto"]) == 9)

    w, hist = start(MORNING)
    run(w, hist)
    w.channel, w.posts = "c2", {}
    n = len(w.creates)
    q, _ = run(w, hist, 5)
    check("TikTok removed from Buffer and added again: the same clips are given again", len(w.creates) == n + 9 and sorted(ids(q["auto"])) == sorted(i["id"] for i in before[:9]))

    w, hist = start(MORNING)
    w.name, w.link = "Astra Q.", "https://www.tiktok.com/@astraquantinutum40k?lang=fr"
    q, _ = run(w, hist)
    check("Buffer shows another name but links to your page: accepted", len(q["auto"]) == 9)

    w, hist = start(MORNING)                                # two clips with the same caption, two weeks of life
    q = json.loads(pq.QUEUE.read_text())
    q["items"][1]["caption"], q["items"][1]["title"] = q["items"][0]["caption"], q["items"][0]["title"]
    pq.QUEUE.write_text(json.dumps(q))
    for _ in range(12):
        q, _c = run(w, hist, 300)
    texts = [p["text"] for p in w.posts.values()]
    check("two clips with the same caption: both go out, once each", texts.count(before[0]["caption"]) == 2 and len(
        [p for p in hist["posted"] if p["key"] in (before[0]["key"], before[1]["key"])]) == 2, texts.count(before[0]["caption"]))

    w, hist = start(MORNING)
    run(w, hist)
    os.environ["BUFFER_API_KEY"] = ""
    w.paused = True
    q, _ = run(w, hist, 60 * 16)
    os.environ["BUFFER_API_KEY"] = KEY
    mine = by_id(q, first["id"])
    check("key removed and Buffer stopped: the missed clip comes back to the phone", first["id"] in ids(q["items"]) and q["mode"] == "phone" and not mine.get("auto"), mine.get("at"))


def days(n):
    """n days, 6 runs a day at uneven times: every slot has its post, none twice, Buffer's limits respected."""
    w, hist = start((2026, 12, 22, 9, 0))
    t0 = time.time()
    runs = [(7, 27), (12, 26), (14, 40), (15, 26), (20, 40), (21, 26)]
    day0 = Clock.T.date()
    worst = 0
    for d in range(n):
        for h, m in runs:
            at = real(day0.year, day0.month, day0.day, h, m, tzinfo=timezone.utc) + timedelta(days=d)
            if at < Clock.T or d % 50 == 20 and h != 20:    # some days GitHub hardly runs at all
                continue
            run(w, hist, (at - Clock.T).total_seconds() / 60)
            worst = max(worst, sum(p["status"] == "scheduled" for p in w.posts.values()))
    slots = [s for d in range(n + 1) for s in campaign.slot_times(cfg, day0 + timedelta(days=d))
             if real(2026, 12, 22, 12, 30, tzinfo=timezone.utc) < s <= Clock.T - timedelta(hours=1)]
    got = sorted(real.fromisoformat(v["t"]) for v in w.videos)
    miss = [s for s in slots if not any(abs((g - s).total_seconds()) < 300 for g in got)]
    texts = [v["title"] for v in w.videos]
    check(f"{n} days: one post at each of the {len(slots)} posting times", not miss, [str(x) for x in miss[:3]])
    check(f"{n} days: {len(texts)} posts, none twice", len(set(texts)) == len(texts))
    check(f"{n} days: never more than 10 waiting in Buffer", worst <= 10, worst)
    asks = [a[0] for a in w.asks]
    month = max(sum(a <= x < a + timedelta(days=30) for x in asks) for a in asks[::25])
    day = max(sum(a <= x < a + timedelta(days=1) for x in asks) for a in asks[::5])
    check(f"{n} days: {month} requests at most in 30 days (allowed: 1000), {day} in a day (600)", month < 900 and day < 300)
    print(f"({time.time() - t0:.0f} s)")


{"cases": cases, "days": lambda: days(int(sys.argv[2]))}[sys.argv[1] if len(sys.argv) > 1 else "cases"]()
print(f"{ok[0]} passed, {ok[1]} failed")
