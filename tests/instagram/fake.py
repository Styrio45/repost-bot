"""Two false exports (JSON in two ZIPs, HTML in one) made from what is known of the former posts. usage: fake.py <repo> <folder> [folder with real videos]"""
import json, random, subprocess, sys, zipfile, html, pathlib
from datetime import datetime, timedelta, timezone
repo, out, real = (*map(pathlib.Path, sys.argv[1:4]), None)[:3]; sys.path.insert(0, str(repo / "scripts")); import read_instagram_export as x
out.mkdir(exist_ok=True); random.seed(4)
known = x.posts(repo); by = {p["id"]: p for p in known}
REAL = {"DeHeszrB0hT", "DfM9dUctZyj", "Dg53k2Agst8", "DhBeaIksR-H"} if real else set()
some = REAL | {"Dg0ucdGtbng", "Dg0tBccvKhh"} | {p["id"] for p in random.sample(known, 60)} | {p["id"] for p in known if not p["hashes"]} | {p["id"] for p in random.sample([p for p in known if len(x.norm(p["title"])) < 60], 25)} | {"DBwwc7WNwtI", "DBwwmG5tBo_"}
print(len(some), "posts in the false exports")
tiny = out / "tiny.mp4"; subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=108x192:d=2:r=10", "-f", "lavfi", "-i", "sine=d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-metadata", "comment=secret", str(tiny)], check=True)
def bad(s): return s.encode("utf-8").decode("latin-1")          # as Meta writes it
MOIS = "jan fév mar avr mai jui jui aoû sep oct nov déc".split()        # as in the first export
def pacific(t):
    d = datetime.fromtimestamp(t, timezone.utc); summer = datetime(d.year, 3, 8, tzinfo=timezone.utc) < d < datetime(d.year, 11, 2, tzinfo=timezone.utc); return d - timedelta(hours=7 if summer else 8)
one, two, page, truth = zipfile.ZipFile(out / "json-part1.zip", "w"), zipfile.ZipFile(out / "json-part2.zip", "w"), zipfile.ZipFile(out / "html.zip", "w"), {}
reels, boxes = [], []
def put(z, name, i): z.write(real / f"{i}.mp4" if i in REAL else tiny, name)
for n, i in enumerate(sorted(some)):
    p = by[i]; t = p["t"] + random.randint(-25, 25); d = datetime.fromtimestamp(t, timezone.utc)
    text = p["title"] + ("" if len(p["title"]) < 118 else random.choice(["mer40k #fyp", " All credits to someone 🔥\n#more #tags", ""])); name = f"media/reels/{d:%Y%m}/{170000000 + n}.mp4"; truth[name] = i
    reels.append({"media": [{"uri": name, "creation_timestamp": t, "media_metadata": {"video_metadata": {"exif_data": [{"device_id": "x"}]}, "camera_metadata": {"has_camera_metadata": False}}, "title": bad(text)}]})
    put(random.choice([one, two]), f"instagram-x-2026/{name}", i); put(page, name, i)
    w = pacific(t); when = f"{MOIS[w.month - 1]} {w.day:02}, {w.year} {w.hour % 12 or 12}:{w:%M} {'pm' if w.hour > 11 else 'am'}"
    boxes.append(f'<div class="pam _3-95 _2ph- _a6-g uiBoxWhite noborder"><h2 class="_3-95 _2pim _a6-h _a6-i">{html.escape(text)}</h2><div class="_a6-p"><div><div><a target="_blank" href="{name}"><video src="{name}" controls="1"></video></a></div></div></div><div class="_3-94 _a6-o">{when}</div></div>')
# what must not count: a story, a picture, a message, a video nobody knows
extra = [("media/stories/202611/1.mp4", {"ig_stories": [{"uri": "media/stories/202611/1.mp4", "creation_timestamp": 1790000000, "title": ""}]}, "your_instagram_activity/media/stories.json"), ("media/other/9.mp4", None, None)]
for z in (two, page):
    for name, js, where in extra:
        z.write(tiny, name)
        if js: z.writestr(where, json.dumps(js))
    z.writestr("media/posts/202501/5.jpg", b"x")
two.writestr("instagram-x-2026/your_instagram_activity/media/reels.json", json.dumps({"ig_reels_media": reels[:-20]}))
two.writestr("instagram-x-2026/your_instagram_activity/media/posts_1.json", json.dumps([{"title": r["media"][0]["title"], "creation_timestamp": r["media"][0]["creation_timestamp"], "media": [{**r["media"][0], "title": ""}, {"uri": "media/posts/202501/5.jpg", "creation_timestamp": 5, "title": ""}]} for r in reels[-20:]]))
page.writestr("your_instagram_activity/media/reels.html", '<html><body><div class="_li">' + "".join(boxes) + "</div></body></html>")
for z in (one, two, page): z.close()
(out / "truth.json").write_text(json.dumps(truth))
