#!/usr/bin/env python3
"""Tests the Android app on an emulator: server.py plays GitHub and TikTok, adb plays your finger.

    python3 android-test/run.py OUT APP.apk FAKE_TIKTOK.apk FAKE_SNAPCHAT.apk NEWER_APP.apk OLD_RELEASE.apk

NEWER_APP is the same app with a higher number; OLD_RELEASE the real one (signed, real GitHub) with a
lower number.
One PASS, FAIL or SKIP line per check (SKIP: this virtual phone cannot do it, with the reason); the
exit code is 1 when one failed. OUT receives the screenshots, the phone's log and its state (dumpsys).
Long delays are skipped by moving the phone's clock.
"""
import base64
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from server import ACCOUNT, SITE, URL, Server

APP = "fr.astra.posts"
OUT, (APK, FAKE, SNAP, NEWER, OLD) = Path(sys.argv[1]), sys.argv[2:7]
SNAPCHAT = {a["id"]: a["name"] for a in json.loads((SITE / "data/snap.json").read_text("utf-8"))["accounts"]}
HOUR = 3600
NEWER_CODE = 1000                                           # the number of NEWER_APP
BROWSER = 86                                                # the oldest Chrome that can run docs/js
SEEN = 0.05                                                 # a 3D view that is drawn lights 15 to 50 % of its middle
STUCK = 1500                                                # ms without a new picture: you feel that the page is stuck
ONLY = os.environ.get("ONLY", "").split()                   # some tests only (first_start prepares the phone)
results: list[tuple[str, str, str]] = []


def note(result: str, what: str, detail="") -> None:
    results.append((result, what, str(detail)))
    print(f"{result}  {what}" + (f"  [{detail}]" if detail != "" else ""), flush=True)


def check(what: str, ok, detail="") -> bool:
    note("PASS" if ok else "FAIL", what, detail)
    if not ok:
        shot("FAIL")
    return bool(ok)


def wait(what, seconds: float = 30, every: float = 0.5):
    """Calls what() until it gives something true; returns its last value."""
    end = time.monotonic() + seconds
    while True:
        value = what()
        if value or time.monotonic() > end:
            return value
        time.sleep(every)


# ---------- the phone ----------

