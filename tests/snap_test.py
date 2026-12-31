"""Our Snapchat tool against a server that behaves as developers.snap.com says. Run from a copy of the repo."""
import base64, hashlib, json, os, random, re, subprocess, sys, tempfile, threading, time, uuid
from datetime import datetime, timedelta, timezone
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.getcwd())
from bot import snap, storage, vault
from bot.posters import snapchat
from bot.posters.snapchat import Refused, Stopped, Unsure
import datetime as dtm

UTC = timezone.utc
NOW = [datetime(2027, 1, 4, 6, 0, tzinfo=UTC)]
class Clock(datetime):
    @classmethod
    def now(cls, tz=None): return NOW[0].astimezone(tz) if tz else NOW[0]
snap.datetime = Clock
SLEPT = []
snapchat.time = type("T", (), {"sleep": staticmethod(SLEPT.append), "monotonic": staticmethod(lambda: NOW[0].timestamp())})

APP, SECRET = "7eacd8be-d6ac-41df-9129-c0f75a2c642d", "88aa1b8f7c0d21cd8e9f"
class Snap:
    def __init__(s):
        s.codes, s.refresh, s.access, s.media, s.posts, s.fail = {}, {}, {}, {}, [], []
        s.allowed, s.log, s.reject, s.rate = True, [], set(), 0
        s.users = {u: {"id": str(uuid.uuid4()), "name": u, "subs": n} for u, n in (("anime.zone", 38211), ("foot.zone", 31870), ("cars.zone", 900))}
    def code(s, user): c = "9-" + uuid.uuid4().hex; s.codes[c] = user; return c
    def token(s, user):
        a, r = "acc." + uuid.uuid4().hex, "ref." + uuid.uuid4().hex
        s.access[a] = (user, NOW[0] + timedelta(seconds=3600)); s.refresh = {k: v for k, v in s.refresh.items() if v != user} | {r: user}
        return {"access_token": a, "token_type": "Bearer", "expires_in": 3600, "refresh_token": r, "scope": "snapchat-profile-api"}
