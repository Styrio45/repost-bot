# A year of videos in a few seconds: does it always find questions, never twice, and does it change?
import os, sys, collections, json, random, time
sys.path.insert(0, os.getcwd()); from bot import quiz as z
n = int(sys.argv[1]); t0 = time.time()
for theme in z.KINDS:
    mem = {theme: {"used": {}, "videos": []}}; keys = []; last = None; games = collections.Counter(); kinds = collections.Counter(); looks = collections.Counter(); caps = []; same = 0; levels = collections.Counter()
    for i in range(n):
        b = set(mem[theme]["used"]); v = z.video(mem, theme); new = set(mem[theme]["used"]) - b
        want = {"choice": 4, "duel": 5, "truth": 5, "number": 4, "score": 4, "top": 1, "rank": 1}.get(v["show"]["game"], 3)
        assert len(new) == want == len(v["show"]["rounds"]), (v["id"], len(new), want)
        same += v["show"]["game"] == last; last = v["show"]["game"]; games[last] += 1; kinds[v["kind"]] += 1; looks[v["show"]["look"]] += 1; caps.append(len(v["caption"]))
    print(theme, n, "videos,", len(mem[theme]["used"]), "questions, same game twice in a row:", same, "| caption up to", max(caps)); print("  ", dict(games)); print("  ", dict(kinds.most_common())); print("  ", dict(looks))
print("PASS", n, "videos for each account,", round(time.time() - t0, 1), "s")
