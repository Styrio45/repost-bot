"""Without a key for Buffer: the queue for the phone, the files on GitHub, what the profile says. (in a copy of the repo)"""
import json, os, subprocess, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.getcwd())
os.environ.update(GITHUB_REPOSITORY="me/repo", GITHUB_TOKEN="tok"); os.environ.pop("BUFFER_API_KEY", None)
from bot import phonequeue as pq, state, status, appdata, pool
import bot.main as main
ASSETS, FAIL, NEXT, SLOTS = {}, [0], [100], []
class R:
    def __init__(s, code, body=None): s.status_code, s._b, s.text = code, body, json.dumps(body)
    def json(s): return s._b
    def raise_for_status(s): assert s.status_code < 400, s.status_code
REL = [False]
def get(url, headers=None, timeout=None, params=None):
    if url.endswith("/releases/tags/queue"): return R(200, {"id": 7}) if REL[0] else R(404, {})
    if url.endswith("/releases/7/assets"):
        items = [{"name": n, "id": i} for n, i in ASSETS.items()]; k = (params["page"] - 1) * 100
        return R(200, items[k:k + 100])
    raise AssertionError(url)
def post(url, headers=None, timeout=None, json=None, params=None, data=None):
    assert headers["Authorization"] == "Bearer tok"
    if url.endswith("/releases"): REL[0] = True; return R(201, {"id": 7})
    assert url == "https://uploads.github.com/repos/me/repo/releases/7/assets", url
    if FAIL[0]: return R(502, {"message": "bad gateway"})
    if params["name"] in ASSETS: return R(422, {})
    assert len(data.read()) > 100; NEXT[0] += 1; ASSETS[params["name"]] = NEXT[0]
    return R(201, {"browser_download_url": f"https://github.com/me/repo/releases/download/queue/{params['name']}"})
def delete(url, headers=None, timeout=None):
    i = int(url.rsplit("/", 1)[1])
    for n in [n for n, v in ASSETS.items() if v == i]: del ASSETS[n]
class Req: pass
from bot import storage; storage.requests = Req(); storage.requests.get, storage.requests.post, storage.requests.delete = get, post, delete
status.update = lambda slot, st, *a, **k: SLOTS.append((str(slot), st, k.get("detail") or (a[2] if len(a) > 2 else "")))
main.WORK = state.ROOT / "work_test"; main.WORK.mkdir(exist_ok=True)
N = [0]
def pick(cfg, hist, n, extra=None, exclude=None, day=None, cands=None, only=None):
    N[0] += 1; i = N[0]; f = main.WORK / f"tiktok_{i}.mp4"; main.WORK.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc=size=720x1280:rate=10:duration={3 + i % 5}",
                    "-f", "lavfi", "-i", f"sine=duration={3 + i % 5}", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(f)], check=True)
    assert f"tiktok:9{i}" not in (exclude or set())
    return [{"key": f"tiktok:9{i}", "url": f"https://www.tiktok.com/@artist{i}/video/9{i}", "title": f"Ork meme number {i}", "caption": f"Ork meme number {i}",
             "description": "x #warhammer40k #orks #fyp #waaagh #dakka", "uploader": f"artist{i}", "label": "meme", "fit_score": 90, "hashes": [], "path": str(f)}]
main.pick_clips = pick; pool.candidates = lambda c, h: []
PROFILE = [None]; appdata.read_profile = lambda cfg: PROFILE[0]
cfg, hist = state.load_config(), state.load_history(); n0 = len(hist["posted"]); cfg["variety"].update(voice_every_days=0, meme_every_days=0, style_every_days={})      # their tests: voice_test.py, mix_test.py
cfg["post_times"], cfg["targets"]["tiktok"]["queue_size"] = ["13:00", "16:00", "22:00"], 21
pq.QUEUE.write_text(json.dumps({"items": [], "auto": []}))              # nothing is ready yet
def q(): return json.loads(pq.QUEUE.read_text())
def video(item, vid, title=None, dur=None, t=None):
    t = t or datetime.now(timezone.utc)
    return {"id": str(vid), "t": t.isoformat(), "title": item["caption"] if title is None else title, "views": 5, "likes": 1, "comments": 0, "shares": 0, "saves": 0,
            "duration": int(item["duration"]) if dur is None else dur, "link": f"https://www.tiktok.com/@astraquantinutum40k/video/{vid}"}