W = Snap()

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(s, *a): pass
    def out(s, code, j, **h):
        b = json.dumps(j).encode(); s.send_response(code); s.send_header("Content-Type", "application/json"); s.send_header("Content-Length", str(len(b)))
        for k, v in h.items(): s.send_header(k.replace("_", "-"), v)
        s.end_headers(); s.wfile.write(b)
    def err(s, code, e, why=""): s.out(code, {"request_id": "x", "request_status": "ERROR", "error_code": e, "debug_message": why, "display_message": why})
    def ok(s, **j): s.out(200, {"request_id": "x", "request_status": "SUCCESS", **j})
    def do_GET(s): s.go("GET")
    def do_POST(s): s.go("POST")
    def go(s, m):
        body = s.rfile.read(int(s.headers.get("Content-Length") or 0)); u = urlparse(s.path); q = parse_qs(u.query); p = u.path
        W.log.append((m, p))
        if p == "/login/oauth2/access_token":
            f = {k: v[0] for k, v in parse_qs(body.decode()).items()}
            if (f.get("client_id"), f.get("client_secret")) != (APP, SECRET): return s.out(401, {"error": "invalid_client", "error_description": "Bad client credentials"})
            if f["grant_type"] == "authorization_code":
                assert f["redirect_uri"] == "https://styrio45.github.io/repost-bot/snapchat.html"
                user = W.codes.pop(f["code"], None)
            else: user = W.refresh.get(f["refresh_token"])
            return s.out(200, W.token(user)) if user else s.out(400, {"error": "invalid_grant", "error_description": "Token was not recognised"})
        user, until = W.access.get((s.headers.get("Authorization") or "").removeprefix("Bearer "), (None, NOW[0]))
        if not user or until <= NOW[0]: return s.out(401, {"error": "invalid_token"})
        if not W.allowed: return s.err(403, "AUTHORIZATION_PERMISSION_DENIED", "client is not allowlisted")
        if W.rate: W.rate -= 1; return s.out(429, {}, Retry_After="7")
        if W.fail and re.search(W.fail[0][0], m + " " + p):
            what = W.fail.pop(0)[1]
            if what == 500: return s.out(500, {"oops": 1})
            if what == "lost": s.close_connection = True; s.connection.close(); return
            if what == "taken": W.quiet = True
        quiet = getattr(W, "quiet", False); W.quiet = False
        me = W.users[user]
        if p == "/v1/public_profiles/my_profile": return s.ok(public_profile={"id": me["id"], "snap_user_name": me["name"], "display_name": me["name"].title(), "profile_tier": "TIER_PUBLIC"})
        if p.startswith("/public/v1/public_profiles/"): return s.ok(public_profiles=[{"sub_request_status": "SUCCESS", "public_profile": {"id": me["id"], "subscriber_count": str(me["subs"])}}])
        r = re.fullmatch(r"(?:/us)?/v1/public_profiles/([0-9a-f-]{36})/(.+)", p)
        assert r, p
        if r[1] != me["id"]: return s.err(403, "AUTHORIZATION_PERMISSION_DENIED", "not your profile")
        path = r[2]
        if path == "media" and m == "POST":
            j = json.loads(body); key, iv = base64.b64decode(j["key"], validate=True), base64.b64decode(j["iv"], validate=True)
            assert j["type"] == "VIDEO" and j["name"] and len(key) == 32 and len(iv) == 16
            i = str(uuid.uuid4()); W.media[i] = {"key": key, "iv": iv, "parts": {}, "done": None, "at": NOW[0], "owner": user}
            add = f"/us/v1/public_profiles/{me['id']}/media/{i}/multipart-upload"
            return s.ok(media_id=i, add_path=add, finalize_path=add)
        r = re.fullmatch(r"media/([0-9a-f-]{36})/multipart-upload", path)
        if r:
            assert s.headers["Content-Type"].startswith("multipart/form-data")
            msg = BytesParser().parsebytes(b"Content-Type: " + s.headers["Content-Type"].encode() + b"\r\n\r\n" + body)
            f = {x.get_param("name", header="content-disposition"): x.get_payload(decode=True) for x in msg.get_payload()}
            x = W.media[r[1]]
            if f["action"] == b"ADD":
                n = int(f["part_number"]); assert 1 <= n <= 35 and 0 < len(f["file"]) <= 32 * 1024 * 1024, (n, len(f["file"]))
                x["parts"][n] = f["file"]
            else:
                assert f["action"] == b"FINALIZE" and sorted(x["parts"]) == list(range(1, len(x["parts"]) + 1))
                with tempfile.NamedTemporaryFile() as t:                    # their own command, the other way round
                    t.write(b"".join(x["parts"][n] for n in sorted(x["parts"]))); t.flush()
                    plain = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-nosalt", "-in", t.name, "-K", x["key"].hex(), "-iv", x["iv"].hex()], capture_output=True, check=True).stdout
                x.update(done=hashlib.sha256(plain).hexdigest(), count=len(x["parts"]), parts={})
            return s.ok()
        if path == "spotlights" and m == "POST":
            j = json.loads(body); x = W.media[j["media_id"]]
            assert x["done"] and x["owner"] == user and NOW[0] - x["at"] < timedelta(hours=24)
            assert len(j["description"].encode("utf-16-le")) // 2 <= 160 and re.fullmatch(r"[a-z]{2}_[A-Z]{2}", j["locale"])
            at = NOW[0]
            if "go_live_timestamp" in j:
                assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", j["go_live_timestamp"])
                at = datetime.fromisoformat(j["go_live_timestamp"].replace("Z", "+00:00"))
                if not NOW[0] < at <= NOW[0] + timedelta(days=30): return s.err(400, "VALIDATION_ERROR", "go_live_timestamp")
            i = "W7_" + uuid.uuid4().hex; W.posts.append({"id": i, "user": user, "text": j["description"], "at": at, "sha": x["done"], "sent": NOW[0]})
            if quiet: s.close_connection = True; s.connection.close(); return
            return s.ok(spotlight_id=i)
        live = lambda x: {"id": x["id"], "profile_id": me["id"], "title": re.sub(r"\s*#\S+", "", x["text"]), "hashtags": re.findall(r"#(\S+)", x["text"]), "duration": 21,
                          "created_at": x["at"].strftime("%Y-%m-%dT%H:%M:%S.240Z"), "status": "REJECTED" if x["text"] in W.reject else "LIVE" if NOW[0] >= x["at"] + timedelta(minutes=3) else "SUBMITTED"}
        mine = sorted((x for x in W.posts if x["user"] == user), key=lambda x: x["at"], reverse=True)
        if path == "spotlights": return s.ok(spotlights=[{"sub_request_status": "SUCCESS", "spotlight": live(x)} for x in mine if x["at"] <= NOW[0]][:int(q["limit"][0])], paging={})
        if path.startswith("spotlights/"):
            x = next((x for x in mine if x["id"] == path[11:]), None)
            return s.ok(spotlights=[{"sub_request_status": "SUCCESS", "spotlight": live(x)}]) if x else s.err(404, "NOT_FOUND", "no such spotlight")
        if path == "stats":
            assert q["assetType"] == ["SPOTLIGHT"]; start = int((q.get("cursor") or ["0"])[0]); page = mine[start:start + 10]
            return s.ok(granularity="LIFETIME", assets=[{"sub_request_status": "SUCCESS", "asset_type": "SPOTLIGHT", "asset_id": x["id"], "timeseries": [{"fields": [
                {"field": {"field_name": "SPOTLIGHT_VIEWS", "report_dimension": "DEFAULT"}, "stats": [{"value": str(1000 + k + start)}]},
                {"field": {"field_name": "SPOTLIGHT_SHARES", "report_dimension": "DEFAULT"}, "stats": [{"value": "7"}]}]}]} for k, x in enumerate(page)],
                paging={"next_page_id": str(start + 10)} if start + 10 < len(mine) else {})
        raise AssertionError((m, p))

srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{srv.server_port}"; snapchat.LOGIN, snapchat.API = base + "/login/oauth2/access_token", base
T = Path(tempfile.mkdtemp(dir=os.environ.get("SNAPTMP"))); snapchat.STATE, snap.FILE, snap.STOCK, snap.WORK = T / "state.enc", T / "snap.json", T / "snapstock.json", T / "work"
VIDEOS = {}
def fetch(i, folder):
    folder.mkdir(exist_ok=True); p = folder / f"{i['id']}.mp4"; p.write_bytes(VIDEOS[i["video"]]); return str(p)
snap.fetch = fetch
good = bad = 0
def ok(what, cond, more=""):
    global good, bad
    good, bad = good + bool(cond), bad + (not cond)
    if not cond: print("FAILED", what, more)
def stops(step, f):
    try: f(); return False
    except Stopped as e: return e.step == step
CFG = {"timezone": "Europe/Paris", "snapchat": {"ahead_hours": 24, "locale": "en_US", "accounts": [{"id": "anime", "title": "Animé", "icon": "star"}, {"id": "foot", "title": "Football", "icon": "ball"}]}}
snap.load_config = lambda: CFG
def reset(link=()):
    global W
    W = Snap(); SLEPT.clear(); NOW[0] = datetime(2027, 1, 4, 6, 0, tzinfo=UTC)
    for f in (snapchat.STATE, snap.FILE): f.unlink(missing_ok=True)
    os.environ["SNAP_KEYS"] = APP + "\n" + SECRET
    for who, user in link: assert "est relié" in linked(who, user), linked
    for who, user in link: assert "C'est noté" in yes(who, "someone")[0]
def linked(who, user, code=None):
    os.environ.update(TITLE=f"Relier Snapchat : {who}", BODY=f"Appuie sur Create.\n\n```\n{code or W.code(user)}\n```\n")
    said, fine = snap.main("link"); return said
def item(k, at, text=None, data=None):
    data = data or os.urandom(5000 + k); url = f"v{k}"; VIDEOS[url] = data
    return {"id": f"c{k}", "video": url, "caption": text or f"Clip {k} (via @someone) #anime #c{k}", "at": at.isoformat(), "state": "ready", "creator": "someone"}
def yes(who, name): os.environ.update(TITLE=f"Relier Snapchat : accord {who} {name}", BODY="Ne change rien : appuie sur « Create »."); return snap.main("link")
def state(): return json.loads(snap.FILE.read_text())
def put(who, items): d = snap.load(CFG); next(a for a in d["accounts"] if a["id"] == who)["items"] = items; snap.save(d)
def items(who): return next(a for a in state()["accounts"] if a["id"] == who)["items"]

# --- 1. the two keys, however they were pasted
reset()
for text in (f"{APP}\n{SECRET}", f"Client ID : {APP}\nClient Secret Key : {SECRET}", f"{SECRET} {APP}", f"Voilà les clés {APP.upper()} et {SECRET}, l'adresse est https://styrio45.github.io/repost-bot/snapchat.html merci",
             f"Snap Client ID\n{APP}\nSnap Client Secret Key\n{SECRET}\nhttps://accounts.snapchat.com/login/oauth2/authorize"):
    os.environ["SNAP_KEYS"] = text; k = snapchat.keys(); ok("keys", (k[0].lower(), k[1]) == (APP, SECRET), k)
for text in ("", APP, SECRET, "bonjour", f"{APP}\nhttps://styrio45.github.io/repost-bot/snapchat.html"):
    os.environ["SNAP_KEYS"] = text; ok("keys missing", stops("given", snapchat.keys), text)
# --- 2. check
reset(); snap.main("check"); d = state(); ok("check: ticks", d["setup"] == {"pro": True, "app": True, "given": True} and d["client_id"] == APP, d)
os.environ["SNAP_KEYS"] = APP + "\nffffffffffffffffffff"; said, fine = snap.main("check"); d = state()
ok("check: wrong secret", d["setup"]["given"] is False and d["setup"]["problem"] == "given" and "refuse nos clés" in d["stopped"] and "refuse" in said, d)
os.environ["SNAP_KEYS"] = ""; said, fine = snap.main("check"); d = state(); ok("check: no key yet, nothing is wrong", fine and "problem" not in d["setup"] and "stopped" not in d and not d["setup"].get("given") and "SNAP_KEYS" in said, (said, d))
reset(); os.environ["SNAP_KEYS"] = ""; snap.main("check"); d = state(); ok("check: never started", d["setup"] == {} and "stopped" not in d, d)
os.environ["SNAP_KEYS"] = APP + "\n" + SECRET; snap.main("check"); os.environ["SNAP_KEYS"] = ""; snap.main("check"); d = state(); ok("check: the keys disappeared", d["setup"]["problem"] == "given" and d["setup"]["given"] is False and "SNAP_KEYS" in d["stopped"], d)
os.environ["SNAP_KEYS"] = APP + "\nffffffffffffffffffff"; snap.main("check"); ok("check: wrong keys, never given before", state()["setup"]["problem"] == "given")
def verify(keys):
    os.environ.update(SNAP_KEYS=keys, TITLE="Relier Snapchat : clés", BODY="Ne change rien : appuie sur « Create »."); return snap.main("link")
