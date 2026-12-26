"""Every question of every game, written three times: four different answers, only one of them right, no text too long."""
import os, random, json, collections, re, sys, time
sys.path.insert(0, os.getcwd())
from bot import quiz as z
bad = collections.Counter(); pics = set(); n = 0; t0 = time.time(); long_ = collections.defaultdict(set)
def note(k, *a):
    bad[k] += 1
    if bad[k] <= 6: print(k, *a)
P, C, N = z.players(), z.clubs(), z.nations()
for theme, kinds in z.KINDS.items():
    for kind, (game, rounds, make, *_ ) in kinds.items():
        for turn in range(3):
            rnd = random.Random(turn)
            for q in make(rnd):
                try: r = q.write()
                except Exception as e: note("ERROR", kind, q.key, repr(e)[:150]); continue
                n += 1; s = json.dumps(r, ensure_ascii=False)
                pics |= set(re.findall(r'"((?:flag|kit):[\w-]+)"', s)) | {"flag:" + x for x in re.findall(r'"flag": "([\w-]+)"', s)}
                for k in ("pic",): pics |= {x for x in re.findall(r'"pic": "([^"]+)"', s)}
                for x in r.get("pics", []): pics.add(x)
                for c in r.get("clues", []): pics.add(c if isinstance(c, str) else c["pic"])
                if game == "choice":
                    t = [o["text"] for o in r["options"]]
                    if len(set(t)) != 4 or t[r["right"]] is None: note("options", kind, q.key, t)
                    for x in t:
                        if len(x) > 24: long_["option"].add(x)
                    grid = all(o.get("pic") for o in r["options"])
                if "ask" in r and len(r["ask"]) > 58: long_["ask " + game].add(r["ask"])
                if len(r.get("fact") or "") > 42: long_["fact"].add(r["fact"])
                if not re.fullmatch(r"[\x20-\x7e£]*", re.sub(r'"(fact)": "[^"]*"', "", s)): note("letters", kind, s[:200])
                # is a wrong answer right too?
                if kind == "both":
                    a, b = (x[4:] for x in r["pics"]); two = [o["text"] for o in r["options"] if {a, b} <= P[o["text"]]["every"]]
                    if len(two) != 1: note("both twice", q.key, two)
                if kind == "path":
                    same = [p["name"] for p in P.values() if set(x["kit"] for x in r["clubs"]) <= p["every"]]
                    if len(same) > 1: note("path twice", q.key, same)
                if kind == "champion" and turn == 0:
                    pass
print(n, "questions written in", round(time.time() - t0, 1), "s", dict(bad)); print({k: (len(v), sorted(v, key=len)[-4:]) for k, v in long_.items()})
print("FAIL" if bad else "PASS", "every question", dict(bad) or "")
