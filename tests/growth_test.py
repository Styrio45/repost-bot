"""The followers won and lost, day by day, counted from one reading of the account to the next. (in a copy of the repo)"""
import json, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.getcwd())
from bot import appdata
FAILED = []
def ok(name, cond, more=""): FAILED.extend([] if cond else [name]); print(("PASS " if cond else "FAIL ") + name, "" if cond else more)
CFG = {"timezone": "Europe/Paris"}; START = datetime(2026, 12, 30, 9, 0, tzinfo=timezone.utc)
VIDEO = {"id": "1", "t": "2026-12-29T13:00:00+01:00", "title": "x", "views": 5, "likes": 1, "comments": 0, "shares": 0, "saves": 0, "duration": 5, "link": "x"}
def read(followers, hours, who="astra", videos=(VIDEO,)):
    appdata.write_tiktok(CFG, {"account": {"username": who, "followers": followers, "following": 0, "likes": 9, "videos": 1}, "videos": [dict(v) for v in videos]}, [], START + timedelta(hours=hours))
    return json.loads(appdata.TIKTOK.read_text())
def day(d, n=-1): r = d["history"][n]; return r["d"][5:], r["followers"], r["up"], r["down"]
def seen(d): return [r["followers"] for r in d["readings"]]

appdata.TIKTOK.unlink(missing_ok=True)
a = read(100, 0); ok("the first reading: nobody won, nobody lost", day(a) == ("12-30", 100, 0, 0) and seen(a) == [100], a["history"])
read(103, 1); read(101, 2); a = read(105, 3)
ok("won and lost on the same day are both counted", day(a) == ("12-30", 105, 7, 2) and seen(a) == [100, 103, 101, 105], a["history"])
a = read(None, 4); ok("a page without the figure changes nothing", day(a) == ("12-30", 105, 7, 2) and seen(a)[-1] == 105 and len(seen(a)) == 4, a["history"])
a = read(0, 5); ok("...nor does a zero: it is a page that was badly read", day(a) == ("12-30", 105, 7, 2) and a["account"]["followers"] == 105 and len(seen(a)) == 4, a["history"])
a = read(104, 13.5); ok("23:30 in Paris is a new day only half an hour later", day(a) == ("12-30", 104, 7, 3), a["history"])
a = read(110, 14.5); ok("after midnight the count starts again", day(a) == ("12-31", 110, 6, 0) and day(a, 0) == ("12-30", 104, 7, 3), a["history"])
for h in (15, 16, 17, 18): a = read(110, h)
ok("nothing moves: the two ends of the flat stretch only", seen(a)[-3:] == [104, 110, 110] and a["readings"][-1]["t"].startswith("2026-12-31T04:00"), a["readings"])
a = read(111, 24 * 4); ok("three days without a reading: all on the day it is seen", day(a) == ("01-03", 111, 1, 0) and len(a["history"]) == 3, a["history"])
rows = a["history"]; ok("each day follows the one before", all(r["followers"] - r["up"] + r["down"] == p["followers"] for p, r in zip(rows, rows[1:])), rows)
a = read(112, 24 * 12); ok("the hours are kept ten days, the days for good", seen(a) == [111, 112] and len(a["history"]) == 4, a["readings"])

old = json.loads(appdata.TIKTOK.read_text()); old.pop("readings"); [(r.pop("up"), r.pop("down")) for r in old["history"]]; appdata.TIKTOK.write_text(json.dumps(old))
a = read(115, 24 * 12 + 1); ok("a file from before: it goes on from there", day(a) == ("01-11", 115, 3, 0) and seen(a) == [115] and "up" not in a["history"][0], a["history"])
a = read(7, 24 * 12 + 2, who="another"); ok("another account in config.yaml: a new count", day(a) == ("01-11", 7, 0, 0) and len(a["history"]) == 1 and seen(a) == [7], a["history"])

sys.exit(1 if FAILED else 0)