def ok(name, cond, more=""): print(("PASS " if cond else "FAIL ") + name, more)
pq.run(cfg, hist)
a = q(); its = a["items"]
ok("21 clips, one per slot", len(its) == 21 and len({i["at"] for i in its}) == 21 and {i["at"][11:16] for i in its} == {"13:00", "16:00", "22:00"}, its[0]["at"] + " .. " + its[-1]["at"])
ok("ids, ts, files", all(i["id"].startswith("t9") and datetime.fromisoformat(i["at"]).timestamp() == i["ts"] for i in its) and len(ASSETS) == 42)
ok("each says what it is, for the mix of the feed", all(i["kind"] == "meme" for i in its), {i.get("kind") for i in its})
ok("5 hashtags at most", max(i["caption"].count("#") for i in its) <= 5, repr(its[0]["caption"]))
ok("original file kept (no re-encode)", all(i["bytes"] > 0 and len(i["sha256"]) == 64 for i in its))
before = pq.QUEUE.read_text(); pq.run(cfg, hist, prepare=False); pq.run(cfg, hist)
ok("nothing new: file untouched", pq.QUEUE.read_text() == before and N[0] == 21)
old = {"id": "1", "t": "2026-01-01T00:00:00+00:00", "title": "older video", "views": 1, "likes": 0, "comments": 0, "shares": 0, "saves": 0, "duration": 5, "link": "x"}
PROFILE[0] = {"account": {"username": "astraquantinutum40k", "followers": 10, "following": 1, "likes": 2, "videos": 2}, "videos": [video(its[0], 111, its[0]["caption"][:60]), old]}
pq.run(cfg, hist, prepare=False); b = {i["id"]: i for i in q()["items"]}
ok("seen on the profile", b[its[0]["id"]]["state"] == "published" and b[its[0]["id"]]["link"].endswith("/111") and sum(i["state"] == "published" for i in b.values()) == 1)
ok("history has it", len(hist["posted"]) == n0 + 1 and hist["posted"][-1]["results"] == {"tiktok": "111"} and SLOTS[-1][1] == "posted")
room = min(1, len(pq.free_slots(cfg, hist, q(), datetime.now(timezone.utc), days=8)))       # late in the evening every time of these eight days has its clip
pq.run(cfg, hist); c = q()["items"]
ok("one new clip prepared, video of the published one deleted", len(c) == 21 + room and f"{its[0]['id']}.mp4" not in ASSETS and f"{its[0]['id']}.jpg" in ASSETS)
ok("not confirmed twice", len(hist["posted"]) == n0 + 1)
ok("app data", json.loads((state.ROOT / "docs/data/bot.json").read_text())["mode"] == "phone" and json.loads((state.ROOT / "docs/data/tiktok.json").read_text())["videos"][0]["bot"])
def shift(item_id, hours, **more):
    d = q()
    for i in d["items"]:
        if i["id"] == item_id:
            t = datetime.now(timezone.utc) - timedelta(hours=hours); i["at"], i["ts"] = t.isoformat(timespec="seconds"), int(t.timestamp()); i["added"] = (t - timedelta(days=1)).isoformat(); i.update(more)
    pq.QUEUE.write_text(json.dumps(d))
x = c[2]["id"]; shift(x, 5); pq.run(cfg, hist, prepare=False)
i = next(i for i in q()["items"] if i["id"] == x); ok("5 h late: still there to publish", i["ts"] < datetime.now().timestamp() and "checked" in i)
shift(x, 13, checked=datetime.now(timezone.utc).isoformat()); pq.run(cfg, hist, prepare=False)
i = next(i for i in q()["items"] if i["id"] == x); ok("13 h late: moved to a free slot", i["ts"] > max(j["ts"] for j in its) - 9 * 3600 * 24 and i["ts"] > datetime.now().timestamp() and i["missed"] == 1, i["at"] + " " + SLOTS[-1][2])
shift(x, 13, checked=datetime.now(timezone.utc).isoformat()); pq.run(cfg, hist, prepare=False)
ok("second miss: dropped", all(i["id"] != x for i in q()["items"]) and "skipped" in hist["rejected"].get(c[2]["key"], ""))
y = c[3]["id"]; PROFILE[0] = None; shift(y, 30); pq.run(cfg, hist, prepare=False); ok("unreadable profile, 30 h: waits", any(i["id"] == y for i in q()["items"]))
shift(y, 50); pq.run(cfg, hist, prepare=False); ok("unreadable for 2 days: counted as published", all(i["id"] != y for i in q()["items"]) and hist["posted"][-1]["results"] == {"tiktok": "unverified"})
k = N[0]; pq.run(cfg, hist, now_count=1); d = q()["items"]; ok("extra clip right now", N[0] == k + 1 and any(abs(i["ts"] - datetime.now().timestamp()) < 120 for i in d))
FAIL[0] = 1
try: pq.run(cfg, hist); ok("failed uploads make a red run", False)
except SystemExit as e: ok("failed uploads make a red run", e.code == 1 and not any(str(v).startswith("could not") for v in hist["rejected"].values()))
A = {"title": "Moth Mortarion", "at": datetime.now(timezone.utc).isoformat(), "caption": "Moth Mortarion\nAll credits to @idio\n#warhammer40k", "creator": "idio", "duration": 20.0, "added": "2026-12-20T00:00:00+00:00"}; B = dict(A, title="Fulgrim again", caption="Fulgrim again\nAll credits to @idio\n#warhammer40k", duration=35.0)
v = [video(B, 5, dur=35, t=datetime.now(timezone.utc))]
ok("same creator, other clip: no confusion", pq.likeness(A, v[0]) == 0 and pq.likeness(B, v[0]) > 0)
ok("own video of yours: no match", pq.likeness(A, video(A, 6, "my painting table tour", dur=20)) == 0)
ok("caption edited, same length", pq.likeness(A, video(A, 7, "Mortarion the moth lol credits @idio #40k", dur=21)) > 0)
