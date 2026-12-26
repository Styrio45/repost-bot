"""What the reader found in the false exports, compared with the truth. usage: check.py <folder>"""
import json, sys, pathlib
d = pathlib.Path(sys.argv[1]); truth = json.load(open(d / "fake/truth.json")); bad = 0
def say(ok, what):
    global bad; bad += not ok; print("ok  " if ok else "FAIL", what)
for kind in ("json", "html"):
    r = json.load(open(d / f"out-{kind}/found.json")); f = {x["id"]: x for x in r["found"]}
    aside = json.load(open(d / "data/aside.json"))["clips"]; have = {i for c in aside if (c["platform"] == "tiktok" or c.get("file")) and not c.get("gone") for i in c.get("was", [])}
    never = {"Dg0ucdGtbng", "Dg0tBccvKhh"}; want = {i for i in truth.values() if i not in have and i not in never}
    wrong = [x["id"] for x in r["found"] if truth.get(x["uri"]) != x["id"]]
    say(not wrong, f"{kind}: every video goes to its own post ({len(wrong)} wrong: {wrong[:6]})")
    say(not (set(f) & have), f"{kind}: nothing that the list has already"); say(not (set(f) & never), f"{kind}: the two that must stay out do")
    miss = [i for i in want if i not in f]; say(len(miss) <= 1, f"{kind}: {len(f)} found of {len(want)} ({len(miss)} not: {miss[:8]})")
    say(not any(x.get("error") for x in r["found"]), f"{kind}: every video readable")
    say([x["uri"] for x in r["unknown"]].count("media/other/9.mp4") == 1 and len(r["unknown"]) == 1 and not any("stories" in x["uri"] for x in r["unknown"]), f"{kind}: the unknown video is shown, the story is not: {[x['uri'] for x in r['unknown']]}")
    for i in ("DeHeszrB0hT", "DfM9dUctZyj", "Dg53k2Agst8", "DhBeaIksR-H"): say(f.get(i, {}).get("far", [99])[:1] != [99] and sorted(f[i]["far"])[2] <= 8 if f.get(i, {}).get("far") else i == "?" or not f.get(i, {}).get("far"), f"{kind}: {i} pictures {f.get(i, {}).get('far')}")
print(bad, "failed")