def adb(*args: str, timeout: float = 180) -> bytes:
    return subprocess.run(["adb", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout).stdout


def sh(command: str) -> str:
    return adb("shell", command).decode("utf-8", "replace").strip()


def now() -> float:
    return float(sh("echo $EPOCHREALTIME"))


def clock(t: float) -> None:
    """Moves the phone's clock forward to that moment (never back)."""
    if t > now() + 1:
        sh("date -u " + time.strftime("%m%d%H%M%Y.%S", time.gmtime(t)))


def shot(name: str) -> None:
    time.sleep(1)                                           # the screen of an emulator is slow to change
    n = len(list(OUT.glob("*.png"))) + 1
    (OUT / f"{n:02d}-{name}.png").write_bytes(adb("exec-out", "screencap -p"))


def start_phone(old_start: str = "") -> None:
    """Waits until the phone is on (again: not the start called old_start), then gets it ready."""
    if not wait(lambda: sh("getprop sys.boot_completed") == "1" and start_id() != old_start
                and "package:" in sh("pm path android"), 240, 1):
        sys.exit("the phone does not start: " + sh("getprop sys.boot_completed"))
    adb("root")
    wait(lambda: sh("id -u") == "0", 30)
    animations(False)
    for command in ("settings put global auto_time 0", "settings put global auto_time_zone 0",
                    "settings put global hide_error_dialogs 1", "settings put global verifier_verify_adb_installs 0",
                    "settings put system screen_off_timeout 1800000", "svc power stayon true",
                    "locksettings set-disabled true", "input keyevent KEYCODE_WAKEUP", "wm dismiss-keyguard"):
        sh(command)
    # a phone that has just started may forget it: every time in the log would be read one hour wrong
    wait(lambda: sh("cmd alarm set-timezone Europe/Paris; sleep 1; getprop persist.sys.timezone") == "Europe/Paris", 40)


def animations(on: bool) -> None:
    for scale in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
        sh(f"settings put global {scale} {int(on)}")


def start_id() -> str:
    return sh("cat /proc/sys/kernel/random/boot_id")


class Log:
    """The phone's log, copied to OUT/logcat.txt from the beginning to the end, over a restart too."""
    def __init__(self):
        self.path = OUT / "logcat.txt"
        self.off = 0, 0                                     # the part where the phone was going off
        self.start()

    def start(self) -> None:
        with self.path.open("ab") as f:
            subprocess.Popen(["adb", "logcat", "-b", "main", "-b", "system", "-b", "crash", "-b", "events",
                              "-v", "threadtime"], stdout=f, stderr=subprocess.DEVNULL)

    def mark(self) -> int:
        return self.path.stat().st_size

    def since(self, mark: int) -> list[str]:
        with self.path.open("rb") as f:
            f.seek(mark)
            return f.read().decode("utf-8", "replace").splitlines()

    def on(self) -> list[str]:
        """Everything, but not the moment where the phone goes off: Android then stops every app, whatever it does."""
        data = self.path.read_bytes()
        return (data[:self.off[0]] + data[self.off[1]:]).decode("utf-8", "replace").splitlines()


# ---------- what you see and touch ----------

def screen() -> list[dict]:
    """Every view on the screen: text, id, x and y of its centre."""
    for _ in range(4):
        xml = sh("rm -f /data/local/tmp/ui.xml; uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1; "
                 "cat /data/local/tmp/ui.xml")
        try:
            out = []
            for node in ET.fromstring(xml).iter("node"):
                x1, y1, x2, y2 = map(int, re.findall(r"-?\d+", node.get("bounds")))
                out.append({"text": node.get("text"), "id": node.get("resource-id"),
                            "x": (x1 + x2) // 2, "y": (y1 + y2) // 2})
            return out
        except ET.ParseError:                               # the screen was moving
            time.sleep(0.5)
    return []


def touch(view: dict) -> None:
    sh(f"input tap {view['x']} {view['y']}")


def tap(what: str, seconds: float = 20) -> bool:
    """Taps the view whose id ends with what."""
    view = wait(lambda: next((v for v in screen() if v["id"].endswith(what)), None), seconds)
    if view:
        touch(view)
    return bool(view)


def press(button: str, title: str) -> bool:
    """Opens the notifications and presses a button of the one with this title."""
    sh("cmd statusbar expand-notifications")
    time.sleep(0.7)
    pressed, end = False, time.monotonic() + 30
    while time.monotonic() < end:
        views = screen()
        titles = [v for v in views if v["text"] == title]
        below = [v for v in views if v["text"].casefold() == button.casefold() and titles and v["y"] > titles[0]["y"]]
        if below:
            touch(min(below, key=lambda v: v["y"]))
            pressed = True
            time.sleep(1.5)                                 # gone: it worked; still there: again
        elif pressed:
            return True
        elif titles:                                        # folded: unfold it
            arrows = [v for v in views if v["id"].endswith(":id/expand_button")]
            if arrows:
                touch(min(arrows, key=lambda v: abs(v["y"] - titles[0]["y"])))
            time.sleep(0.7)
    return pressed


def open_app() -> None:
    sh("cmd statusbar collapse")
    sh(f"am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n {APP}/.MainActivity")


def close_app() -> bool:
    """You leave the app, then Android ends its process to free memory (its alarms stay)."""
    sh("cmd statusbar collapse")
    sh("input keyevent KEYCODE_HOME")
    return bool(wait(lambda: not sh(f"am kill {APP}; pidof {APP}"), 40, 1))


def network(on: bool) -> bool:
    for kind in ("wifi", "data"):
        sh(f"svc {kind} {'enable' if on else 'disable'}")
    return bool(wait(lambda: (" 0% packet loss" in sh("ping -c 1 -W 1 10.0.2.2")) == on, 60, 1))


def metered() -> bool:
    """Android counts the data of the present network (mobile data)."""
    dump = sh("dumpsys connectivity")
    active = re.search(r"Active default network: (\d+)", dump)
    line = next((x for x in dump.splitlines() if "NetworkAgentInfo" in x and active
                 and f"network{{{active[1]}}}" in x), "")
    return "NOT_METERED" not in line


def wifi(on: bool) -> bool:
    """Wi-Fi, or mobile data only."""
    sh(f"svc wifi {'enable' if on else 'disable'}")
    return bool(wait(lambda: metered() != on and " 0% packet loss" in sh("ping -c 1 -W 1 10.0.2.2"), 60, 1))


def run_job() -> None:
    """The 15-minute job, now."""
    sh(f"cmd jobscheduler run -f {APP} 1")


# ---------- what Android knows ----------

def number(cid: str) -> int:
    """The notification number of a clip: Java's String.hashCode()."""
    h = 0
    for ch in cid:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return h - (1 << 32) if h >> 31 else h


def notifications() -> dict[int, dict]:
    """The app's notifications that are showing: {number: {title, text, buttons}}."""
    out, one = {}, None
    for line in sh("dumpsys notification --noredact").split("Notification List:", 1)[-1].splitlines():
        if record := re.match(r" {4}NotificationRecord\(.*?pkg=(\S+) .*?\bid=(-?\d+) ", line):
            one = {"title": "", "text": "", "buttons": []}
            if record[1] == APP:
                out[int(record[2])] = one
        elif line.strip() and not line.startswith("    "):
            break                                           # the next part of the report
        elif one is not None:
            if found := re.match(r"\s+android\.(title|text)=\w+ \((.*)\)$", line):
                one[found[1]] = found[2]
            elif found := re.match(r'\s+\[\d+\] "(.*)" -> ', line):
                one["buttons"].append(found[1])
    return out


def showing(clip: dict) -> dict:
    """The notification of this clip; or what is left of its group (~number), which must go away with it."""
    all_, key = notifications(), number(clip["id"])
    return all_.get(key) or all_.get(~key, {})


def unfolded() -> list[str]:
    """The titles of the notifications that Android did not fold into one line without buttons."""
    return [v["text"] for v in screen() if v["id"] == "android:id/title"]


def posted(clip: dict, mark: int) -> list[float]:
    """When the app showed the notification of this clip since that mark of the log."""
    year = datetime.fromtimestamp(now(), ZONE).year
    event = re.compile(rf"(\d\d-\d\d \d\d:\d\d:\d\d\.\d+) .*notification_enqueue: \[\d+,\d+,{APP},{number(clip['id'])},")
    return [datetime.strptime(f"{year}-{m[1]}", "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=ZONE).timestamp()
            for m in map(event.match, log.since(mark)) if m]


def alarms(kind: str) -> dict[float, str]:
    """The app's alarms of this kind (DUE, REMIND, CHECK): {time: Android's name of the alarm}."""
    return {int(when) / 1000: name for name, when in re.findall(
        rf"Alarm\{{(\w+) type 0 (?:origWhen|when) (\d+)[^}}]* {APP}\}}\s+tag=\*walarm\*:{APP}\.{kind}\b",
        sh("dumpsys alarm"))}


def pref(name: str) -> str | None:
    def whole() -> str:                                     # not while the app is writing it
        xml = sh(f"cat /data/data/{APP}/shared_prefs/queue.xml")
        return xml if xml.endswith("</map>") else ""
    found = re.search(rf'name="{re.escape(name)}"(?: value="([^"]*)"|>([^<]*)<)', wait(whole, 3, 0.1))
    return found and (found[1] if found[1] is not None else found[2])


def state(clip: dict) -> str:
    return pref("s:" + clip["id"]) or ""


def videos() -> set[str]:
    return set(sh(f"ls /data/data/{APP}/files/videos").split())


def gallery() -> set[str]:
    return set(re.findall(r"_display_name=(astra_\S+\.mp4)",
                          sh("content query --uri content://media/external/video/media --projection _display_name")))


def info() -> dict:
    """What the page in the app gets from window.AstraNative.info()."""
    return json.loads(server.js("AstraNative.info()"))


# ---------- the checks ----------

def on_time(what: str, clip: dict, expected: float, mark: int, title: str) -> bool:
    """The notification appears at that second, with that title."""
    times = wait(lambda: posted(clip, mark), 60)
    late = f"{times[0] - expected:+.1f} s" if times else "never"
    ok = check(what, times and -0.5 <= times[0] - expected <= 10, late)
    seen = wait(lambda: showing(clip), 10)
    return check(f"{what}: its text", seen and seen["title"] == title and seen["text"].startswith(clip["title"]),
                 f"{seen.get('title')} / {seen.get('text')} / {seen.get('buttons')}") and ok


def received(what: str, clip: dict, mark: int, caption: str = "", app: str = "TikTok") -> bool:
    """TikTok (or Snapchat) opened and got this clip: every byte of it, and its exact caption."""
    if SDK < 29 and not storage_allowed():                  # the first time, old Android asks
        tap(":id/permission_allow_button")
    line = wait(lambda: next((x for x in log.since(mark) if "FakeTikTok: got " in x), ""), 45)
    if not check(f"{what}: {app} opens", line and app.lower().replace("tiktok", "musically") in line, line[-60:] if line else ""):
        about = re.compile(rf"{APP}|zhiliaoapp|MediaScanner|MediaProvider|Not enough space")
        print("".join(f"      {x[:240]}\n" for x in log.since(mark) if about.search(x))[-9000:], flush=True)
        return False
    got = json.loads(line.split("FakeTikTok: got ", 1)[1])
    text = base64.b64decode(got["caption64"]).decode("utf-8")
    ok = check(f"{what}: the video is identical, byte for byte",
               (got["bytes"], got["sha256"]) == (clip["bytes"], clip["sha256"]),
               f"{got['bytes']} bytes, sha256 {got['sha256'][:16]}…, playable: {got['playable']}")
    return check(f"{what}: the exact caption is in the clipboard", text == (caption or clip["caption"]),
                 repr(text)) and ok


def storage_allowed() -> bool:
    return "WRITE_EXTERNAL_STORAGE: granted=true" in sh(f"dumpsys package {APP}")


def title(clip: dict, again: bool = False) -> str:
    account = next((SNAPCHAT[a] for a, l in server.snaps.items() if clip in l), "")
    return ("Rappel · " if again else "") + (f"{account} · Snapchat" if account else clip["at"][11:16] + " · ton TikTok est prêt")


def path(clip: dict) -> str:
    """The clip's video on the server."""
    return f"/videos/queue/{clip['id']}.mp4"


def move(clip: dict, ts: float) -> None:
    """The bot gives this clip another posting time."""
    clip["ts"], clip["at"] = int(ts), datetime.fromtimestamp(int(ts), ZoneInfo("Europe/Paris")).isoformat()


def first_start() -> None:
    t = now()
    for name, cid, hours, text, creator in (
            ("first", "tFirst_1-9", 1, "Khârn’s “quiet” day & <skulls>", "blood.painter"),
            ("offline", "t-Offline_2", 2, "Titans walk at dawn", "mars_forge"),
            ("later", "yLater_3", 3, "Orks: how it works", "waaagh40k"),
            ("bot", "tBot-4", 4, "Custodes, one vs. all", "gold_ten"),
            ("page", "yPage_5", 6, "Tyranids arrive 🔥", "hive.mind"),
            ("off", "tOff_6", 7, "Night Lords", "midnight"),
            ("off2", "tOff_7", 8, "Iron Warriors", "siege"),
            ("damaged", "tDamaged_8", 11, "Necrons wake", "tomb"),
            ("edited", "tEdited_9", 30, "Sisters of Battle", "rose"),
            ("far", "tFar_10", 100, "Eldar farseer", "ulthwe")):
        clips[name] = server.clip(cid, t + hours * HOUR, text, creator)
    waiting = list(server.items)
    server.clip("tOld_11", t - 20 * HOUR, "Already online", "yesterday", state="published",
                link=f"https://www.tiktok.com/@{ACCOUNT}/video/7", published_at="2026-01-01T12:00:00+01:00")
    server.damaged.add(path(clips["damaged"]))

    check("the app installs", b"Success" in adb("install", "-r", APK))
    check("the fake TikTok installs", b"Success" in adb("install", "-r", FAKE))
    check("first start: the phone is on mobile data", wifi(False))
    open_app()
    if SDK >= 33:
        shot("first-start")
        check("first start: Android asks to allow notifications", tap(":id/permission_allow_button", 60))
    data = {}

    def ready():
        nonlocal data
        try:
            data = info()
        except (TimeoutError, json.JSONDecodeError) as e:
            data = {"error": repr(e)}
        return wanted <= {k for k, v in data.get("items", {}).items() if v["file"] == "yes"}

    def asked() -> dict:
        return {c["id"]: server.asked(path(c)) for c in waiting}

    wanted = {c["id"] for c in waiting if c["ts"] < t + 12 * HOUR and c is not clips["damaged"]}
    check("first start, mobile data: the videos of the next 12 hours are downloaded", wait(ready, 90), asked())
    time.sleep(3)
    check("first start, mobile data: not the others", not asked()[clips["edited"]["id"]], asked())
    check("first start: Wi-Fi is on", wifi(True))
    server.js("AstraNative.sync()")
    ready_soon = [c for c in waiting if c["ts"] < t + 72 * HOUR and c is not clips["damaged"]]
    wanted = {c["id"] for c in ready_soon}
    check("first start, Wi-Fi: the videos of the next 72 hours are downloaded", wait(ready, 90), asked())
    shot("page-in-the-app")
    items = data.get("items", {})
    check("page: AstraNative.info() is valid JSON with every clip",
          items.keys() == {c["id"] for c in server.items} and data["version"] >= 4 and data["notifications"]
          and data["tiktok"] and abs(data["synced"] / 1000 - now()) < 300, {k: v for k, v in data.items() if k != "items"})
    same = [c for c in ready_soon if hashlib.sha256(adb("exec-out", f"cat /data/data/{APP}/files/videos/{c['id']}.mp4"))
            .hexdigest() == c["sha256"]]
    check("first start: the files are identical to the bot's, byte for byte", same == ready_soon, f"{len(same)} files")
    check("first start: each video was downloaded once only", all(server.asked(path(c)) == 1 for c in ready_soon), asked())
    damaged = clips["damaged"]["id"]
    check("first start: a damaged download is refused", server.asked(path(clips["damaged"]))
          and items.get(damaged, {}).get("file") == "no" and damaged + ".mp4" not in videos())
    check("first start: a clip for later is not downloaded yet", not server.asked(path(clips["far"])))
    check("first start: one exact alarm per clip, at its posting time", sorted(alarms("DUE")) ==
          [c["ts"] for c in waiting], [datetime.fromtimestamp(x, ZONE).strftime("%d/%m %H:%M:%S") for x in sorted(alarms("DUE"))])
    check("first start: the 15-minute job is registered",
          re.search(rf"{APP}/\.StatusJob[\s\S]*?PERIODIC: interval=\+15m", sh("dumpsys jobscheduler")))
    check("first start: no notification about an old post", not notifications(), notifications())
    profile = data.get("profile", {})
    check("live numbers: followers, likes and videos of the profile page",
          (profile.get("followers"), profile.get("likes"), profile.get("videos")) == (211, 2526, 8)
          and abs(profile["t"] / 1000 - now()) < 300, profile)
    check("live numbers: not read again within 10 minutes", server.asked("/profile") == 1, server.asked("/profile"))
    check("page: it is told when something changes (window.onAstra)", int(server.js("calls")) > 0, server.js("calls"))


def reminder() -> None:
    """In real time: the bot moves the first clip to 40 seconds from now, the app is closed."""
    clip, old = clips["first"], clips["first"]["ts"]
    move(clip, now() + 40)
    server.js("AstraNative.sync()")
    check("a clip moved by the bot: its alarm moves too",
          wait(lambda: clip["ts"] in alarms("DUE") and old not in alarms("DUE"), 20))
    mark = log.mark()
    check("the app is closed (no process)", close_app())
    on_time("app closed: the reminder comes at the exact time", clip, clip["ts"], mark, title(clip))
    shot("reminder")
    sh("cmd statusbar expand-notifications")
    shot("reminder-open")
    sh("cmd statusbar collapse")
    check("the reminder has its buttons", showing(clip).get("buttons") == ["Publier", "Dans 15 min"])
    again = sorted(alarms("REMIND"))
    check("ignored, it will come back 20 minutes later", len(again) == 1 and abs(again[0] - clip["ts"] - 1200) < 15,
          [f"{x - clip['ts']:.0f} s" for x in again])


def from_the_page() -> None:
    """publish(id) in the page, for a clip whose time is only in 6 hours."""
    clip = clips["page"]
    open_app()
    mark = log.mark()
    server.js(f"AstraNative.publish('{clip['id']}')")
    received("page: publish(id)", clip, mark)
    shot("tiktok-from-the-page")
    check("page: the video is in the gallery (Movies/Astra)", f"astra_{clip['id']}.mp4" in gallery()
          and f"astra_{clip['id']}.mp4" in sh("ls /sdcard/Movies/Astra"), gallery())
    check("page: the profile is checked 3 minutes later", wait(lambda: alarms("CHECK"), 10),
          [f"{x - now():.0f} s" for x in alarms("CHECK")])
    check("page: no more alarm at its posting time", clip["ts"] not in alarms("DUE"))
    check("page: the clip is noted as opened in TikTok", state(clip) == "handed", state(clip))
    open_app()
    mark = log.mark()
    server.js(f"AstraNative.publish('{clip['id']}')")
    received("the same clip again, TikTok still open", clip, mark)
    t = time.monotonic()
    open_app()                                              # you come back: the queue is read again
    wait(lambda: server.asked("/data/queue.json", t), 20)
    time.sleep(3)
    check("published before its time: still noted after the next look at the queue", state(clip) == "handed",
          repr(state(clip)))


def restart() -> None:
    due, remind, checks = alarms("DUE"), alarms("REMIND"), alarms("CHECK")
    old, end = start_id(), log.mark()
    adb("reboot")
    start_phone(old)
    log.off = end, log.mark()
    log.start()
    back = wait(lambda: alarms("DUE").keys() == due.keys(), 120, 2)
    check("after a restart of the phone: every posting alarm is back", back, f"{len(alarms('DUE'))} of {len(due)}")
    check("after a restart of the phone: the ignored reminder is back", alarms("REMIND").keys() == remind.keys(),
          f"{len(alarms('REMIND'))} of {len(remind)}")
    check("after a restart of the phone: the check of the profile is back", alarms("CHECK") or not checks,
          f"{len(alarms('CHECK'))} of {len(checks)}")
    check("after a restart of the phone: the 15-minute job is still there",
          f"{APP}/.StatusJob" in sh("dumpsys jobscheduler"))
    shot("after-restart")


def install_again() -> None:
    kinds = ("DUE", "REMIND", "CHECK")
    old = {k: alarms(k) for k in kinds}
    check("the APK installs over itself", b"Success" in adb("install", "-r", APK))

    def back():
        new = {k: alarms(k) for k in kinds}
        return new["DUE"].keys() == old["DUE"].keys() and not set(new["DUE"].values()) & set(old["DUE"].values())
    check("after the update: every posting alarm is set again", wait(back, 60, 1),
          f"{len(alarms('DUE'))} of {len(old['DUE'])}")
    check("after the update: the reminder and the profile check are there",
          all(bool(alarms(k)) == bool(old[k]) for k in ("REMIND", "CHECK")),
          {k: len(alarms(k)) for k in ("REMIND", "CHECK")})


def confirmed() -> None:
    """Your video is online: the profile has one more."""
    clip = clips["page"]
    wait(lambda: pref("b:" + clip["id"]) is not None, 5)
    server.numbers.update(videoCount=9, followerCount=215, heartCount=2600)
    times = sorted(alarms("CHECK"))
    if not check("the profile check is planned", times):
        return
    mark = log.mark()
    clock(times[0] - 4)
    on_time("one more video on the profile: the phone says it", clip, times[0], mark, "✅ Publié sur TikTok")
    sh("cmd statusbar expand-notifications")
    shot("published")
    check("the clip is noted as seen online", state(clip) == "seen", state(clip))
    open_app()
    profile = info().get("profile", {})
    check("live numbers: new after the post", (profile.get("followers"), profile.get("likes"), profile.get("videos"))
          == (215, 2600, 9), profile)


def ignored() -> None:
    """The first reminder was ignored: it comes back, you open TikTok but publish nothing."""
    clip, times = clips["first"], sorted(alarms("REMIND"))
    if not check("the ignored reminder is planned", times):
        return
    close_app()
    mark = log.mark()
    clock(times[0] - 4)
    on_time("ignored: the reminder comes back", clip, times[0], mark, title(clip, again=True))
    mark = log.mark()
    check('button "Publier" pressed', press("Publier", title(clip, again=True)))
    received('button "Publier"', clip, mark)
    shot("tiktok-from-the-reminder")
    check("the reminder is gone once TikTok is open", not showing(clip), showing(clip))
    question = "Tu as publié ce TikTok ?"
    for turn in range(3):
        times = sorted(alarms("CHECK"))
        if not check(f"profile check {turn + 1} is planned", times):
            return
        t, mark = time.monotonic(), log.mark()
        clock(times[0] - 3)
        wait(lambda: server.asked("/profile", t), 30)
        time.sleep(2)
        if turn < 2:
            check(f"no new video at check {turn + 1}: no question yet", not showing(clip), showing(clip))
    on_time("no new video after 20 minutes: the phone asks", clip, times[0], mark, question)
    check("the question has its buttons", showing(clip).get("buttons") == ["Oui, c'est publié", "Pas encore"])
    check('button "Oui, c\'est publié" pressed', press("Oui, c'est publié", question))
    check('"Oui": the clip is done, the question is gone', wait(lambda: state(clip) == "done" and not showing(clip), 10),
          state(clip))


def offline() -> None:
    """The worst case: no network, screen off, deep sleep, app closed."""
    clip = clips["offline"]
    check("the app is closed again", close_app())
    check("the network is off", network(False))
    sh("dumpsys battery unplug")
    sh("input keyevent KEYCODE_SLEEP")
    idle = sh("dumpsys deviceidle enable > /dev/null; dumpsys deviceidle force-idle")
    mark, t = log.mark(), time.monotonic()
    clock(clip["ts"] - 12)
    on_time("no network, deep sleep, app closed: the reminder is on time", clip, clip["ts"], mark, title(clip))
    check("the phone was really in deep sleep", "idle" in idle and "Unable" not in idle, idle)
    for command in ("dumpsys deviceidle unforce", "dumpsys battery reset", "input keyevent KEYCODE_WAKEUP",
                    "wm dismiss-keyguard"):
        sh(command)
    mark = log.mark()
    check('no network: button "Publier" pressed', press("Publier", title(clip)))
    received("no network", clip, mark)
    shot("tiktok-without-network")
    check("no network: nothing reached the server", not server.asked("/", t))
    check("the network is back", network(True))


def later() -> None:
    clip = clips["later"]
    close_app()
    mark = log.mark()
    clock(clip["ts"] - 6)
    on_time("next clip: the reminder is on time", clip, clip["ts"], mark, title(clip))
    check('button "Dans 15 min" pressed', press("Dans 15 min", title(clip)))
    pressed = now()
    check('"Dans 15 min": the reminder goes away', wait(lambda: not showing(clip), 10))
    times = sorted(alarms("REMIND"))
    check('"Dans 15 min": it will be back in 15 minutes', len(times) == 1 and abs(times[0] - pressed - 900) < 20,
          [f"{x - pressed:.0f} s" for x in times])
    for what, minutes in (('"Dans 15 min": it is back', 40), ("ignored again: it comes back once more", 0)):
        mark = log.mark()
        clock(times[0] - 4)
        on_time(what, clip, times[0], mark, title(clip, again=True))
        last, times = times[0], sorted(alarms("REMIND"))
        if minutes:
            check(f"ignored: one more reminder {minutes} minutes later",
                  len(times) == 1 and abs(times[0] - last - minutes * 60) < 20, [f"{x - last:.0f} s" for x in times])
        else:
            check("then the reminders stop", not times)


def seen_by_the_bot() -> None:
    """You published from the computer: the bot saw it and says so in queue.json."""
    clip = clips["bot"]
    name = f"astra_{clip['id']}.mp4"
    open_app()
    server.js(f"AstraNative.save('{clip['id']}')")
    check("page: save(id) puts the video in the gallery", wait(lambda: name in gallery(), 20), gallery())
    close_app()
    clip.update(state="published", link=f"https://www.tiktok.com/@{ACCOUNT}/video/8",
                published_at=datetime.fromtimestamp(now(), ZONE).isoformat())
    server.numbers.update(videoCount=10, followerCount=230)
    mark = log.mark()
    run_job()
    wait(lambda: posted(clip, mark), 40)
    seen = wait(lambda: showing(clip), 5)
    check("published in queue.json: the phone says it", seen and seen["title"] == "✅ Publié sur TikTok", seen)
    check("published in queue.json: the video is deleted from the app",
          wait(lambda: clip["id"] + ".mp4" not in videos(), 10), videos())
    check("published in queue.json: its copy leaves the gallery", name not in gallery()
          and name not in sh("ls /sdcard/Movies/Astra"), gallery())
    check("published in queue.json: its alarm is gone", clip["ts"] not in alarms("DUE"))
    for _ in range(2):
        t = time.monotonic()
        run_job()
        wait(lambda: server.asked("/data/queue.json", t), 20)
        time.sleep(3)
    check("published in queue.json: said once only", len(posted(clip, mark)) == 1, len(posted(clip, mark)))
    open_app()
    check("live numbers: read again after that post", info().get("profile", {}).get("followers") == 230,
          info().get("profile"))


def numbers_kept() -> None:
    """TikTok does not answer, or answers with another page: the last good numbers stay."""
    before = info().get("profile")
    for kind in ("down", "other"):
        server.profile = kind
        clock(now() + 11 * 60)
        t = time.monotonic()
        server.js("AstraNative.sync()")
        asked = wait(lambda: server.asked("/profile", t), 20)
        time.sleep(1)
        check(f"live numbers: kept after a failed reading ({kind})", asked and info().get("profile") == before,
              info().get("profile"))
    server.profile = "ok"
    t = time.monotonic()
    server.js("AstraNative.sync()")
    check("live numbers: read again when older than 10 minutes", wait(lambda: server.asked("/profile", t), 20)
          and wait(lambda: info()["profile"]["t"] > before["t"], 10))


def phone_was_off() -> None:
    """Two posting times passed without the phone: its alarms never rang."""
    first, last = clips["off"], clips["off2"]
    sh("input keyevent KEYCODE_HOME")
    sh(f"am force-stop {APP}")
    clock(last["ts"] + 300)
    mark = log.mark()
    open_app()
    seen = wait(lambda: showing(last), 30)
    check("the phone was off: the last clip missed is announced", seen and seen["title"] == title(last), seen)
    check("a clip published before its time is not announced at its time", not posted(clips["page"], mark))
    server.js(f"AstraNative.skip('{last['id']}', true)")
    check("page: skip(id) removes the reminder", wait(lambda: not showing(last), 10) and state(last) == "skipped")
    server.js(f"AstraNative.done('{first['id']}', true)")
    check("page: done(id) notes the clip as published", state(first) == "done")


def left_during_the_download() -> None:
    """The video is not on the phone yet; you go back to the home screen while it comes."""
    clip = clips["far"]
    server.slow[path(clip)] = clip["bytes"] / 12
    mark = log.mark()
    server.js(f"AstraNative.publish('{clip['id']}')")
    wait(lambda: server.asked(path(clip)), 15)
    time.sleep(3)
    shot("download-when-publishing")
    sh("input keyevent KEYCODE_HOME")
    wait(lambda: clip["id"] + ".mp4" in videos(), 40)
    time.sleep(4)
    opened = any("FakeTikTok: got " in x for x in log.since(mark))
    check("left during the download: the clip is not noted as opened when TikTok is not", opened or state(clip) == "",
          f"TikTok opened: {opened}, noted: {state(clip)!r}")
    if not opened:
        open_app()
        server.js(f"AstraNative.publish('{clip['id']}')")
    received("video downloaded at the last moment", clip, mark)


def edited() -> None:
    """Your own caption; then the bot finds nothing on the profile and gives the clip a new time."""
    clip = clips["edited"]
    text = "Ma légende à moi 🔥 <b>&amp;\nligne 2 \"ici\"\n#été"
    open_app()
    server.js(f"AstraNative.caption('{clip['id']}', {json.dumps(text)})")
    check("page: caption(id, text) is kept", info()["items"][clip["id"]].get("caption") == text)
    mark = log.mark()
    server.js(f"AstraNative.publish('{clip['id']}')")
    received("your own caption", clip, mark, text)
    clock(clip["ts"] + 13 * HOUR)
    move(clip, clip["ts"] + 24 * HOUR)
    open_app()
    server.js("AstraNative.sync()")
    check("not published, moved by the bot: to publish again, with its new alarm",
          wait(lambda: state(clip) == "" and clip["ts"] in alarms("DUE"), 20), repr(state(clip)))


def repaired() -> None:
    clip = clips["damaged"]
    server.damaged.clear()
    move(clip, now() + 5 * HOUR)

    def again():
        server.js("AstraNative.sync()")                     # does nothing while another download runs
        return wait(lambda: clip["id"] + ".mp4" in videos(), 5)
    check("a video damaged before is downloaded again", wait(again, 40))
    server.js(f"AstraNative.later('{clip['id']}', 30)")
    check("page: later(id, 30) sets a reminder in 30 minutes",
          any(abs(x - now() - 1800) < 20 for x in alarms("REMIND")), [f"{x - now():.0f} s" for x in alarms("REMIND")])


def page_without_network() -> None:
    sh("input keyevent KEYCODE_HOME")
    sh(f"am force-stop {APP}")
    network(False)
    open_app()
    time.sleep(4)
    shot("started-without-network")
    check("started without network, then the network is back", network(True))
    sh("input keyevent KEYCODE_HOME")
    time.sleep(1)
    open_app()
    try:
        check("the page loads when you come back to the app", server.js("1 + 1", 40) == "2")
    except TimeoutError as e:
        check("the page loads when you come back to the app", False, e)


def page_ends() -> None:
    """The process of the page ends (Android needs the memory) or it is stuck: the app stays open, the page comes back."""
    def end() -> list[str]:
        found = re.findall(r"^\s*(\d+) \S*sandboxed_process", sh("ps -A -w -o PID,NAME"), re.M)
        if found:
            sh("kill -9 " + " ".join(found))
        return found

    def answers(seconds: float = 40) -> bool:
        try:
            return server.js("1 + 1", seconds) == "2"
        except TimeoutError:
            return False
    open_app()
    answers()
    app = sh(f"pidof {APP}")
    ended = end()
    check("the page's process ends while you look at it: the app stays open, the page comes back",
          ended and answers() and sh(f"pidof {APP}") == app, f"ended: {ended}")
    time.sleep(1)
    sh("input keyevent KEYCODE_HOME")
    time.sleep(2)
    ended = end()
    time.sleep(3)
    still = sh(f"pidof {APP}") == app
    open_app()
    check("it ends while you are elsewhere: the page is there when you come back",
          ended and still and answers() and sh(f"pidof {APP}") == app, f"ended: {ended}, app still there: {still}")

    if SDK < 29:
        note("SKIP", "the page is stuck: it is opened again by itself", "Android 9 cannot tell; the app does it from Android 10")
    else:
        server.js("setTimeout(function () { for (;;); }, 300), ''")
        start = time.monotonic()
        for _ in range(3):
            time.sleep(1)
            sh("input tap 360 800")                         # Android notices when your finger gets no answer
        check("the page is stuck: it is opened again by itself", answers(60) and sh(f"pidof {APP}") == app,
              f"{time.monotonic() - start:.0f} s")

    message = None
    for _ in range(4):
        end()
        message = wait(lambda: next((v for v in screen() if "plusieurs fois" in v["text"]), None), 6)
        if message or not answers():
            break
    check("it ends again and again: the app says so, it does not try for ever", message, message and message["text"])
    shot("page-ended-again-and-again")
    if message:
        touch(message)
        check("a touch opens the page again", answers() and sh(f"pidof {APP}") == app)


def goes_out_alone() -> None:
    """Automatic publishing: the bot gave these clips to Buffer. No reminder, nothing to do: the phone
    only says when they are online."""
    t = now()
    server.items.clear()
    online, stuck, taken = (server.clip(cid, t + minutes * 60, text, creator) for cid, minutes, text, creator in (
        ("tAlone_20", 40, "Goes out alone", "cadia"), ("tAlone_21", 300, "Refused by TikTok", "armageddon"),
        ("tAlone_22", 900, "Was waiting for you", "terra")))
    open_app()
    server.js("AstraNative.sync()")
    wait(lambda: {online["ts"], stuck["ts"]} <= set(alarms("DUE")), 30)
    server.js("AstraNative.test()")
    check("before: a reminder is showing for this clip", wait(lambda: showing(online), 10))
    for clip in (online, stuck):
        clip["auto"] = True
    server.js("AstraNative.sync()")
    check("goes out alone: the alarm is 3 minutes before, to count your videos",
          wait(lambda: {online["ts"] - 180, stuck["ts"] - 180} <= set(alarms("DUE")), 20)
          and online["ts"] not in alarms("DUE"), sorted(x - t for x in alarms("DUE")))
    check("goes out alone: a reminder that was showing goes away", wait(lambda: not showing(online), 10), showing(online))
    check("goes out alone: the clip you publish yourself keeps its alarm", taken["ts"] in alarms("DUE"))
    server.js(f"AstraNative.publish('{online['id']}')")
    time.sleep(2)
    check("goes out alone: the app does not publish it a second time", state(online) == "", state(online))
    server.js("AstraNative.sync()")                         # (a download that was running has ended)
    check("goes out alone: its video leaves the phone", wait(lambda: online["id"] + ".mp4" not in videos(), 10), videos())
    server.numbers.update(videoCount=20)
    close_app()
    mark = log.mark()
    clock(online["ts"] - 185)
    check("goes out alone: the phone counts your videos just before",
          wait(lambda: pref("b:" + online["id"]) == "20", 40), pref("b:" + online["id"]))
    check("goes out alone: no reminder", not posted(online, mark))
    server.numbers.update(videoCount=21)
    clock(online["ts"] - 5)
    on_time("goes out alone: the phone says that it is online", online, online["ts"], mark, "✅ Publié sur TikTok")
    shot("published-alone")
    online.update(state="published", link=f"https://www.tiktok.com/@{ACCOUNT}/video/30",
                  published_at=datetime.fromtimestamp(now(), ZONE).isoformat())
    server.slots = {"old": {"state": "failed", "title": "Old failure", "detail": "", "link": ""}}
    for _ in range(2):
        mono = time.monotonic()
        run_job()
        wait(lambda: server.asked("/data/slots.json", mono), 20)
        time.sleep(3)
    check("goes out alone: said once only", len(posted(online, mark)) == 1, len(posted(online, mark)))
    mark = log.mark()
    for minutes in (-3, 0, 5, 17, 42):                      # TikTok refused this one: your count never moves
        mono = time.monotonic()
        clock(stuck["ts"] + minutes * 60 - 3)
        wait(lambda: server.asked("/profile", mono), 30)
        time.sleep(2)
    check("not online: the phone looked 4 times", pref("k:" + stuck["id"]) == "3" and not alarms("CHECK"),
          pref("k:" + stuck["id"]))
    check("not online: the phone does not claim it, and asks nothing", not posted(stuck, mark), showing(stuck))
    server.slots["new"] = {"state": "failed", "title": "Refused by TikTok", "detail": "video too long", "link": ""}
    server.slots["midnight"] = {"state": "failed", "title": "Vidéo à supprimer", "head": "🗑️ Vidéo à supprimer", "detail": "Touche ici : elle s'ouvre dans TikTok.",
                                "link": f"https://www.tiktok.com/@{ACCOUNT}/video/30"}
    run_job()
    check("not online: the bot's reason is announced", wait(lambda: any(
        n["title"] == "❌ Publication échouée" and "video too long" in n["text"] for n in notifications().values()), 30),
        notifications())
    check("a request in the comments: its own words, not a failed post", wait(lambda: any(
        n["title"] == "🗑️ Vidéo à supprimer" and n["text"] == "Touche ici : elle s'ouvre dans TikTok." for n in notifications().values()), 30),
        notifications())
    check("not online: old failures are not announced", not any("Old failure" in n["text"] for n in notifications().values()))
    server.slots = {}
    mark = log.mark()
    taken["auto"] = True                                    # given to Buffer at the last minute: the phone does not know yet
    clock(taken["ts"] - 5)
    rang = wait(lambda: posted(taken, mark), 40)
    check("last minute: the reminder leaves by itself", wait(lambda: not showing(taken), 20) and rang, (len(rang or []), showing(taken)))


def snapchat() -> None:
    """The videos of your Snapchat accounts, published by you: the phone tells you when, and opens Snapchat with each one."""
    t = now()
    server.items.clear()
    beside = server.clip("tBeside_30", t + 9 * HOUR, "TikTok beside", "cadia")
    one = server.snap("anime", "anime-quiz-0001", t + 0.5 * HOUR, "Quel héros manque ?")
    two = server.snap("foot", "foot-quiz-0001", t + 0.5 * HOUR, "Où est le ballon ?")
    then, last = (server.snap("foot", f"foot-quiz-000{n}", t + h * HOUR, f"Quiz {n}") for n, h in ((2, 3), (3, 5)))
    server.snap("anime", "anime-quiz-0009", t + 2 * HOUR, "Postée ailleurs", state="posted")
    server.snap("anime", "anime-quiz-0008", t - 50 * HOUR, "Trop vieille")
    check("the fake Snapchat installs", b"Success" in adb("install", "-r", SNAP))
    check("Snapchat: the phone is on Wi-Fi", wifi(True))
    open_app()
    server.js("AstraNative.sync()")
    check("Snapchat: one alarm per video to publish, beside those of TikTok",
          wait(lambda: sorted(alarms("DUE")) == [one["ts"], then["ts"], last["ts"], beside["ts"]], 30), [x - t for x in sorted(alarms("DUE"))])
    check("Snapchat: their videos are ready in advance", wait(lambda: {x["id"] + ".mp4" for x in (one, two, then, last)} <= videos(), 60), videos())
    page = info()
    check("Snapchat: the page knows them, and that Snapchat is there", page["snapchat"] is True and page["version"] >= 6
          and {one["id"], two["id"], beside["id"]} <= set(page["items"]) and "anime-quiz-0009" not in page["items"], list(page["items"]))
    close_app()
    mark = log.mark()
    clock(one["ts"] - 6)
    for clip, name in ((one, "the first account"), (two, "the second one, at the same time")):
        on_time(f"Snapchat, {name}", clip, clip["ts"], mark, title(clip))
    check("Snapchat: the buttons", showing(two).get("buttons") == ["Publier", "Dans 15 min"], showing(two))
    check("Snapchat: told once, no reminder after it", not alarms("REMIND"), alarms("REMIND"))
    sh("cmd statusbar expand-notifications")
    time.sleep(4)                                           # Android 16 folds them after 3 seconds
    shot("snapchat-reminders")
    check("Snapchat: four notifications or more, those with something to do are not folded",
          len([n for n in notifications().values() if n["title"]]) >= 4 and {title(one), title(two)} <= set(unfolded()), unfolded())

    def asked(name: str, button: str) -> bool:
        """The question about the account, then your answer."""
        view = wait(lambda: (lambda v: any(x["text"] == "Compte " + name for x in v)
                             and next((x for x in v if x["text"].casefold() == button.casefold()), None))(screen()), 20)
        shot("snapchat-which-account")
        if view:
            touch(view)
        return bool(view)
    mark = log.mark()
    check('Snapchat: "Publier" pressed', press("Publier", title(one)))
    check("Snapchat: it asks if the right account is open", asked(SNAPCHAT["anime"], "Oui, continuer"))
    received("Snapchat, the first account", one, mark, app="Snapchat")
    shot("snapchat-first-account")
    check("Snapchat: noted, its reminder goes away", wait(lambda: state(one) == "handed" and not showing(one), 10), state(one))
    check("Snapchat: nobody looks at your TikTok for it", not alarms("CHECK") and pref("b:" + one["id"]) is None, alarms("CHECK"))
    check("Snapchat: the video is in the gallery too", f"astra_{one['id']}.mp4" in gallery(), gallery())
    mark = log.mark()
    check('Snapchat, the other account: "Publier" pressed', press("Publier", title(two)))
    check("Snapchat, the other account: it asks again", asked(SNAPCHAT["foot"], "Changer de compte"))
    check('"Changer de compte": Snapchat opens, without a video', wait(lambda: any("FakeTikTok: opened com.snapchat" in x for x in log.since(mark)), 20))
    check('"Changer de compte": the reminder is still there', wait(lambda: showing(two), 10) and state(two) == "", state(two))
    mark = log.mark()
    check("Snapchat: you touch it again", press("Publier", title(two)))
    received("Snapchat, the other account: no question this time", two, mark, app="Snapchat")

    close_app()
    mark = log.mark()
    clock(then["ts"] - 6)
    on_time("Snapchat, the next one", then, then["ts"], mark, title(then))
    check('Snapchat: "Dans 15 min" pressed', press("Dans 15 min", title(then)))
    times = wait(lambda: sorted(alarms("REMIND")), 10)
    check('Snapchat, "Dans 15 min": back in 15 minutes', len(times) == 1 and abs(times[0] - now() - 900) < 30, [f"{x - now():.0f} s" for x in times])
    mark = log.mark()
    clock(times[0] - 4)
    on_time('Snapchat, "Dans 15 min": it is back', then, times[0], mark, title(then, again=True))
    check('Snapchat, "Dans 15 min": once', not alarms("REMIND"), alarms("REMIND"))
    mark = log.mark()
    clock(last["ts"] - 6)
    on_time("Snapchat, the last one", last, last["ts"], mark, title(last))
    check("Snapchat: one reminder at a time for each account", wait(lambda: not showing(then), 10), showing(then))

    check("Snapchat: the phone is on mobile data", wifi(False))
    late = server.snap("foot", "foot-quiz-0004", now() + HOUR, "Quiz 4")
    open_app()
    server.js("AstraNative.sync()")
    wait(lambda: late["ts"] in alarms("DUE"), 20)
    time.sleep(4)
    check("Snapchat, mobile data: nothing is downloaded in advance", late["ts"] in alarms("DUE") and not server.asked(path(late)), server.asked(path(late)))
    mark = log.mark()
    server.js(f"AstraNative.publish('{late['id']}')")
    received("Snapchat, from the page, before its time", late, mark, app="Snapchat")
    check("Snapchat: no more alarm for it", wait(lambda: late["ts"] not in alarms("DUE"), 10))
    check("Snapchat: TikTok keeps its own", alarms("DUE").keys() == {beside["ts"]} and state(beside) == "", [x - t for x in sorted(alarms("DUE"))])
    server.snaps.clear()
    check("Wi-Fi again", wifi(True))
    open_app()
    server.js("AstraNative.sync()")
    check("Snapchat: videos that left the list leave the phone", wait(lambda: not any("quiz" in x for x in videos()), 20), videos())
    check("Snapchat: ...and their reminder goes away", wait(lambda: not showing(last), 10), showing(last))


def version() -> int:
    return int((re.search(r"versionCode=(\d+)", sh(f"dumpsys package {APP}")) or [0, 0])[1])


def updates_itself() -> None:
    """A new version: Android 12 and later install it without you; older ones need your tap."""
    t = now()
    server.items.clear()
    first, second = (server.clip(cid, t + hours * HOUR, text, creator) for cid, hours, text, creator in (
        ("tUpdate_30", 2, "Before the update", "calth"), ("tUpdate_31", 5, "After the update", "isstvan")))
    open_app()
    server.js("AstraNative.sync()")
    wait(lambda: {first["ts"], second["ts"]} == set(alarms("DUE")), 30)
    server.js(f"AstraNative.caption('{second['id']}', 'Ma légende')")
    old, code = version(), NEWER_CODE
    server.files["/videos/app/AstraPosts.apk"] = Path(NEWER).read_bytes()       # a new version is on "GitHub"
    server.app = {"version": code, "url": URL + "/videos/app/AstraPosts.apk"}
    allowed = info()["updates"]
    if SDK >= 26:
        check("update: Android wants your permission first", allowed is False, allowed)
    server.js("AstraNative.sync()")
    ready = wait(lambda: any(n["title"] == "Mise à jour prête" for n in notifications().values()), 40)
    check("update: not allowed yet, a notification says that it is ready", ready, notifications())
    check("update: the page knows it", info()["update"] == code, info()["update"])
    check("update: not installed without permission", version() == old, version())
    if SDK >= 31:
        server.js("AstraNative.allowUpdates()")
        switch = wait(lambda: next((v for v in screen() if v["text"] == "Allow from this source"
                                    or re.search("switch_widget|checkbox", v["id"])), None), 20)
        shot("allow-updates")
        check("update: the button opens Android's switch", switch, [v["text"] for v in screen() if v["text"]][:6])
        move(first, now() + 10 * 60)                        # a clip to publish in 10 minutes: not now
        if switch:
            touch(switch)
        time.sleep(2)
        shot("updates-allowed")
        open_app()
        check("update: allowed", wait(lambda: info()["updates"], 10))
        server.js("AstraNative.sync()")
        time.sleep(6)
        check("update: not while the app is open", version() == old, version())
        sh("input keyevent KEYCODE_HOME")
        time.sleep(3)
        run_job()
        time.sleep(8)
        check("update: not just before a clip you publish", version() == old, version())
        move(first, now() + 2 * HOUR)
        mark = log.mark()
        run_job()
        check("update: installed without you, the app closed", wait(lambda: version() == code, 60, 1), version())
        asked = [x for x in log.since(mark) if "ConfirmInstall" in x or "PackageInstallerActivity" in x]
        check("update: Android asked nothing", not asked, asked[:2] or "")
    else:
        animations(False)
        sh("cmd statusbar expand-notifications")
        note_ = wait(lambda: next((v for v in screen() if v["text"] == "Mise à jour prête"), None), 15)
        shot("update-ready")
        if note_:
            touch(note_)
        texts = []
        for _ in range(12):                                 # Android's own questions
            time.sleep(2)
            views = screen()
            texts.append([v["text"] for v in views if v["text"]][:6])
            if version() == code:
                break
            go = next((v for v in views if v["text"].casefold() in ("settings", "install", "update")), None)
            switch = next((v for v in views if re.search("switch", v["id"], re.I)), None)
            if go:
                touch(go)
            elif switch:
                touch(switch)
                time.sleep(1)
                sh("input keyevent KEYCODE_BACK")
        shot("update-by-hand")
        check("update: installed after your tap", wait(lambda: version() == code, 30, 1), texts)
    done = wait(lambda: any(n["title"] == "Application mise à jour ✓" and "9.9" in n["text"]
                            for n in notifications().values()), 30)
    check("update: a notification says that it is done", done, notifications())
    check("update: the alarms are back", wait(lambda: {first["ts"], second["ts"]} == set(alarms("DUE")), 30),
          f"{len(alarms('DUE'))} of 2")
    check("update: the 15-minute job is still there", f"{APP}/.StatusJob" in sh("dumpsys jobscheduler"))
    open_app()
    check("update: the new version runs, your captions are kept", info()["version"] == code
          and info()["items"][second["id"]].get("caption") == "Ma légende", info()["version"])
    check("update: nothing more to install", info()["update"] == 0 and not sh(
        f"ls /data/data/{APP}/files | grep update"), sh(f"ls /data/data/{APP}/files"))
    shot("updated")


def github(file: str) -> dict:
    """A file of the real bot. GitHub is sometimes too busy for a few seconds."""
    for pause in (3, 10, 20, 0):
        try:
            with urllib.request.urlopen("https://raw.githubusercontent.com/Styrio45/repost-bot/main/docs/data/" + file) as f:
                return json.load(f)
        except urllib.error.URLError:
            if not pause:
                raise
            time.sleep(pause)


def real_update() -> None:
    """The real thing: an older number of the real app (same signature) updates itself from GitHub."""
    if not Path(OLD).exists():
        return note("SKIP", "the real update", "no signed build here")
    newest = github("app.json")["version"]
    adb("uninstall", APP)
    sh("date -u " + time.strftime("%m%d%H%M%Y.%S", time.gmtime()))              # back to the real time
    check("real update: an old version is installed", b"Success" in adb("install", OLD) and version() < newest, version())
    for x in github("queue.json")["items"]:                 # the app waits around the time of a clip
        if x["state"] == "ready" and -HOUR < x["ts"] - now() < 1000:
            clock(x["ts"] + HOUR + 60)
    if SDK < 31:
        return note("SKIP", "real update without you", "Android 11 and older ask you to confirm")
    if SDK >= 33:
        sh(f"pm grant {APP} android.permission.POST_NOTIFICATIONS")
    sh(f"appops set {APP} REQUEST_INSTALL_PACKAGES allow")
    open_app()
    wait(lambda: pref("u:ready"), 60, 1)
    sh("input keyevent KEYCODE_HOME")                       # you leave the app: nothing else to do
    check("real update: the version on GitHub installs itself", wait(lambda: version() == newest, 60, 1),
          f"{version()} of {newest}")


def without_queue() -> None:
    """Automatic publishing (no queue.json): what the bot posted or missed."""
    server.items.clear()
    server.slots = {"a": {"state": "posted", "title": "Old post", "link": ""}}
    sh(f"pm clear {APP}")
    if SDK >= 33:
        sh(f"pm grant {APP} android.permission.POST_NOTIFICATIONS")
    open_app()
    check("no queue: the app reads the bot's status", wait(lambda: server.asked("/data/slots.json"), 30))
    time.sleep(2)
    check("no queue: old posts are not announced", not notifications(), notifications())
    server.slots["b"] = {"state": "failed", "title": "New post", "detail": "refused", "link": ""}
    server.js("AstraNative.sync()")
    check("no queue: a new failure is announced", wait(lambda: any(
        n["title"] == "❌ Publication échouée" for n in notifications().values()), 20), notifications())


def seen_in_page(part: str) -> str:
    """The text of this part of the page (a CSS selector). The page never breaks a line before "?": plain spaces here."""
    return server.js(f"(document.querySelector({json.dumps(part)}) || {{}}).textContent || ''").replace("\u00a0", " ")


def place(part: str) -> tuple[int, int]:
    """Where the middle of this part of the page is on the screen."""
    x, y = json.loads(server.js(f"""(function (r, k) {{ return JSON.stringify([(r.left + r.right) / 2 * k,
        (r.top + r.bottom) / 2 * k]); }})(document.querySelector({json.dumps(part)}).getBoundingClientRect(),
        devicePixelRatio)"""))
    top = {}                                                # where the page begins, under the phone's own bar
    for line in sh(f"dumpsys activity {APP}/.MainActivity").splitlines():
        if view := re.match(r"( +)([\w.$]+)\{\w+ \S+ \S+ -?\d+,(-?\d+)-", line):
            depth = len(view[1])
            top[depth] = top.get(depth - 2, 0) + int(view[3])
            if view[2] == "android.webkit.WebView":
                return round(x), round(y) + top[depth]
    raise ValueError("the page is not on the screen")


def touch_page(part: str) -> None:
    """Your finger on the middle of this part of the page."""
    x, y = place(part)
    touch({"x": x, "y": y})


def lit(part: str, around: int = 70) -> float:
    """How much of the middle of this part of the page is not dark, seen on the screen (0 to 1)."""
    (x, y), raw = place(part), adb("exec-out", "screencap")
    width, height = struct.unpack("<II", raw[:8])
    start = len(raw) - width * height * 4                   # the length of the header depends on the Android version
    points = [start + 4 * (width * j + i) for j in range(y - around, y + around) for i in range(x - around, x + around)]
    return round(sum(max(raw[p:p + 3]) > 100 for p in points) / len(points), 3)


def thrown(part: str) -> int:
    """Your finger throws this 3D sideways: the longest time between two pictures of the page during the next 6 seconds (ms)."""
    server.js(f"document.querySelector({json.dumps(part)}).scrollIntoView({{block: 'center'}}), ''")
    time.sleep(2)
    x, y = place(part)
    server.js("""(function (last, longest, end) {
        requestAnimationFrame(function next() {
            longest = Math.max(longest, performance.now() - last);
            last = performance.now();
            if (last < end) requestAnimationFrame(next); else last = Infinity;
        });
        window.longest = function () { return Math.round(Math.max(longest, performance.now() - last)); };
        return '';
    })(performance.now(), 0, performance.now() + 7000)""")
    sh(f"input swipe {x + 200} {y + 60} {x - 200} {y + 60} 120")
    time.sleep(6)
    try:
        return int(server.js("window.longest()", 60))
    except TimeoutError:
        return 60_000


def real_page() -> None:
    """The real page (docs/) in the app, with the clips of this queue at your next posting times."""
    today = datetime.fromtimestamp(now(), ZoneInfo("Europe/Paris")).replace(minute=0, second=0, microsecond=0)
    times = [(today + timedelta(days=d)).replace(hour=h).timestamp() for d in range(-1, 4) for h in (13, 16, 22)]
    server.items.clear()
    server.clip("tShown_0", [x for x in times if x < now()][-1], "Already online", "yesterday", state="published",
                link=f"https://www.tiktok.com/@{ACCOUNT}/video/9", published_at="2026-01-01T12:00:00+01:00")
    coming = [server.clip(f"yShown-{n}", at, text, creator) for n, (at, text, creator) in enumerate(zip(
        [x for x in times if x > now() + 600], ("Sanguinius, l’ange de Baal", "Krieg: nobody asks why", "Ultramarines",
                                               "The Lion & the Wolf", "Tau: greater good", "Mechanicus hymn"),
        ("baal.archive", "trench_coat", "macragge", "first.legion", "sept_40k", "omnissiah")), 1)]
    clip = coming[0]
    quiz = server.snap("foot", "foot-quiz-0009", [x for x in times if x > now() + 600][0], "Où est le ballon ?")
    server.real_page()
    server.ahead = now() - time.time()
    animations(True)                                        # as on your phone: without them the 3D stands still
    sh(f"am force-stop {APP}")
    mark = log.mark()
    open_app()
    browser = int(re.search(r"Chrome/(\d+)", server.js("navigator.userAgent"))[1])
    if browser < BROWSER:
        time.sleep(10)
        shot("real-page-old-browser")
        return note("SKIP", "the real page in the app", f"the browser inside this virtual phone is Chrome {browser}, "
                    f"the page needs {BROWSER}; a real phone gets the current one from the Play Store")
    shown = wait(lambda: seen_in_page("#hero-title") == clip["title"], 40)
    when = seen_in_page("#hero .when")
    check("real page: the next clip is on top, with its time", shown and clip["at"][11:16] in when,
          f"{seen_in_page('#hero-title')} / {when}")
    check("real page: its video is ready on the phone",
          wait(lambda: "Vidéo prête sur ton téléphone" in seen_in_page("#hero"), 60))
    followers = f"{server.numbers['followerCount']} abonnés"
    check("real page: the numbers read by the phone", wait(lambda: followers in seen_in_page("#account-strip")
          and "lu sur ton téléphone" in seen_in_page("#account-strip"), 20), seen_in_page("#account-strip"))
    check("real page: notifications are allowed, no banner asks for them", info()["notifications"]
          and "notifications" not in seen_in_page("#banners"), seen_in_page("#banners"))
    tabs, opened, drawn = ["publier", "stats", "avis", "bot", "archive"], [], {}
    for tab in tabs:
        touch_page("#tab-" + tab)
        time.sleep(3)
        opened.append(server.js("document.documentElement.dataset.tab"))
        shot("real-page-" + tab)
        view = f"document.querySelector('#panel-{tab} .view3d')"
        if server.js(f"{view} ? ({view}.scrollIntoView({{block: 'center'}}), 'yes') : ''"):
            time.sleep(3)                                   # the 3D draws only while you see it
            shot(f"real-page-{tab}-3d")
            drawn[tab] = int(server.js(f"{view}.parentNode.frames"))
    check("real page: your finger opens each tab", opened == tabs, opened)
    server.js("scrollTo(0, 0), ''")                         # the switch is at the top of the page
    there = []
    for target in ("[data-space=snap]", "#tab-foot", "[data-space=tiktok]"):
        touch_page(target)
        time.sleep(2)
        there.append(server.js("document.documentElement.dataset.tab"))
        shot("real-page-space-" + there[-1])
    check("real page: your finger opens Snapchat, its two accounts, then TikTok again",
          there == ["anime", "foot", tabs[-1]], there)
    check("real page: the 3D is drawn", len(drawn) == 3 and all(drawn.values()), f"images: {drawn}")
    again = {}
    for tab in ("stats", "archive", "publier"):
        touch_page("#tab-" + tab)
        time.sleep(1)
        server.js(f"document.querySelector('#panel-{tab} .view3d').scrollIntoView({{block: 'center'}}), ''")
        time.sleep(3)
        shot(f"real-page-{tab}-again")
        again[tab] = lit(f"#panel-{tab} .view3d")
    check("real page: every 3D is whole when you come back to its tab", min(again.values()) > SEEN, f"lit: {again}")
    waits = {"#orbit": thrown("#orbit")}
    touch_page("#tab-stats")
    time.sleep(2)
    waits["#panel-stats .skyline"] = thrown("#panel-stats .skyline")
    check("real page: you throw the 3D with your finger, the page still follows", max(waits.values()) < STUCK,
          f"longest wait, in ms: {waits}")
    touch_page("#tab-publier")
    server.js("document.querySelector('#orbit').scrollIntoView({block: 'center'}), ''")
    images = lambda: int(server.js("document.querySelector('#orbit').frames"))
    time.sleep(14)                                          # it moves for 9 seconds after your last touch
    before = images()
    time.sleep(4)
    rest = images()
    check("real page: the 3D rests when you leave it alone", rest - before <= 2, f"{rest - before} images in 4 seconds")
    start = log.mark()
    touch_page("#dock .publish")
    received('real page: "Publier sur TikTok"', clip, start)
    open_app()
    check("real page: back from TikTok, it asks if the clip is published",
          wait(lambda: "C'est publié ?" in seen_in_page("#dock"), 15), seen_in_page("#dock"))
    shot("real-page-back-from-tiktok")
    # one new picture is enough: a phone as slow as this one gets no quiet movement any more
    check("real page: back from TikTok, the 3D is drawn again", wait(lambda: images() > rest, 10), f"images: {rest}, then {images()}")
    server.js("document.querySelector('#orbit').scrollIntoView({block: 'center'}), ''")
    time.sleep(4)
    shot("real-page-back-from-tiktok-later")
    check("real page: back from TikTok, the 3D is still whole", wait(lambda: lit("#orbit") > SEEN, 5),
          f"lit: {again['publier']} before, {lit('#orbit')} after")

    server.js("scrollTo(0, 0), ''")
    for target in ("[data-space=snap]", "#tab-foot"):
        touch_page(target)
        time.sleep(2)
    card = "#panel-foot .hero-body + .btn"
    check("real page: the next video for Snapchat, with its time", "Poster sur Snapchat" in seen_in_page(card)
          and quiz["title"] in seen_in_page("#panel-foot") and quiz["at"][11:16] in seen_in_page("#panel-foot"), seen_in_page("#panel-foot")[:200])
    shot("real-page-snapchat")
    adb("install", "-r", SNAP)
    animations(False)
    start = log.mark()
    server.js(f"document.querySelector('{card}').scrollIntoView({{block: 'center'}}), ''")
    touch_page(card)
    view = wait(lambda: next((v for v in screen() if v["text"].casefold() == "oui, continuer"), None), 15)
    if view:
        touch(view)                                         # which account: asked unless it was the last one
    received('real page: "Poster sur Snapchat"', quiz, start, app="Snapchat")
    open_app()
    check("real page: back from Snapchat, nothing is left to post", wait(lambda: "Tout est posté" in seen_in_page("#panel-foot")
          and "Ouverte dans Snapchat" in seen_in_page("#panel-foot"), 15), seen_in_page("#panel-foot")[:200])
    shot("real-page-back-from-snapchat")
    server.snaps.clear()

    def errors(since: int) -> list[str]:
        return [x for x in log.since(since) if "CONSOLE" in x and re.search(r"Uncaught|pageerror|\b[A-Z]\w*Error\b", x)]
    check("real page: no JavaScript error in the phone's log", not errors(mark), errors(mark)[:3] or "")
    start = log.mark()
    server.js("setTimeout(function () { throw new Error('on purpose'); })")
    check("real page: (an error made on purpose is seen there)", wait(lambda: errors(start), 10))


def real_download() -> None:
    """The real thing: the APK you download, the bot's real queue, its videos and page on GitHub.
    Only TikTok stays fake: nothing is published."""
    queue = github("queue.json")
    coming = [x for x in queue["items"] if x["state"] == "ready" and x["ts"] > time.time() + 300]
    if not coming or queue.get("auto"):                     # automatic publishing: nothing to do on the phone
        return note("SKIP", "the real download", "no clip is waiting for the phone in the real queue")
    apk, clip = OUT / "AstraPosts.apk", coming[0]
    urllib.request.urlretrieve("https://github.com/Styrio45/repost-bot/releases/download/app/AstraPosts.apk", apk)
    animations(False)                                       # screen() reads a page that stands still
    adb("uninstall", APP)
    sh("date -u " + time.strftime("%m%d%H%M%Y.%S", time.gmtime()))              # back to the real time
    adb("install", "-r", FAKE)
    installed = b"Success" in adb("install", str(apk))
    name = re.search(r"versionName=(\S+)", sh(f"dumpsys package {APP}"))
    check("the APK of the release installs", installed, name and name[1])
    if SDK >= 33:
        sh(f"pm grant {APP} android.permission.POST_NOTIFICATIONS")
    open_app()
    times = {x["ts"] for x in coming}
    check("real queue: one alarm per clip, at its time", wait(lambda: times <= set(alarms("DUE")), 60, 2),
          f"{len(times & set(alarms('DUE')))} of {len(times)} alarms, next: {clip['at']}")
    file = f"/data/data/{APP}/files/videos/{clip['id']}.mp4"
    check("real queue: the next video is downloaded from GitHub, whole",
          wait(lambda: sh(f"sha256sum {file}").split()[0] == clip["sha256"], 90, 2), f"{clip['title']}, {clip['bytes']} bytes")
    note("INFO", "real queue: your real profile, as the phone reads it", pref("profile") or "TikTok did not answer")

    def on_page() -> bool:
        return any(clip["title"] in v["text"] for v in screen())
    chrome = re.search(r"Current WebView package.*?, (\d+)\.", sh("dumpsys webviewupdate"))
    page = chrome and int(chrome[1]) >= BROWSER
    if page:
        check("real page on GitHub: the next clip is on top", wait(on_page, 60, 2), clip["title"])
        shot("published-app")
        network(False)
        sh(f"am force-stop {APP}")
        open_app()
        check("real page without network: the copy kept on the phone opens", wait(on_page, 60, 2))
        shot("published-app-offline")
        network(True)
    else:
        note("SKIP", "real page on GitHub", f"Chrome {chrome and chrome[1]} in this virtual phone, the page needs {BROWSER}")
    close_app()
    clock(clip["ts"] - 20)
    mark = log.mark()
    on_time("real queue: the reminder comes at the exact time", clip, clip["ts"], mark, title(clip))
    mark = log.mark()
    check("real queue: the button of the reminder", press("Publier", title(clip)))
    received('real queue: "Publier"', clip, mark)
    shot("published-app-tiktok")


def no_crash() -> None:
    lines = log.on()
    bad = [x for x in lines if re.search(rf"(am_crash|am_anr): \[.*({APP}|com\.zhiliaoapp|com\.snapchat)", x)]
    bad += [x for i, x in enumerate(lines) if "FATAL EXCEPTION" in x
            and any(p in y for y in lines[i:i + 4] for p in (APP, "com.zhiliaoapp", "com.snapchat"))]
    check("no crash and no freeze in the phone's log", not bad and len(lines) > 1000, bad[:3] or f"{len(lines)} lines")


def report() -> None:
    for name in ("alarm", "notification --noredact", "jobscheduler", f"package {APP}", "deviceidle", "connectivity"):
        (OUT / f"dumpsys-{name.split()[0]}.txt").write_bytes(adb("shell", f"dumpsys {name}"))
    (OUT / "app-preferences.xml").write_bytes(adb("exec-out", f"cat /data/data/{APP}/shared_prefs/queue.xml"))
    passed, failed, skipped = (sum(1 for x in results if x[0] == kind) for kind in ("PASS", "FAIL", "SKIP"))
    text = (f"Android {sh('getprop ro.build.version.release')} (API {SDK}): "
            f"{passed} passed, {failed} failed, {skipped} skipped")
    print("\n" + text)
    (OUT / "results.txt").write_text(text + "\n" + "".join(
        f"{result}  {what}  [{detail}]\n" for result, what, detail in results), encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"### {text}\n\n" + "".join(
                f"- {result} {what}" + (f" ({detail})" if result != "PASS" else "") + "\n" for result, what, detail in results))
    sys.exit(1 if failed else 0)


# Google's services restart once, 2 or 3 minutes after the phone's first start: Android may end the app with them
TAKEN = re.compile(rf"am_kill .*{APP}.*depends on provider com\.google")
# what the phone's log says about the app when a test stops before its end
ABOUT = re.compile(rf"am_(anr|kill|crash|proc_\w+|low_memory).*({APP}|gms\.persistent)|FATAL|Fatal signal|W Astra|render.?process", re.I)
OUT.mkdir(parents=True, exist_ok=True)
start_phone()
SDK, ZONE = int(sh("getprop ro.build.version.sdk")), ZoneInfo(sh("getprop persist.sys.timezone") or "UTC")
print(f"Android {sh('getprop ro.build.version.release')}, API {SDK}, {ZONE}", flush=True)
server, log, clips = Server(OUT / "server.txt"), Log(), {}
for test in (first_start, reminder, from_the_page, restart, install_again, confirmed, ignored, offline, later,
             seen_by_the_bot, numbers_kept, phone_was_off, left_during_the_download, edited, repaired,
             page_without_network, page_ends, goes_out_alone, snapchat, updates_itself, without_queue, real_page, real_update,
             real_download, no_crash):
    if ONLY and test.__name__ not in ONLY:
        continue
    started, begun = time.monotonic(), log.mark()
    print(f"\n--- {test.__name__}", flush=True)
    try:
        try:
            test()
        except TimeoutError:
            if test is not real_page or not any(TAKEN.search(x) for x in log.since(begun)):
                raise
            print("      Google's services restarted and Android ended the app with them: this test starts again", flush=True)
            test()
    except Exception:
        check(f"{test.__name__} runs to its end", False, traceback.format_exc())
        print("\n".join("      " + x[:240] for x in log.since(begun) if ABOUT.search(x)), flush=True)
    print(f"    {time.monotonic() - started:.0f} s", flush=True)
report()
