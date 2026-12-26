# samples.py out.json theme kind,kind n [seed]: n videos of one kind, each in another look, with the moments to look at
import os, sys, json, random; sys.path.insert(0, os.getcwd()); from bot import quiz as z
out, theme, kinds, n = sys.argv[1], sys.argv[2], sys.argv[3].split(","), int(sys.argv[4]); seed = int(sys.argv[5]) if len(sys.argv) > 5 else 1; L = []
T = {"odd": [1.2, 4, 7.9, 11, 14.9, 18, 21.9], "under": [1.2, 2.9, 4.6, 8.4, 9.8, 18.9, 27.9], "count": [1.2, 4.4, 8.2, 9.9, 13.6, 22.6, 27.9], "gone": [1.2, 5, 9, 10.9, 15, 25, 30.9]}
i = 0
for kind in kinds:
    for k in range(n):
        mem = {theme: {"used": {}, "videos": [{"id": "x", "kind": "x", "look": l, "who": []} for l in z.LOOKS[theme][:0]]}}; rnd = random.Random(f"{seed} {kind} {k}")
        table = z.KINDS[theme][kind]; q = z.choose(rnd, list(table[2](rnd)), z.STEPS[table[1]], {}, set()); look = z.LOOKS[theme][(i + seed) % len(z.LOOKS[theme])]; i += 1
        show = {"theme": theme, "game": table[0], "look": look, "seed": seed + k, "hook": table[4][k % len(table[4])], "dare": rnd.choice(z.DARES["eyes"]), "rounds": [x.write() for x in q], "ranks": [list(r) for r in zip(z.POINTS[3], z.RANKS[theme][0])], "end": z.ENDS[0], "call": z.CALLS[0], "pics": table[6], "levels": ["EASY", "MEDIUM", "EVIL"], "at": T[table[0]]}
        if theme == "foot": show["kits"] = z.kits(show)
        else: h = rnd.choice(list(z.heroes().values())); show.update(color=h["color"], deep=h["deep"])
        L.append(show)
json.dump(L, open(out, "w"), ensure_ascii=False); print(len(L), "videos")