reset(); said, fine = verify(""); d = state(); ok("Vérifier: no keys", fine and said.startswith("Pas encore") and "SNAP_KEYS" in said and d["setup"] == {}, (said, d["setup"]))
said, fine = verify(APP + "\nffffffffffffffffffff"); d = state(); ok("Vérifier: wrong keys", fine and "refuse nos clés" in said and d["setup"]["problem"] == "given", (said, d["setup"]))
said, fine = verify(APP + "\n" + SECRET); d = state(); ok("Vérifier: right keys", fine and "sont bonnes" in said and d["setup"] == {"pro": True, "app": True, "given": True} and d["client_id"] == APP and "stopped" not in d and not any(a["linked"] for a in d["accounts"]), (said, d))
was = snap.FILE.read_text(); NOW[0] += timedelta(hours=1); snap.main("check"); ok("nothing new: the file does not change", snap.FILE.read_text() == was)
os.environ["SNAP_KEYS"] = ""; snap.main("check"); ok("something new: it changes", snap.FILE.read_text() != was)
os.environ["SNAP_KEYS"] = APP + "\n" + SECRET; os.environ.update(TITLE="Relier Snapchat : cles", BODY="x"); said, fine = snap.main("link"); ok("unknown account", said.startswith("Pas encore") and "il manque" in said, said)
os.environ["SNAP_KEYS"] = APP + "\n" + SECRET; snap.main("check"); d = state(); ok("check: repaired", d["setup"]["given"] and "problem" not in d["setup"] and "stopped" not in d, d)
ok("the secret is not in what the app reads", SECRET not in snap.FILE.read_text())
# --- 3. linking
reset(); said = linked("anime", "anime.zone"); d = state(); a = d["accounts"][0]
ok("link", said == "@anime.zone est relié ✅ Le bot peut publier dessus." and a["linked"] and a["followers"] == 38211 and d["setup"]["approved"], (said, a))
raw = snapchat.STATE.read_bytes(); ok("token unreadable", b"ref." not in raw and W.users["anime.zone"]["id"].encode() not in raw and "ref." not in snap.FILE.read_text())
ok("same account twice", "déjà relié" in linked("foot", "anime.zone") and not state()["accounts"][1]["linked"])
d = snap.load(CFG); d["accounts"][1]["name"] = "@foot.zone"; snap.save(d)
ok("wrong account open", "est ouvert sur @cars.zone" in linked("foot", "cars.zone") and not state()["accounts"][1]["linked"])
ok("old code", "ne marche plus" in linked("foot", "foot.zone", code="9-old"))
ok("no code", "il manque" in (os.environ.update(BODY="rien"), snap.main("link"))[1][0]); ok("unknown account", "il manque" in linked("cars", "cars.zone"))
W.allowed = False; said = linked("foot", "foot.zone"); d = state(); ok("not allowed yet", "n'a pas ouvert l'accès" in said and d["setup"]["problem"] == "approved" and not d["accounts"][1]["linked"], (said, d["setup"]))
W.allowed = True; ok("allowed", "@foot.zone est relié" in linked("foot", "foot.zone") and "problem" not in state()["setup"]); ok("first one still there", len(snapchat.tokens()) == 2)
# --- 4. tokens
reset([("anime", "anime.zone")]); before = snapchat.tokens()["anime"]["token"]; snap.main("publish"); snap.main("check")
ok("a new refresh token is kept", snapchat.tokens()["anime"]["token"] != before and W.refresh.get(snapchat.tokens()["anime"]["token"]) == "anime.zone")
acc = snapchat.Account("anime"); acc.spotlights(); NOW[0] += timedelta(minutes=58); acc._until += 9999; NOW[0] += timedelta(minutes=5); acc.spotlights(); ok("token over in the middle: goes on", True)
W.refresh.clear(); snap.main("check"); a = state()["accounts"][0]; ok("you removed our app", not a["linked"] and "relie-le" in a["problem"], a)
ok("linked again", "est relié" in linked("anime", "anime.zone") and "problem" not in state()["accounts"][0])
os.environ["SNAP_KEYS"] = APP + "\n" + "0" * 20; ok("another secret reads nothing", snapchat.tokens() == {})
# --- 5. files, whole after encryption and cutting
reset([("anime", "anime.zone")]); acc = snapchat.Account("anime"); acc.who(); P = snapchat.PART
for size, parts in ((1, 1), (15, 1), (16, 1), (17, 1), (4_000_003, 1), (P, 1), (P + 1, 2), (2 * P + 777, 3)):
    data = random.Random(size).randbytes(size); f = T / "f.mp4"; f.write_bytes(data); m = W.media[acc.upload(str(f))]
    ok(f"file of {size}", m["done"] == hashlib.sha256(data).hexdigest() and m["count"] == parts, m["count"])
