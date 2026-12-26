"""Gives Buffer the next clips from another computer, with BUFFER_API_KEY set there; GitHub goes on afterwards. Used once, on 22/12/2026."""
import os, sys
from datetime import datetime, timezone
sys.path.insert(0, os.getcwd())
from bot import autopilot, phonequeue as pq
from bot.state import load_config, load_history, save_history


def bridge(cfg, hist, look_only=False):
    now, failures = datetime.now(timezone.utc).replace(microsecond=0), 0
    q = pq.load()
    link = autopilot.connect(cfg, q, now)
    if link:
        autopilot.check(cfg, hist, q, now, link, False)
        if not look_only:
            failures = autopilot.hand_over(cfg, hist, q, now, link)
    q["mode"] = "phone"                 # until GitHub has the key: later clips stay with the phone
    q["setup"]["given"] = False
    if not look_only:
        pq.save(cfg, hist, q)
        save_history(hist)
    return q, link, failures


if __name__ == "__main__":
    q, link, failures = bridge(load_config(), load_history(), look_only="--go" not in sys.argv)
    print("setup", q["setup"], "| stopped:", q.get("stopped"), "| failures", failures)
    print("in Buffer:", [(i["at"][5:16], i["title"][:30]) for i in q["items"] if i.get("auto") and i["state"] == "ready"])
