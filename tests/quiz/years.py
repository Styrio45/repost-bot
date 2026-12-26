"""usage: years.py foot|anime <videos>. Three videos a day for years on each account: does it ever stop, when does a question come back, does the mix stay varied?"""
import os, sys, time; sys.path.insert(0, os.getcwd())
from collections import Counter
from bot import quiz
theme, n = sys.argv[1], int(sys.argv[2]); mem = {t: {"used": {}, "videos": []} for t in quiz.KINDS}; t0 = time.time(); back = []; first = None
for k in range(1, n + 1):
    before = dict(mem[theme]["used"]); v = quiz.video(mem, theme); again = [k - before[q] for q, w in mem[theme]["used"].items() if w == k and q in before]
    if again: back += again; first = first or k
    if k % 365 == 0: last = mem[theme]["videos"][-365:]; print(theme, k, len(mem[theme]["used"]), "questions,", len({x["kind"] for x in last}), "kinds,", Counter(x["kind"] for x in last).most_common(5), f"{time.time() - t0:.0f} s", flush=True)
games = [quiz.KINDS[theme][x["kind"]][0] for x in mem[theme]["videos"]]
print(theme, "first question that came back: video", first, "; how many:", len(back), "; at least", min(back, default=None), "videos later; same game twice in a row:", sum(a == b for a, b in zip(games, games[1:]))); print("PASS" if len(games) == n else "FAIL", theme, n, "videos made")