# --- 6. publishing
def day(h, plus=0): return datetime(2027, 1, 4, h, 0, tzinfo=UTC) + timedelta(days=plus)
reset([("anime", "anime.zone"), ("foot", "foot.zone")]); clips = [item(k, day(h, n)) for k, (n, h) in enumerate((n, h) for n in range(3) for h in (12, 15, 21))]
put("anime", clips); put("foot", [item(50, day(13))]); snap.main("publish")
ok("a day ahead, on the right account", [(p["user"], p["at"]) for p in W.posts] == [("anime.zone", day(12)), ("anime.zone", day(15)), ("anime.zone", day(21)), ("foot.zone", day(13))], [(p["user"], str(p["at"])) for p in W.posts])
ok("the right files", [p["sha"] for p in W.posts] == [hashlib.sha256(VIDEOS[v]).hexdigest() for v in ("v0", "v1", "v2", "v50")])
snap.main("publish"); ok("a second run gives nothing twice", len(W.posts) == 4)
NOW[0] = day(13) + timedelta(minutes=20); snap.main("publish"); i = items("anime"); ok("live, with its link and views", i[0]["state"] == "live" and i[0]["link"].endswith(W.posts[0]["id"]) and i[0]["views"] >= 1000 and i[0]["shares"] == 7 and i[1]["state"] == "given", i[0])
ok("the next ones are given", len(W.posts) == 5 and items("foot")[0]["state"] == "live")
# late: GitHub was off for a day and a half
NOW[0] = day(18, 1) + timedelta(minutes=5); snap.main("publish"); given = sorted(p["at"] for p in W.posts if p["user"] == "anime.zone" and p["sent"] == NOW[0])
ok("late ones: apart, never together", len(given) == 4 and all(b - a >= timedelta(minutes=45) for a, b in zip(given, given[1:])), [str(x) for x in given])
# refused, deleted, lost answers
reset([("anime", "anime.zone")]); put("anime", [item(1, day(8)), item(2, day(10)), item(3, day(12)), item(4, day(14))]); W.reject.add("Clip 1 (via @someone) #anime #c1"); snap.main("publish"); W.posts = [p for p in W.posts if "#c2" not in p["text"]]
NOW[0] = day(11); snap.main("publish"); i = {x["id"]: x for x in items("anime")}; ok("refused by Snapchat", i["c1"]["state"] == "refused" and i["c1"]["why"] == "refusée par Snapchat", i["c1"]); ok("deleted by you", i["c2"]["state"] == "refused" and "introuvable" in i["c2"]["why"], i["c2"]); ok("the others go on", i["c3"]["state"] == i["c4"]["state"] == "given")
for what, count in (("taken", 1), (500, 0), ("lost", 0)):
    reset([("anime", "anime.zone")]); put("anime", [item(1, day(8))]); W.fail = [(r"POST .*/spotlights$", what)]; snap.main("publish"); ok(f"{what}: not sent twice", len(W.posts) == count and items("anime")[0]["state"] == "given", items("anime"))
    snap.main("publish"); ok(f"{what}: nor at the next run", len(W.posts) == count)
    NOW[0] = day(9); snap.main("publish"); ok(f"{what}: out once in the end", len(W.posts) == 1, len(W.posts)); NOW[0] = day(9) + timedelta(minutes=10); snap.main("publish"); ok(f"{what}: seen", items("anime")[0]["state"] == "live" and len(W.posts) == 1, items("anime"))
