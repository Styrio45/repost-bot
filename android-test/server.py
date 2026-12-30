"""Plays GitHub and TikTok for the debug build of the app, which sees this computer as 10.0.2.2:8000.

GitHub: the bot's queue.json, snap.json, slots.json, app.json (updates of the app) and the videos. TikTok: the public profile page. It also
serves the app's page: a small one, or the real one (docs/). Both run the JavaScript that the test sends.
"""
import hashlib
import json
import mimetypes
import random
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

URL = "http://10.0.2.2:8000"
ACCOUNT = "astraquantinutum40k"
CLIP = (Path(__file__).parent / "clip.mp4").read_bytes()
SITE = Path(__file__).resolve().parent.parent / "docs"

PAGE = """<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Test</title><style>body{background:#0f1115;color:#efefef;font:13px monospace;margin:14px}
pre{white-space:pre-wrap;word-break:break-all}</style><h3>Page de test : AstraNative.info()</h3><pre id="o"></pre><script>
var calls = 0, app = window.AstraNative;
function show() { document.getElementById("o").textContent = JSON.stringify(JSON.parse(app.info()), null, 1); }
window.onAstra = function () { calls++; show(); };
show();
</script></html>"""

LISTEN = """<script>
var waiting = null;
function ask(method, path, body, done) {
  var x = new XMLHttpRequest(); x.open(method, path); x.timeout = 8000;
  x.onloadend = function () { done(x.status === 200 ? x.responseText : ""); }; x.send(body);
  return x;
}
function loop() {
  waiting = ask("GET", "/next", null, function (code) {
    waiting = null;
    if (!code) return setTimeout(loop, 200);
    var said; try { said = String(eval(code)); } catch (e) { said = "ERROR " + e; }
    ask("POST", "/answer", said, loop);
  });
}
loop();
// Android 16 cuts the network of an app five seconds after you left it: what was on its way is lost, so ask again when
// you come back (and after the timeout, if it was cut at that very moment)
document.addEventListener("visibilitychange", function () { if (!document.hidden && waiting) waiting.abort(); });
</script>"""


def make_video(name: str, size: int) -> bytes:
    """A real MP4 of exactly that size, different for every name: clip.mp4, then a box of free space."""
    pad = size - len(CLIP)
    return CLIP + pad.to_bytes(4, "big") + b"free" + random.Random(name).randbytes(pad - 8)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, log: Path):
        super().__init__(("", 8000), Handler)
        self.items, self.slots, self.files, self.hits = [], {}, {}, []
        self.snaps = {}                                 # the videos of your Snapchat accounts: {"foot": [...]}
        self.app = {"version": 1, "url": ""}            # the newest version of the app
        self.damaged, self.slow = set(), {}             # videos sent wrong / bytes per second
        self.numbers = {"followerCount": 211, "heartCount": 2526, "videoCount": 8}
        self.profile = "ok"                             # "other": another page form, "down": an error
        self.site = {}                                  # the real page and its files, once real_page() asks
        self.ahead = 0.0                                # seconds: the phone's clock, moved forward by the test
        self.out, self.page = log.open("w", encoding="utf-8"), threading.Condition()
        self.turn, self.code, self.answer = 0, None, None
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def handle_error(self, request, client_address):        # the app was closed during an answer
        pass

    # ---------- GitHub ----------

    def clip(self, cid: str, ts: float, title: str, creator: str, state: str = "ready", **more) -> dict:
        """A clip like the ones of bot/phonequeue.py, with its own video."""
        data = make_video(cid, 3_000_000 + random.Random(cid).randrange(2_000_000))
        self.files[f"/videos/queue/{cid}.mp4"] = data
        at = datetime.fromtimestamp(int(ts), ZoneInfo("Europe/Paris")).isoformat(timespec="seconds")
        item = {"id": cid, "at": at, "ts": int(ts), "state": state, "title": title, "creator": creator,
                "caption": f"{title}\nAll credits to @{creator}\n#warhammer40k #40k #été #fyp 🔥",
                "video": f"{URL}/videos/queue/{cid}.mp4", "thumb": None, "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(), "duration": 3.0,
                "source": f"https://www.tiktok.com/@{creator}/video/1", "link": None, "published_at": None,
                "key": "tiktok:1", "tags": "", "hashes": ["0f0f"], "label": None, "added": at} | more
        self.items.append(item)
        return item

    def snap(self, account: str, cid: str, ts: float, title: str, state: str = "hand") -> dict:
        """A video like the ones of bot/snap.py, for this Snapchat account."""
        item = self.clip(cid, ts, title, "", state, caption=f"{title} 🤔 #quiz #été")
        self.items.remove(item)
        self.snaps.setdefault(account, []).append(item)
        return item

    def snapchat(self) -> str:
        """The bot's real file, with the videos of this test."""
        real = json.loads((SITE / "data/snap.json").read_text("utf-8"))
        for a in real["accounts"]:
            a.update(items=self.snaps.get(a["id"], []), linked=False)
        return json.dumps(real, ensure_ascii=False)

    def queue(self) -> str:
        updated = datetime.fromtimestamp(time.time() + self.ahead, timezone.utc).isoformat()
        alone = [i for i in self.items if i.get("auto") and i["state"] != "published"]      # go out by themselves
        return json.dumps({"updated": updated, "account": ACCOUNT, "mode": "auto" if alone else "phone",
                           "times": ["13:00", "16:00", "22:00"], "items": [i for i in self.items if i not in alone],
                           "auto": alone, "goal": {"start": None, "days": 190, "per_day": 3, "done": 0}}, ensure_ascii=False)

    def real_page(self) -> None:
        """From now on the app's page is the real one, with the bot's real data but this queue."""
        self.site = {"/" + f.relative_to(SITE).as_posix(): f for f in SITE.rglob("*") if f.is_file()}

    # ---------- TikTok ----------

    def profile_page(self) -> str:
        n = self.numbers | {"heart": self.numbers["heartCount"], "followingCount": 0, "diggCount": 0, "friendCount": 0}
        if self.profile == "other":
            return f'<html><script id="NEW_FORM">{{"user":{{"videoCount":{n["videoCount"]}}}}}</script></html>'
        data = {"webapp.app-context": {"language": "fr", "note": "x" * 150_000},
                "webapp.user-detail": {
                    "userInfo": {"user": {"id": "1", "uniqueId": ACCOUNT, "nickname": "Astra"},
                                 "stats": n, "statsV2": {k: str(v) for k, v in n.items()}, "itemList": []},
                    "shareMeta": {"title": "Astra"}, "statusCode": 0, "statusMsg": ""}}
        # another account's count comes first on purpose: only the parsed JSON gives the right one
        return ('<!DOCTYPE html><html lang="fr"><head><script>window.x = {"videoCount":999};</script></head><body>'
                '<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">'
                + json.dumps({"__DEFAULT_SCOPE__": data}, separators=(",", ":")) + "</script></body></html>")

    # ---------- the page inside the app ----------

    def js(self, code: str, timeout: float = 25) -> str:
        """Runs code in the page that is open in the app; its result as text."""
        with self.page:
            self.turn += 1                              # requests of a page that is gone get nothing
            self.code, self.answer = code, None
            self.page.notify_all()
            if not self.page.wait_for(lambda: self.answer is not None, timeout):
                self.code = None
                raise TimeoutError(f"the page in the app did not answer: {code}")
            return self.answer

    def next_code(self) -> str:
        with self.page:
            turn = self.turn
            if self.code is None:
                self.page.wait_for(lambda: self.turn != turn, 5)
                return ""
            return self.code                            # again if it asks again: Android cut its connection, the reply was lost

    # ---------- what the app asked ----------

    def asked(self, path: str, since: float = 0) -> int:
        """How many times the app asked for this path since that moment (time.monotonic())."""
        return sum(1 for t, p in list(self.hits) if t >= since and p.startswith(path))


