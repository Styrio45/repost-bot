"""Thousands of puzzles of the four games drawn at random: is every answer the right one, and can everything be seen?"""
import os, sys, json, random, collections; sys.path.insert(0, os.getcwd()); from bot import quiz as z
S = os.environ.get("OUT", ".") + "/"; n = collections.Counter(); bad = collections.Counter(); keys = collections.defaultdict(set); pics = set(); js = []; asks = set()
def ok(what, cond, more=""):
    if not cond:
        bad[what] += 1
        if bad[what] < 4: print("FAIL", what, str(more)[:300])
for theme in z.KINDS:
    for seed in range(260):
        rnd = random.Random(f"{theme}{seed}")
        for kind in ("odd", "under", "count", "gone"):
            level = collections.Counter()
            for q in z.KINDS[theme][kind][2](rnd):
                r = q.write(); n[theme, kind] += 1; level[q.level] += 1; keys[theme, kind].add(q.key); asks.update((r["ask"], r.get("watch", "")))
                ok("written twice the same", json.dumps(r) == json.dumps(q.write()), q.key)
                pics |= set(r.get("pics", [])) | {t["pic"] for t in r.get("things", [])} | ({r["pic"]} if "pic" in r else set())
                if kind == "odd": ok("one place in the crowd", 0 <= r["at"] < r["cols"] * r["rows"] and r.get("other") != r["same"], r); ok("two names", "NOT" not in r["fact"] or r["fact"][7:].split(", NOT ")[0] != r["fact"].split(", NOT ")[1], r["fact"])
                if kind == "under":
                    p = r["start"]
                    for a, b in r["swaps"]: ok("two places", a != b and max(a, b) < r["cups"]); p = b if p == a else a if p == b else p
                    ok("under the right cup", p == r["right"] and r["fact"].endswith("ABCD"[p]), r); ok("it moves", sum(1 for a, b in r["swaps"]) == {1: 5, 2: 8, 3: 11}[q.level])
                    if len(js) < 1500: js.append(r)
                if kind == "count":
                    good = [f for f in r["flock"] if f[0] == r["pics"][0]]; ok("the number", str(len(good)) == r["value"], r["value"]); ok("the traps", len(r["flock"]) - len(good) == {1: 0, 2: 5, 3: 9}[q.level])
                    ok("all of them pass in time", all(1.0 <= f[1] and f[1] + f[3] <= 4.9 for f in r["flock"]), r["flock"]); lanes = collections.defaultdict(list)
                    for f in r["flock"]: lanes[f[2]].append(f[1])
                    gap = min((b - a for l in lanes.values() for a, b in zip(sorted(l), sorted(l)[1:])), default=9); speed = (1080 + 2 * r["size"]) / r["flock"][0][3]; ok("they do not touch", gap * speed > r["size"] * 1.2, gap * speed)
                if kind == "gone": t = [x["text"] for x in r["things"]]; ok("no name twice", len(set(t)) == len(t) == {1: 6, 2: 9, 3: 12}[q.level], t); ok("a place for each", sorted(r["after"]) == list(range(len(t)))); ok("the one that is gone", r["fact"] == "IT WAS " + t[r["gone"]]); ok("short names", max(map(len, t)) < 16)
            ok("three levels", set(level) == {1, 2, 3} and min(level.values()) >= 5, (theme, kind, level))
for k, v in n.items(): print(k, v, "puzzles,", len(keys[k]), "different")
print("texts longer than 34:", sorted({a for a in asks if len(a) > 34})); json.dump({"pics": sorted(pics), "under": js}, open(S + "seen.json", "w")); print("FAIL" if bad else "PASS", "the four games", dict(bad) or "")