reset([("anime", "anime.zone")]); put("anime", [item(1, day(8))]); W.fail = [("POST .*/media$", 500), ("POST .*/multipart", "lost"), ("POST .*/multipart", 500)]; W.rate = 2; snap.main("publish"); ok("stumbles: tried again", len(W.posts) == 1 and 7 in SLEPT, SLEPT)
reset([("anime", "anime.zone"), ("foot", "foot.zone")]); put("anime", [item(1, day(8))]); put("foot", [item(2, day(8))]); W.refresh = {k: v for k, v in W.refresh.items() if v != "anime.zone"}; snap.main("publish")
ok("one account cut: the other goes on", [p["user"] for p in W.posts] == ["foot.zone"] and state()["accounts"][0]["problem"] and state()["accounts"][1]["linked"])
W.allowed = False; put("foot", [item(3, day(9))]); snap.main("publish"); d = state(); ok("Snap closes the access", d["setup"]["problem"] == "approved" and "n'a pas ouvert" in d["stopped"], d["setup"]); W.allowed = True; snap.main("publish"); ok("and opens it again", "problem" not in state()["setup"] and len(W.posts) == 2)
# --- 6b. nothing goes out before its creator said yes
reset([("anime", "anime.zone"), ("foot", "foot.zone")]); one = [item(k, day(8 + k)) | {"creator": c} for k, c in enumerate(("Ooomin", "someone", "", "ooomin", "nobody"))]; no_name = item(9, day(9)); del no_name["creator"]
put("anime", one + [no_name]); put("foot", [item(20, day(8)) | {"creator": "ooomin"}]); snap.main("publish"); sent = lambda: sorted((p["user"], re.search(r"#c(\d+)$", p["text"])[1]) for p in W.posts)
ok("no yes, no video: only the known yes and your own go out", sent() == [("anime.zone", "1"), ("anime.zone", "2")], sent()); ok("the others wait", [i["state"] for i in items("anime")] == ["ready", "given", "given", "ready", "ready", "ready"], items("anime"))
said, fine = yes("anime", "ooomin"); ok("the yes is noted", fine and "@ooomin est d'accord pour Animé" in said and state()["accounts"][0]["creators"][-1] == {"name": "ooomin", "link": "https://www.tiktok.com/@ooomin", "state": "yes"}, said)
snap.main("publish"); ok("then they go out, on that account only", sent() == [("anime.zone", k) for k in "0123"], sent())
said, fine = yes("anime", "OOOMIN"); ok("said twice: noted once", fine and len([c for c in state()["accounts"][0]["creators"] if c["name"].lower() == "ooomin"]) == 1)
d = snap.load(CFG); d["accounts"][0]["creators"].append({"name": "Other.One", "about": "x", "link": "https://www.tiktok.com/@Other.One/video/1", "state": "new"}); snap.save(d); yes("anime", "other.one"); ok("a creator of the list keeps what we know", state()["accounts"][0]["creators"][-1] == {"name": "Other.One", "about": "x", "link": "https://www.tiktok.com/@Other.One/video/1", "state": "yes"}, state()["accounts"][0]["creators"])
CFG["left_out"] = {snap.variety.hidden("ooomin")}; put("anime", [item(30, day(9)) | {"creator": "ooomin"}, item(31, day(9)) | {"creator": "other.one"}]); snap.main("publish")          # one of them asks, on TikTok, never to be reposted
ok("on the blacklist: their yes no longer counts, the others go on", [i["state"] for i in items("anime")] == ["ready", "given"] and [c["name"] for c in state()["accounts"][0]["creators"]].count("ooomin") == 0, items("anime"))
said, fine = yes("anime", "Ooomin"); ok("...and it cannot be noted again by mistake", fine and said.startswith("Pas encore : cet accord ne peut pas") and "noire" not in said and not any(c["name"].lower() == "ooomin" for c in state()["accounts"][0]["creators"]), said); CFG["left_out"] = set()
for title in ("accord cars someone", "accord anime @", "accord anime ", "accord anime a/b", "accord"):
    before = snap.FILE.read_text(); os.environ["TITLE"] = "Relier Snapchat : " + title; said, fine = snap.main("link"); ok("an unclear yes changes nothing: " + title, said.startswith("Pas encore") and fine and snap.FILE.read_text() == before, said)