class Handler(BaseHTTPRequestHandler):
    server: Server

    def reply(self, body: bytes, kind: str = "text/html; charset=utf-8", code: int = 200) -> None:
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        s, path = self.server, urlparse(self.path).path
        if path == "/next":
            return self.reply(s.next_code().encode())
        s.hits.append((time.monotonic(), path))
        if path == "/status.html":
            self.reply((s.site[path].read_bytes() if s.site else PAGE.encode()) + LISTEN.encode())
        elif path == "/data/queue.json" and s.items:
            self.reply(s.queue().encode(), "application/json")
        elif path == "/data/snap.json":
            self.reply(s.snapchat().encode(), "application/json")
        elif path == "/data/slots.json" and s.slots:
            self.reply(json.dumps({"slots": s.slots}).encode(), "application/json")
        elif path == "/data/app.json":
            self.reply(json.dumps(s.app).encode(), "application/json")
        elif path in s.files:                               # GitHub sends you to its storage, so do we
            self.send_response(302)
            self.send_header("Location", path.replace("/videos/", "/storage/") + "?signature=1")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif path.replace("/storage/", "/videos/") in s.files:
            self.video(path.replace("/storage/", "/videos/"))
        elif path == f"/profile/@{ACCOUNT}" and s.profile != "down":
            self.reply(s.profile_page().encode())
        elif path in s.site and path != "/data/queue.json":
            self.reply(s.site[path].read_bytes(), mimetypes.guess_type(path)[0] or "application/octet-stream")
        else:
            self.reply(b"not here", code=503 if path.startswith("/profile") else 404)

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        with self.server.page:
            self.server.answer, self.server.code = body, None
            self.server.page.notify_all()
        self.reply(b"ok")

    def video(self, path: str) -> None:
        s, data = self.server, self.server.files[path]
        if path in s.damaged:
            data = data[:-1] + bytes([data[-1] ^ 1])
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        for i in range(0, len(data), 65536):
            self.wfile.write(data[i:i + 65536])
            if path in s.slow:
                time.sleep(65536 / s.slow[path])

    def log_message(self, fmt, *args):
        if "/next" not in str(args[0]) and "/answer" not in str(args[0]):
            self.server.out.write(f"{time.strftime('%H:%M:%S')} {fmt % args}\n")
            self.server.out.flush()