os.environ["TITLE"] = "Relier Snapchat : accord anime @with.at"; ok("with its @ too", "@with.at est d'accord" in snap.main("link")[0])
r_ = subprocess.run([sys.executable, "-m", "bot.snap", "link"], capture_output=True, text=True, env=os.environ | {"TITLE": "Relier Snapchat : accord anime again.one", "ANSWER": os.environ["SNAPTMP"] + "/answer.txt"})
ok("the answer on GitHub: no bare @name", r_.returncode == 0 and "`@again.one` est d'accord" in Path(os.environ["SNAPTMP"], "answer.txt").read_text(), r_.stderr[-300:])
W.reject.clear()
# --- 6c. the reserve: every free place of the day ahead, three a day, two reposts for one quiz, and those you posted yourself
CFG["snapchat"]["times"] = ["13:00", "16:00", "22:00"]
def reserve(**who): snap.STOCK.write_text(json.dumps({"accounts": who}))
def quizz(k): i = item(k, day(0)); del i["at"], i["state"]; return i | {"creator": "", "title": f"Quiz {k}"}
def theirs(k, who): return quizz(k) | {"creator": who, "caption": f"Clip {k} (via @{who}) #anime #c{k}"}
paris = lambda t: t.astimezone(timezone(timedelta(hours=1))).strftime("%d %H:%M"); sent_ = lambda who="anime.zone": [(paris(p["at"]), re.search(r"#c(\d+)$", p["text"])[1]) for p in sorted(W.posts, key=lambda p: p["at"]) if p["user"] == who]
reset([("anime", "anime.zone")]); d = snap.load(CFG); d["accounts"][0]["creators"] = [{"name": n, "state": "yes"} for n in ("Aa", "Bb", "Cc")] + [{"name": "Dd", "state": "new"}]; snap.save(d)
reserve(anime=[quizz(1), quizz(2), theirs(3, "Dd"), theirs(4, "Aa"), theirs(5, "aa"), theirs(6, "Bb"), theirs(7, "Cc")], foot=[quizz(50)]); snap.main("publish")
ok("the three places of the day ahead", sent_() == [("04 13:00", "4"), ("04 16:00", "6"), ("04 22:00", "1")], sent_()); ok("nothing on an account that is not linked", not sent_("foot.zone")); snap.main("publish"); ok("a second run adds nothing", len(W.posts) == 3)
NOW[0] = day(12) + timedelta(minutes=30); snap.main("publish"); ok("the next place, a day ahead", sent_()[3:] == [("05 13:00", "7")], sent_()); NOW[0] = day(22); snap.main("publish"); ok("then its quiz comes back, never the same creator twice in a row", sent_()[4:] == [("05 16:00", "5"), ("05 22:00", "2")], sent_())
NOW[0] = day(23, 1); snap.main("publish"); ok("an empty reserve: nothing, and no error", len(W.posts) == 6 and not state().get("stopped"), sent_()); ok("the one of the creator who did not answer never went out", "3" not in [k for _, k in sent_()])
NOW[0] = day(9, 40); snap.main("publish"); ok("still in the reserve after a month: remembered, not used again", len(W.posts) == 6 and len(items("anime")) == 6); reserve(anime=[]); snap.main("publish"); ok("then forgotten", items("anime") == [])
reset([("anime", "anime.zone")]); reserve(anime=[quizz(k) for k in (1, 2, 3, 4, 5)]); os.environ["TITLE"] = "Relier Snapchat : postée anime c1"; NOW[0] = day(10); said, fine = snap.main("link"); ok("you posted one yourself", fine and "Quiz 1" in said and "deuxième fois" in said and items("anime")[0]["state"] == "posted", said)
snap.main("link"); ok("said twice: noted once", len(items("anime")) == 1); snap.main("publish"); ok("the bot never posts it, and three a day with yours", sent_() == [("04 13:00", "2"), ("04 16:00", "3")], sent_()); NOW[0] = day(23); snap.main("publish"); ok("the next day has its three", sent_()[2:] == [("05 13:00", "4"), ("05 16:00", "5")], sent_())
for title in ("postée anime c99", "postée cars c1", "postée anime", "postée anime ../x"):
    before = snap.FILE.read_text(); os.environ["TITLE"] = "Relier Snapchat : " + title; said, fine = snap.main("link"); ok("not a video that waits: " + title, said.startswith("Pas encore") and fine and snap.FILE.read_text() == before, said)
reset([("anime", "anime.zone")]); reserve(anime=[quizz(k) for k in range(1, 9)]); W.reject.clear(); W.fail = [("POST .*/media$", 500)] * 4; snap.main("publish"); ok("an upload that fails: tried again at the next run, at its time", len(W.posts) == 0 and items("anime")[0]["state"] == "ready", items("anime")); snap.main("publish"); ok("and nothing is skipped", sent_() == [("04 13:00", "1"), ("04 16:00", "2"), ("04 22:00", "3")], sent_())
# --- 6d. by hand: Snapchat has not opened the accounts, the phone gets the videos of the day ahead
def named(**names): d = snap.load(CFG); [a.update(name=names.get(a["id"], "")) for a in d["accounts"]]; snap.save(d)
hand = lambda who="anime": [(paris(datetime.fromisoformat(i["at"])), i["id"], i["state"]) for i in items(who)]
CFG["snapchat"]["by_hand"] = True; reset(); os.environ["SNAP_KEYS"] = ""; named(anime="anime.zone", foot="foot.zone"); ten = [quizz(k) for k in range(1, 11)]
reserve(anime=[theirs(30, "Dd")] + ten, foot=[quizz(50), quizz(51)]); snap.main("publish")
ok("by hand: the three places of the day ahead", hand() == [("04 13:00", "c1", "hand"), ("04 16:00", "c2", "hand"), ("04 22:00", "c3", "hand")], hand()); ok("by hand: the other account too", [x[1] for x in hand("foot")] == ["c50", "c51"], hand("foot"))
ok("by hand: the phone reads the time as a number", all(i["ts"] == datetime.fromisoformat(i["at"]).timestamp() for i in items("anime"))); ok("by hand: Snapchat hears nothing, nothing is wrong", not W.log and "problem" not in state()["setup"] and "stopped" not in state())
was = snap.FILE.read_text(); NOW[0] += timedelta(minutes=30); snap.main("publish"); ok("by hand: a second run changes nothing", snap.FILE.read_text() == was)
NOW[0] = day(13); snap.main("publish"); ok("by hand: the next place, a day ahead", hand()[3:] == [("05 13:00", "c4", "hand")], hand()); reserve(anime=ten[4:], foot=[])
os.environ["TITLE"] = "Relier Snapchat : postée anime c2"; said, fine = snap.main("link"); ok("by hand: you say it is published", fine and "C'est noté" in said and hand()[1][2] == "posted", (said, hand()))
NOW[0] = day(13, 2); snap.main("publish"); ok("by hand: two days after its time a video leaves the phone, and never comes back", [x[1] for x in hand()] == ["c2", "c3", "c4", "c5", "c6", "c7"], hand())
os.environ["SNAP_KEYS"] = APP + "\n" + SECRET; assert "est relié" in linked("anime", "anime.zone"); snap.main("publish"); ok("linked: what your phone has is not sent as well", sent_() == [] and "c7" in [x[1] for x in hand()], (sent_(), hand()))
NOW[0] = day(20, 2); snap.main("publish"); ok("linked: the free places go out by themselves", sent_() == [("07 16:00", "8")], sent_())
reset(); named(anime="", foot="foot.zone"); reserve(anime=ten, foot=ten); snap.main("publish"); ok("by hand: not on an account without a name", not hand() and len(hand("foot")) == 3); CFG["snapchat"]["by_hand"] = False; reset(); named(foot="foot.zone"); snap.main("publish"); ok("by hand can be turned off", not hand("foot"))
CFG["snapchat"].pop("times"); snap.STOCK.unlink()
# --- 7. descriptions
for title, who, tags in (("Gojo vs Sukuna", "editor", ["anime", "#JJK", "jjk", "gojo"]), ("🔥" * 200, "x", ["a"]), ("a" * 300, "someone_with_a_long_name", ["tag"] * 50), ("", "", ["x", "", "#"]), ("Titre  avec\nlignes", "", [f"motclef{k}" for k in range(60)])):
    t = snapchat.describe(title, who, tags); ok("description", len(t.encode("utf-16-le")) // 2 <= 160 and (not who or f"(via @{who})" in t) and "\n" not in t, t)
ok("description: text", snapchat.describe("Gojo vs Sukuna", "editor", ["anime", "#JJK", "jjk"]) == "Gojo vs Sukuna (via @editor) #anime #jjk")
# --- 8. sixty days, three accounts (one added on day 10), runs missed, network cut now and then
r = random.Random(4); reset([("anime", "anime.zone"), ("foot", "foot.zone")]); CFG["snapchat"]["accounts"] = CFG["snapchat"]["accounts"][:2]; n = 100; want = {}
for step in range(60 * 4):
    now = NOW[0]; now_day = step // 4
    if step == 40:
        CFG["snapchat"]["accounts"].append({"id": "cars", "title": "Voitures", "icon": "camera"}); ok("a new account: one line and one tap", "@cars.zone est relié" in linked("cars", "cars.zone")); yes("cars", "someone")
    if step % 4 == 0 and now_day < 57:
        d = snap.load(CFG)
        for a in d["accounts"]:
            for h in (12, 15, 21): n += 1; at = day(h, now_day + 2); a["items"].append(item(n, at)); want[f"c{n}"] = (a["id"], at)
        snap.save(d)
    if r.random() < .12: NOW[0] = now + timedelta(hours=6); continue                       # the run never happened
    if r.random() < .3: W.fail = [(r.choice(["POST .*/spotlights$", "POST .*/media$", "GET"]), r.choice([500, "lost", "taken"]))]
    snap.main("publish"); W.fail = []; NOW[0] = now + timedelta(hours=6)
got = {}
for p in W.posts: got.setdefault(re.search(r"#(c\d+)$", p["text"])[1], []).append(p)
names = {"anime": "anime.zone", "foot": "foot.zone", "cars": "cars.zone"}
ok("60 days: every video once", all(len(got.get(k, [])) == 1 for k in want) and len(got) == len(want), (len(want), len(got), [k for k in want if len(got.get(k, [])) != 1][:5]))
ok("60 days: on its account", all(got[k][0]["user"] == names[w[0]] for k, w in want.items() if k in got))
late = [k for k, w in want.items() if k in got and got[k][0]["at"] != w[1]]; ok("60 days: nearly all at their minute", len(late) < len(want) * .06, len(late))
for who in names.values():
    ts = sorted(p["at"] for p in W.posts if p["user"] == who); ok("60 days: apart", all(b - a >= timedelta(minutes=45) for a, b in zip(ts, ts[1:])), min(b - a for a, b in zip(ts, ts[1:])))
print(f"{good} passed, {bad} failed; 60 days: {len(want)} videos, {len(late)} moved, {len(W.log)} requests"); srv.shutdown(); sys.exit(bool(bad))
